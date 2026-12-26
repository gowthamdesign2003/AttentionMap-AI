"""Extract page evidence and apply the same on-page rubric to every URL."""

import itertools
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

_stop = Path("models/stopwords.txt")
if _stop.is_file():
    ENGLISH_STOP_WORDS = _stop.read_text().splitlines()
else:
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

EVIDENCE = """()=> {
 const meta=n=>document.querySelector('meta[name="'+n+'" i]')?.content?.trim()||''
 const text=e=>e.innerText?.trim().replace(/\\s+/g,' ').slice(0,260)
 const all=s=>Array.from(document.querySelectorAll(s))
 const headings=all('h1,h2,h3,h4,h5,h6').filter(e=>e.getClientRects().length && text(e))
 const imgs=all('img:not([role=presentation])')
 const links=all('a[href]').filter(a=>a.origin===location.origin&&a.pathname!==location.pathname)
 return {url:location.href,title:document.title.trim().slice(0,240),description:meta('description').slice(0,550),
 name:document.querySelector('meta[property="og:site_name"]')?.content?.slice(0,80)||location.hostname.replace(/^www\\./,''),
 location:meta('geo.placename')||meta('geo.region')||document.querySelector('[itemprop="addressLocality"]')?.textContent?.trim().slice(0,60)||'',
 headings:headings.slice(0,100).map(e=>[+e.tagName[1],text(e)]),h1:headings.filter(e=>e.tagName==='H1').length,
 lang:document.documentElement.lang,viewport:meta('viewport'),canonical:document.querySelector('link[rel=canonical]')?.href||'',
 noindex:/noindex|(?:^| )none(?: |$)/i.test(meta('robots')+' '+meta('googlebot')),
 missing:imgs.filter(e=>!e.hasAttribute('alt')).length,links:new Set(links.map(a=>a.pathname)).size,
 body:(document.querySelector('main')||document.body).innerText.slice(0,35000)}
}"""

STOP = set(ENGLISH_STOP_WORDS) | {
    "home",
    "website",
    "privacy",
    "cookies",
    "cookie",
    "policy",
    "read",
    "page",
    "login",
    "menu",
    "email",
    "copyright",
    "rights",
    "reserved",
    "terms",
    "settings",
    "contact",
    "blog",
    "news",
    "skip",
    "learn",
    "click",
    "www",
    "https",
    "com",
    "services",
    "business",
    "company",
    "help",
    "free",
}


def tokens(text):
    return [w for w in re.findall(r"[^\W\d_]{3,}", text.lower()) if w not in STOP]


def keywords(m):
    brand = set(tokens(m["name"])) | set(tokens(urlsplit(m["url"]).hostname or ""))
    for part in re.split(r" [|–-] ", m["title"]):
        if (
            re.sub(r"[^a-z0-9]", "", part.lower()) in urlsplit(m["url"]).hostname
            and len(part) > 3
        ):
            brand.update(tokens(part))
    words = tokens(
        (m["title"] + " " + m["description"])
        + " "
        + " ".join(t for n, t in m["headings"] if n <= 2)
    )
    freq = Counter(w for w in words * 3 + tokens(m["body"]) if w not in brand)
    return [w for w, _ in freq.most_common(12)]


def suggest(m, elements):
    terms = keywords(m)
    topic = " ".join(terms[:4]) or m["name"]
    candidates = list(
        dict.fromkeys(
            s
            for s in [
                m["description"],
                *[e["text"] for e in elements if e["tag"] == "p"],
                m["title"],
            ]
            if len(s) > 12 and (s != m["title"] or not m["description"])
        )
    )[:28] or [m["name"]]
    actions = list(
        dict.fromkeys(
            " ".join(
                dict.fromkeys(
                    line.strip() for line in e["text"].splitlines() if line.strip()
                )
            )
            for e in elements
            if e["tag"] in ("a", "button")
            and 3 < len(e["text"]) < 55
            and not re.search(
                "cookie|privacy|terms|menu|@|https", e["text"], re.IGNORECASE
            )
        )
    )[:60]
    from .nlp import embed

    vectors = embed(
        [
            m["title"] + " " + topic,
            "who we serve, designed for customers, teams and people",
            "sign up, shop, start, get a quote, contact us, book, download, request a demo",
            *candidates,
            *actions,
        ]
    )
    choices = vectors[3 : 3 + len(candidates)]
    description = candidates[(choices @ vectors[0]).argmax()]
    if len(m["description"]) >= 50:
        description = m["description"]
    audience = ""
    for i in (choices @ vectors[1]).argsort()[::-1]:
        match = re.search(
            r"\b(?:built for|designed for|for|we help|we serve) ([\w &-]{4,65})",
            candidates[i],
            re.IGNORECASE,
        )
        if (
            match
            and len(match[1].split()) <= 9
            and not re.match(
                r"(more|a |the |your |this |our |example|free|over )",
                match[1],
                re.IGNORECASE,
            )
        ):
            audience = re.split(r"\b(?:that|who|with|and their)\b", match[1])[0].strip()
            break
    if not audience:
        audience = (
            "People interested in " + ", ".join(terms[:3])
            if terms
            else "Visitors exploring " + m["name"]
        )
    goals = []
    if actions:
        scores = vectors[-len(actions) :] @ (0.72 * vectors[2] + 0.28 * vectors[0])
        for j, a in enumerate(actions):
            if re.search(
                r"\b(start|sign up|get|try|book|buy|shop|contact|schedule|subscribe|register|order|demo|join|request|apply|download)\b",
                a,
                re.IGNORECASE,
            ):
                scores[j] += 0.5
        for i in scores.argsort()[::-1][:3]:
            goals.append("Encourage clicks on “" + actions[i] + "”")
    goals.extend(
        [
            "Highlight "
            + (next((t for n, t in m["headings"] if n == 1), m["title"]) or topic)[:90],
            "Build awareness of " + m["name"],
        ]
    )
    return {
        "business": description[:500],
        "audience": audience[:250],
        "objectives": goals[:5],
        "keywords": terms[:6],
        "location": place(m),
    }


