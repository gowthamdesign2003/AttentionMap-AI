import cv2
import numpy as np

from .runtime import COMPACT

cv2.setNumThreads(1)
N = 48
Y, X = np.mgrid[-1 : 1 : complex(N), -1 : 1 : complex(N)].astype(np.float32)


def features(image):
    small = cv2.resize(image, (N, N), interpolation=cv2.INTER_AREA).astype("f") / 255
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = (
        cv2.resize(cv2.Canny(gray, 75, 160), (N, N), interpolation=cv2.INTER_AREA) / 255
    )
    contrast = np.abs(small - cv2.GaussianBlur(small, (9, 9), 2)).mean(2)
    array = np.stack(
        [*small.transpose(2, 0, 1), edges, contrast, X, Y, X**2, Y**2]
    ).astype("f")
    if COMPACT:
        return array
    import torch

    return torch.from_numpy(array)


def model():
    import torch
    from torch import nn

    torch.set_num_threads(2)
    return nn.Sequential(
        nn.Conv2d(9, 16, 5, padding=2),
        nn.SiLU(),
        nn.Conv2d(16, 16, 5, padding=2),
        nn.SiLU(),
        nn.Conv2d(16, 1, 3, padding=1),
        nn.Flatten(),
        nn.LogSoftmax(dim=1),
    )


def density(a):
    if not np.isfinite(a).all() or a.sum() <= 0:
        raise ValueError("Missing attention signal.")
    return a / a.sum()
