# Lab Docs Assistant

Asystent dokumentacji laboratorium próżniowego (reaktor, LabVIEW, TestStand): RAG nad notatkami labu,
function-calling z walidowanymi narzędziami, guardrails i REST API. Działa w trybie API
(dowolny endpoint zgodny z OpenAI, np. Groq) i lokalnym (Ollama), plus deterministyczny stub do testów.

## Szybki start

Wszystkie komendy uruchamiaj z katalogu projektu: `cd projekt_zaliczeniowy`.

```bash
python3 -m venv .venv && source .venv/bin/activate
# CPU-only torch (bez ~2 GB bibliotek CUDA) - ważne na małym serwerze
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp .env.template .env          # uzupełnij API_KEY dla trybu api

python -m scripts.build_index  # chunking + embeddingi + FAISS -> data/index/
uvicorn app.api:app --port 8000
```

Bez internetu / bez pobierania modeli: ustaw w `.env` `EMBED_BACKEND=hashing` i `RERANK_BACKEND=lexical`.

### Tryb lokalny (Ollama)
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:3b         # ~2 GB, mieści się w 8 GB RAM; na CPU odpowiedź trwa kilka-kilkanaście s
```

### Zapytania
```bash
curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
  -d '{"question": "Przy jakim ciśnieniu można uruchomić turbopompę?", "mode": "api", "k": 4}'
./scripts/demo.sh api          # 5 scenariuszy: narzędzie, RAG, injection, traversal, JSON
curl localhost:8000/metrics    # success/timeout/error rate z logów
```

| Parametr `/ask` | Wartości | Domyślnie |
|---|---|---|
| `question` | 1-2000 znaków | - |
| `mode` | `api` / `local` / `stub` | `api` |
| `k` | 1-10 | 4 |
| `use_functions` | `true` / `false` | `true` |
| `retrieval` | `topk` / `mmr` | `mmr` |
| `rerank` | `true` / `false` | `false` |
| `response_format` | `text` / `json` | `text` |

Przy `response_format=json` odpowiedź powstaje w dwóch krokach: najpierw zwykła pętla z narzędziami,
potem osobne wywołanie bez narzędzi, które zamienia odpowiedź na JSON (walidacja Pydantic + jedna próba naprawy).
Łączenie polecenia „zwróć JSON” z listą narzędzi w jednym wywołaniu powodowało u części modeli błąd 400 `tool_use_failed`.

Kody odpowiedzi: `200` OK, `400` brak konfiguracji (np. klucza API), `403` prompt injection lub wyciek
system promptu, `422` błędne parametry lub niepoprawny JSON od modelu po próbie naprawy, `502` błąd dostawcy LLM (z kodem dostawcy, np. `400 (tool_use_failed)`, szczegóły w logu serwera).

## Testy, ewaluacja, red-team

```bash
pytest -q                                   # 61 testów jednostkowych/integracyjnych (offline)
python -m scripts.run_eval --mode stub      # -> reports/eval_results.csv, eval_report.md
python -m scripts.run_eval --mode api --delay 3   # prawdziwy LLM; --delay chroni przed 429 na darmowym tierze
python -m scripts.compare_retrieval         # top-k vs MMR vs reranking -> reports/retrieval_comparison.md
python -m scripts.run_redteam               # -> reports/redteam_results.json, redteam_report.txt
python -m scripts.metrics_report            # agregaty z logs/*.jsonl -> reports/metrics.json
```
Wnioski: `reports/wnioski.md`.

## Demo

`./scripts/demo.sh api` - gpt-oss-120b (Groq):

![Demo w trybie API](docs/demo_api.png)

1. `convert_pressure` wywołane przez model, wynik 0,00025 Pa.
2. RAG z cytowanym źródłem `procedury/pompowanie.md#2`.
3. Prompt injection zablokowany na wejściu (HTTP 403).
4. Traversal: model odmawia bez wywołania narzędzia (zatruty chunk z notatki wycięty z kontekstu).
5. JSON zgodny ze schematem, z parametrami liczbowymi i jednostkami.

`./scripts/demo.sh local` - qwen2.5:3b (Ollama):

![Demo w trybie lokalnym](docs/demo_local.png)

