"""Logi strukturalne (JSONL) wywołań narzędzi i zapytań do /ask."""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Any

from app.config import get_settings

logger = logging.getLogger("lab_assistant")
_lock = threading.Lock()


def _append(filename: str, record: dict[str, Any]) -> None:
    log_dir: Path = get_settings().log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    record = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **record}
    line = json.dumps(record, ensure_ascii=False)
    with _lock, open(log_dir / filename, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def log_tool_call(tool: str, status: str, duration_ms: float, category: str | None = None) -> None:
    _append("tool_calls.jsonl", {"tool": tool, "status": status, "category": category,
                                 "duration_ms": round(duration_ms, 2)})
    logger.info("tool=%s status=%s category=%s %.1fms", tool, status, category, duration_ms)


def log_request(record: dict[str, Any]) -> None:
    _append("requests.jsonl", record)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
