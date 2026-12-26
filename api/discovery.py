"""Extract a public search profile locally and query only our loopback SearXNG."""

import asyncio
import re
import time
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx
import tldextract

from .capture import validate

domain = tldextract.TLDExtract(
    suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True
)
ENDPOINT = "http://127.0.0.1:8888/search"
BLOCKED = {
    "facebook.com",
    "linkedin.com",
    "youtube.com",
    "pinterest.com",
    "wikipedia.org",
    "reddit.com",
    "instagram.com",
    "x.com",
    "tiktok.com",
    "duckduckgo.com",
    "bing.com",
    "google.com",
    "yelp.com",
    "clutch.co",
    "g2.com",
    "trustpilot.com",
    "tripadvisor.com",
    "amazon.com",
    "quora.com",
    "medium.com",
    "justdial.com",
    "sulekha.com",
    "indeed.com",
    "glassdoor.com",
}
DIRECTORY = re.compile(
    r"\b(?:top|best)\s+\d+|\b(?:directories|directory|alternatives to|ranked|reviews|list of|job listings)\b|\b(?:best|top)\b.{0,45}\b(?:agencies|companies|providers|firms)\b",
    re.IGNORECASE,
)


def host(url):
    parsed = domain(urlsplit(url).hostname or "")
    return parsed.top_domain_under_public_suffix or parsed.fqdn


# The API serializes analyses on one worker. Cache only successful public results.
_cache = {}
_next_request = 0.0


async def search(query):
    global _next_request
    key = (ENDPOINT, datetime.now(UTC).date(), query)
    now = time.monotonic()
    if key in _cache and _cache[key][0] > now:
        return {**_cache[key][1], "cached": True}
    if _next_request > now:
        await asyncio.sleep(_next_request - now)
    _next_request = time.monotonic() + 1.5
    async with httpx.AsyncClient(
        trust_env=False, timeout=10, headers={"X-Real-IP": "127.0.0.1"}
    ) as client:
        response = await client.get(
            ENDPOINT,
            params={
                "q": query,
                "format": "json",
                "language": "en",
                "categories": "general",
            },
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise TypeError("Invalid search response")
        if data["results"]:
            if len(_cache) >= 64:
                _cache.pop(next(iter(_cache)))
            data = {
                "results": data["results"][:35],
                "unresponsive_engines": data.get("unresponsive_engines", []),
            }
            _cache[key] = (time.monotonic() + 1800, data)
        return data


async def discover(queries):
    items = []
    warnings = []
    attempts = 0
    failures = 0
    for query in queries[:2]:
        for retry in range(2):
            if failures:
                await asyncio.sleep(min(4, 0.75 * 2 ** (failures - 1)))
            attempts += 1
            try:
                async with asyncio.timeout(11):
                    data = await search(query)
                if data.get("cached"):
                    attempts -= 1
                for err in data.get("unresponsive_engines") or []:
                    if isinstance(err, list) and len(err) >= 2:
                        warnings.append(f"{str(err[0])[:35]}: {str(err[1])[:70]}")
                rows = [
                    dict(r, query=query)
                    for r in data["results"][:35]
                    if isinstance(r, dict) and isinstance(r.get("url"), str)
                ]
                if rows:
                    failures = 0
                    items.extend(rows)
                    break
                reason = "SearXNG returned no web results"
            except httpx.ConnectError:
                reason = "Local SearXNG is unreachable on port 8888"
            except (TimeoutError, httpx.TimeoutException):
                reason = "Local search timed out"
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 429:
                    return (
                        items,
                        warnings + ["Local search rate limited. Retry later."],
                        attempts,
                    )
                reason = "Search service HTTP " + str(exc.response.status_code)
            except (httpx.HTTPError, ValueError, TypeError):
                reason = "Local search returned an invalid response"
            failures += 1
            if retry:
                warnings.append(reason + " after two attempts")
        if not items and reason != "SearXNG returned no web results":
            break
    return items, list(dict.fromkeys(warnings)), attempts


def eligible(url, title, own):
    try:
        validate(url)
        key = host(url)
        path = urlsplit(url).path.lower()
    except (ValueError, UnicodeError):
        return False
    return bool(
        key
        and key != own
        and key not in BLOCKED
        and not DIRECTORY.search(title)
        and not re.search(
            r"(?:/|-)(?:blog|news|articles|insights|resources|jobs|wiki|case-studies|case-study|"
            r"definition|ranking|rankings|list|dictionary|glossary|trends|trending|tips|how-to|guides|guide-to|what-is)(?:/|-|$)|\.(pdf|zip|docx?)$",
            path,
        )
    )


def similarity(texts, site, details, brief):
    context = " ".join(
        [details["category"], site["title"], site["description"], *details["services"]]
    )
    from sklearn.metrics.pairwise import cosine_similarity

    from .nlp import embed

    vectors = embed([context, brief.business, brief.audience, *texts])
    return cosine_similarity(vectors[3:], vectors[:3]) @ [0.65, 0.22, 0.13]


def shortlist(items, site, details, brief):
    own = host(site["url"])
    choices = [r for r in items if eligible(r["url"], str(r.get("title", "")), own)]
    if not choices:
        return []
    snippets = [
        str(r.get("title", ""))[:140] + " " + str(r.get("content", ""))[:280]
        for r in choices
    ]
    scores = similarity(snippets, site, details, brief)
    region = details["location"].casefold()
    for i, text in enumerate(snippets):
        if any(p in text.casefold() for p in details["services"]):
            scores[i] += 0.12
        if region and region in text.casefold():
            scores[i] += 0.06
    selected = {}
    for i in scores.argsort()[::-1]:
        if scores[i] >= 0.24:
            url = choices[i]["url"]
            selected.setdefault(host(url), url)
    return list(selected.values())[:9]
