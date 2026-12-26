import base64
from functools import lru_cache

import cv2
import numpy as np

from .hierarchy import evaluate
from .nlp import prioritize
from .runtime import COMPACT
from .vision import N, density, model
from .windows import alignment, goal, opening_goal, predict, summarize


@lru_cache
def load():
    if COMPACT:
        return dict(np.load("models/saliency.npz")), dict(
            np.load("models/industry.npz")
        )
    import torch

    net = model()
    net.load_state_dict(
        torch.load("models/saliency.pt", map_location="cpu", weights_only=True)
    )
    return net.eval(), dict(np.load("models/industry.npz"))


def encode(image, ext):
    return base64.b64encode(cv2.imencode(ext, image)[1]).decode()


ALPHA = np.uint8(np.sqrt(np.arange(256) / 255) * 235)


def overlay(a, aspect):
    intensity = cv2.resize(
        a, (192, round(192 * aspect)), interpolation=cv2.INTER_LINEAR
    )
    strength = np.uint8(
        255
        * np.clip(intensity / max(float(np.percentile(intensity, 99.7)), 1e-10), 0, 1)
    )
    rgb = cv2.applyColorMap(strength, cv2.COLORMAP_TURBO)
    return encode(np.dstack((rgb, ALPHA[strength])), ".png")


def peak(values, height, vh):
    if values.max() <= 0:
        return "No shortfall"
    y, x = np.unravel_index(values.argmax(), values.shape)
    section = int((y + 0.5) * height / len(values) / vh) + 1
    return f"Peak in section {section} · {round((x + 0.5) * 100 / N)}% from left"


def analyze(device, shot, elements, vh, context, on_hierarchy=None):
    media = [e for e in elements if not e["text"]]
    elements = [e for e in elements if e["text"]]
    net, weights = load()
    img = cv2.imdecode(np.frombuffer(shot, np.uint8), 1)
    height, width = img.shape[:2]
    pred, first = predict(net, img, vh)
    rows = len(pred)
    industry, priorities = prioritize(elements, context, weights)
    desired = goal(elements, priorities, rows, rows * vh / height)
    if on_hierarchy:
        on_hierarchy()
    hierarchy = evaluate(img, vh, elements, media, pred, desired, priorities, device)
    sections = summarize(pred, desired, height, vh)
    gap = np.maximum(desired - pred, 0)
    first = density(first)
    target = opening_goal(first, elements, priorities, vh / height)
    opening = (
        [first] if target is None else [first, target, np.maximum(target - first, 0)]
    )
    notes = []
    for i in priorities.argsort()[::-1][:6]:
        e = elements[i]
        x, y, w, h = e["box"]
        region = np.s_[
            int(y * rows) : int(np.ceil((y + h) * rows)),
            int(x * N) : int(np.ceil((x + w) * N)),
        ]
        diff = float((desired[region] - pred[region]).sum())
        if diff < 0.00005:
            continue
        action = {
            "button": "Increase button contrast and clear space around it",
            "a": "Give this link a stronger visual treatment",
            "img": "Simplify nearby imagery and keep this image prominent",
            "input": "Use a visible label and a stronger field border",
        }.get(e["tag"], "Increase text contrast and reduce competing details nearby")
        if y * height % vh > 0.72 * vh:
            action += " and test a higher position in the viewport"
        elif (
            device == "Mobile"
            and e["tag"] in {"button", "a", "input"}
            and h * height < 40
        ):
            action += " and test a larger touch target"
        elif e["tag"] == "p" and len(e["text"]) > 100:
            action = "Lead with one short benefit relevant to your audience and move supporting detail below it"
        notes.append(
            {
                "text": e["text"],
                "box": e["box"],
                "action": action,
                "deficit": round(diff * 100, 2),
            }
        )
    notes.sort(key=lambda e: -e["deficit"])
    return {
        "device": device,
        "industry": industry,
        "hierarchy": hierarchy,
        "score": alignment(pred, desired),
        "firstImpression": None if target is None else alignment(first, target),
        "peaks": [peak(m, height, vh) for m in (pred, desired, gap)],
        "openingPeaks": [peak(m, vh, vh) for m in opening],
        "openingMaps": [overlay(m, vh / width) for m in opening],
        "width": width,
        "height": height,
        "sections": sections,
        "image": encode(img, ".jpg"),
        "maps": [overlay(m, height / width) for m in (pred, desired, gap)],
        "notes": notes[:3],
        "priority": elements[priorities.argmax()]["text"],
    }
