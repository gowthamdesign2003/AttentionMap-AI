import numpy as np

from api.hierarchy import contrast, evaluate


def test_solid_contrast_only():
    style = {"color": "rgb(0, 0, 0)", "background": "rgb(255, 255, 255)"}
    assert contrast(style) == 21
    assert contrast({**style, "background": None}) is None
    assert contrast({**style, "color": "rgba(0, 0, 0, 0.5)"}) is None


def test_geometry_evidence_and_priority():
    style = {
        "size": 16,
        "weight": 400,
        "padding": [2] * 4,
        "action": True,
        "heading": False,
        "color": "rgb(0, 0, 0)",
        "background": "rgb(255, 255, 255)",
    }
    elements = [
        {"tag": "button", "text": "Book", "style": style, "box": [0, 0.45, 0.5, 0.1]},
        {
            "tag": "p",
            "text": "Details",
            "style": {**style, "action": False},
            "box": [0, 0.57, 0.5, 0.1],
        },
    ]
    image = np.full((200, 200, 3), 255, np.uint8)
    density = np.ones((100, 100)) / 10000

    def score(pred, device="Mobile"):
        return evaluate(
            image, 100, elements, [], pred, density, np.array([0.8, 0.2]), device
        )

    result = score(density)
    m = result["metrics"]
    assert m["Contrast"] == m["Content priority"] == 100
    assert m["Positioning"] == m["Whitespace"] == 50
    assert (
        m["CTA visibility"] == 45
        and score(density, "Desktop")["metrics"]["CTA visibility"] == 56
    )
    assert m["Image prominence"] is None
    assert result["elements"][0]["status"] == "critical"
    assert result["elements"][1]["status"] == "improve"
    elements[1]["box"][1] = 0.55
    assert score(density)["elements"][1]["status"] == "improve"
    elements[1]["box"][1] = 0.57
    shifted = density.copy()
    shifted[:56] = 0
    shifted[80:] += density[:56].sum() / shifted[80:].size
    assert score(shifted)["score"] < result["score"]
    assert score(shifted)["metrics"]["Content priority"] == 20
