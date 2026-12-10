"""Embeddingi: sentence-transformers (docelowo) albo hashing (offline fallback, bez pobierania modeli)."""
from __future__ import annotations

import re
import unicodedata
import zlib
from typing import Protocol

import numpy as np

from app.config import Settings


class Embedder(Protocol):
    name: str
    dim: int

    def encode(self, texts: list[str], *, is_query: bool) -> np.ndarray: ...


def _normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return (vectors / np.maximum(norms, 1e-12)).astype("float32")


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # import leniwy: ciężka zależność

        self.name = model_name
        self._model = SentenceTransformer(model_name)
        get_dim = getattr(self._model, "get_embedding_dimension", None) or self._model.get_sentence_embedding_dimension
        self.dim = int(get_dim())
        # modele E5 wymagają prefiksów "query:" / "passage:"
        self._e5 = "e5" in model_name.lower()

    def encode(self, texts: list[str], *, is_query: bool) -> np.ndarray:
        if self._e5:
            prefix = "query: " if is_query else "passage: "
            texts = [prefix + t for t in texts]
        vecs = self._model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
        return vecs.astype("float32")


def strip_accents(text: str) -> str:
    text = text.replace("ł", "l").replace("Ł", "L")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", strip_accents(text.lower()))


class HashingEmbedder:
    """Wektory z haszowanych słów i trigramów znakowych (trigramy łagodzą polską fleksję)."""

    def __init__(self, dim: int = 2048) -> None:
        self.name = f"hashing-{dim}"
        self.dim = dim

    def _features(self, text: str) -> list[str]:
        words = tokenize(text)
        feats = [f"w:{w}" for w in words]
        feats += [f"b:{a}_{b}" for a, b in zip(words, words[1:])]
        for w in words:
            padded = f"<{w}>"
            feats += [f"c:{padded[i:i + 3]}" for i in range(len(padded) - 2)]
        return feats

    def encode(self, texts: list[str], *, is_query: bool) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype="float32")
        for row, text in enumerate(texts):
            for feat in self._features(text):
                h = zlib.crc32(feat.encode("utf-8"))
                sign = 1.0 if (h >> 31) & 1 else -1.0
                weight = 1.0 if feat.startswith("w:") else 0.5
                out[row, h % self.dim] += sign * weight
        out = np.sign(out) * np.log1p(np.abs(out))
        return _normalize(out)


def get_embedder(settings: Settings) -> Embedder:
    if settings.embed_backend == "hashing":
        return HashingEmbedder()
    return SentenceTransformerEmbedder(settings.embed_model)
