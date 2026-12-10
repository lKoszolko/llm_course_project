"""Agreguje logi do reports/metrics.json: python -m scripts.metrics_report"""
from __future__ import annotations

import json

from app.config import ROOT, get_settings
from app.metrics import tool_metrics


def main() -> None:
    data = tool_metrics(get_settings().log_dir)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "metrics.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
