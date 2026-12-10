"""Klient dla każdego API zgodnego z OpenAI: OpenAI, Groq, Gemini (endpoint /openai), OpenRouter, Ollama."""
from __future__ import annotations

import logging
from typing import Any

from openai import APIError, OpenAI

from app.llm.base import LLMError, LLMResponse, ToolCall

logger = logging.getLogger(__name__)


class OpenAICompatClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout_s: float, max_retries: int = 5) -> None:
        self.name = f"{model}@{base_url}"
        self.model = model
        # Ollama ignoruje klucz, ale biblioteka wymaga niepustej wartości
        self._client = OpenAI(base_url=base_url, api_key=api_key or "not-needed", timeout=timeout_s,
                              max_retries=max_retries)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        kwargs: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": 0}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        try:
            resp = self._client.chat.completions.create(**kwargs)
        except APIError as exc:
            logger.warning("Błąd API LLM: %s", exc)
            # Kod statusu i kod błędu dostawcy (np. 400 tool_use_failed) nie są wrażliwe, a ułatwiają diagnozę.
            # Treści komunikatu nie zwracamy: może zawierać fragmenty promptu.
            status = getattr(exc, "status_code", None) or "?"
            code = getattr(exc, "code", None) or type(exc).__name__
            raise LLMError(f"dostawca LLM zwrócił błąd {status} ({code})") from None
        except Exception as exc:  # noqa: BLE001 - np. brak połączenia z Ollamą
            logger.warning("Nie można połączyć się z LLM: %s", exc)
            raise LLMError(f"brak połączenia z LLM ({type(exc).__name__})") from None

        msg = resp.choices[0].message
        calls = [ToolCall(tc.id, tc.function.name, tc.function.arguments or "{}")
                 for tc in (msg.tool_calls or []) if tc.type == "function"]
        usage = resp.usage
        return LLMResponse(content=msg.content, tool_calls=calls,
                           prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                           completion_tokens=getattr(usage, "completion_tokens", 0) or 0)
