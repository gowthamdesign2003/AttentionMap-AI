"""Build a business profile from public content, keeping contact details out of search."""

import re
from functools import lru_cache
from urllib.parse import urlsplit

from .runtime import COMPACT
from .seo import keywords, place, tokens

NOISE = re.compile(
    r"\b(?:office|address|floor|suite|phone|contact|fax|copyright|branch|privacy|cookies?|"
    r"terms (?:of|and)|sign (?:in|up)|log in|navigation|menu|about us|follow us|"
    r"get started|learn more|book now|click here|subscribe|limited time|all rights reserved)\b"
    r"|@|\d{4,}|\+\d",
    re.IGNORECASE,
)
FILLER = {
    "best",
    "leading",
    "top",
    "award",
    "winning",
    "dream",
    "number",
    "place",
    "right",
    "ready",
    "personalized",
    "journey",
    "support",
    "world",
    "today",
    "new",
    "discover",
    "experience",
    "explore",
    "home",
    "more",
    "offers",
    "offer",
    "success",
    "start",
    "trusted",
    "expert",
    "ultimate",
    "instant",
    "resources",
    "events",
    "blogs",
    "choose",
    "welcome",
    "global",
    "great",
    "solutions",
    "quality",
    "perfect",
    "affordable",
    "professional",
    "premium",
    "powered",
}
TYPES = re.compile(
    r"\b(agency|consultancy|consultants?|clinic|dentist|law firm|studio|platform|software|store|shop|school|academy|restaurant|hotel|manufacturer|supplier|coaching|training|courses?)\b",
    re.IGNORECASE,
)
STUDY = re.compile(
    r"\b(study(?:ing)? (?:abroad|overseas)|overseas education|international education|education abroad)\b",
    re.IGNORECASE,
)
ADVISOR = re.compile(
    r"\b(counse[l]{1,2}(?:ing|ors?)|consultants?|consultanc(?:y|ies)|admission guidance|advisors?|visa assistance|application assistance)\b",
    re.IGNORECASE,
)


@lru_cache
def models():
    import spacy
    from keybert import KeyBERT

    from .nlp import encoder

    model = encoder()
    if COMPACT:
        from keybert.backend import BaseEmbedder

        class Backend(BaseEmbedder):
            def embed(self, documents, verbose=False):
                return model.encode(documents)

        return spacy.load("en_core_web_sm"), KeyBERT(model=Backend())
    return spacy.load("en_core_web_sm"), KeyBERT(model=model)


def clean(site):
    lines = [
        site["title"],
        site["description"],
        *[t for n, t in site["headings"][:15] if n <= 3],
        *site["body"].splitlines(),
    ]
    return "\n".join(
        dict.fromkeys(s.strip() for s in lines if s.strip() and not NOISE.search(s))
    )[:5000]


def locality(site, doc):
    explicit = site["location"].strip()
    if explicit and not NOISE.search(explicit):
        return explicit[:60]
    # Service areas take precedence over destinations like "study in the USA".
    area = re.search(
        r"(?i:\b(?:serving|based in|centres across|centers across|locations across|operating in))\s+([A-Z][a-zA-Z]+(?: [A-Z][a-zA-Z]+){0,2})",
        site["body"],
    )
    if area and not NOISE.search(area[1]):
        return area[1]
    for ent in doc.ents:
        if ent.label_ == "GPE" and re.search(
            r"\b(in|serving|across|near|throughout)\s*$",
            doc.text[max(0, ent.start_char - 15) : ent.start_char],
            re.IGNORECASE,
        ):
            return ent.text[:60]
    return place({**site, "location": ""})


def service_words(text):
    return set(tokens(text)) - FILLER


def profile(site, category):
    nlp, bert = models()
    text = clean(site)
    doc = nlp(text)
    location = locality(site, doc)
    region = re.findall(r"[^\W\d_]{2,}", location.lower())[:3]
    domain = (urlsplit(site["url"]).hostname or "").removeprefix("www.").split(".")[0]
    ignore = set(tokens(site["name"])) | set(region) | FILLER
    ignore.update(
        t.lower_ for t in doc if len(t) > 3 and t.lower_ in domain and t.pos_ == "PROPN"
    )
    terms = [
        w
        for w in keywords(
            {
                **site,
                "body": text,
                "headings": [],
                "title": text[:250],
                "description": "",
            }
        )
        if w not in ignore
    ]
    chunks = []
    for chunk in doc.noun_chunks:
        words = [
            t.lower_
            for t in chunk
            if t.is_alpha
            and t.pos_ in ("ADJ", "NOUN", "PROPN")
            and t.lower_ not in ignore
            and not t.is_stop
        ]
        if 1 <= len(words) <= 3 and set(words) & set(terms):
            chunks.append(" ".join(words))
    candidates = list(dict.fromkeys(chunks + terms))[:60]
    phrases = (
        [
            p
            for p, _ in bert.extract_keywords(
                text,
                candidates=candidates,
                keyphrase_ngram_range=(1, 3),
                top_n=8,
                use_mmr=True,
                diversity=0.35,
            )
        ]
        if candidates
        else []
    )
    services = [p for p in phrases if " " in p] or phrases[:3] or terms[:3]
    match = TYPES.search(text[:700])
    kind = match[0].lower() if match else ""
    if STUDY.search(text[:800]) and ADVISOR.search(text):
        services = ["study abroad", "overseas education"]
        kind = "consultants"
    elif re.search(r"\bseo\b", text[:250], re.IGNORECASE) and re.search(
        r"\b(agency|services|management|strategy)\b", text, re.IGNORECASE
    ):
        vertical = re.search(
            r"\b(travel|healthcare|dental|legal|ecommerce|hospitality|finance|local)\b",
            text[:360],
            re.IGNORECASE,
        )
        services = [
            (vertical[0].lower() + " " if vertical else "") + "seo",
            "search engine optimization",
        ]
        kind = "agency"
    elif services:
        # Preserve a descriptive title phrase even when repeated body terms dominate.
        lead = next(
            (p for p in chunks if p in site["title"].lower() and len(p.split()) > 1),
            None,
        )
        services = list(dict.fromkeys(([lead] if lead else []) + services))[:3]
    queries = []
    for phrase in services[:2]:
        words = phrase.split()
        if kind and not TYPES.search(phrase):
            words += kind.split()
        if len(words) == 1 and category not in ("General", "Services"):
            words.append(category.lower())
        queries.append(" ".join(dict.fromkeys(words + region))[:150])
    if len(queries) == 1 and terms:
        other = " ".join(dict.fromkeys(terms[:2] + kind.split() + region))
        if other:
            queries.append(other)
    return {
        "category": category,
        "location": location,
        "services": services,
        "businessType": kind,
        "terms": list(dict.fromkeys(tokens(" ".join(services)) + terms))[:8],
        "queries": list(dict.fromkeys(queries)),
    }
