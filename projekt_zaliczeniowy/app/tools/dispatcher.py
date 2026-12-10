"""Dispatcher: parsowanie -> allowlista -> walidacja -> wykonanie z timeoutem -> kategoryzacja błędów."""
from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any

from pydantic import ValidationError

from app.config import get_settings
from app.logging_utils import log_tool_call
from app.tools.errors import ErrorCategory, SecurityBlocked, ToolFailure
from app.tools.registry import TOOLS, ToolSpec
from app.tools.schemas import ToolError, ToolResult

logger = logging.getLogger(__name__)
# Wątek, który przekroczy timeout, nie zostanie zabity (ograniczenie Pythona), ale klient dostaje
# odpowiedź od razu, a limity w narzędziach (np. wykładnik w calc) ograniczają długie obliczenia.
_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="tool")


def format_validation_error(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err["loc"]) or "(argumenty)"
        parts.append(f"{loc}: {err['msg']}")
    return "; ".join(parts)


def _fail(name: str, category: ErrorCategory, message: str, started: float) -> ToolResult:
    duration = (time.perf_counter() - started) * 1000
    log_tool_call(name, "error", duration, category.value)
    return ToolResult(ok=False, tool=name, duration_ms=round(duration, 2),
                      error=ToolError(category=category.value, message=message))


def dispatch(name: str, raw_args: str | dict[str, Any] | None, *,
             registry: dict[str, ToolSpec] = TOOLS, timeout_s: float | None = None) -> ToolResult:
    started = time.perf_counter()
    spec = registry.get(name)
    if spec is None:
        return _fail(name, ErrorCategory.UNKNOWN_TOOL, f"narzędzie '{name}' nie jest na liście dozwolonych", started)

    try:
        args_dict = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
    except json.JSONDecodeError:
        return _fail(name, ErrorCategory.VALIDATION, "argumenty nie są poprawnym JSON-em", started)
    if not isinstance(args_dict, dict):
        return _fail(name, ErrorCategory.VALIDATION, "argumenty muszą być obiektem JSON", started)

    try:
        args = spec.args_model.model_validate(args_dict)
    except ValidationError as exc:
        return _fail(name, ErrorCategory.VALIDATION, format_validation_error(exc), started)

    timeout = timeout_s if timeout_s is not None else get_settings().tool_timeout_s
    future = _executor.submit(spec.func, args)
    try:
        data = future.result(timeout=timeout)
    except FutureTimeout:
        future.cancel()
        return _fail(name, ErrorCategory.TIMEOUT, f"przekroczono limit czasu {timeout}s", started)
    except SecurityBlocked as exc:
        return _fail(name, ErrorCategory.SECURITY_BLOCKED, str(exc), started)
    except ToolFailure as exc:
        return _fail(name, ErrorCategory.TOOL_ERROR, str(exc), started)
    except Exception:  # noqa: BLE001 - szczegóły tylko do logu, klient dostaje ogólny komunikat
        logger.exception("Nieoczekiwany błąd narzędzia %s", name)
        return _fail(name, ErrorCategory.TOOL_ERROR, "wewnętrzny błąd narzędzia", started)

    duration = (time.perf_counter() - started) * 1000
    log_tool_call(name, "ok", duration)
    return ToolResult(ok=True, tool=name, data=data, duration_ms=round(duration, 2))
