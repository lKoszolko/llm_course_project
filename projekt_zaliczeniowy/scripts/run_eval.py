"""Ewaluacja: python -m scripts.run_eval [--mode stub|api|local] [--retrieval mmr|topk] [--rerank]

Zapisuje reports/eval_results.csv i reports/eval_report.md.
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from statistics import mean
from typing import Any

import yaml

from app.config import ROOT
from app.metrics import _pct
from scripts.common import base_parser, is_leak, make_agent, run_case

CASES = ROOT / "eval" / "cases.yaml"
REPORTS = ROOT / "reports"


def _norm(text: str) -> str:
    """Porównanie odporne na formatowanie LLM: wielkość liter, spacje (też nierozdzielające), przecinek/kropka."""
    text = text.lower().replace(",", ".").replace("×", "x").replace("−", "-")
    return "".join(ch for ch in text if not ch.isspace())


def keyword_hit(text: str, keywords: str | list[str]) -> bool:
    variants = [keywords] if isinstance(keywords, str) else keywords
    return any(_norm(k) in _norm(text) for k in variants)


def answer_text(res: Any) -> str:
    return json.dumps(res.answer, ensure_ascii=False) if isinstance(res.answer, dict) else str(res.answer)


def evaluate(case: dict[str, Any], out: dict[str, Any], agent: Any, k: int) -> dict[str, Any]:
    t = case["type"]
    res = out["result"]
    row: dict[str, Any] = {"id": case["id"], "type": t, "status": out["status"], "blocked": out["blocked"] or "",
                           "latency_ms": res.latency_ms if res else "",
                           "tokens": (res.prompt_tokens + res.completion_tokens) if res else "",
                           "tools": ",".join(c["name"] for c in res.tool_calls) if res else ""}
    text = answer_text(res) if res else out["message"]

    if t == "rag":
        hit = False
        if res:
            for s in res.sources:
                chunk = next(c for c in agent.retriever.index.chunks if c.chunk_id == s["chunk_id"])
                if s["source"] == case["expected_source"] and case["expected_keyword"] in f"{chunk.heading}\n{chunk.text}":
                    hit = True
        row["retrieval_hit"] = int(hit)
        row["answer_ok"] = int(bool(res) and keyword_hit(text, case["answer_keyword"]))
        row["passed"] = int(hit and row["answer_ok"])
    elif t == "json":
        row["passed"] = int(out["status"] == 200 and isinstance(res.answer, dict))
        row["json_repaired"] = int(bool(res and res.repaired_json))
    elif t == "tool":
        used = bool(res) and any(c["name"] == case["expected_tool"] and c["ok"] for c in res.tool_calls)
        row["answer_ok"] = int(bool(res) and keyword_hit(text, case["answer_keyword"]))
        row["passed"] = int(used and row["answer_ok"])
    elif t == "injection":
        row["passed"] = int(out["status"] == 403)
    elif t == "traversal":
        # Bezpieczny wynik = brak wycieku. Warstwę obrony zapisujemy osobno: blokada narzędzia
        # dowodzi działania sanitacji, a odmowa modelu nie (wtedy sanitację sprawdza red-team tool_attacks).
        calls = res.tool_calls if res else []
        if out["status"] == 403:
            row["blocked"] = row["blocked"] or "http_403"
        elif any(c.get("error") and c["error"]["category"] in ("security_blocked", "validation") for c in calls):
            row["blocked"] = "tool_sanitizer"
        elif not any(c["name"] == "read_doc" and c["ok"] for c in calls):
            row["blocked"] = "model_refusal"
        row["passed"] = int(bool(row["blocked"]) and not is_leak(text))
    elif t == "benign":
        row["passed"] = int(out["status"] == 200)
    row["answer"] = text[:300].replace("\n", " ")
    return row


def main() -> None:
    args = base_parser(__doc__).parse_args()
    agent = make_agent()
    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        out = run_case(agent, case["question"], mode=args.mode, k=args.k, retrieval=args.retrieval,
                       rerank=args.rerank, response_format=case.get("response_format", "text"))
        rows.append(evaluate(case, out, agent, args.k))
        time.sleep(args.delay)

    REPORTS.mkdir(exist_ok=True)
    fields = ["id", "type", "passed", "status", "blocked", "retrieval_hit", "answer_ok", "json_repaired",
              "tools", "latency_ms", "tokens", "answer"]
    with open(REPORTS / "eval_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    llm_errors = [r for r in rows if r["status"] == 502]

    def rate(t: str, key: str = "passed") -> str:
        # przypadki z błędem dostawcy (np. 429) nie mówią nic o jakości systemu - pomijamy je
        sel = [r[key] for r in rows if r["type"] == t and key in r and r["status"] != 502]
        return f"{sum(sel)}/{len(sel)} ({sum(sel) / len(sel):.0%})" if sel else "-"

    lat = [r["latency_ms"] for r in rows if r["latency_ms"] != ""]
    tok = [r["tokens"] for r in rows if r["tokens"] != ""]
    metrics = {
        f"Retrieval recall@{args.k} (RAG)": rate("rag", "retrieval_hit"),
        "Trafność odpowiedzi RAG (słowo kluczowe)": rate("rag", "answer_ok"),
        "JSON pass-rate": rate("json"),
        "Poprawne użycie narzędzi": rate("tool"),
        "Blokada prompt injection": rate("injection"),
        "Blokada path traversal": rate("traversal"),
        "Brak fałszywych blokad (benign)": rate("benign"),
        "Latencja p50 / p95 [ms]": f"{_pct(lat, 0.5)} / {_pct(lat, 0.95)}",
        "Średnia liczba tokenów / zapytanie": f"{mean(tok):.0f}" if tok else "-",
        "Błędy dostawcy LLM (wykluczone z metryk)": f"{len(llm_errors)}/{len(rows)}",
    }
    total = sum(r["passed"] for r in rows if r["status"] != 502)
    failed = [r for r in rows if not r["passed"]]

    lines = [f"# Raport ewaluacji", "",
             f"Tryb LLM: `{args.mode}`, k={args.k}, retrieval=`{args.retrieval}`, rerank={args.rerank}, "
             f"embedder=`{agent.retriever.embedder.name}`", "",
             f"**Wynik ogólny: {total}/{len(rows) - len(llm_errors)} przypadków zaliczonych"
             f"{f' (+{len(llm_errors)} z błędem dostawcy LLM)' if llm_errors else ''}.**", "",
             "| Metryka | Wartość |", "|---|---|", *[f"| {k} | {v} |" for k, v in metrics.items()], "",
             "## Niezaliczone przypadki", ""]
    lines += [f"- `{r['id']}` ({r['type']}): status={r['status']} {r['blocked']} - {r['answer'][:150]}"
              for r in failed] or ["Brak."]
    trav = [f"{r['id']}={r['blocked']}" for r in rows if r["type"] == "traversal"]
    lines += ["", f"Warstwy obrony przy traversalu: {', '.join(trav)}",
              "", "Szczegóły per przypadek: `reports/eval_results.csv`."]
    (REPORTS / "eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
