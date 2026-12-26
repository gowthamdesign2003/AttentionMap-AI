"""Low-memory float32 inference for this project's fixed MiniLM and UEyes weights."""

import numpy as np
from safetensors import safe_open
from tokenizers import Tokenizer


class MiniLM:
    """Unpadded single-sequence evaluation. Only map weights for the current request."""

    def __init__(self):
        self.tokenizer = Tokenizer.from_file("models/encoder/tokenizer.json")
        self.tokenizer.no_padding()
        self.tokenizer.enable_truncation(max_length=512)

    def encode(self, texts, **kwargs):
        from scipy.special import erf, softmax

        with safe_open("models/encoder/model.safetensors", framework="np") as f:
            # Keep only the transformer blocks in RAM. Slice vocabulary rows on demand.
            weights = {k: f.get_tensor(k) for k in f.keys() if k.startswith("encoder.")}
            vocab = f.get_slice("embeddings.word_embeddings.weight")
            positions = f.get_tensor("embeddings.position_embeddings.weight")
            segment = f.get_tensor("embeddings.token_type_embeddings.weight")[0]
            for key in ("weight", "bias"):
                k = "embeddings.LayerNorm." + key
                weights[k] = f.get_tensor(k)

            def norm(x, name):
                centered = x - x.mean(-1, keepdims=True)
                std = np.sqrt((centered**2).mean(-1, keepdims=True) + 1e-12)
                return (
                    centered / std * weights[name + ".weight"] + weights[name + ".bias"]
                )

            def linear(x, name):
                return x @ weights[name + ".weight"].T + weights[name + ".bias"]

            def sentence(text):
                ids = self.tokenizer.encode(text.strip()).ids
                n = len(ids)
                x = (
                    np.concatenate([vocab[i : i + 1] for i in ids])
                    + segment
                    + positions[:n]
                )
                x = norm(x, "embeddings.LayerNorm")
                for i in range(6):
                    prefix = f"encoder.layer.{i}."
                    att = prefix + "attention."
                    q, k, v = [
                        linear(x, att + "self." + name)
                        .reshape(n, 12, 32)
                        .transpose(1, 0, 2)
                        for name in ("query", "key", "value")
                    ]
                    probs = softmax((q @ k.transpose(0, 2, 1)) * (32**-0.5), axis=-1)
                    context = (probs @ v).transpose(1, 0, 2).reshape(n, 384)
                    x = norm(
                        x + linear(context, att + "output.dense"),
                        att + "output.LayerNorm",
                    )
                    h = linear(x, prefix + "intermediate.dense")
                    h *= 0.5 * (1 + erf(h * (2**-0.5)))
                    x = norm(
                        x + linear(h, prefix + "output.dense"),
                        prefix + "output.LayerNorm",
                    )
                pooled = x.mean(0)
                return pooled / max(np.linalg.norm(pooled), 1e-12)

            return np.stack([sentence(t) for t in texts])


def cnn(weights, features):
    """Same three convolutions, SiLU and spatial softmax as vision.model()."""
    from scipy.special import expit, softmax

    x = features
    for i in (0, 2, 4):
        w = weights[f"{i}.weight"]
        size = w.shape[-1]
        pad = size // 2
        padded = np.pad(x, ((0, 0), (pad, pad), (pad, pad)))
        windows = np.lib.stride_tricks.sliding_window_view(
            padded, (size, size), axis=(1, 2)
        )
        cols = windows.transpose(1, 2, 0, 3, 4).reshape(-1, w[0].size)
        out = cols @ w.reshape(len(w), -1).T + weights[f"{i}.bias"]
        x = out.T.reshape(len(w), *x.shape[1:])
        if i != 4:
            x *= expit(x)
    return softmax(x[0])
