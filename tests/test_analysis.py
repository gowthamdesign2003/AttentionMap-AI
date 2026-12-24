import numpy as np
from fastapi.testclient import TestClient

from api.main import app
from api.windows import goal


def test_goal():
    a = goal([{"box": [0, 0, 0.2, 0.2]}], [1])
    assert np.isclose(a.sum(), 1) and a[:12, :12].sum() > 0.5


def test_round_trip():
    with TestClient(app) as c:
        assert c.get("/api/report/missing").status_code == 404
        assert c.post("/api/analyze", json={}).status_code == 422
        r = c.post(
            "/api/analyze",
            json={
                "urls": ["https://example.com", "https://example.org"],
                "devices": ["Desktop", "Tablet", "Mobile"],
                "business": "Information about example domains",
                "audience": "Web developers",
                "objective": "Learn more",
            },
        )
        assert r.status_code == 200, r.text[:200]
        data = r.json()
        assert len(data["sites"]) == 2
        for site in data["sites"]:
            assert len(site["views"]) == 3
            for v in site["views"]:
                assert 0 < v["score"] <= 100 and len(set(v["maps"])) == 3
        assert c.get("/api/report/" + data["token"]).json() == data


def test_context_changes_priority():
    from types import SimpleNamespace

    from api.analysis import load
    from api.nlp import prioritize

    ctx = SimpleNamespace(
        business="online shopping store",
        audience="new customers",
        objective="buy shoes",
    )
    elements = [
        {"text": "Buy shoes", "tag": "button"},
        {"text": "Read reviews", "tag": "button"},
    ]
    industry, a = prioritize(elements, ctx, load()[1])
    ctx.objective = "Read reviews"
    _, b = prioritize(elements, ctx, load()[1])
    assert industry == "Retail" and a[0] > a[1] and b[1] > b[0]


def test_request_limits():
    c = TestClient(app)
    assert c.post("/api/analyze", content="{}").status_code == 415
    assert c.post("/api/analyze", json={"a": "x" * 40000}).status_code == 413
    assert (
        c.post(
            "/api/analyze", json={}, headers={"sec-fetch-site": "cross-site"}
        ).status_code
        == 403
    )


def test_url_only_with_search_offline(monkeypatch):
    from api import discovery

    monkeypatch.setattr(discovery, "ENDPOINT", "http://127.0.0.1:1/search")
    with TestClient(app) as client:
        response = client.post("/api/analyze", json={"url": "https://example.com"})
        assert response.status_code == 200, response.text[:200]
        site = response.json()["sites"][0]
        assert len(site["views"]) == 3
        assert site["seo"]["attempts"] == 2
        assert "unreachable" in site["seo"]["warnings"][0]
        assert not site["seo"]["peers"]
