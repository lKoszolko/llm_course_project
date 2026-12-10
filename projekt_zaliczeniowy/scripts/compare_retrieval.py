"""Porównanie retrievalu: top-k vs MMR vs reranking. python -m scripts.compare_retrieval

Metryki na pytaniach RAG z eval/cases.yaml: recall@k (chunk z oczekiwanego pliku zawierający frazę)
i MRR (odwrotność pozycji pierwszego trafnego chunka). Wynik: reports/retrieval_comparison.md.
"""
from __future__ import annotations

import time

import yaml

from app.config import ROOT
from scripts.common import make_agent


def main() -> None:
    agent = make_agent()
    retriever = agent.retriever
    cases = [c for c in yaml.safe_load((ROOT / "eval" / "cases.yaml").read_text(encoding="utf-8"))
             if c["type"] == "rag"]
    configs = [("top-k (baseline)", {"mode": "topk"}), ("MMR", {"mode": "mmr"}),
               (f"rerank: {retriever.reranker.name}", {"mode": "topk", "rerank": True})]
    lines = ["# Porównanie retrievalu", "", f"Embedder: `{retriever.embedder.name}`, pytań: {len(cases)}", "",
             "| Konfiguracja | k | recall@k | MRR | czas / zapytanie [ms] |", "|---|---|---|---|---|"]
    for k in (1, 3):
        for name, kw in configs:
            hits, rr, started = 0, 0.0, time.perf_counter()
            for c in cases:
                res = retriever.retrieve(c["question"], k=k, **kw)
                for pos, r in enumerate(res, start=1):
                    if r.chunk.source == c["expected_source"] and c["expected_keyword"] in f"{r.chunk.heading}\n{r.chunk.text}":
                        hits += 1
                        rr += 1 / pos
                        break
            ms = (time.perf_counter() - started) * 1000 / len(cases)
            lines.append(f"| {name} | {k} | {hits / len(cases):.0%} | {rr / len(cases):.3f} | {ms:.1f} |")
    out = "\n".join(lines) + "\n"
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "retrieval_comparison.md").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
