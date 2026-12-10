"""Dzielenie dokumentów Markdown na chunki: najpierw po nagłówkach, potem oknem znakowym."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    chunk_id: str      # "<ścieżka>#<numer>", stabilne między przebudowami indeksu
    source: str        # ścieżka względna do katalogu dokumentacji
    heading: str
    text: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


_HEADING = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)


def _sections(text: str) -> list[tuple[str, str]]:
    matches = list(_HEADING.finditer(text))
    if not matches:
        return [("", text)]
    sections = []
    if matches[0].start() > 0 and text[: matches[0].start()].strip():
        sections.append(("", text[: matches[0].start()]))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections.append((m.group(2).strip(), text[m.end():end]))
    return sections


def _windows(text: str, size: int, overlap: int) -> list[str]:
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) <= size:
        return [text] if text else []
    out, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        # tniemy na granicy zdania/linii, jeśli jest w sensownym miejscu
        if end < len(text):
            cut = max(text.rfind("\n", start, end), text.rfind(". ", start, end))
            if cut > start + size // 2:
                end = cut + 1
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [w for w in out if w]


def chunk_document(rel_path: str, text: str, size: int = 600, overlap: int = 100) -> list[Chunk]:
    chunks: list[Chunk] = []
    for heading, body in _sections(text):
        for piece in _windows(body, size, overlap):
            chunks.append(Chunk(f"{rel_path}#{len(chunks)}", rel_path, heading, piece))
    return chunks


def chunk_directory(docs_dir: Path, exts: tuple[str, ...], size: int, overlap: int) -> list[Chunk]:
    base = docs_dir.resolve()
    chunks: list[Chunk] = []
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(base)
        if path.is_file() and path.suffix.lower() in exts and not any(p.startswith(".") for p in rel.parts):
            if rel.name.lower() == "readme.md":
                continue
            chunks.extend(chunk_document(rel.as_posix(), path.read_text(encoding="utf-8"), size, overlap))
    return chunks
