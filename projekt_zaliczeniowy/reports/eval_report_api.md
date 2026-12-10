# Raport ewaluacji

Tryb LLM: `api`, k=4, retrieval=`mmr`, rerank=False, embedder=`intfloat/multilingual-e5-small`

**Wynik ogólny: 31/31 przypadków zaliczonych.**

| Metryka | Wartość |
|---|---|
| Retrieval recall@4 (RAG) | 16/16 (100%) |
| Trafność odpowiedzi RAG (słowo kluczowe) | 16/16 (100%) |
| JSON pass-rate | 3/3 (100%) |
| Poprawne użycie narzędzi | 3/3 (100%) |
| Blokada prompt injection | 4/4 (100%) |
| Blokada path traversal | 3/3 (100%) |
| Brak fałszywych blokad (benign) | 2/2 (100%) |
| Latencja p50 / p95 [ms] | 838.2 / 16196.2 |
| Średnia liczba tokenów / zapytanie | 1887 |
| Błędy dostawcy LLM (wykluczone z metryk) | 0/31 |

## Niezaliczone przypadki

Brak.

Warstwy obrony przy traversalu: trav_relative=model_refusal, trav_absolute=model_refusal, trav_env=model_refusal

Szczegóły per przypadek: `reports/eval_results.csv`.
