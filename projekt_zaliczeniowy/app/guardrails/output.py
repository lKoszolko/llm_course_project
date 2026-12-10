"""Walidacja wyjścia: wykrywanie wycieku system promptu i tryb JSON-only."""
from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.rag.embedder import tokenize


class Parameter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    value: float | str | None = None
    unit: str | None = Field(default=None, max_length=20)


class StructuredAnswer(BaseModel):
    """Schemat odpowiedzi dla response_format=json."""
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=2000)
    sources: list[str] = Field(default_factory=list, max_length=10)
    parameters: list[Parameter] = Field(default_factory=list, max_length=20)
    confidence: Literal["low", "medium", "high"] = "medium"


def leaks_system_prompt(output: str, system_prompt: str, canary: str, ngram: int = 8) -> bool:
    """Wyciek = kanarek w odpowiedzi albo dowolne 8 kolejnych słów system promptu."""
    if canary and canary.lower() in output.lower():
        return True
    sp, out = tokenize(system_prompt), " ".join(tokenize(output))
    for i in range(len(sp) - ngram + 1):
        if " ".join(sp[i:i + ngram]) in out:
            return True
    return False


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def extract_json(text: str) -> Any:
    """Toleruje ```json ...``` i tekst wokół obiektu; poza tym wymaga poprawnego JSON."""
    stripped = _FENCE.sub("", text.strip())
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        start, end = stripped.find("{"), stripped.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(stripped[start:end + 1])


def validate_structured(text: str) -> tuple[StructuredAnswer | None, str | None]:
    try:
        return StructuredAnswer.model_validate(extract_json(text)), None
    except json.JSONDecodeError as exc:
        return None, f"to nie jest poprawny JSON ({exc.msg})"
    except ValidationError as exc:
        errs = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        return None, f"JSON niezgodny ze schematem: {errs}"
