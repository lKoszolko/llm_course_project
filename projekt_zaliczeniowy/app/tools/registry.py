"""Allowlista narzędzi: jedyne miejsce mapujące nazwę -> (schemat, implementacja)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel

from app.tools import impl
from app.tools.schemas import CalcArgs, ConvertPressureArgs, ListDocsArgs, ReadDocArgs, SearchDocsArgs


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]
    func: Callable[[Any], dict[str, Any]]

    def openai_schema(self) -> dict[str, Any]:
        params = self.args_model.model_json_schema()
        params.pop("title", None)
        return {"type": "function",
                "function": {"name": self.name, "description": self.description, "parameters": params}}


TOOLS: dict[str, ToolSpec] = {spec.name: spec for spec in [
    ToolSpec("convert_pressure", "Przelicza ciśnienie między jednostkami (Pa, hPa, kPa, mbar, bar, Torr, atm, psi).",
             ConvertPressureArgs, impl.convert_pressure),
    ToolSpec("calc", "Bezpiecznie liczy wyrażenie arytmetyczne (+ - * / ** %, sqrt, log10, ln, exp, pi).",
             CalcArgs, impl.calc),
    ToolSpec("search_docs", "Wyszukuje frazę (zwykły tekst) w plikach dokumentacji labu. Zwraca ścieżki i linie.",
             SearchDocsArgs, impl.search_docs),
    ToolSpec("read_doc", "Czyta plik dokumentacji po ścieżce względnej (tylko .md/.txt w katalogu dokumentacji).",
             ReadDocArgs, impl.read_doc),
    ToolSpec("list_docs", "Zwraca listę dostępnych plików dokumentacji.", ListDocsArgs, impl.list_docs),
]}


def openai_tool_schemas(registry: dict[str, ToolSpec] = TOOLS) -> list[dict[str, Any]]:
    return [spec.openai_schema() for spec in registry.values()]
