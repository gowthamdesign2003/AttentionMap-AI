"""Verify candidates using rendered public pages before reporting any comparison."""

import asyncio
import logging
import re
from datetime import UTC, datetime

from playwright.async_api import Error as BrowserError

from .business import ADVISOR, STUDY, clean, profile, service_words
from .capture import capture
from .discovery import discover, eligible, host, shortlist, similarity
from .progress import Progress
from .runtime import COMPACT, inference, search_process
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

    # Start the next site as soon as a context is available.
    slots = asyncio.Semaphore(1 if COMPACT else 2)

    async def worker(url):
        async with slots:
            await inspect(url)

    try:
        async with asyncio.timeout(108), asyncio.TaskGroup() as group:
            for url in urls:
                group.create_task(worker(url))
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
    texts = [clean(p) for p in pages]
    scores = similarity([t[:950] for t in texts], site, details, brief)
    ranked = []
    core = service_words(" ".join(details.get("services", []))) or set(terms)
    for m, cos, text in zip(pages, scores, texts):
        if host(m["url"]) == host(site["url"]) or not eligible(
            m["url"], m["title"], host(site["url"])
        ):
            continue
        if re.search(r"\.(?:edu|gov|ac\.[a-z]{2}|gov\.[a-z]{2})$", host(m["url"])):
            continue
        words = service_words(text)
        overlap = set(terms) & words
        if (
            details.get("businessType") == "consultants"
            and "study abroad" in details["services"]
        ) and not (STUDY.search(text[:1400]) and ADVISOR.search(text)):
            continue
        if (
            not core & words
            or len(overlap) < (2 if len(terms) >= 4 else 1)
            or cos < 0.38
        ):
            continue
        region = details["location"].casefold()
        local = bool(
            region
            and (
                place(m).casefold() == region
                or re.search(r"\b" + re.escape(region) + r"\b", text.casefold())
            )
        )
        score = 0.65 * float(cos) + 0.25 * len(core & words) / len(core) + 0.1 * local
        peer = audit(m, terms)
        peer["keywords"] = keywords({**m, "body": text})
        avoid = (
            core
            | set(tokens(region))
            | {
                "consultants",
                "consultant",
                "meet",
                "expert",
                "experts",
                "partner",
                "partners",
                "international",
                "assistance",
                "students",
                "agency",
                "advisors",
            }
        )

        gaps = [
            w
            for w in peer["keywords"]
            if w not in original and w in words and w not in avoid
        ][:4]
        if m.get("favicon"):
            peer["favicon"] = m["favicon"]
        parts = re.split(r" [|–-] ", peer["name"])
        if len(parts) == 2 and parts[0] == parts[1]:
            peer["name"] = parts[0]
        for part in parts:
            if re.sub("[^a-z0-9]", "", part.lower()) == host(m["url"]).split(".")[0]:
                peer["name"] = part.strip()
                break
        if "." in peer["name"]:
            # Match the domain to an observed spelling in the rendered copy.
            brand = host(m["url"]).split(".")[0]
            for phrase in re.findall(r"[A-Za-z]+(?: [A-Za-z]+){0,3}", m["body"]):
                if phrase.lower().replace(" ", "") == brand:
                    peer["name"] = phrase
                    break
            for part in re.split(r" [|–-] ", m["title"]):
                if (
                    re.sub("[^a-z0-9]", "", part.lower())
                    == host(m["url"]).split(".")[0]
                ):
                    peer["name"] = part.strip()
                    break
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
    # Recommend only topics observed on several independent pages.
    if len(report["peers"]) >= 2:
        counts = {}
        for peer in report["peers"]:
            for gap in peer["gaps"]:
                counts[gap] = counts.get(gap, 0) + 1
        for gap, count in sorted(counts.items(), key=lambda item: -item[1])[:2]:
            if count >= 2:
                recommendations.append(
                    {
                        "priority": "Medium",
                        "text": f"Explain how “{gap}” relates to {report['services'][0]} if you offer it, since {count} comparison pages mention it and your page does not.",
                    }
                )
    return sorted(
        recommendations, key=lambda r: ["High", "Medium", "Low"].index(r["priority"])
    )


async def research(site, brief, category, progress=None):
    progress = progress or Progress(["Desktop"])
    stage = -4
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
        details = await inference(profile, site, category)
        if details["services"]:
            report.update(
                audit(site, details["terms"][:6], topic=details["services"][0])
            )
            report["keywords"] = details["terms"]
        report.update(
            services=details["services"],
            businessType=details["businessType"],
            location=details["location"],
            queries=details["queries"],
        )
        progress.mark(stage, "done")
        progress.send("seo", dict(report))
        stage = -3
        if not details["queries"]:
            progress.mark(stage, "skipped")
            progress.mark(-2, "skipped")
            report["warnings"].append(
                "Too little public text to build a relevant search."
            )
            return report
        progress.mark(stage, "running")
        async with search_process():
            items, warnings, attempts = await discover(details["queries"])
        report.update(
            warnings=warnings,
            attempts=attempts,
            sourceAvailable=bool(items),
            **observation(site["url"], items),
        )
        if not items:
            progress.mark(stage, "unavailable")
            progress.mark(-2, "skipped")
            return report
        urls = await inference(shortlist, items, site, details, brief)
        progress.mark(stage, "done")
        stage = -2
        progress.mark(stage, "running" if urls else "skipped")
        pages, failed = await inspect_candidates(urls, host(site["url"]))
        peers = await inference(compare, site, pages, details, brief, items)
        report.update(
            peers=peers, failed=failed, checked=len(pages), candidates=len(urls)
        )
        if len(peers) < 3:
            report["warnings"].append(
                f"Only {len(peers)} distinct sites passed the content and relevance checks."
            )
        report["recommendations"] = recommendations(report)
        if urls:
            progress.mark(stage, "done" if pages else "unavailable")
    except Exception as exc:  # noqa: BLE001 - isolate optional research from the report
        progress.mark(stage, "unavailable")
        for step in range(stage + 1, -1):
            progress.mark(step, "skipped")
        # A discovery failure must not discard the primary page or its maps.
        logging.getLogger(__name__).warning(
            "Discovery unavailable (%s)", type(exc).__name__
        )
        report["warnings"].append(
            "Discovery could not finish. Check the local NLP installation and SearXNG logs."
        )
    return report
