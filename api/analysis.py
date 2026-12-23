import base64
from functools import lru_cache

import cv2
import numpy as np
import torch

from .nlp import prioritize
from .vision import N, X, Y, density, features, model


@lru_cache
def load():
    net = model()
    net.load_state_dict(
        torch.load("models/saliency.pt", map_location="cpu", weights_only=True)
    )
    return net.eval(), dict(np.load("models/industry.npz"))


def goal(elements, priorities):
    target = np.zeros_like(X)
    for e, weight in zip(elements, priorities):
        x, y, w, h = e["box"]
        influence = np.exp(
            -0.5
            * (
                ((X + 1 - 2 * x - w) / (0.10 + 0.65 * w)) ** 2
                + ((Y + 1 - 2 * y - h) / (0.10 + 0.65 * h)) ** 2
            )
        )
        target += density(influence) * weight
    return density(target)


def encode(image, ext):
    return base64.b64encode(cv2.imencode(ext, image)[1]).decode()


def overlay(a):
    intensity = cv2.resize(a, (384, 384), interpolation=cv2.INTER_LINEAR)
    strength = np.uint8(
        255
        * np.clip(intensity / max(float(np.percentile(intensity, 99.7)), 1e-10), 0, 1)
    )
    rgb = cv2.applyColorMap(strength, cv2.COLORMAP_TURBO)
    return encode(np.dstack((rgb, np.uint8(np.sqrt(strength / 255) * 235))), ".png")


def analyze(device, shot, elements, context):
    net, weights = load()
    img = cv2.imdecode(np.frombuffer(shot, np.uint8), 1)
    with torch.inference_mode():
        pred = net(features(img)[None]).exp().numpy().reshape(N, N)
    industry, priorities = prioritize(elements, context, weights)
    desired = goal(elements, priorities)
    gap = np.maximum(desired - pred, 0)
    notes = []
    for i in priorities.argsort()[::-1][:6]:
        e = elements[i]
        x, y, w, h = e["box"]
        region = np.s_[
            int(y * N) : int(np.ceil((y + h) * N)),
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
        if y > 0.72:
            action += " and test a higher position in the viewport"
        elif (
            device == "Mobile" and e["tag"] in {"button", "a", "input"} and h * 844 < 40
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
        "score": round(float(np.minimum(pred, desired).sum()) * 100, 1),
        "image": encode(img, ".jpg"),
        "maps": [overlay(m) for m in (pred, desired, gap)],
        "notes": notes[:3],
        "priority": elements[priorities.argmax()]["text"],
    }
