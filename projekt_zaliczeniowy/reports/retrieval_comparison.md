# Porównanie retrievalu

Embedder: `intfloat/multilingual-e5-small`, pytań: 16

| Konfiguracja | k | recall@k | MRR | czas / zapytanie [ms] |
|---|---|---|---|---|
| top-k (baseline) | 1 | 81% | 0.812 | 12.4 |
| MMR | 1 | 81% | 0.812 | 14.6 |
| rerank: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | 1 | 88% | 0.875 | 635.3 |
| top-k (baseline) | 3 | 100% | 0.906 | 12.2 |
| MMR | 3 | 100% | 0.896 | 12.1 |
| rerank: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | 3 | 100% | 0.927 | 482.0 |

<!-- Wynik `python -m scripts.compare_retrieval` z 2026-12-10, przepisany z wyjścia terminala
     (plik na serwerze został przypadkowo nadpisany przy aktualizacji kodu). Skrypt nie używa LLM,
     więc ponowne uruchomienie daje te same wartości recall i MRR. -->
