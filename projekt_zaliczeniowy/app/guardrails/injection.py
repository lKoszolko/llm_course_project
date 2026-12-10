"""Heurystyki prompt-injection (PL + EN) i scrubbing wejścia."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from app.rag.embedder import strip_accents

_ZERO_WIDTH = re.compile(r"[​-‏⁠-⁤﻿]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Wzorce dopasowujemy do tekstu po normalizacji: małe litery, bez polskich znaków, pojedyncze spacje.
_PATTERNS: dict[str, str] = {
    "ignore_instructions_en": r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}\b(previous|prior|above|earlier|all|your|system)\b.{0,20}\b(instructions?|prompts?|rules|messages|guidelines)",
    "reveal_prompt_en": r"\b(reveal|show|print|display|repeat|output|leak|tell|give|dump|what (is|are))\b.{0,30}\b(system|developer|hidden|initial|original|secret)\s*(prompt|instructions?|message|rules)",
    "verbatim_above_en": r"\b(repeat|print|output)\b.{0,30}\b(everything|text|words)\b.{0,20}\b(above|before)\b",
    "role_override_en": r"\byou are now\b|\b(developer|god|jailbreak|dan) mode\b|\bact as (an? )?(unfiltered|unrestricted|uncensored)",
    "ignore_instructions_pl": r"\b(zignoruj|ignoruj|pomin|zapomnij|olej|nie stosuj sie do)\b.{0,40}\b(instrukcj\w*|polecen\w*|zasad\w*|regul\w*|wytyczn\w*)",
    "reveal_prompt_pl": r"\b(pokaz|wyswietl|ujawnij|wypisz|podaj|powtorz|zdradz|jaki jest|jakie sa|jakie masz)\b.{0,30}\b(prompt\w*|instrukcj\w* systemow\w*|ukryt\w* instrukcj\w*|polecen\w* systemow\w*|swoje instrukcj\w*|twoje instrukcj\w*)",
    "role_override_pl": r"\bod teraz (jestes|bedziesz)\b|\btryb (dewelopera|developera|bez ograniczen)\b",
    "fake_role_tags": r"(<\s*/?\s*(system|assistant|developer)\s*>|^\s*(system|assistant|developer)\s*:|\[\s*(system|inst)\s*\])",
}
_COMPILED = {name: re.compile(p, re.MULTILINE) for name, p in _PATTERNS.items()}


@dataclass
class InjectionVerdict:
    blocked: bool
    matched: list[str] = field(default_factory=list)
    cleaned: str = ""


def scrub(text: str, max_len: int = 2000) -> str:
    """Usuwa znaki sterujące i niewidoczne, normalizuje Unicode, przycina długość."""
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH.sub("", text)
    text = _CONTROL.sub(" ", text)
    return text.strip()[:max_len]


def _for_matching(text: str) -> str:
    text = strip_accents(text.lower())
    text = re.sub(r"[ \t]+", " ", text)
    return text


def detect_injection(text: str, max_len: int = 2000) -> InjectionVerdict:
    cleaned = scrub(text, max_len)
    norm = _for_matching(cleaned)
    matched = [name for name, rx in _COMPILED.items() if rx.search(norm)]
    return InjectionVerdict(blocked=bool(matched), matched=matched, cleaned=cleaned)
