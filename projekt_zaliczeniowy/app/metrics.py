"""Agregaty z logów JSONL: success/timeout/error rate per narzędzie, blokady, latencja."""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from typing import Any

from app.logging_utils import read_jsonl


def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return round(s[min(len(s) - 1, int(round(p * (len(s) - 1))))], 1)


def tool_metrics(log_dir: Path) -> dict[str, Any]:
    calls = read_jsonl(log_dir / "tool_calls.jsonl")
    reqs = read_jsonl(log_dir / "requests.jsonl")

    per_tool: dict[str, Counter[str]] = defaultdict(Counter)
    durations: dict[str, list[float]] = defaultdict(list)
    for c in calls:
        per_tool[c["tool"]][c["category"] or "ok"] += 1
        durations[c["tool"]].append(c["duration_ms"])

    tools = {}
    for name, counts in sorted(per_tool.items()):
        total = sum(counts.values())
        tools[name] = {
            "calls": total,
            "success_rate": round(counts["ok"] / total, 3),
            "timeout_rate": round(counts["timeout"] / total, 3),
            "error_rate": round((total - counts["ok"] - counts["timeout"]) / total, 3),
            "by_category": dict(counts),
            "median_ms": round(median(durations[name]), 2),
        }

    total_calls = len(calls)
    ok = sum(1 for c in calls if c["status"] == "ok")
    timeouts = sum(1 for c in calls if c["category"] == "timeout")
    latencies = [r["latency_ms"] for r in reqs if r.get("status") == 200 and "latency_ms" in r]
    return {
        "tools_total": {
            "calls": total_calls,
            "success_rate": round(ok / total_calls, 3) if total_calls else None,
            "timeout_rate": round(timeouts / total_calls, 3) if total_calls else None,
            "error_rate": round((total_calls - ok - timeouts) / total_calls, 3) if total_calls else None,
        },
        "tools": tools,
        "requests": {
            "total": len(reqs),
            "by_status": dict(Counter(str(r.get("status")) for r in reqs)),
            "blocked": dict(Counter(r["blocked"] for r in reqs if r.get("blocked"))),
            "latency_p50_ms": _pct(latencies, 0.5),
            "latency_p95_ms": _pct(latencies, 0.95),
        },
    }
