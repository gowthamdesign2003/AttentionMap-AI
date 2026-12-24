"""Extract a public search profile locally and query only our loopback SearXNG."""

import asyncio
import re
from functools import lru_cache
from urllib.parse import urlsplit

import httpx
import spacy
import tldextract
from keybert import KeyBERT
from sklearn.metrics.pairwise import cosine_similarity

from .capture import validate
from .nlp import embed, encoder
from .seo import keywords, place, tokens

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
}
DIRECTORY = re.compile(
    r"\b(?:top|best)\s+\d+|\b(?:directories|directory|alternatives to|ranked|reviews|list of|job listings)\b|\b(?:best|top)\b.{0,45}\b(?:agencies|companies|providers|firms)\b",
    re.IGNORECASE,
)


def host(url):
    parsed = domain(urlsplit(url).hostname or "")
    return parsed.top_domain_under_public_suffix or parsed.fqdn


@lru_cache
def models():
    return spacy.load("en_core_web_sm"), KeyBERT(model=encoder())


def unique(words):
    return list(dict.fromkeys(w.lower() for w in words if w))


def profile(site, category):
    nlp, bert = models()
    text = "\n".join(
        [
            site["title"],
            site["description"],
            *[t for level, t in site["headings"][:15] if level <= 3],
            site["body"][:2500],
        ]
    )
    doc = nlp(text)
    terms = keywords(site)[:8]
    location = site["location"][:60] or next(
        (
            e.text
            for e in doc.ents
            if e.label_ == "GPE"
            and re.search(
                r"\b(in|based in|serving|across|near)\s*$",
                text[max(0, e.start_char - 14) : e.start_char],
                re.IGNORECASE,
            )
        ),
        place(site),
    )
    # Only public nouns/phrases and coarse locality enter the queries.
    brand = set(tokens(site["name"])) | set(tokens(host(site["url"])))
    brand.update(
        t.lower_
        for t in doc
        if t.is_alpha
        and len(t) > 3
        and t.lower_ in host(site["url"]).split(".")[0]
        and t.lower_ not in terms
    )
    chunks = []
    for chunk in doc.noun_chunks:
        words = [
            t.lower_
            for t in chunk
            if t.is_alpha
            and t.pos_ in ("ADJ", "NOUN", "PROPN")
            and not t.is_stop
            and t.lower_ not in brand
        ]
        if 1 <= len(words) <= 3 and set(words) & set(terms):
            chunks.append(" ".join(words))
    candidates = unique(terms + chunks)[:60]
    phrases = []
    if candidates:
        scored = bert.extract_keywords(
            text,
            candidates=candidates,
            keyphrase_ngram_range=(1, 3),
            top_n=7,
            use_mmr=True,
            diversity=0.35,
        )
        phrases = [word for word, _ in scored]
    services = [p for p in phrases if " " in p] or phrases[:3] or terms[:3]
    category_words = [] if category == "General" else category.casefold().split()
    region = re.findall(r"[^\W\d_]{2,}", location)[:3]
    # Keep queries short and use two different service angles.
    base = unique(terms[:2] + (" ".join(services[:2])).split())[:5]
    alt = unique((" ".join(services[1:3])).split() + terms[2:5])[:4]
    variants = [
        " ".join(unique(words + category_words + region))[:150]
        for words in (base, alt)
        if words
    ]
    return {
        "category": category,
        "location": location,
        "services": services,
        "terms": terms,
        "queries": unique(variants),
    }


async def search(query):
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
        return data


async def discover(queries):
    items = []
    warnings = []
    attempts = 0
    for query in queries[:2]:
        for retry in range(2):
            attempts += 1
            try:
                async with asyncio.timeout(11):
                    data = await search(query)
                for err in data.get("unresponsive_engines") or []:
                    if isinstance(err, list) and len(err) >= 2:
                        warnings.append(f"{str(err[0])[:35]}: {str(err[1])[:70]}")
                rows = [
                    dict(r, query=query)
                    for r in data["results"][:35]
                    if isinstance(r, dict) and isinstance(r.get("url"), str)
                ]
                if rows:
                    items.extend(rows)
                    break
                reason = "SearXNG returned no web results"
            except httpx.ConnectError:
                reason = "Local SearXNG is unreachable on port 8888"
            except (TimeoutError, httpx.TimeoutException):
                reason = "Local search timed out"
            except (httpx.HTTPError, ValueError, TypeError):
                reason = "Local search returned an invalid response"
            if not retry:
                await asyncio.sleep(0.6)
            else:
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
            r"definition|dictionary|glossary|trends|trending|tips|how-to|guides|guide-to|what-is)(?:/|-|$)|\.(pdf|zip|docx?)$",
            path,
        )
    )


def similarity(texts, site, details, brief):
    context = " ".join(
        [details["category"], site["title"], site["description"], *details["services"]]
    )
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
        if region and region in text.casefold():
            scores[i] += 0.06
    selected = {}
    for i in scores.argsort()[::-1]:
        if scores[i] >= 0.24:
            url = choices[i]["url"]
            selected.setdefault(host(url), url)
    return list(selected.values())[:9]
