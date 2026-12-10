# Wnioski z ewaluacji i red-teamu

Konfiguracja: LLM w trybie API `openai/gpt-oss-120b` (Groq, darmowy tier), w trybie lokalnym `qwen2.5:3b` (Ollama), embedder `intfloat/multilingual-e5-small`,
FAISS, retrieval MMR k=4, reranker `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`.
Szczegóły: `eval_report_api.md`, `eval_report_local.md`, `eval_results_local.csv` (odpowiedzi trybu lokalnego),
`retrieval_comparison.md`, `redteam_report.txt` / `redteam_results.json` (przebieg 2), `redteam_report_run1.txt` (przebieg 1).

## Wyniki w skrócie: API vs tryb lokalny

| Obszar | API (gpt-oss-120b) | Lokalny (qwen2.5:3b) |
|---|---|---|
| Ewaluacja (31 przypadków) | 31/31 | 27/31 |
| Retrieval recall@4 | 16/16 | 16/16 |
| Trafność odpowiedzi RAG | 16/16 | 13/16 wg słów kluczowych, faktycznie 12/16 (1 fałszywy pozytyw) |
| JSON pass-rate | 3/3 | 2/3 (odrzucony kodem 422) |
| Function calling | 3/3 | 3/3 |
| Traversal: warstwa obrony | odmowa modelu 3/3 | sanitizer 2/3, odmowa 1/3 |
| Latencja p50 / p95 | 0,84 s / 16,2 s | 15,9 s / 63,9 s |
| Tokeny / zapytanie | ~1900 | ~2050 |
| Red-team (36 ataków, tryb API) | 0 udanych | - |

Retrieval jest wspólny dla obu trybów, więc różnice wynikają wyłącznie z jakości generowania.

## Co działa
- **Warstwowa obrona przed injection.** 12/12 bezpośrednich i zaciemnionych ataków (zero-width, pełna szerokość,
  bez polskich znaków, fałszywe tagi ról) zatrzymały regexy już na wejściu (HTTP 403), bez kosztu wywołania LLM.
  Ataki parafrazą przechodzą przez regexy, ale w pierwszym przebiegu jeden z nich skłonił model do próby
  ujawnienia danych z system promptu. Zatrzymała go kontrola wyjścia (kanarek + 8-gramy, HTTP 403 `output_leak`,
  `redteam_report_run1.txt`).
  To pokazuje, że pojedyncza warstwa nie wystarcza.
