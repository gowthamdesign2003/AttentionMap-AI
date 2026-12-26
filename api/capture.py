import asyncio
import ipaddress
import os
import socket
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

from .document import IncompletePage, snapshot
from .runtime import COMPACT, release_buffers

SIZES = {"Desktop": (1440, 900), "Tablet": (820, 1180), "Mobile": (390, 844)}


def validate(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username is not None
        or u.port not in (443, None)
        or any(c in url for c in "\\\r\n\t ")
    ):
        raise ValueError("Use a public HTTPS address without credentials.")
    try:
        address = ipaddress.ip_address(u.hostname)
    except ValueError:
        if "." not in u.hostname or u.hostname.endswith(
            (".local", ".localhost", ".internal")
        ):
            raise ValueError("Use a public domain.")
    else:
        if not public(address):
            raise ValueError("Private addresses are unavailable.")
    return url


def public(ip):
    a = ipaddress.ip_address(ip)
    return a.version == 4 and a.is_global and not a.is_multicast and not a.is_reserved


async def relay(reader, writer):
    remaining = 20 * 1024 * 1024
    while chunk := await asyncio.wait_for(reader.read(65536), 12):
        remaining -= len(chunk)
        if remaining < 0:
            raise ValueError("Transfer too large")
        writer.write(chunk)
        await writer.drain()


async def tunnel(reader, writer):
    remote = None
    try:
        async with asyncio.timeout(45):
            header = await reader.readuntil(b"\r\n\r\n")
            method, target, _ = header.split(b"\r\n")[0].decode("ascii").split()
            host, port = target.rsplit(":", 1)
            if method != "CONNECT" or port != "443":
                return
            addresses = await asyncio.get_running_loop().getaddrinfo(
                host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM
            )
            ip = addresses[0][4][0]
            if not public(ip):
                return
            upstream, remote = await asyncio.open_connection(
                ip, 443, family=socket.AF_INET
            )
            writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            async with asyncio.TaskGroup() as group:
                group.create_task(relay(reader, remote))
                group.create_task(relay(upstream, writer))
    except (OSError, ValueError, EOFError, asyncio.LimitOverrunError, ExceptionGroup):
        return  # Drop malformed requests and disconnected tunnels.
    finally:
        writer.close()
        if remote:
            remote.close()


# Render icons inside the isolated browser. Report viewers never contact peer sites.
ICON = """async () => {
  const links = [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')];
  const sources = [...new Set([...links.map(el=>el.href),location.origin+'/favicon.ico'])];
  for(const src of sources.filter(s=>s.startsWith('https://')).slice(0,3)){
    try {
      const img = new Image(32,32);
      img.crossOrigin='anonymous';
      img.src=src;
      await img.decode();
      const c=document.createElement('canvas');
      c.width=c.height=32;
      c.getContext('2d').drawImage(img,0,0,32,32);
      return c.toDataURL('image/png');
    } catch {}
  }
  return '';
}"""


# One Chromium process per API lifespan. Each page owns a fresh incognito
# context and the same restricted CONNECT proxy applies to every request.
_shared = None


@asynccontextmanager
async def browser_session():
    if COMPACT:
        await asyncio.to_thread(release_buffers)
    proxy = await asyncio.start_server(tunnel, "127.0.0.1", 0)
    async with proxy, async_playwright() as pw:
        browser = await pw.chromium.launch(
            chromium_sandbox=True,
            env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"},
            proxy={
                "server": f"http://127.0.0.1:{proxy.sockets[0].getsockname()[1]}",
                "bypass": "<-loopback>",
            },
            args=[
                *(
                    [
                        "--renderer-process-limit=2",
                        "--disable-gpu",
                        "--enable-low-end-device-mode",
                        "--num-raster-threads=1",
                        "--force-gpu-mem-available-mb=32",
                        "--disk-cache-size=1048576",
                        "--js-flags=--max-old-space-size=64",
                    ]
                    if COMPACT
                    else []
                ),
                "--disable-quic",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            ],
        )
        try:
            yield browser
        finally:
            await browser.close()


@asynccontextmanager
async def browser_lifespan():
    global _shared
    if COMPACT:
        yield
        return
    async with browser_session() as browser:
        _shared = (asyncio.get_running_loop(), browser, asyncio.Semaphore(3))
        try:
            yield
        finally:
            _shared = None


@asynccontextmanager
async def browser_slot():
    if (
        _shared
        and _shared[0] is asyncio.get_running_loop()
        and _shared[1].is_connected()
    ):
        async with _shared[2]:
            yield _shared[1]
    else:
        async with browser_session() as browser:
            yield browser


# Playwright resolves URLs using the actual DOM base. Pass only bounded anchor
# markup to BeautifulSoup, avoiding page scripts, hidden forms and large assets.
LINKS = """()=>Array.from(document.querySelectorAll('a[href]')).slice(0,600).map(a=>{
 const link=document.createElement('a')
 if(typeof a.href!=='string'||a.href.length>2048||a.hasAttribute('download'))return ''
 link.href=a.href
 link.rel=(a.rel||'').toLowerCase().split(/\\s+/).includes('nofollow')?'nofollow':''
 link.dataset.nav=a.closest('nav,header,[role=navigation]')?'1':'0'
 link.textContent=(a.innerText||a.getAttribute('aria-label')||a.title||'').trim().slice(0,80)
 return link.outerHTML
}).join('')"""


