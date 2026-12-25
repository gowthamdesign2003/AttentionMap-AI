"""Full-page design diagnostics from existing saliency, priority and CSS evidence."""

import re

import cv2
import numpy as np

WEIGHTS = {
    "Typography": 15,
    "Contrast": 15,
    "CTA visibility": 15,
    "Positioning": 10,
    "Whitespace": 10,
    "Visual clarity": 10,
    "Image prominence": 5,
    "Content priority": 20,
}


def luminance(value):
    if not value or not re.fullmatch(r"rgb\(\d+, \d+, \d+\)", value):
        return None
    channels = [int(x) / 255 for x in re.findall(r"\d+", value)]
    return sum(
        w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
        for c, w in zip(channels, (0.2126, 0.7152, 0.0722))
    )


def contrast(style):
    fg, bg = luminance(style["color"]), luminance(style["background"])
    if fg is None or bg is None:
        return None
    return (max(fg, bg) + 0.05) / (min(fg, bg) + 0.05)


def sample(items, order):
    # Reserve capacity for structural elements and the whole document on dense sites.
    if len(items) <= 160:
        return range(len(items))
    special = [
        i
        for i, e in enumerate(items)
        if e["style"]["heading"] or e["style"]["action"] or e["tag"] in ("img", "video")
    ]
    spread = np.linspace(0, len(items) - 1, 40, dtype=int)
    return list(
        dict.fromkeys([*order[:60], *special[:60], *spread, *order, *range(len(items))])
    )[:160]


