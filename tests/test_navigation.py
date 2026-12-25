import asyncio

import pytest
from protego import Protego

from api import navigation as nav

ROOT = "https://www.example.org/"


@pytest.mark.parametrize(
    "href",
    [
        "https://example.org/page",
        "https://www.example.org.evil.org/",
        "http://www.example.org/pricing",
        "//127.0.0.1/a",
        "https://name@www.example.org/about",
        "/account/settings",
        "/logout",
        "/login.php",
        "/ad%6din/panel",
        "/file.pdf",
        "/one/two/three/four",
        "/?next=private",
        "/blog?page=2",
        "/foo%2fbar",
        "/foo%00bar",
        "/index.html#top",
        "/foo%252fbar",
    ],
)
def test_restricted(href):
    assert nav.normalize(ROOT, href) is None


def test_priority_limits_and_robots(monkeypatch):
    monkeypatch.setattr(nav, "LIMIT", 4)
    rules = Protego.parse(
        "User-agent: *\nDisallow: /billing*\nDisallow: /staff/\nAllow: /staff/public/"
    )
    html = """<a href="/other">Other</a>
    <a data-nav="1" href="/about/#mission">About us</a>
    <a href="/about">About</a>
    <a rel="NOFOLLOW" href="/promo">Promo</a>
    <a href="/staff/secret">Staff</a>"""
    pages = nav.candidates(
        ROOT,
        html,
        ["/about/", "/promo", "/pricing", "/staff/public/", "/overflow"],
        rules,
    )
    assert [p["url"] for p in pages] == [
        ROOT + "about/",
        ROOT + "pricing",
        ROOT + "other",
    ]
    assert pages[0]["label"] == "About us"


def test_xml_and_limits(monkeypatch):
    calls = []

    async def read(client, url, limit):
        calls.append(url)
        if url.endswith("robots.txt"):
            return (
                b"User-agent: *\nDisallow: /blocked\nSitemap: https://other.org/index.xml",
                {},
            )
        if url.endswith("sitemap.xml"):
            return (
                b"<sitemapindex><sitemap><loc>https://www.example.org/pages.xml</loc></sitemap></sitemapindex>",
                {},
            )
        return (
            b'<urlset xmlns="https://example.org"><url><loc>https://www.example.org/faq</loc></url><url><loc>https://www.example.org/demo</loc></url><url><loc>https://www.example.org/blocked</loc></url></urlset>',
            {},
        )

    monkeypatch.setattr(nav, "read", read)
    monkeypatch.setattr(nav, "MAPS", 2)
    meta = {"url": ROOT, "anchors": '<a href="/demo#plan">Demo</a>'}
    assert asyncio.run(nav.discover_pages(meta)) == [
        {"url": ROOT + "demo", "label": "Demo"},
        {"url": ROOT + "faq", "label": "Faq"},
    ]
    assert calls == [ROOT + "robots.txt", ROOT + "sitemap.xml", ROOT + "pages.xml"]
    assert not asyncio.run(nav.discover_pages({**meta, "nofollow": True}))
    assert len(calls) == 3
    with pytest.raises(ValueError):
        nav.parse_map(b'<!DOCTYPE map [<!ENTITY x "text">]><map/>')


def test_discovery_fails_closed(monkeypatch):
    async def denied(url):
        raise TimeoutError

    monkeypatch.setattr(nav, "policy_for", denied)
    assert not asyncio.run(
        nav.discover_pages({"url": ROOT, "anchors": '<a href="/demo">Demo</a>'})
    )


def test_only_saved_indexes_can_run(monkeypatch):
    from fastapi.testclient import TestClient

    from api import main

    lookup = {
        "devices": ["Desktop"],
        "pages": [
            {"url": ROOT, "token": "home"},
            {"url": ROOT + "demo", "token": "saved"},
        ],
    }
    monkeypatch.setattr(main, "navigation_for", lambda root: lookup)
    with TestClient(main.app) as client:
        for index in (-1, 0, 2, 50):
            assert (
                client.post(
                    f"/api/report/home/pages/{index}/stream", json={}
                ).status_code
                == 404
            )
        cached = client.post(
            "/api/report/home/pages/1/stream", json={"url": "https://evil.example.org"}
        )
        assert 'data: {"cached":"saved"}' in cached.text
        lookup["pages"][1] = {"url": "https://evil.example.org"}
        blocked = client.post("/api/report/home/pages/1/stream", json={})
        assert "event: error" in blocked.text and "outside" in blocked.text


def test_no_external_redirects_or_private_paths(monkeypatch):
    import httpx

    calls = []

    async def handler(request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://other.example.org/"})

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(httpx.HTTPStatusError):
                await nav.read(client, ROOT + "about", 1024)
        policy = nav.Policy(Protego.parse("User-agent: *\nDisallow: /hidden"))
        with pytest.raises(ValueError):
            await policy.document(ROOT + "hidden", "browser")

    asyncio.run(check())
    assert calls == [ROOT + "about"]
