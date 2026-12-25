"""Check streamed progress, draft reuse and equivalence to single-window inference."""

import json

import numpy as np
import torch
from fastapi.testclient import TestClient

from api import discovery, main
from api.analysis import load
from api.nlp import embed, encoder
from api.windows import predict


def events(response):
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "no-transform" in response.headers["cache-control"]
    for frame in response.text.strip().split("\n\n"):
        if frame.startswith(":"):
            continue
        event, data = frame.splitlines()
        yield event[7:], json.loads(data[6:])


def test_stream(monkeypatch):
    monkeypatch.setattr(discovery, "ENDPOINT", "http://127.0.0.1:1/search")
    calls = []
    capture = main.capture

    async def count(url, devices, meta):
        calls.extend(devices)
        return await capture(url, devices, meta)

    monkeypatch.setattr(main, "capture", count)
    url = "https://example.com"
    with TestClient(main.app) as client:
        inspection = list(events(client.post("/api/inspect/stream", json={"url": url})))
        assert [t["state"] for t in inspection[0][1]] == ["running", "pending"]
        assert inspection[-1][0] == "done"
        brief = inspection[-1][1]
        payload = {
            "urls": [url],
            "devices": ["Desktop", "Mobile"],
            "draft": brief["draft"],
            "business": brief["business"],
            "audience": brief["audience"],
            "objective": brief["objectives"][0],
        }
        for _ in range(2):
            frames = list(events(client.post("/api/analyze/stream", json=payload)))
            types = [e for e, _ in frames]
            assert types[-1] == "done" and types.count("views") == 2
            assert types.index("views") < types.index("done")
            assert any(
                "visual hierarchy" in t["label"] and t["state"] == "running"
                for event, data in frames
                if event == "tasks"
                for t in data
            )
            assert all(
                v["views"][0]["hierarchy"]["elements"]
                for event, v in frames
                if event == "views"
            )
            assert "sites" not in frames[-1][1]
            assert calls == ["Desktop", "Mobile"]
            final = client.get("/api/report/" + frames[-1][1]["token"]).json()["sites"][
                0
            ]
            assert final["views"] == [v["views"][0] for e, v in frames if e == "views"]
            assert final["seo"] == frames[-1][1]["audits"][0]
            assert "unavailable" in [t["state"] for t in frames[-2][1]]


def test_batched_inference_equivalence():
    texts = ["Book a flight", "Study abroad", "Book a flight"]
    expected = encoder().encode(texts, normalize_embeddings=True, batch_size=1)
    np.testing.assert_allclose(embed(texts), expected, atol=2e-6)
    net, _ = load()
    image = np.random.default_rng(23).integers(0, 256, (1100, 400, 3), dtype=np.uint8)

    def separate(batch):
        return torch.cat([net(x[None]) for x in batch])

    for a, b in zip(predict(net, image, 360), predict(separate, image, 360)):
        np.testing.assert_allclose(a, b, atol=1e-7, rtol=1e-5)
