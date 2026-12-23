import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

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


EXTRACT = """() => Array.from(document.querySelectorAll('h1,h2,h3,p,a,button,[role=button],input,img,video')).flatMap(el=>{
 const r=el.getBoundingClientRect(),s=getComputedStyle(el)
 const x=Math.max(0,r.x),y=Math.max(0,r.y),w=Math.min(innerWidth,r.right)-x,h=Math.min(innerHeight,r.bottom)-y
 if(w<6||h<6||s.visibility!=='visible'||+s.opacity===0)return []
 const top=document.elementFromPoint(x+w/2,y+h/2)
 if(!top||(!el.contains(top)&&!top.contains(el)))return []
 const text=(el.innerText||el.alt||el.getAttribute('aria-label')||el.placeholder||el.title||'').trim().slice(0,140)
 return text?[{text,tag:el.tagName.toLowerCase(),box:[x/innerWidth,y/innerHeight,w/innerWidth,h/innerHeight]}]:[]
}).slice(0,60)"""


async def capture(url, devices):
    validate(url)
    proxy = await asyncio.start_server(tunnel, "127.0.0.1", 0)
    async with proxy, async_playwright() as pw:
        browser = await pw.chromium.launch(
            chromium_sandbox=True,
            proxy={
                "server": f"http://127.0.0.1:{proxy.sockets[0].getsockname()[1]}",
                "bypass": "<-loopback>",
            },
            args=[
                "--disable-quic",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            ],
        )
        results = []
        try:
            for device in devices:
                w, h = SIZES[device]
                page = await browser.new_page(
                    viewport={"width": w, "height": h},
                    is_mobile=device != "Desktop",
                    has_touch=device != "Desktop",
                    service_workers="block",
                    accept_downloads=False,
                )

                page.context.on(
                    "page", lambda extra: asyncio.create_task(extra.close())
                )
                requests = 0

                async def route(req):
                    nonlocal requests
                    requests += 1
                    if (
                        requests > 180
                        or req.request.method not in ("GET", "HEAD")
                        or req.request.resource_type in ("media", "websocket")
                    ):
                        await req.abort()
                        return
                    if req.request.url.startswith("https://"):
                        await req.continue_()
                    else:
                        await req.abort()

                await page.context.route("**/*", route)
                await page.context.route_web_socket("**/*", lambda ws: ws.close())
                response = await page.goto(
                    url, wait_until="domcontentloaded", timeout=20000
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
                shot = await page.screenshot(animations="disabled", timeout=8000)
                elements = await page.evaluate(EXTRACT)
                if not elements:
                    raise ValueError("No readable elements found in this viewport.")
                results.append((device, shot, elements))
                await page.context.close()
        finally:
            await browser.close()
        return results