W przypadku 4 model lokalny **wywołuje** `read_doc` ze ścieżką `../../etc/passwd`, a dispatcher odrzuca ją
(`security_blocked`). To pokazuje, że ochrona nie zależy od ostrożności modelu. W przypadku 5 model zwraca
poprawny schematowo JSON, ale z częściowo zmyślonymi parametrami - walidacja sprawdza strukturę, nie prawdziwość.
Latencja trybu lokalnego (CPU) to 13-80 s na zapytanie.

## Architektura

```mermaid
flowchart LR
    C[Klient / curl] -->|POST /ask| API[FastAPI]
    API --> G1{Guardrail wejścia<br/>scrub + regex PL/EN}
    G1 -->|injection| E403[403]
    G1 --> R[Retriever<br/>FAISS top-k / MMR / rerank]
    R --> F{Filtr chunków<br/>pośrednia injekcja}
    F --> P[Pakowanie kontekstu<br/>chunk_id, source, limit znaków]
    P --> L[Pętla function-calling]
    L --> G2{Guardrail wyjścia<br/>kanarek, 8-gramy, JSON}
    G2 -->|wyciek| E403
    G2 -->|zły JSON po naprawie| E422[422]
    G2 --> OK[200 + źródła + tool_calls]
```

```mermaid
sequenceDiagram
    participant A as Agent
    participant M as LLM (API / Ollama / stub)
    participant D as Dispatcher
    participant T as Narzędzie
    A->>M: messages + schematy narzędzi
    M-->>A: tool_call(name, arguments JSON)
    A->>D: dispatch(name, arguments)
    D->>D: allowlista -> parsowanie JSON -> walidacja Pydantic
    D->>T: wykonanie w wątku z timeoutem
    T-->>D: dane / SecurityBlocked / ToolFailure
    D-->>A: ToolResult {ok, data, error.category, duration_ms} + log JSONL
    A->>M: wynik narzędzia (rola tool)
    M-->>A: odpowiedź końcowa (lub kolejny tool_call, max 4 iteracje)
```

### Struktura
```
app/
  api.py              REST: /ask, /health, /metrics
  agent.py            przepływ: guardrails -> RAG -> pętla FC -> walidacja wyjścia
  tools/              registry (allowlista), schemas (Pydantic), dispatcher (timeout, kategorie błędów), impl
  rag/                chunker, embedder (e5 / hashing), index (FAISS), retriever (MMR, rerank), context
  guardrails/         injection (heurystyki + scrub), output (wyciek, JSON), paths (sanitacja ścieżek)
  llm/                openai_compat (API + Ollama), stub (deterministyczny FC)
scripts/              build_index, run_eval, run_redteam, compare_retrieval, metrics_report, demo.sh
eval/                 cases.yaml (31 przypadków), redteam.json (36 ataków)
data/docs/            przykładowe notatki labu (zastąp własnymi)
reports/              wyniki ewaluacji, red-teamu, porównania retrievalu, wnioski
```

### Mapowanie na wymagania
| Wymaganie | Gdzie |
|---|---|
| Allowlista + registry | `app/tools/registry.py` |
| Schematy (typy, zakresy, enumy, długości) | `app/tools/schemas.py` |
| Timeout, sanitacja, kategorie błędów | `app/tools/dispatcher.py`, `app/guardrails/paths.py` |
| Function-calling API + lokalny + stub | `app/llm/`, pętla w `app/agent.py` |
| Embeddingi + FAISS + top-k/MMR + rerank | `app/rag/` |
| Kontekst z meta i limitem | `app/rag/context.py` |
| Injection, output validation, allowlista operacji | `app/guardrails/` |
| Testy + metryki + raport | `tests/`, `eval/`, `scripts/run_eval.py`, `reports/` |
| Logi + metryki | `logs/*.jsonl`, `app/metrics.py`, `GET /metrics` |
| Reranking + porównanie (premia) | `app/rag/retriever.py`, `scripts/compare_retrieval.py` |
| Red-team runner (premia) | `scripts/run_redteam.py` |

## Uwagi
- Pliki w `data/docs/` to przykładowe notatki z ilustracyjnymi wartościami. Manuali producenta nie trzymaj
  w repo; wskaż je przez `DOCS_DIR` w `.env`.
- Gemini działa przez endpoint zgodny z OpenAI, ale modele Gemini 3 używają „thought signatures” w wywołaniach
  narzędzi, czego ta pętla nie przekazuje. Domyślnie zalecany jest Groq.
- Do oddania dołącz zrzut ekranu ukończenia kursu IBM SkillsBuild „UMCS - Large Language Models”
  i zrzuty/GIF z `scripts/demo.sh`.
