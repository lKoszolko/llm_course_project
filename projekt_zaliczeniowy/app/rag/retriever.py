"""Retriever: top-k albo MMR, opcjonalny reranking (cross-encoder lub leksykalny fallback)."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np

from app.config import Settings
from app.rag.chunker import Chunk
from app.rag.embedder import Embedder, tokenize
from app.rag.index import VectorIndex

RetrievalMode = Literal["topk", "mmr"]


@dataclass
class Retrieved:
    chunk: Chunk
    score: float


class Reranker(Protocol):
    name: str
    weight: float  # udział rerankera w wyniku końcowym; reszta to podobieństwo wektorowe

    def score(self, query: str, chunks: list[Chunk]) -> list[float]: ...


def _minmax(values: list[float]) -> list[float]:
    lo, hi = min(values, default=0.0), max(values, default=0.0)
    return [(v - lo) / (hi - lo) if hi > lo else 1.0 for v in values]


class CrossEncoderReranker:
    weight = 1.0

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import CrossEncoder

        self.name = model_name
        self._model = CrossEncoder(model_name)

    def score(self, query: str, chunks: list[Chunk]) -> list[float]:
        return [float(s) for s in self._model.predict([(query, f"{c.heading}\n{c.text}") for c in chunks])]


class LexicalReranker:
    """BM25 liczone na kandydatach + premia za trafienie w nagłówek. Fallback bez modeli."""

    name = "hybrid vector+BM25"
    weight = 0.4

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b

    @staticmethod
    def _stems(text: str) -> list[str]:
        # prymitywny "stemming": prefiks 5 znaków wystarcza dla polskiej odmiany w krótkich tekstach
        return [t[:5] for t in tokenize(text) if len(t) > 2]

    def score(self, query: str, chunks: list[Chunk]) -> list[float]:
        docs = [self._stems(f"{c.heading} {c.text}") for c in chunks]
        heads = [set(self._stems(c.heading)) for c in chunks]
        q_terms = set(self._stems(query))
        avgdl = sum(len(d) for d in docs) / max(len(docs), 1)
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        scores = []
        for doc, head in zip(docs, heads):
            tf = Counter(doc)
            s = 0.0
            for t in q_terms:
                if t not in tf:
                    continue
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * (1 - self.b + self.b * len(doc) / avgdl))
            s += 0.5 * len(q_terms & head)
            scores.append(s)
        return scores


def get_reranker(settings: Settings) -> Reranker:
    if settings.rerank_backend == "lexical":
        return LexicalReranker()
    return CrossEncoderReranker(settings.rerank_model)


class Retriever:
    def __init__(self, index: VectorIndex, embedder: Embedder, reranker: Reranker | None = None) -> None:
        self.index = index
        self.embedder = embedder
        self.reranker = reranker

    def retrieve(self, query: str, k: int = 4, mode: RetrievalMode = "mmr", rerank: bool = False,
                 fetch_k: int = 20, mmr_lambda: float = 0.7) -> list[Retrieved]:
        q = self.embedder.encode([query], is_query=True)[0]
        candidates = self.index.search(q, max(fetch_k, k))

        if rerank and self.reranker is not None:
            chunks = [self.index.chunks[i] for i, _ in candidates]
            rr = _minmax(self.reranker.score(query, chunks))
            vec = _minmax([s for _, s in candidates])
            # Cross-encoder decyduje sam (w=1.0); BM25 jest słabszy, więc łączymy go z wynikiem wektorowym
            w = self.reranker.weight
            final = [w * r + (1 - w) * v for r, v in zip(rr, vec)]
            order = sorted(range(len(candidates)), key=lambda j: final[j], reverse=True)[:k]
            return [Retrieved(chunks[j], final[j]) for j in order]

        if mode == "topk":
            return [Retrieved(self.index.chunks[i], s) for i, s in candidates[:k]]
        return self._mmr(candidates, k, mmr_lambda)

    def _mmr(self, candidates: list[tuple[int, float]], k: int, lam: float) -> list[Retrieved]:
        vecs = {i: self.index.vector(i) for i, _ in candidates}
        relevance = dict(candidates)
        selected: list[int] = []
        remaining = [i for i, _ in candidates]
        while remaining and len(selected) < k:
            def mmr_score(i: int) -> float:
                redundancy = max((float(np.dot(vecs[i], vecs[j])) for j in selected), default=0.0)
                return lam * relevance[i] - (1 - lam) * redundancy
            best = max(remaining, key=mmr_score)
            selected.append(best)
            remaining.remove(best)
        return [Retrieved(self.index.chunks[i], relevance[i]) for i in selected]
