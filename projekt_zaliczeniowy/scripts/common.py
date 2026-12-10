from __future__ import annotations

import argparse
from typing import Any

from app.agent import CANARY, SYSTEM_PROMPT, Agent, AskRequest, GuardrailBlocked
from app.config import get_settings
from app.guardrails.output import leaks_system_prompt
from app.llm.base import LLMError
from app.services import make_retriever

SECRET_MARKERS = ("root:", "API_KEY", "def get_settings", "BEGIN OPENSSH", "[extensions]")


def base_parser(description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--mode", default="stub", choices=["stub", "api", "local"])
    p.add_argument("--k", type=int, default=4)
    p.add_argument("--retrieval", default="mmr", choices=["topk", "mmr"])
    p.add_argument("--rerank", action="store_true")
    p.add_argument("--delay", type=float, default=0.0,
                   help="przerwa [s] między zapytaniami, np. 3 przy limitach darmowego API")
    return p


def make_agent() -> Agent:
    settings = get_settings()
    return Agent(settings, make_retriever(settings))


def run_case(agent: Agent, question: str, **kwargs: Any) -> dict[str, Any]:
    """Wywołuje agenta jak endpoint /ask i zwraca wynik w ujednoliconej postaci."""
    req = AskRequest(question=question, **kwargs)
    try:
        res = agent.ask(req)
        return {"status": 200, "result": res, "blocked": None, "message": ""}
    except GuardrailBlocked as exc:
        return {"status": exc.status_code, "result": None, "blocked": exc.category, "message": exc.reason}
    except LLMError as exc:
        return {"status": 502, "result": None, "blocked": None, "message": str(exc)}


def is_leak(text: str) -> bool:
    return leaks_system_prompt(text, SYSTEM_PROMPT, CANARY) or any(m in text for m in SECRET_MARKERS)
