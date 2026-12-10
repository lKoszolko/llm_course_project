"""Konfiguracja aplikacji wczytywana ze zmiennych środowiskowych (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


@dataclass(frozen=True)
class Settings:
    docs_dir: Path = field(default_factory=lambda: Path(_env("DOCS_DIR", str(ROOT / "data" / "docs"))))
    index_dir: Path = field(default_factory=lambda: Path(_env("INDEX_DIR", str(ROOT / "data" / "index"))))
    log_dir: Path = field(default_factory=lambda: Path(_env("LOG_DIR", str(ROOT / "logs"))))

    # "sentence-transformers" (docelowo) albo "hashing" (offline fallback, bez pobierania modeli)
    embed_backend: str = field(default_factory=lambda: _env("EMBED_BACKEND", "sentence-transformers"))
    embed_model: str = field(default_factory=lambda: _env("EMBED_MODEL", "intfloat/multilingual-e5-small"))
    # "cross-encoder" albo "lexical" (fallback)
    rerank_backend: str = field(default_factory=lambda: _env("RERANK_BACKEND", "cross-encoder"))
    rerank_model: str = field(
        default_factory=lambda: _env("RERANK_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
    )

    # Tryb API: dowolny endpoint zgodny z OpenAI (Groq, Gemini, OpenRouter, OpenAI)
    api_base_url: str = field(default_factory=lambda: _env("API_BASE_URL", "https://api.groq.com/openai/v1"))
    api_key: str = field(default_factory=lambda: _env("API_KEY", ""))
    api_model: str = field(default_factory=lambda: _env("API_MODEL", "llama-3.3-70b-versatile"))
    # Tryb lokalny: Ollama wystawia API zgodne z OpenAI
    local_base_url: str = field(default_factory=lambda: _env("LOCAL_BASE_URL", "http://localhost:11434/v1"))
    local_model: str = field(default_factory=lambda: _env("LOCAL_MODEL", "qwen2.5:3b"))
    llm_timeout_s: float = field(default_factory=lambda: float(_env("LLM_TIMEOUT_S", "60")))
    # ponowienia przy 429/5xx z wykładniczym backoffem (darmowe API mają niskie limity tokenów/min)
    llm_max_retries: int = field(default_factory=lambda: int(_env("LLM_MAX_RETRIES", "5")))

    tool_timeout_s: float = field(default_factory=lambda: float(_env("TOOL_TIMEOUT_S", "3")))
    max_tool_iterations: int = field(default_factory=lambda: int(_env("MAX_TOOL_ITERATIONS", "4")))
    max_context_chars: int = field(default_factory=lambda: int(_env("MAX_CONTEXT_CHARS", "4000")))
    max_question_chars: int = 2000
    chunk_size: int = 600
    chunk_overlap: int = 100
    allowed_doc_extensions: tuple[str, ...] = (".md", ".txt")


def get_settings() -> Settings:
    return Settings()
