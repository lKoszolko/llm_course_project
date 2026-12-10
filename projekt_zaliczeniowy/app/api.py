"""REST API: POST /ask, GET /health, GET /metrics."""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.agent import AskRequest, GuardrailBlocked
from app.config import get_settings
from app.llm.base import LLMError
from app.logging_utils import log_request
from app.metrics import tool_metrics
from app.services import get_agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("lab_assistant.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_agent()  # ładowanie indeksu i modeli przy starcie, a nie przy pierwszym zapytaniu
    yield


app = FastAPI(title="Lab Docs Assistant", version="0.1.0", lifespan=lifespan)


def _error(status: int, category: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"category": category, "message": message}})


@app.exception_handler(RequestValidationError)
async def on_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    msg = "; ".join(f"{'.'.join(str(x) for x in e['loc'] if x != 'body')}: {e['msg']}" for e in exc.errors())
    return _error(422, "validation", msg)


@app.exception_handler(Exception)
async def on_unexpected(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Nieobsłużony wyjątek")
    return _error(500, "internal_error", "wewnętrzny błąd serwera")


@app.get("/health")
def health() -> dict[str, Any]:
    agent = get_agent()
    return {"status": "ok", "chunks": len(agent.retriever.index.chunks),
            "embedder": agent.retriever.embedder.name}


@app.get("/metrics")
def metrics() -> dict[str, Any]:
    return tool_metrics(get_settings().log_dir)


@app.post("/ask")
def ask(req: AskRequest) -> JSONResponse:
    started = time.perf_counter()
    log: dict[str, Any] = {"mode": req.mode, "k": req.k, "use_functions": req.use_functions,
                           "format": req.response_format}
    try:
        result = get_agent().ask(req)
    except GuardrailBlocked as exc:
        log_request({**log, "status": exc.status_code, "blocked": exc.category,
                     "latency_ms": round((time.perf_counter() - started) * 1000, 1)})
        return _error(exc.status_code, exc.category, exc.reason)
    except LLMError as exc:
        log_request({**log, "status": 502, "blocked": None, "error": "llm_error"})
        return _error(502, "llm_error", str(exc))

    log_request({**log, "status": 200, "blocked": None, "latency_ms": result.latency_ms,
                 "tools": [t["name"] for t in result.tool_calls],
                 "tokens": result.prompt_tokens + result.completion_tokens})
    return JSONResponse(content=asdict(result))
