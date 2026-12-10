"""Buduje indeks FAISS z katalogu dokumentacji: python -m scripts.build_index"""
from __future__ import annotations

from app.config import get_settings
from app.services import build_index


def main() -> None:
    settings = get_settings()
    index = build_index(settings)
    sources = sorted({c.source for c in index.chunks})
    print(f"Zaindeksowano {len(index.chunks)} chunków z {len(sources)} plików ({index.embedder_name}) "
          f"-> {settings.index_dir}")


if __name__ == "__main__":
    main()
