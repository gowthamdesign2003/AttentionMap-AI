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
    rows = [
        {
            "url": "https://example.org/",
            "engines": ["bing"],
            "positions": [4],
            "query": "photography london",
        }
    ]
    assert competitors.observation("https://example.org/", rows)["position"] == 4
    assert not competitors.observation("https://example.org/pricing", rows)
    rows[0]["engines"].append("duckduckgo")
    assert not competitors.observation("https://example.org/", rows)


def test_invalid_competitor():
    c = TestClient(app)
    assert (
        c.post(
            "/api/analyze",
            json={"url": "https://example.com", "competitors": ["https://example.org"]},
        ).status_code
        == 422
    )
    assert c.post("/api/analyze", json={"url": "https://127.0.0.1"}).status_code == 422


def test_unavailable(monkeypatch):
    import httpx

    from api import discovery

    async def down(query):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(discovery, "search", down)
    result = asyncio.run(competitors.research(page(), SimpleNamespace(), "Education"))
    assert result["attempts"] == 2 and "unreachable" in result["warnings"][0]
    assert not result["peers"] and result["score"] == 82


def test_discovery(monkeypatch):
    from api import discovery

    async def search(q):
        return {
            "results": [
                {
                    "url": "https://" + name + "/",
                    "title": "Photography courses London",
                    "content": "Beginner photography courses",
                }
                for name in (
                    "example.com",
                    "www.example.com",
                    "example.org",
                    "example.net",
                    "example.co.uk",
                    "a.example.org",
                    "localhost",
                    "example.fr",
                    "example.ca",
                    "example.de",
                )
            ],
            "unresponsive_engines": [["bing", "timeout"]],
        }

    async def capture(url, devices, meta, *, evidence_only):
        assert evidence_only and devices == ["Desktop"]
        meta.append(
            {
                **page(),
                "url": url,
                "missing": 0,
                "body": "Lighting training and workshops " * 8,
            }
        )

    monkeypatch.setattr(discovery, "search", search)
    monkeypatch.setattr(competitors, "capture", capture)
    result = asyncio.run(
        competitors.research(
            page(),
            SimpleNamespace(
                business="Photography courses", audience="Beginner photographers"
            ),
            "Education",
        )
    )
    assert result["sourceAvailable"] and result["warnings"] == ["bing: timeout"]
    assert len(result["peers"]) == 5
    assert len({discovery.host(p["url"]) for p in result["peers"]}) == 5
    assert all(
        p["sameRegion"] and "workshops" in p["gaps"] and p["score"] == 88
        for p in result["peers"]
    )
    assert "5 of 5" in result["recommendations"][0]["text"]
    assert all("example.com" not in p["url"] for p in result["peers"])


def test_retry(monkeypatch):
    from api import discovery

    calls = []

    async def search(q):
        calls.append(q)
        return {"results": [] if len(calls) % 2 else [{"url": "https://example.org/"}]}

    monkeypatch.setattr(discovery, "search", search)
    rows, warnings, count = asyncio.run(discovery.discover(["one", "two", "three"]))
    assert count == 4 and not warnings and len(rows) == 2


def test_domain_filters():
    from api.discovery import eligible

    assert not eligible("https://news.example.co.uk/", "Example", "example.co.uk")
    assert not eligible(
        "https://example.com/", "Top 10 photography companies", "others.com"
    )
    assert not eligible("https://127.0.0.1/", "Photography", "others.com")


def test_empty_results_try_second_query(monkeypatch):
    from api import discovery

    async def empty(query):
        return {"results": [], "unresponsive_engines": [["bing", "blocked"]]}

    monkeypatch.setattr(discovery, "search", empty)
    rows, warnings, count = asyncio.run(discovery.discover(["one", "two", "three"]))
    assert count == 4 and not rows
    assert warnings == [
        "bing: blocked",
        "SearXNG returned no web results after two attempts",
    ]


def test_exclude_editorial_results():
    from api.discovery import eligible

    for path in (
        "travel-seo-trends-2026",
        "definition/english/travel",
        "marketing-resources/trending-seo",
        "case-studies/travel",
    ):
        assert not eligible("https://example.org/" + path, "Travel SEO", "example.com")
    assert eligible(
        "https://example.org/travel-seo-services/", "Travel SEO", "example.com"
    )


def test_single_generic_term_cannot_qualify_a_peer(monkeypatch):
    monkeypatch.setattr(competitors, "similarity", lambda *args: [0.8])
    details = {"terms": ["photography", "optics", "travel", "camera"], "location": ""}
    assert not competitors.compare(page(), [page()], details, None, [])
