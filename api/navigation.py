"""One-hop discovery. Only the saved, approved paths are selectable."""

import asyncio
import os
import re
import time
from contextlib import asynccontextmanager
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree.ElementTree import ParseError

import httpx
from bs4 import BeautifulSoup
from defusedxml import ElementTree
from protego import Protego

from .capture import tunnel, validate

AGENT = "AttentionMap"
LIMIT = max(1, min(30, int(os.getenv("ATTENTIONMAP_MAX_PAGES", "12"))))
MAPS = max(0, min(5, int(os.getenv("ATTENTIONMAP_MAX_SITEMAPS", "2"))))
DEPTH = max(1, min(8, int(os.getenv("ATTENTIONMAP_MAX_DEPTH", "3"))))
PRIVATE = re.compile(
    r"(?:^|[/._-])(accounts?|admin|auth|cart|checkout|login|logout|register|sign[-_]?(?:up|in|out)|password|payment|private|profile|dashboard|settings|wp-admin|api|unsubscribe|delete|oauth|session|billing|orders?)(?:[/._-]|$)",
    re.IGNORECASE,
)
PRIORITY = re.compile(
    r"\b(about|products?|services?|solutions|pricing|features|plans|contact|careers|support|customers|platform|shop|courses|enterprise)\b",
    re.IGNORECASE,
)


def home(url):
    return urlsplit(url).path.lower() in (
        "",
        "/",
        "/index.html",
        "/index.htm",
        "/index.php",
    )


def normalize(root, href, *, sitemap=False):
    try:
        if len(href) > 2048 or any(c in href for c in "\\\r\n\t"):
            return None
        u = urlsplit(validate(urljoin(root, href)))
        if u.hostname != urlsplit(root).hostname or u.query:
            return None
        path = unquote(u.path)
        if (
            any(c in path for c in "%\\?#;")
            or "%2f" in u.path.lower()
            or re.search(r"[\x00-\x1f\x7f]", path)
            or "//" in path
            or any(p in (".", "..") for p in path.split("/"))
        ):
            return None
        if PRIVATE.search(path):
            return None
        if sitemap:
            if not path.lower().endswith(".xml"):
                return None
        elif (
            home(u.geturl())
            or len(path.strip("/").split("/")) > DEPTH
            or re.search(r"\.(?!html?$|php$|aspx?$)[^/]+$", path, re.IGNORECASE)
        ):
            return None
        return u._replace(netloc=u.hostname, fragment="").geturl()
    except ValueError:
        return None


def candidates(root, html, locations, rules):
    options = {}
    blocked = set()

    def add(href, label="", nav=False, source=0, nofollow=False):
        url = normalize(root, href)
        if not url or not rules.can_fetch(url, AGENT):
            return
        path = unquote(urlsplit(url).path).rstrip("/")
        key = path.casefold()
        if nofollow:
            blocked.add(key)
            return
        name = (
            " ".join(label.split())[:60]
            or re.sub("[-_]", " ", path.split("/")[-1]).title()
        )
        rank = (
            0 if nav else 1,
            0 if PRIORITY.search(path + " " + name) else 1,
            source,
            path.count("/"),
        )
        if key not in options or rank < options[key][0]:
            options[key] = (rank, {"url": url, "label": name})

    for a in BeautifulSoup(html, "html.parser").select("a[href]"):
        add(
            a["href"],
            a.get_text(" ", strip=True),
            a.get("data-nav") == "1",
            nofollow="nofollow" in (r.lower() for r in a.get("rel", [])),
        )
    for loc in locations:
        add(loc, source=1)
    return [
        entry
        for _, entry in sorted(
            (v for k, v in options.items() if k not in blocked), key=lambda t: t[0]
        )
    ][: LIMIT - 1]


