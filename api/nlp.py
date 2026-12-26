from collections import OrderedDict
from functools import lru_cache
from hashlib import sha256
from threading import Lock

import numpy as np

from .runtime import COMPACT

# Small, manually authored training corpus. Last item of each class is held out.
CORPUS = {
    "Software": [
        "cloud software for teams",
        "productivity apps and developer tools",
        "SaaS platform integrations",
        "project management dashboard",
        "automate workflows with an API",
    ],
    "Retail": [
        "online shopping delivery and returns",
        "fashion clothing store",
        "shop products cart checkout",
        "buy furniture and home goods",
        "order shoes online",
    ],
    "Finance": [
        "banking loans and credit",
        "personal investment advice",
        "insurance mortgage accounts",
        "digital payments fintech",
        "open a savings account",
    ],
    "Education": [
        "online university course",
        "tutoring for students",
        "learn skills with teachers",
        "school lessons and degrees",
        "enroll in a class",
    ],
    "Healthcare": [
        "hospital patient care",
        "book a doctor visit",
        "health and medical services",
        "clinic appointments",
        "find a dentist",
    ],
    "Travel": [
        "hotel booking and vacation",
        "airline tickets and flights",
        "tourism resorts",
        "plan a trip",
        "reserve accommodation",
    ],
    "Media": [
        "news articles and journalism",
        "watch films and entertainment",
        "read magazine stories",
        "podcasts and streaming",
        "breaking headlines",
    ],
    "Services": [
        "consulting agency",
        "architecture and design portfolio",
        "hire a freelancer",
        "professional marketing services",
        "creative studio for brands",
    ],
}


@lru_cache
def encoder():
    if COMPACT:
        from .compact import MiniLM

        return MiniLM()
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer("models/encoder", local_files_only=True, device="cpu")


# Bounded CPU cache shared across device captures. Retain digests rather than
# raw business briefs. Restore duplicate rows in the original DOM order.
_vectors = OrderedDict()
_vector_lock = Lock()


def embed(texts):
    with _vector_lock:
        keys = [sha256(t.encode()).digest() for t in texts]
        rows = {key: _vectors[key] for key in keys if key in _vectors}
        missing = {key: text for key, text in zip(keys, texts) if key not in rows}
        if missing:
            encoded = encoder().encode(
                list(missing.values()),
                normalize_embeddings=True,
                show_progress_bar=False,
                batch_size=16,
            )
            rows.update(zip(missing, encoded))
        for key, row in rows.items():
            _vectors[key] = row.copy()
            _vectors.move_to_end(key)
        while len(_vectors) > 4096:
            _vectors.popitem(last=False)
        return np.stack([rows[key] for key in keys])


def prioritize(elements, context, weights):
    vectors = embed(
        [context.business, context.audience, context.objective]
        + [e["text"] for e in elements]
    )
    page = 0.75 * vectors[0] + 0.25 * vectors[3:].mean(0)
    scores = weights["coef"] @ page + weights["bias"]
    industry = (
        str(weights["labels"][scores.argmax()]) if scores.max() > 0.35 else "General"
    )
    relevance = vectors[3:] @ (0.2 * vectors[0] + 0.2 * vectors[1] + 0.6 * vectors[2])
    emphasis = {"h1": 1.5, "button": 1.4, "h2": 1.15, "input": 1.2}
    priorities = np.exp(8 * relevance) * [emphasis.get(e["tag"], 1) for e in elements]
    return industry, priorities / priorities.sum()
