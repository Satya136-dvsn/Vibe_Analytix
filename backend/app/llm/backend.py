from __future__ import annotations

from app.interfaces import ModelConfig
from app.llm.factory import create_provider
from app.llm.models import LLMRequest, LLMResponse
from app.llm.providers import LLMProvider


class LLMBackend:
    """
    Thin infrastructure wrapper around a single provider instance.
    Keeps provider selection/config centralized and stable.
    """

    def __init__(self, provider: LLMProvider | None = None):
        self._provider = provider or create_provider()

    @property
    def provider_name(self) -> str:
        return getattr(self._provider, "name", "unknown")

    def generate(self, prompt: str, config: ModelConfig) -> LLMResponse:
        request = LLMRequest(
            prompt=prompt,
            model=config.model_name,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            task_type=config.task_type,
            timeout_seconds=config.timeout_seconds,
        )
        return self._provider.generate(request)

