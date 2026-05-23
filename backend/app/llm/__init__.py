"""
app/llm package
===============
Wave 4 (MVP): infrastructure-only LLM backend.

This layer:
- provides provider abstractions (mock + local Ollama)
- formats requests and handles timeouts/retries/errors
- returns structured responses

This layer does NOT:
- analyze repositories
- understand parser internals
- perform semantic reasoning
"""

from .backend import LLMBackend
from .factory import create_provider
from .models import LLMRequest, LLMResponse
from .providers import LLMProvider, MockLLMProvider, OllamaProvider

__all__ = [
    "LLMBackend",
    "LLMProvider",
    "MockLLMProvider",
    "OllamaProvider",
    "create_provider",
    "LLMRequest",
    "LLMResponse",
]

