"""Map viewport-local model outputs onto a shared, document-relative grid."""

import cv2
import numpy as np

from .runtime import COMPACT
from .vision import N, density, features


def goal(elements, priorities, rows=N, view_rows=N):
    target = np.zeros((rows, N), np.float32)
    xx = (np.arange(N) + 0.5) / N
    for e, weight in zip(elements, priorities):
        x, y, w, h = e["box"]
        cy = (y + h / 2) * rows
        sy = 0.05 * view_rows + 0.325 * h * rows
        lo = max(0, int(cy - 5 * sy))
        hi = min(rows, int(np.ceil(cy + 5 * sy)))
        dy = (np.arange(lo, hi) + 0.5 - cy) / sy
        dx = (xx - x - w / 2) / (0.05 + 0.325 * w)
        influence = np.exp(-0.5 * (dy[:, None] ** 2 + dx**2))
        target[lo:hi] += density(influence) * weight
    return density(target)


def alignment(a, b):
    if b.sum() <= 0:
        return None
    return round(100 * float(np.minimum(density(a), density(b)).sum()), 1)


def predict(net, image, vh):
    height = image.shape[0]
    # Anchor the last full-sized crop to the footer, even for a tiny remainder.
    starts = sorted(
        set(range(0, height - vh + 1, vh))
        | set(range(vh // 2, height - vh + 1, vh))
        | {height - vh}
    )
    rows = round(height * N * 2 / vh)
    acc = np.zeros((rows, N), np.float32)
    total = np.zeros((rows, 1), np.float32)
    # The network normalizes each viewport independently along dim=1.
    if COMPACT:
        from .compact import cnn

        predictions = (
            cnn(net, features(image[start : start + vh])) for start in starts
        )
    else:
        import torch

        with torch.inference_mode():
            batch = torch.stack(
                [features(image[start : start + vh]) for start in starts]
            )
            predictions = net(batch).exp().numpy().reshape(-1, N, N)
    for start, local in zip(starts, predictions):
        lo, hi = round(start * rows / height), round((start + vh) * rows / height)
        values = cv2.resize(local, (N, hi - lo))
        # Cosine taper in overlapping strips, normalized even at irregular last step.
        t = (np.arange(hi - lo) + 0.5) / (hi - lo)
        weight = np.sin(np.pi * t) ** 2
        if start == 0:
            first = values
            weight[t < 0.5] = 1
        if start + vh == height:
            weight[t > 0.5] = 1
        acc[lo:hi] += values * weight[:, None]
        total[lo:hi] += weight[:, None]
    return density(acc / total), first


def opening_goal(first, elements, priorities, fraction):
    """Exclude below-fold targets, including their Gaussian tails."""
    visible = []
    weights = []
    for element, weight in zip(elements, priorities):
        x, y, w, h = element["box"]
        if y < fraction:
            visible.append(
                {"box": [x, y / fraction, w, min(h, fraction - y) / fraction]}
            )
            weights.append(weight)
    if not visible:
        return None
    return goal(visible, weights, len(first), len(first))


def summarize(pred, desired, height, vh):
    sections = []
    for top in range(0, height, vh):
        end = min(height, top + vh)
        lo = round(top * len(pred) / height)
        hi = round(end * len(pred) / height)
        # A final sliver can be narrower than one heatmap row.
        region = slice(min(lo, hi - 1), hi)
        sections.append(
            {
                "top": top,
                "height": end - top,
                "score": alignment(pred[region], desired[region]),
            }
        )
    return sections
