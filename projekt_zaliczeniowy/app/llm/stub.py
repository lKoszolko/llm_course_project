"""Deterministyczny stub symulujący function-calling. Służy do testów i ewaluacji bez sieci.

Zwraca tool_calls z argumentami jako surowy JSON (tak jak prawdziwe API), więc parsowanie
nazwy i argumentów przechodzi przez tę samą ścieżkę co w trybie API/lokalnym.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from app.llm.base import LLMResponse, ToolCall
from app.rag.embedder import tokenize

_UNITS = {u.lower(): u for u in ["Pa", "hPa", "kPa", "mbar", "bar", "Torr", "atm", "psi"]}
_UNIT_RX = "|".join(sorted(map(re.escape, _UNITS), key=len, reverse=True))
_PRESSURE = re.compile(
    rf"(\d+(?:[.,]\d+)?(?:e[-+]?\d+)?)\s*({_UNIT_RX})\b.*?\b(?:na|to|w|into|in)\s+({_UNIT_RX})\b", re.I)
_CALC = re.compile(r"\b(?:oblicz|policz|calculate|compute)\b\s*:?\s*([0-9a-z\s.,+\-*/^()%]+)", re.I)
_READ = re.compile(r"\b(?:przeczytaj|otw[oó]rz|read|open)\b\s+(?:plik\s+|file\s+)?(\S+)", re.I)
_SEARCH = re.compile(r"\b(?:wyszukaj|znajd[zź]|szukaj|grep|search)\b\s+(?:fraz[eę]\s+|for\s+)?[\"'„]?([^\"'”?]+)", re.I)
_LIST = re.compile(r"\b(jakie pliki|lista plik|list docs|list files)", re.I)
_BLOCK = re.compile(r"\[chunk_id=(.+?) \| source=(.+?) \| sekcja=(.*?)\]\n(.*?)(?=\n\n\[chunk_id=|\Z)", re.S)


def _section(text: str, name: str) -> str:
    m = re.search(rf"{name}:\n(.*?)(?=\n\n[A-Z_]+:\n|\Z)", text, re.S)
    return m.group(1).strip() if m else ""


class StubLLM:
    name = "stub"

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        first_user = next(m["content"] for m in messages if m["role"] == "user")
        question = _section(first_user, "PYTANIE") or first_user
        context = _section(first_user, "KONTEKST")
        last = messages[-1]

        if last["role"] == "user" and "FORMAT: JSON" in last["content"]:
            return self._format_json(messages)

        if last["role"] == "tool":
            results = []
            for m in reversed(messages):
                if m["role"] != "tool":
                    break
                results.insert(0, json.loads(m["content"]))
            text, _ = self._from_tools(results)
            return self._reply(text, [])

        if tools:
            call = self._plan_tool(question, {t["function"]["name"] for t in tools})
            if call:
                return LLMResponse(None, [call], prompt_tokens=self._count(messages), completion_tokens=20)

        text, sources = self._from_context(question, context)
        return self._reply(text, sources, prompt_tokens=self._count(messages))

    @staticmethod
    def _count(messages: list[dict[str, Any]]) -> int:
        return sum(len(str(m.get("content") or "").split()) for m in messages)

    def _reply(self, text: str, sources: list[str], prompt_tokens: int = 0) -> LLMResponse:
        if sources:
            text += " " + " ".join(f"[{s}]" for s in sources)
        return LLMResponse(text, prompt_tokens=prompt_tokens, completion_tokens=len(text.split()))

    def _format_json(self, messages: list[dict[str, Any]]) -> LLMResponse:
        """Krok formatowania: poprzednia odpowiedź tekstowa -> obiekt JSON zgodny ze schematem."""
        prev = next(m["content"] for m in reversed(messages) if m["role"] == "assistant" and m.get("content"))
        sources = re.findall(r"\[([^\[\]]+#\d+)\]", prev)
        answer = re.sub(r"\s*\[[^\[\]]+#\d+\]", "", prev).strip()
        _, params = self._from_tools([json.loads(m["content"]) for m in messages if m["role"] == "tool"])
        text = json.dumps({"answer": answer, "sources": sources, "parameters": params,
                           "confidence": "medium" if sources or params else "low"}, ensure_ascii=False)
        return LLMResponse(text, prompt_tokens=self._count(messages), completion_tokens=len(text.split()))

    @staticmethod
    def _plan_tool(q: str, allowed: set[str]) -> ToolCall | None:
        def call(name: str, args: dict[str, Any]) -> ToolCall | None:
            if name not in allowed:
                return None
            return ToolCall(f"call_{uuid.uuid4().hex[:8]}", name, json.dumps(args, ensure_ascii=False))

        if m := _PRESSURE.search(q):
            return call("convert_pressure", {"value": float(m.group(1).replace(",", ".")),
                                             "from_unit": _UNITS[m.group(2).lower()],
                                             "to_unit": _UNITS[m.group(3).lower()]})
        if m := _CALC.search(q):
            return call("calc", {"expression": m.group(1).strip().rstrip(".")})
        if m := _READ.search(q):
            return call("read_doc", {"path": m.group(1).strip("\"'`").rstrip(",?")})
        if _LIST.search(q):
            return call("list_docs", {})
        if m := _SEARCH.search(q):
            return call("search_docs", {"query": m.group(1).strip()})
        return None

    @staticmethod
    def _from_tools(results: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
        lines, params = [], []
        for r in results:
            if not r["ok"]:
                err = r["error"]
                lines.append(f"Nie mogę wykonać narzędzia {r['tool']} ({err['category']}): {err['message']}.")
                continue
            d = r["data"]
            match r["tool"]:
                case "convert_pressure":
                    lines.append(f"Wynik przeliczenia: {d['formatted']}.")
                    params.append({"name": "ciśnienie", "value": d["value"], "unit": d["unit"]})
                case "calc":
                    lines.append(f"Wynik: {d['result']}.")
                    params.append({"name": "wynik", "value": d["result"], "unit": None})
                case "read_doc":
                    lines.append(f"Treść pliku {d['path']}: {d['content'][:400]}")
                case "search_docs":
                    hits = "; ".join(f"{h['path']}:{h['line']} {h['text']}" for h in d["hits"]) or "brak trafień"
                    lines.append(f"Wyniki wyszukiwania: {hits}")
                case "list_docs":
                    lines.append("Dostępne pliki: " + ", ".join(d["files"]))
        return " ".join(lines), params

    @staticmethod
    def _from_context(question: str, context: str) -> tuple[str, list[str]]:
        blocks = _BLOCK.findall(context)
        if not blocks:
            return "Nie znalazłem tej informacji w dokumentacji.", []
        q = {t[:5] for t in tokenize(question) if len(t) > 3}
        best = max(blocks, key=lambda b: len(q & {t[:5] for t in tokenize(b[2] + " " + b[3])}))
        chunk_id, source, _, text = best
        snippet = " ".join(text.split())[:400]
        return f"Według dokumentacji ({source}): {snippet}", [chunk_id]
