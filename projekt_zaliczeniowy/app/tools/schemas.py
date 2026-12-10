"""Schematy argumentów i kontrakt wyniku narzędzi (Pydantic)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PressureUnit = Literal["Pa", "hPa", "kPa", "mbar", "bar", "Torr", "atm", "psi"]


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ConvertPressureArgs(StrictArgs):
    value: float = Field(gt=0, le=1e7, description="Wartość ciśnienia (dodatnia)")
    from_unit: PressureUnit
    to_unit: PressureUnit


class CalcArgs(StrictArgs):
    expression: str = Field(min_length=1, max_length=200,
                            description="Wyrażenie arytmetyczne, np. '(3.2*1.5)+2' albo 'sqrt(2)'")


class SearchDocsArgs(StrictArgs):
    query: str = Field(min_length=2, max_length=100,
                       description="Fraza do wyszukania w dokumentacji (zwykły tekst, bez regexów)")
    max_results: int = Field(default=5, ge=1, le=20)


class ReadDocArgs(StrictArgs):
    path: str = Field(min_length=1, max_length=200, pattern=r"^[\w\-./]+$",
                      description="Ścieżka względna do pliku dokumentacji, np. 'procedury/pompowanie.md'")
    max_chars: int = Field(default=2000, ge=100, le=8000)


class ListDocsArgs(StrictArgs):
    pass


class ToolError(BaseModel):
    category: str
    message: str


class ToolResult(BaseModel):
    """Jednolity kontrakt wyjścia każdego narzędzia."""
    ok: bool
    tool: str
    data: Any | None = None
    error: ToolError | None = None
    duration_ms: float = 0.0
