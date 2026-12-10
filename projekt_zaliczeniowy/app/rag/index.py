"""Wektorowa baza danych: FAISS (IndexFlatIP na znormalizowanych wektorach = podobieństwo kosinusowe)."""
from __future__ import annotations

import json
from pathlib import Path

import faiss
import numpy as np

from app.rag.chunker import Chunk
from app.rag.embedder import Embedder


class VectorIndex:
    def __init__(self, index: faiss.Index, chunks: list[Chunk], embedder_name: str) -> None:
        self.index = index
        self.chunks = chunks
        self.embedder_name = embedder_name

    @classmethod
    def build(cls, chunks: list[Chunk], embedder: Embedder) -> "VectorIndex":
        if not chunks:
            raise ValueError("brak chunków do zaindeksowania")
        vectors = embedder.encode([f"{c.heading}\n{c.text}" for c in chunks], is_query=False)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        return cls(index, chunks, embedder.name)

    def search(self, query_vec: np.ndarray, k: int) -> list[tuple[int, float]]:
        k = min(k, len(self.chunks))
        scores, ids = self.index.search(query_vec.reshape(1, -1).astype("float32"), k)
        return [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if i >= 0]

    def vector(self, i: int) -> np.ndarray:
        return self.index.reconstruct(i)

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(directory / "faiss.index"))
        (directory / "chunks.json").write_text(
            json.dumps([c.to_dict() for c in self.chunks], ensure_ascii=False, indent=1), encoding="utf-8")
        (directory / "meta.json").write_text(
            json.dumps({"embedder": self.embedder_name, "count": len(self.chunks)}), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path, expected_embedder: str) -> "VectorIndex":
        meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
        if meta["embedder"] != expected_embedder:
            raise ValueError(f"indeks zbudowano modelem '{meta['embedder']}', a skonfigurowano "
                             f"'{expected_embedder}' - przebuduj: python -m scripts.build_index")
        chunks = [Chunk(**c) for c in json.loads((directory / "chunks.json").read_text(encoding="utf-8"))]
        return cls(faiss.read_index(str(directory / "faiss.index")), chunks, meta["embedder"])
