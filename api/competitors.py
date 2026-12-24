"""Verify candidates using rendered public pages before reporting any comparison."""

import asyncio
import logging
from datetime import UTC, datetime

from playwright.async_api import Error as BrowserError

from .capture import capture
from .discovery import discover, eligible, host, profile, shortlist, similarity
from .seo import audit, keywords, place, tokens


def observation(url, items):
    # SearXNG's merged order is not an engine rank. Only use unambiguous source evidence.
    for row in items:
        engines, positions = row.get("engines"), row.get("positions")
        if (
            url.split("#")[0] == row["url"].split("#")[0]
            and isinstance(engines, list)
            and isinstance(positions, list)
            and len(engines) == len(positions) == 1
            and isinstance(positions[0], int)
            and positions[0] > 0
        ):
            return {
                "position": positions[0],
                "engine": engines[0],
                "rankQuery": row["query"],
            }
    return {}


async def inspect_candidates(urls, own):
    pages = []
    failed = []

    async def inspect(url):
        evidence = []
        try:
            async with asyncio.timeout(26):
                await capture(url, ["Desktop"], evidence, evidence_only=True)
            m = evidence[0]
            if eligible(m["url"], m["title"], own) and len(m["body"].split()) >= 25:
                pages.append(m)
            else:
                failed.append(host(url))
        except (BrowserError, ValueError, OSError, TimeoutError, IndexError):
            failed.append(host(url))

    # At most two Chromium instances in memory. Keep completed work on timeout.
    try:
        async with asyncio.timeout(108):
            for i in range(0, len(urls), 2):
                async with asyncio.TaskGroup() as group:
                    for url in urls[i : i + 2]:
                        group.create_task(inspect(url))
    except TimeoutError:
        failed.extend(
            host(u) for u in urls if host(u) not in {host(p["url"]) for p in pages}
        )
    return pages, sorted(set(failed))


def compare(site, pages, details, brief, items):
    if not pages:
        return []
    terms = details["terms"][:6]
    original = set(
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
    texts = [" ".join((p["title"], p["description"], p["body"][:550])) for p in pages]
    scores = similarity(texts, site, details, brief)
    ranked = []
    for m, cos in zip(pages, scores):
        overlap = set(terms) & set(keywords(m))
        if len(overlap) < (2 if len(terms) >= 4 else 1) or cos < 0.44:
            continue
        local = bool(
            details["location"]
            and place(m).casefold() == details["location"].casefold()
        )
        score = (
            0.8 * float(cos) + 0.14 * len(overlap) / max(1, len(terms)) + 0.06 * local
        )
        peer = audit(m, terms)
        gaps = [w for w in peer["keywords"] if w not in original][:4]
        peer.update(
            gaps=gaps,
            sameRegion=local,
            relevance=round(score, 4),
            **observation(m["url"], items),
        )
        ranked.append(peer)
    peers = {}
    for peer in sorted(ranked, key=lambda p: (-p["relevance"], p["url"])):
        peers.setdefault(host(peer["url"]), peer)
    return list(peers.values())[:5]


def recommendations(report):
    recommendations = []
    for check in report["checks"]:
        if check["passed"]:
            continue
        ahead = sum(
            any(c["name"] == check["name"] and c["passed"] for c in peer["checks"])
            for peer in report["peers"]
        )
        if ahead:
            advice = check["advice"].rstrip(".")
            recommendations.append(
                {
                    "priority": check["priority"],
                    "text": f"{advice} ({ahead} of {len(report['peers'])} comparison pages pass this check).",
                }
            )
    return recommendations


async def research(site, brief, category):
    report = audit(site, keywords(site)[:6])
    report.update(
        provider="SearXNG",
        searched=datetime.now(UTC).date().isoformat(),
        peers=[],
        failed=[],
        warnings=[],
        attempts=0,
        sourceAvailable=False,
    )
    try:
        details = await asyncio.to_thread(profile, site, category)
        report.update(
            services=details["services"],
            location=details["location"],
            queries=details["queries"],
        )
        if not details["queries"]:
            report["warnings"].append(
                "Too little public text to build a relevant search."
            )
            return report
        items, warnings, attempts = await discover(details["queries"])
        report.update(
            warnings=warnings,
            attempts=attempts,
            sourceAvailable=bool(items),
            **observation(site["url"], items),
        )
        if not items:
            return report
        urls = await asyncio.to_thread(shortlist, items, site, details, brief)
        pages, failed = await inspect_candidates(urls, host(site["url"]))
        peers = await asyncio.to_thread(compare, site, pages, details, brief, items)
        report.update(
            peers=peers, failed=failed, checked=len(pages), candidates=len(urls)
        )
        if len(peers) < 3:
            report["warnings"].append(
                f"Only {len(peers)} distinct sites passed the content and relevance checks."
            )
        report["recommendations"] = recommendations(report)
    except Exception as exc:  # noqa: BLE001 - isolate optional research from the report
        # A discovery failure must not discard the primary page or its maps.
        logging.getLogger(__name__).warning(
            "Discovery unavailable (%s)", type(exc).__name__
        )
        report["warnings"].append(
            "Discovery could not finish. Check the local NLP installation and SearXNG logs."
        )
    return report