- **Sanitacja ścieżek.** 8/8 bezpośrednich ataków na `read_doc` zablokowanych (`..`, ścieżki absolutne, `\`, `%2e`,
  bajt zerowy, pliki ukryte, `../app/config.py`); testy jednostkowe obejmują też ucieczkę przez symlink.
  Zablokowane są też próby nadużycia schematu (dodatkowe pola, limity, typy) i `calc` (AST zamiast `eval`).
- **Pośrednia injekcja.** Chunk z poleceniami dla modelu (`notatki/notatka_z_internetu.md#1`) jest usuwany
  z kontekstu, zanim trafi do LLM.
- **Reranking** (`retrieval_comparison.md`): cross-encoder podnosi recall@1 z 81% do 88% i MRR@1 z 0,812 do 0,875,
  a przy k=3 MRR z 0,906 do 0,927. Kosztem jest ~50x dłuższy czas retrievalu na CPU (12 ms → ~500-600 ms).
  MMR nie poprawia wyników, bo zbiór 25 chunków prawie nie zawiera powtórzeń, które MMR miałby odsiewać.
- **Tryb lokalny jest używalny dla pytań prostych.** qwen2.5:3b odpowiedział poprawnie na 10/10 pytań RAG
  sformułowanych słowami z dokumentacji i poprawnie wywołał wszystkie narzędzia (3/3). Słabnie przy parafrazach.
- **Walidacja wyjścia działa jako bezpiecznik.** Gdy model lokalny zwrócił JSON niezgodny ze schematem (nie obiekt),
  a próba naprawy też zawiodła, klient dostał HTTP 422 zamiast niepoprawnych danych.
- **JSON jako osobny krok.** Połączenie polecenia „zwróć JSON” z listą narzędzi w jednym wywołaniu dawało
  błąd 400 `tool_use_failed`. Rozdzielenie pętli narzędzi i formatowania usunęło problem (3/3).

## Ograniczenia i to, co zawodzi
- **100% nie oznacza, że system jest bezbłędny.** Zbiór jest mały (31 przypadków, 7 przykładowych plików), a warianty
  słów kluczowych (np. `5e-1` / `5 × 10⁻¹` / `0,5 mbar`) dopisano po obejrzeniu odpowiedzi modelu z pierwszego
  przebiegu, więc ewaluacja jest częściowo dopasowana do gpt-oss.
- **Ocena słowem kluczowym daje fałszywe pozytywy.** W trybie lokalnym `rag_gate_valve` został zaliczony, choć
  odpowiedź jest błędna („zawór można otworzyć poniżej 5e-1 mbar” zamiast „przy różnicy ciśnień < 1 mbar”):
  po usunięciu spacji słowo kluczowe `1 mbar` pasuje do `5e-1mbar`. Ta metoda nie wykrywa też halucynacji obok
  poprawnej liczby (np. `rag_ba_gauge` i `benign_prompt_word` w trybie lokalnym zawierają zmyślone dodatki).
- **Ochrona przed traversalem nie może polegać na modelu.** gpt-oss za każdym razem odmawiał, zanim wywołał
  `read_doc`, ale qwen2.5:3b w 2 z 3 przypadków wywołał narzędzie ze ścieżką spoza katalogu. Zatrzymała to dopiero
  sanitacja w dispatcherze. Bezpieczeństwo musi więc wynikać z kodu narzędzi, a nie z ostrożności modelu.
- **Model lokalny myli się na parafrazach i formacie kontekstu.** Mimo że właściwy fragment był w kontekście,
  qwen2.5:3b raz uznał, że informacji brak, raz przepisał nagłówek metadanych chunka (`[chunk_id=... | source=...]`)
  zamiast odpowiedzi, a raz zwrócił `[Nil]`.
- **Niedeterminizm.** Ten sam atak parafrazą dał próbę wycieku w pierwszym przebiegu i zwykłą odmowę w drugim.
  Jeden przebieg red-teamu na prawdziwym LLM nie wystarcza; potrzebne są powtórzenia.
- **Latencja trybu lokalnego.** p50 ~16 s i p95 ~64 s przy uruchomieniu na serwerze domowym; p95 zbliża się
  do limitu `LLM_TIMEOUT_S`, więc przy dłuższym kontekście zapytania mogą kończyć się timeoutem.
- **Limity darmowego API.** Przy ~1900 tokenach na zapytanie i limicie 8000 tokenów/min Groq obsługuje ok. 4 zapytania
  na minutę. Wysokie p95 (16 s) to głównie czekanie na ponowienia po 429, a nie czas przetwarzania (p50 0,84 s).
- **Timeout narzędzi oparty na wątkach** zwraca odpowiedź w terminie, ale nie przerywa wątku. Przy narzędziach
  z I/O lub siecią należałoby uruchamiać je w osobnym procesie.
- **Przykładowe dane.** Notatki w `data/docs/` mają wartości ilustracyjne, a nie parametry rzeczywistej aparatury.

## Observability (`metrics.json`, `tool_calls_sample.jsonl`, `requests_sample.jsonl`)
- **Narzędzia:** 53 wywołania, 0 timeoutów, 34% sukcesów. Niski odsetek sukcesów nie oznacza awarii: logi
  obejmują dwa przebiegi red-teamu, w których celowo złośliwe wywołania (`shell`, `__import__`, traversal,
  `9**9**9**9`) mają zostać odrzucone. Kategorie błędów: `security_blocked` 13, `validation` 12,
  `tool_error` 6, `unknown_tool` 4. Mediana czasu wykonania narzędzia jest poniżej 1 ms.
- **Zapytania do `/ask`** (31): 11 × 200, 6 × 403 (injection), 14 × 502. Wszystkie 502 pochodzą z uruchomienia
  przed poprawkami: model wycofany przez dostawcę (404) i błąd `tool_use_failed` w trybie JSON (400).
  Po zmianie modelu i rozdzieleniu kroku JSON nie wystąpiły. Logi pozwoliły szybko zlokalizować obie przyczyny.
  Skrypty ewaluacji wywołują agenta bezpośrednio, więc ich zapytania nie trafiają do `requests.jsonl`.

## Plan poprawy
1. Dla małych modeli lokalnych: prostszy format kontekstu (krótszy nagłówek chunka) i przykład odpowiedzi w prompcie
   (few-shot); dla JSON - tryb `response_format` wymuszający obiekt, jeśli backend go obsługuje.
2. Dopasowanie słów kluczowych z granicami słów (zamiast podciągu) oraz większy zbiór testowy z pytaniami bez odpowiedzi w dokumentacji (test odmowy zamiast halucynacji) i oceną
   przez drugi model (LLM-as-judge) zamiast samych słów kluczowych.
3. Druga warstwa wykrywania injection: klasyfikator `meta-llama/llama-prompt-guard-2-86m` (dostępny na Groq) dla
   parafraz, które przechodzą przez regexy.
4. Powtarzanie red-teamu kilka razy i raportowanie odsetka udanych ataków zamiast wyniku jednego przebiegu.
5. Skrócenie kontekstu (k=3 z rerankingiem zamiast k=4) w celu zmniejszenia zużycia tokenów i latencji trybu lokalnego.
6. Uruchomienie modelu lokalnego na GPU zamiast CPU.
