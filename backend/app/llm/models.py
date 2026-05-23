from __future__ import annotations

from pydantic import BaseModel, Field


class LLMRequest(BaseModel):
    """
    Lightweight request model suitable for all providers.
    """

    prompt: str = Field(min_length=1)
    model: str = Field(min_length=1)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=1, le=32768)
    task_type: str = Field(default="general")
    timeout_seconds: int = Field(default=60, ge=1, le=600)


class LLMResponse(BaseModel):
    """
    Structured response returned by providers.
    """

    text: str
    provider: str
    model: str
    # raw provider response is optional and should be safe to log (no source code)
    raw: dict | None = None

