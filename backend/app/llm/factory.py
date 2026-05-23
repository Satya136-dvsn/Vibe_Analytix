from __future__ import annotations

from app.config import settings
from app.llm.providers import LLMProvider, MockLLMProvider, OllamaProvider


def create_provider(provider_name: str | None = None) -> LLMProvider:
    """
    Provider factory/registry.
    - MVP supports: mock, ollama
    - Other providers are intentionally not implemented in Wave 4
    """
    name = (provider_name or settings.llm_provider or "ollama").lower()
    if name == "mock":
        return MockLLMProvider()
    if name == "ollama":
        return OllamaProvider(base_url=settings.ollama_base_url, retries=2)

    # Be conservative for MVP: unknown -> mock to keep system usable without breaking.
    return MockLLMProvider()