def place(m):
    host = urlsplit(m["url"]).hostname
    return m["location"][:60] or {
        "uk": "UK",
        "in": "India",
        "au": "Australia",
        "ca": "Canada",
        "de": "Germany",
        "fr": "France",
        "nz": "New Zealand",
    }.get(host.split(".")[-1], "")


def audit(m, terms, *, topic=None):
    title, desc = m["title"], m["description"]
    heads = m["headings"]
    label = next((t for n, t in heads if n == 1), title or m["name"])[:65].strip(" .!?")
    label = re.sub(r"[.!?]+", " ", label).strip()
    if topic and (not label or re.search(r"[a-z][A-Z][a-z]", label)):
        label = topic
    word_count = len(m["body"].split())
    present = set(tokens(m["body"] + " " + title + " " + desc))
    shared = [w for w in terms if w in present]
    focus = terms[0] if terms else label
    checks = []

    def check(name, ok, weight, priority, advice):
        checks.append(
            {
                "name": name,
                "passed": bool(ok),
                "weight": weight,
                "priority": priority,
                "advice": advice,
            }
        )

    check(
        "Title",
        12 <= len(title) <= 65,
        12,
        "High",
        f"Write a concise title around “{label}” to replace the current {len(title)}-character title.",
    )
    check(
        "Description",
        60 <= len(desc) <= 165,
        10,
        "Medium",
        f"Summarize “{label}” and the next step in a search description of 60–165 characters instead of the current {len(desc)}.",
    )
    check(
        "Main heading",
        m["h1"] == 1,
        12,
        "High",
        f"Use one H1 for “{label}” on this page, which currently has {m['h1']}.",
    )
    jump = next((b[1] for a, b in itertools.pairwise(heads) if b[0] > a[0] + 1), None)
    if jump:
        jump = re.sub(r"[.!?]+", " ", jump).strip()
    check(
        "Heading order",
        not jump and any(n == 2 for n, t in heads),
        6,
        "Medium",
        f"Use an H2 to introduce “{(jump or focus)[:55]}” under the main heading.",
    )
    check(
        "Indexability",
        not m["noindex"],
        15,
        "High",
        f"Review the noindex directive on “{label}” and remove it if this page should appear in search.",
    )
    check(
        "Canonical",
        m["canonical"].startswith("https://"),
        8,
        "Medium",
        f"Specify the preferred HTTPS canonical for “{label}” to consolidate duplicate URLs.",
    )
    check(
        "Mobile viewport",
        "width=device-width" in m["viewport"].replace(" ", ""),
        7,
        "High",
        f"Set the viewport width to device-width so “{label}” scales on phones.",
    )
    check(
        "Document language",
        m["lang"],
        4,
        "Low",
        f"Declare the language of “{label}” on the HTML root.",
    )
    check(
        "Image alternatives",
        not m["missing"],
        6,
        "Medium",
        f"Add alt attributes to the {m['missing']} images missing them on “{label}”, using empty values for decorative images.",
    )
    check(
        "Internal navigation",
        m["links"] > 0,
        5,
        "Low",
        f"Link “{label}” to a related page using descriptive anchor text.",
    )
    check(
        "Content depth",
        word_count >= 150,
        4,
        "Medium",
        f"Expand the {word_count}-word page with a concrete example explaining “{focus}” for visitors.",
    )
    check(
        "Topic in title",
        bool(set(terms) & set(tokens(title))) if terms else bool(title),
        5,
        "Medium",
        f"Include “{focus}” in the title if it describes the primary offer on “{label}”.",
    )
    main_terms = tokens(label)
    check(
        "Heading and title consistency",
        m["h1"] == 1
        and len(set(main_terms) & set(tokens(title))) >= min(2, len(set(main_terms)))
        and bool(main_terms),
        3,
        "Low",
        f"Align the title and main heading around the key terms in “{label}” so visitors can recognize the landing page.",
    )
    long = next(
        (
            sentence
            for sentence in re.split(r"[.!?\n]+", m["body"])
            if len(sentence.split()) > 40
        ),
        None,
    )
    check(
        "Sentence clarity",
        not long,
        3,
        "Low",
        f"Split the {len((long or '').split())}-word sentence beginning “{(long or '').strip()[:45]}…” into shorter statements.",
    )
    score = sum(c["weight"] for c in checks if c["passed"])
    return {
        "url": m["url"],
        "name": m["name"],
        "title": title,
        "description": desc,
        "words": word_count,
        "headings": [t for n, t in heads if n <= 2][:10],
        "keywords": keywords(m),
        "matched": shared,
        "location": place(m),
        "score": score,
        "readiness": "Indexing blocked"
        if m["noindex"]
        else "Strong"
        if score >= 85
        else "Moderate"
        if score >= 65
        else "Needs work",
        "checks": checks,
    }