def evaluate(image, vh, elements, media, pred, desired, priorities, device):
    items = elements + media
    if not all(e.get("style") for e in items):
        return None
    height, width = image.shape[:2]
    boxes = np.array([e["box"] for e in items]) * [width, height, width, height]
    body = [e["style"]["size"] for e in elements if e["tag"] == "p"]
    reference = float(np.median(body)) if body else None
    # Downsample once to keep Canny memory bounded on long captures.
    scale = min(1, 720 / width)
    gray = cv2.cvtColor(
        cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA),
        cv2.COLOR_BGR2GRAY,
    )
    edges = cv2.Canny(gray, 75, 160)
    order = priorities.argsort()[::-1]
    totals = {k: [] for k in WEIGHTS}
    results = []
    for i in sample(items, order):
        e = items[i]
        tag, style = e["tag"], e["style"]
        picture = tag in ("img", "video")
        x, y, w, h = boxes[i]
        left, top, bw, bh = e["box"]
        rows, cols = pred.shape
        region = np.s_[
            int(top * rows) : int(np.ceil((top + bh) * rows)),
            int(left * cols) : int(np.ceil((left + bw) * cols)),
        ]
        attention = float(pred[region].sum())
        target = float(desired[region].sum())
        importance = float(priorities[i]) if i < len(elements) else 0
        checks = []

        def check(key, value, evidence, action, importance=importance, checks=checks):
            value = float(np.clip(value, 0, 1))
            totals[key].append((value, importance))
            checks.append((value, key, evidence, action))

        if not picture:
            size, weight = style["size"], style["weight"]
            if style["heading"] and reference:
                goal = reference * (1.5 if tag == "h1" else 1.2)
                check(
                    "Typography",
                    size / goal,
                    f"{size:g}px heading · {reference:g}px body",
                    f"Increase the heading to {np.ceil(goal):g}px to separate it from body text.",
                )
            elif tag == "p":
                check(
                    "Typography",
                    size / 16,
                    f"{size:g}px paragraph",
                    "Raise paragraph text to 16px for a clearer reading size.",
                )
            ratio = contrast(style) if tag != "input" else None
            if ratio is not None:
                threshold = (
                    3 if size >= 24 or (weight >= 700 and size >= 18.67) else 4.5
                )
                check(
                    "Contrast",
                    ratio / threshold,
                    f"CSS contrast {ratio:.2f}:1 · target {threshold:g}:1",
                    f"Adjust the foreground or background to reach {threshold:g}:1 text contrast.",
                )
        if style["action"]:
            minimum = 36 if device == "Desktop" else 44
            check(
                "CTA visibility",
                min(w, h) / minimum,
                f"{w:.0f} × {h:.0f}px action · {style['padding'][0]:g}px top padding",
                f"Adjust padding to make the action at least {minimum}px in both dimensions.",
            )
        if (style["action"] or style["heading"]) and y < vh:
            visible = min(h, max(0, vh - y)) / h
            check(
                "Positioning",
                visible,
                f"{visible:.0%} inside the opening viewport",
                "Move this element clear of the opening viewport boundary so it appears in full.",
            )
        dx = np.maximum(boxes[:, 0] - x - w, x - boxes[:, 0] - boxes[:, 2])
        dy = np.maximum(boxes[:, 1] - y - h, y - boxes[:, 1] - boxes[:, 3])
        separate = (dx >= 0) | (dy >= 0)
        if separate.any():
            gap = float(np.hypot(dx[separate].clip(0), dy[separate].clip(0)).min())
            check(
                "Whitespace",
                gap / 8,
                f"{gap:.1f}px nearest box gap",
                "Leave at least 8px between this box and its nearest neighbor.",
            )

        # Edge density outside the element avoids penalizing its own text or imagery.
        def patch(pad, x=x, y=y, w=w, h=h):
            return edges[
                max(0, round((y - pad) * scale)) : round((y + h + pad) * scale),
                max(0, round((x - pad) * scale)) : round((x + w + pad) * scale),
            ]

        outer, inner = patch(24), patch(0)
        if outer.size > inner.size:
            noise = (cv2.countNonZero(outer) - cv2.countNonZero(inner)) / (
                outer.size - inner.size
            )
            check(
                "Visual clarity",
                (0.22 - noise) / 0.14,
                f"{noise:.1%} edges in surrounding 24px",
                "Simplify nearby details or add clear space around this element.",
            )
        if picture:
            check(
                "Image prominence",
                attention / (bw * bh),
                f"{attention:.2%} predicted share · {bw * bh:.2%} page area",
                "Test a tighter crop to make the image subject more prominent.",
            )
        if importance and target > 0:
            check(
                "Content priority",
                attention / target,
                f"{attention:.2%} predicted · {target:.2%} desired in box",
                "Reduce competing emphasis nearby to bring predicted attention closer to the objective.",
            )
        if not checks:
            continue
        # A tight gap alone is weak evidence of a critical problem. Give severe
        # contrast and action-size failures precedence over incidental details.
        severe = [
            c for c in checks if c[1] in ("Contrast", "CTA visibility") and c[0] < 0.5
        ]
        worst, key, evidence, action = min(severe or checks, key=lambda c: c[0])
        quality = sum(c[0] * WEIGHTS[c[1]] for c in checks) / sum(
            WEIGHTS[c[1]] for c in checks
        )
        status = (
            "critical"
            if severe or quality < 0.5
            else "improve"
            if worst < 1
            else "good"
        )
        results.append(
            {
                "text": " ".join(e["text"].split())[:80] or f"{tag} at {round(y)}px",
                "box": e["box"],
                "tag": tag,
                "status": status,
                "issue": key,
                "evidence": evidence,
                "details": [c[2] for c in checks],
                "action": action if worst < 1 else None,
                "priority": importance,
                "severity": 1 - worst,
            }
        )
    if not results:
        return None
    metrics = {}
    for key, values in totals.items():
        if not values:
            metrics[key] = None
            continue
        scores, weights = zip(*values)
        metrics[key] = round(
            100
            * np.average(scores, weights=weights if key == "Content priority" else None)
        )
    used = [k for k in metrics if metrics[k] is not None]
    score = round(
        sum(metrics[k] * WEIGHTS[k] for k in used) / sum(WEIGHTS[k] for k in used)
    )
    results.sort(
        key=lambda r: (
            r["status"] == "critical",
            r["severity"] > 0,
            r["priority"],
            r["severity"],
        ),
        reverse=True,
    )
    return {
        "score": score,
        "metrics": metrics,
        "elements": results,
        "total": len(items),
    }
