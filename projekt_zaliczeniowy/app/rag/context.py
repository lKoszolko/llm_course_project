"""Pakowanie kontekstu dla LLM z metadanymi (źródło, chunk_id) i limitem długości."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.rag.retriever import Retrieved


@dataclass
class PackedContext:
    text: str
    used: list[Retrieved] = field(default_factory=list)
    truncated: bool = False

    @property
    def chunk_ids(self) -> list[str]:
        return [r.chunk.chunk_id for r in self.used]


def pack_context(retrieved: list[Retrieved], max_chars: int) -> PackedContext:
    parts: list[str] = []
    used: list[Retrieved] = []
    total = 0
    truncated = False
    for r in retrieved:
        header = f"[chunk_id={r.chunk.chunk_id} | source={r.chunk.source} | sekcja={r.chunk.heading}]"
        block = f"{header}\n{r.chunk.text}"
        if total + len(block) > max_chars:
            room = max_chars - total - len(header) - 5
            if room > 150:  # obcięty, ale wciąż użyteczny fragment
                block = f"{header}\n{r.chunk.text[:room]}..."
            else:
                truncated = True
                break
            truncated = True
        parts.append(block)
        used.append(r)
        total += len(block) + 2
        if truncated:
            break
    return PackedContext("\n\n".join(parts), used, truncated)
