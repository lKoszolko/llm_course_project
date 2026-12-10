"""Składanie zależności (indeks, embedder, reranker, agent) w jednym miejscu."""
from __future__ import annotations

import logging
from functools import lru_cache

from app.agent import Agent
from app.config import Settings, get_settings
from app.rag.chunker import chunk_directory
from app.rag.embedder import get_embedder
from app.rag.index import VectorIndex
from app.rag.retriever import LexicalReranker, Reranker, Retriever, get_reranker

logger = logging.getLogger(__name__)


def build_index(settings: Settings) -> VectorIndex:
    embedder = get_embedder(settings)
    chunks = chunk_directory(settings.docs_dir, settings.allowed_doc_extensions,
                             settings.chunk_size, settings.chunk_overlap)
    index = VectorIndex.build(chunks, embedder)
    index.save(settings.index_dir)
    return index


def make_retriever(settings: Settings) -> Retriever:
    embedder = get_embedder(settings)
    if (settings.index_dir / "meta.json").exists():
        index = VectorIndex.load(settings.index_dir, embedder.name)
    else:
        logger.info("Brak indeksu - buduję z %s", settings.docs_dir)
        index = build_index(settings)
    reranker: Reranker
    try:
        reranker = get_reranker(settings)
    except Exception as exc:  # noqa: BLE001 - np. brak sieci do pobrania modelu
        logger.warning("Cross-encoder niedostępny (%s) - używam rerankera leksykalnego", exc)
        reranker = LexicalReranker()
    return Retriever(index, embedder, reranker)


@lru_cache(maxsize=1)
def get_agent() -> Agent:
    settings = get_settings()
    return Agent(settings, make_retriever(settings))
