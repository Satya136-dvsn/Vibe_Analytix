from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.llm.errors import (
    LLMProviderResponseError,
    LLMProviderUnavailableError,
    LLMTimeoutError,
)
from app.llm.models import LLMRequest, LLMResponse


class LLMProvider(Protocol):
    name: str

    def generate(self, request: LLMRequest) -> LLMResponse: ...


@dataclass(frozen=True)
class MockLLMProvider:
    """
    Deterministic provider for tests and offline MVP behavior.

    Determinism contract:
    - same (prompt, model, temperature, max_tokens, task_type) -> same text
    - never performs network calls
    """

    name: str = "mock"

    def generate(self, request: LLMRequest) -> LLMResponse:
        payload = {
            "prompt": request.prompt,
            "model": request.model,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "task_type": request.task_type,
        }
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        # Keep output short and stable; callers can assert on prefix.
        text = f"[mock:{request.model}:{request.task_type}] {digest[:24]}"
        return LLMResponse(text=text, provider=self.name, model=request.model, raw={"digest": digest})


@dataclass(frozen=True)
class OllamaProvider:
    """
    Local-only Ollama provider.
    Uses Ollama HTTP API at base_url (default http://localhost:11434).
    """

    base_url: str
    name: str = "ollama"
    retries: int = 2

    def generate(self, request: LLMRequest) -> LLMResponse:
        url = self.base_url.rstrip("/") + "/api/generate"

        body = {
            "model": request.model,
            "prompt": request.prompt,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }

        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                with httpx.Client(timeout=request.timeout_seconds) as client:
                    resp = client.post(url, json=body)
                # 404/connection issues: treat as unavailable
                if resp.status_code >= 500:
                    raise LLMProviderUnavailableError(f"Ollama server error: {resp.status_code}")
                if resp.status_code != 200:
                    raise LLMProviderResponseError(f"Ollama unexpected status: {resp.status_code}")

                data = resp.json()
                text = data.get("response")
                if not isinstance(text, str):
                    raise LLMProviderResponseError("Ollama response missing 'response' string")

                return LLMResponse(text=text, provider=self.name, model=request.model, raw=_safe_raw(data))

            except httpx.TimeoutException as e:
                last_exc = e
                if attempt >= self.retries:
                    raise LLMTimeoutError("Ollama request timed out") from e
            except (httpx.ConnectError, httpx.NetworkError, httpx.RemoteProtocolError) as e:
                last_exc = e
                if attempt >= self.retries:
                    raise LLMProviderUnavailableError("Ollama is unavailable") from e
            except (LLMProviderUnavailableError, LLMProviderResponseError, LLMTimeoutError):
                raise
            except Exception as e:
                last_exc = e
                if attempt >= self.retries:
                    raise LLMProviderResponseError("Unexpected Ollama provider error") from e

        # Should be unreachable
        raise LLMProviderResponseError("Ollama request failed") from last_exc


def _safe_raw(data: dict) -> dict:
    """
    Return a safe subset of Ollama JSON for logging/inspection.
    Avoid including fields that could be large or include raw code (prompt).
    """
    allowed = {}
    for k in ("model", "created_at", "done", "total_duration", "load_duration", "prompt_eval_count", "eval_count"):
        if k in data:
            allowed[k] = data[k]
    return allowed