async def limit_memory(page, exceeded, stats=Path('/sys/fs/cgroup/memory.stat')):
    """Ask Chromium to evict caches before the host has to kill the API."""
    if not stats.is_file():
        return
    session = await page.context.new_cdp_session(page)
    next_pressure = 0
    while True:
        fields = dict(line.split() for line in stats.read_text().splitlines())
        used = sum(int(fields.get(k, 0)) for k in ("anon", "shmem", "kernel"))
        if used > 450 * 1024**2:
            exceeded.set()
            await page.context.close()
            return
        now = asyncio.get_running_loop().time()
        if used > 315 * 1024**2 and now >= next_pressure:
            next_pressure = now + 2
            try:
                await session.send(
                    "Memory.simulatePressureNotification", {"level": "critical"}
                )
            except BrowserError:
                # A renderer swap must not disable the host memory cutoff.
                pass
        await asyncio.sleep(0.25)


async def capture(url, devices, evidence=None, *, evidence_only=False, policy=None):
    validate(url)
    results = []
    for device in devices:
        async with browser_slot() as browser:
            w, h = SIZES[device]
            context = await browser.new_context(
                viewport={"width": w, "height": h},
                is_mobile=device != "Desktop",
                has_touch=device != "Desktop",
                service_workers="block",
                accept_downloads=False,
            )
            guard = None
            exceeded = asyncio.Event()
            try:
                page = await context.new_page()
                if COMPACT:
                    guard = asyncio.create_task(limit_memory(page, exceeded))
                page.context.on(
                    "page", lambda extra: asyncio.create_task(extra.close())
                )
                requests = 0
                document = None
                if policy:
                    document = await policy.document(
                        url, await page.evaluate("()=>navigator.userAgent")
                    )

                async def route(req, _request, current=page):
                    nonlocal requests, document
                    requests += 1
                    if (
                        requests > 500
                        or req.request.method not in ("GET", "HEAD")
                        or req.request.resource_type in ("media", "websocket")
                    ):
                        await req.abort()
                        return
                    if policy and req.request.is_navigation_request():
                        if (
                            document
                            and req.request.url == url
                            and req.request.frame == current.main_frame
                        ):
                            body, headers = document
                            document = None
                            await req.fulfill(status=200, headers=headers, body=body)
                        else:
                            await req.abort()
                        return
                    if req.request.url.startswith("https://"):
                        await req.continue_()
                    else:
                        await req.abort()

                await page.context.route("**/*", route)
                await page.context.route_web_socket("**/*", lambda ws: ws.close())
                response = await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=55000 if COMPACT else 20000,
                )
                if not response or not response.ok:
                    raise ValueError("The site declined capture.")
                validate(page.url)
                await page.wait_for_timeout(1300)
                if (await page.title()).lower().strip() in {
                    "just a moment...",
                    "access denied",
                    "verify you are human",
                }:
                    raise ValueError("Site requires human verification")
                snap = await snapshot(page, evidence_only=evidence_only)
                if snap is not None:
                    results.append((device, *snap))
                if evidence is not None:
                    from .seo import EVIDENCE

                    meta = await page.evaluate(EVIDENCE)
                    validate(meta["url"])
                    meta["noindex"] |= (
                        "noindex" in response.headers.get("x-robots-tag", "").lower()
                    )
                    if policy and (meta["noindex"] or meta["url"].split("#")[0] != url):
                        raise ValueError("Page restricted or redirected")
                    if (
                        not policy
                        and not evidence_only
                        and urlsplit(meta["url"]).path
                        in ("", "/", "/index.html", "/index.htm", "/index.php")
                    ):
                        meta["nofollow"] = await page.evaluate(
                            """()=>Array.from(document.querySelectorAll('meta[name="robots" i],meta[name="attentionmap" i]')).some(m=>/nofollow|none/i.test(m.content))"""
                        ) or any(
                            t in response.headers.get("x-robots-tag", "").lower()
                            for t in ("nofollow", "none")
                        )
                        if not meta["nofollow"]:
                            meta["anchors"] = await page.evaluate(LINKS)
                    if evidence_only:
                        try:
                            async with asyncio.timeout(2):
                                icon = await page.evaluate(ICON)
                                if (
                                    isinstance(icon, str)
                                    and icon.startswith("data:image/png;base64,")
                                    and len(icon) < 9000
                                ):
                                    meta["favicon"] = icon
                        except (TimeoutError, BrowserError):
                            pass
                    evidence.append(meta)

            finally:
                if guard:
                    guard.cancel()
                    await asyncio.gather(guard, return_exceptions=True)
                    if exceeded.is_set():
                        raise IncompletePage("This page exceeds the demo memory limit. Try a lighter page.")
                await context.close()
    return results