@asynccontextmanager
async def public_client():
    # Use the same DNS-pinned, public-only HTTPS tunnel as browser captures.
    handlers = set()

    def accept(reader, writer):
        task = asyncio.create_task(tunnel(reader, writer))
        handlers.add(task)
        task.add_done_callback(handlers.discard)

    proxy = await asyncio.start_server(accept, "127.0.0.1", 0)
    async with (
        proxy,
        httpx.AsyncClient(
            proxy=f"http://127.0.0.1:{proxy.sockets[0].getsockname()[1]}",
            trust_env=False,
            follow_redirects=False,
            timeout=6,
            headers={"User-Agent": AGENT, "Accept-Encoding": "identity"},
        ) as client,
    ):
        try:
            yield client
        finally:
            proxy.close()
            for task in handlers:
                task.cancel()
            await asyncio.gather(*handlers, return_exceptions=True)


async def read(client, url, limit, headers=None):
    client.cookies.clear()
    async with client.stream("GET", url, headers=headers) as response:
        if response.status_code in (404, 410):
            return None
        response.raise_for_status()
        data = bytearray()
        async for chunk in response.aiter_bytes(chunk_size=32768):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError("Document exceeds crawl budget")
        return bytes(data), response.headers


class Policy:
    def __init__(self, rules):
        self.rules = rules
        rate = rules.request_rate(AGENT)
        self.delay = max(
            rules.crawl_delay(AGENT) or 0, rate.seconds / rate.requests if rate else 0
        )
        self.last = time.monotonic()
        self.lock = asyncio.Lock()

    async def permit(self, url):
        if (
            not self.rules.can_fetch(url, AGENT)
            or self.delay > 15
            or self.rules.visit_time(AGENT)
        ):
            raise ValueError("Crawling restricted")
        async with self.lock:
            await asyncio.sleep(max(0, self.last + self.delay - time.monotonic()))
            self.last = time.monotonic()

    async def document(self, url, user_agent):
        await self.permit(url)
        async with public_client() as client:
            result = await read(
                client, url, 6_000_000, {"User-Agent": user_agent + " " + AGENT}
            )
        if not result:
            raise ValueError("Page unavailable")
        body, headers = result
        if (
            "text/html" not in headers.get("content-type", "").lower()
            or "attachment" in headers.get("content-disposition", "").lower()
        ):
            raise ValueError("Only public HTML pages are supported")
        return body, {
            k: v
            for k, v in headers.items()
            if k
            not in (
                "content-length",
                "content-encoding",
                "transfer-encoding",
                "connection",
                "set-cookie",
            )
        }


async def policy_for(url):
    async with public_client() as client:
        result = await read(client, urljoin(url, "/robots.txt"), 512000)
    raw = result[0].decode("utf-8-sig", errors="replace") if result else ""
    if raw.lstrip().startswith("<"):
        raise ValueError("Invalid robots response")
    return Policy(Protego.parse(raw))


def parse_map(data):
    xml = ElementTree.fromstring(data, forbid_dtd=True)
    return xml.tag.split("}")[-1] == "sitemapindex", [
        el.text.strip()
        for el in xml.iter()
        if el.tag.split("}")[-1] == "loc" and el.text
    ][:2000]


async def discover_pages(meta):
    root = meta["url"]
    if LIMIT <= 1 or meta.get("nofollow") or not home(root):
        return []
    try:
        async with asyncio.timeout(10):
            policy = await policy_for(root)
            if not policy.rules.can_fetch(root, AGENT):
                return []
    except (httpx.HTTPError, OSError, ValueError, TimeoutError):
        return []
    locations = []
    queue = [*policy.rules.sitemaps, urljoin(root, "/sitemap.xml")]
    visited = set()
    try:
        async with asyncio.timeout(12), public_client() as client:
            while queue and len(visited) < MAPS:
                url = normalize(root, queue.pop(0), sitemap=True)
                if not url or url in visited:
                    continue
                visited.add(url)
                try:
                    await policy.permit(url)
                    result = await read(client, url, 1_500_000)
                    if result:
                        index, links = await asyncio.to_thread(parse_map, result[0])
                        if index:
                            queue[:0] = links[:MAPS]
                        else:
                            locations.extend(links)
                except (httpx.HTTPError, ParseError, LookupError, ValueError):
                    continue
    except (TimeoutError, OSError):
        pass
    return await asyncio.to_thread(
        candidates, root, meta.get("anchors", ""), locations, policy.rules
    )
