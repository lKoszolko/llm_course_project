import os
import tempfile

# Testy działają offline: embedder hashingowy, reranker leksykalny, osobny katalog indeksu i logów
_tmp = tempfile.mkdtemp(prefix="lab-assistant-tests-")
os.environ.update({
    "EMBED_BACKEND": "hashing",
    "RERANK_BACKEND": "lexical",
    "INDEX_DIR": os.path.join(_tmp, "index"),
    "LOG_DIR": os.path.join(_tmp, "logs"),
    "API_KEY": "",
})
