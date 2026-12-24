import asyncio
from types import SimpleNamespace

from fastapi.testclient import TestClient

from api import competitors
from api.main import app
from api.seo import audit, keywords, suggest


def page():
    return {
        "url": "https://example.com/",
        "description": "Explore photography courses designed for beginner photographers. Learn portrait lighting and composition.",
        "name": "Academy",
        "title": "Photography courses for beginners",
        "headings": [[1, "Photography courses"], [2, "Lighting"]],
        "body": "Learn photography lighting skills",
        "noindex": False,
        "missing": 2,
        "links": 2,
        "location": "London",
        "canonical": "",
        "lang": "en",
        "viewport": "width=device-width",
        "h1": 1,
    }


def test_audit():
    m = page()
    terms = keywords(m)[:6]
    a = audit(m, terms)
    assert sum(c["weight"] for c in a["checks"]) == 100
    assert a["score"] == 82
    assert audit({**m, "noindex": True}, terms)["score"] == 67
    assert "2 images" in str(a["checks"])
    brief = suggest(m, [{"tag": "button", "text": "Book class"}])
    assert "beginner photographers" in brief["audience"]
    assert "Book class" in brief["objectives"][0]


def test_observation():
    results = competitors.Results()
    results.feed(
        '<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2F">Example</a>'
    )
    assert competitors.rank("https://example.org/", results.items) == 1
    assert competitors.rank("https://example.org/pricing", results.items) is None


def test_no_results(monkeypatch):
    async def empty(q):
        return []

    monkeypatch.setattr(competitors, "search", empty)
    result = asyncio.run(
        competitors.research(page(), SimpleNamespace(), "Education", [], True)
    )
    assert result["peers"] == [] and result["position"] is None


def test_invalid_competitor():
    c = TestClient(app)
    assert c.post("/api/inspect", json={"url": "https://127.0.0.1"}).status_code == 422
    assert (
        c.post(
            "/api/analyze",
            json={
                "urls": ["https://example.org"],
                "competitors": ["https://localhost"],
                "business": "Travel",
                "audience": "tourists",
                "objective": "Book",
                "devices": ["Desktop"],
            },
        ).status_code
        == 422
    )


def test_manual_and_search(monkeypatch):
    async def search(query):
        return [
            ("https://example.com/", "Photography courses"),
            ("https://example.org/", "Photography courses for beginners"),
        ]

    async def capture(url, devices, meta):
        meta.append({**page(), "url": url, "body": "Lighting training and workshops"})

    monkeypatch.setattr(competitors, "capture", capture)
    monkeypatch.setattr(competitors, "search", search)
    result = asyncio.run(
        competitors.research(
            page(),
            SimpleNamespace(
                business="Photography courses", audience="Beginner photographers"
            ),
            "Education",
            ["https://example.net/"],
            True,
        )
    )
    assert len(result["query"].split()) == len(set(result["query"].split()))
    assert result["position"] == 1
    assert len(result["peers"]) == 2
    assert {p["position"] for p in result["peers"]} == {None, 2}
    assert all(p["sameRegion"] and "workshops" in p["gaps"] for p in result["peers"])
