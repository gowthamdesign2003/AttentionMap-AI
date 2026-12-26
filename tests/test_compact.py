"""Check the inference export against the training checkpoint on a development host."""
import numpy as np
import torch

from api.compact import MiniLM, cnn
from api.vision import model


def test_export_equivalence():
    net = model()
    weights = torch.load("models/saliency.pt", map_location="cpu", weights_only=True)
    net.load_state_dict(weights)
    x = np.random.default_rng(42).normal(size=(9, 48, 48)).astype("f")
    with torch.inference_mode():
        expected = net(torch.from_numpy(x[None])).exp().numpy().reshape(48, 48)
    with np.load("models/saliency.npz") as exported:
        for name, value in weights.items():
            np.testing.assert_array_equal(exported[name], value.numpy())
        np.testing.assert_allclose(cnn(exported, x), expected, atol=1e-7)


def test_minilm_equivalence():
    from sentence_transformers import SentenceTransformer

    texts = ["Students in India", "Free consultation", "École", "", "context " * 600]
    reference = SentenceTransformer("models/encoder", local_files_only=True, device="cpu")
    expected = reference.encode(texts, normalize_embeddings=True)
    np.testing.assert_allclose(MiniLM().encode(texts), expected, atol=2e-6)
