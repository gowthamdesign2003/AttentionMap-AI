import json
import random
from pathlib import Path

import cv2
import numpy as np
import torch
from sklearn.linear_model import LogisticRegression

from .nlp import CORPUS, embed
from .vision import N, density, features, model


def train_text():
    train = [(s, k) for k, v in CORPUS.items() for s in v[:-1]]
    clf = LogisticRegression(alpha=0.1).fit(
        embed([s for s, k in train]), [k for s, k in train]
    )
    np.savez(
        "models/industry.npz", labels=clf.classes_, coef=clf.coef_, bias=clf.intercept_
    )
    return clf.score(embed([v[-1] for v in CORPUS.values()]), list(CORPUS))


def train_visual():
    torch.manual_seed(42)
    files = sorted(Path("data/images").glob("*.png"))
    random.Random(42).shuffle(files)
    assert len(files) >= 50
    x, y = [], []
    for f in files:
        target = cv2.imread("data/maps/" + f.name, 0)
        a = cv2.resize(target, (N, N), interpolation=cv2.INTER_AREA).astype("f")
        if not a.any():
            continue
        x.append(features(cv2.imread(str(f))))
        y.append(density(a.flatten()))
    x = torch.stack(x)
    y = torch.tensor(np.stack(y))
    n = int(0.8 * len(x))
    net = model()
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    for epoch in range(16):
        for ids in torch.randperm(n).split(16):
            loss = -(net(x[ids]) * y[ids]).sum(1).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        print(epoch, loss.item(), flush=True)
    torch.save(net.state_dict(), "models/saliency.pt")
    with torch.no_grad():
        p = net(x[n:]).exp().numpy()
        truth = y[n:].numpy()

        def cc(pred):
            return float(
                np.mean([np.corrcoef(i, j)[0, 1] for i, j in zip(pred, truth)])
            )

        return {
            "train": n,
            "test": len(truth),
            "mean_cc": cc(p),
            "mean_map_cc": cc([y[:n].mean(0).numpy()] * len(truth)),
            "similarity": float(np.minimum(p, truth).sum(1).mean()),
        }


if __name__ == "__main__":
    metrics = {
        "ueyes_3s": train_visual(),
        "industry_accuracy_8_authored_examples": train_text(),
    }
    print(metrics)
    Path("models/metrics.json").write_text(
        json.dumps(metrics, indent=2, allow_nan=False)
    )
