"""Loopback access checks without starting Chromium or the analysis worker."""

import httpx
from fastapi.testclient import TestClient

from mac_demo import HOST, SITE, app


def test_demo_access_and_forwarding():
    with TestClient(app, base_url="http://" + HOST, follow_redirects=False) as client:
        assert client.get("/", headers={"host": "other.example"}).status_code == 403
        assert client.get("/", headers={"sec-fetch-mode": "cors"}).status_code == 403
        launch = client.get("/")
        assert launch.status_code == 303
        assert launch.headers["cache-control"] == "no-store"
        key = launch.headers["location"].split("#mac=")[1]
        path = "/api/inspect/stream"
        headers = {"origin": SITE}
        assert (
            client.options(path, headers=headers).headers["access-control-allow-origin"]
            == SITE
        )
        assert client.post(path, headers=headers, json={}).status_code == 401
        headers["Authorization"] = "Bearer " + key
        assert (
            client.post(
                path, headers={**headers, "origin": SITE + ".example"}, json={}
            ).status_code
            == 403
        )
        assert client.get("/api/health", headers=headers).status_code == 404
        assert (
            client.post(path, headers=headers, json={"x": "x" * 32768}).status_code
            == 413
        )
        assert client.post(path, headers=headers, content=b"{}").status_code == 415

        def check(request):
            assert request.url == "http://127.0.0.1:8000/api/inspect/stream"
            assert "authorization" not in request.headers
            assert request.content == b"{}"
            return httpx.Response(422, json={"detail": "Missing URL"})

        async def send(request, stream):
            assert stream
            return check(request)

        app.state.api.send = send
        result = client.post(path, headers=headers, json={})
        assert result.status_code == 422
        assert result.json()["detail"] == "Missing URL"
