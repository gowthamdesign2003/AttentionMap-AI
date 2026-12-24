"""Key-free search discovery. Never infer ranking from a model score."""

import asyncio
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

import httpx
from playwright.async_api import Error as BrowserError

from .capture import capture, validate
from .nlp import embed
from .seo import audit, keywords, place, tokens


class Results(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "result__a" in (a.get("class") or "").split():
            href = a.get("href") or ""
            try:
                parsed = urlsplit(href)
            except ValueError:
                return
            if parsed.path == "/y.js":
                return
            if parsed.hostname in ("duckduckgo.com", "www.duckduckgo.com"):
                href = parse_qs(parsed.query).get("uddg", [""])[0]
            self.current = [href, ""]
            self.items.append(self.current)

    def handle_data(self, data):
        if self.current:
            self.current[1] += data

    def handle_endtag(self, tag):
        if tag == "a":
            self.current = None


def host(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


def rank(url, items):
    key = url.split("#")[0]
    return next(
        (i for i, (href, _) in enumerate(items, 1) if href.split("#")[0] == key), None
    )


async def search(query):
    async with httpx.AsyncClient(
        timeout=8,
        headers={
            "User-Agent": "AttentionMap/1.0 (https://github.com/gowthamdesign2003/AttentionMap-AI)"
        },
    ) as client:
        res = await client.get("https://html.duckduckgo.com/html/", params={"q": query})
        if res.status_code != 200:
            return []
        parser = Results()
        parser.feed(res.text)
        return parser.items


def shortlist(items, site, brief, category):
    choices = []
    seen = {host(site["url"])}
    for url, title in items:
        try:
            validate(url)
        except ValueError:
            continue
        domain = host(url)
        if domain in seen or domain in {
            "youtube.com",
            "wikipedia.org",
            "en.wikipedia.org",
            "reddit.com",
            "instagram.com",
            "facebook.com",
            "linkedin.com",
            "duckduckgo.com",
        }:
            continue
        seen.add(domain)
        choices.append((url, title[:180]))
    if not choices:
        return []
    v = embed(
        [
            category + " " + site["title"],
            brief.audience,
            brief.business,
            *[t for _, t in choices],
        ]
    )
    scores = v[3:] @ (0.45 * v[0] + 0.20 * v[1] + 0.35 * v[2])
    return [choices[i][0] for i in scores.argsort()[::-1][:3] if scores[i] > 0.23]


def compare(site, other, terms, brief, category):
    title = other["title"] + " " + other["description"] + " " + other["body"][:400]
    v = embed(
        [
            category + " " + site["title"] + " " + site["description"],
            brief.audience,
            brief.business,
            title,
        ]
    )
    overlap = set(terms) & set(tokens(title + " " + other["body"]))
    local = bool(place(site) and place(other).casefold() == place(site).casefold())
    relevance = (
        float(v[3] @ (0.45 * v[0] + 0.2 * v[1] + 0.35 * v[2]))
        + 0.18 * len(overlap) / max(1, len(terms))
        + 0.08 * local
    )
    return relevance, local


async def research(site, brief, category, manual, discover):
    terms = keywords(site)[:6]
    parts = terms[:4] + [category if category != "General" else "", place(site)]
    query = " ".join(dict.fromkeys(" ".join(parts).casefold().split()))[:180]
    report = audit(site, terms)
    peers = []
    failed = []
    items = []
    if discover and terms:
        try:
            items = await search(query)
        except (httpx.HTTPError, ValueError):
            items = []
    report.update(
        query=query if discover else "",
        searched=datetime.now(UTC).date().isoformat(),
        position=rank(site["url"], items),
        sourceAvailable=bool(items),
    )
    candidates = await asyncio.to_thread(shortlist, items, site, brief, category)
    seen = {host(site["url"])}
    for url in [*manual, *candidates]:
        if host(url) in seen:
            if url in manual:
                failed.append(url)
            continue
        seen.add(host(url))
        meta = []
        try:
            async with asyncio.timeout(32):
                await capture(url, ["Desktop"], meta)
            other = meta[0]
            if host(other["url"]) != host(url) and host(other["url"]) in seen:
                raise ValueError("duplicate redirect")
            seen.add(host(other["url"]))
            relevance, local = await asyncio.to_thread(
                compare, site, other, terms, brief, category
            )
            if url not in manual and (
                relevance < 0.4 or not set(terms) & set(keywords(other))
            ):
                continue
            peer = audit(other, terms)
            gaps = [
                w
                for w in peer["keywords"]
                if w
                not in set(
                    tokens(
                        " ".join(
                            [
                                site["body"],
                                site["title"],
                                site["description"],
                                *[t for _, t in site["headings"]],
                            ]
                        )
                    )
                )
            ][:4]
            peer.update(
                position=rank(other["url"], items),
                manual=url in manual,
                gaps=gaps,
                sameRegion=local,
            )
            peers.append((relevance, peer))
        except (BrowserError, ValueError, OSError, TimeoutError):
            if url in manual:
                failed.append(url)
        if len(peers) >= 3:
            break
    report.update(
        peers=[p for _, p in sorted(peers, key=lambda pair: -pair[0])], failed=failed
    )
    return report
