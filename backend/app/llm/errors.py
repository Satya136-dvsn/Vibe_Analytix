from __future__ import annotations


class LLMError(Exception):
    """Base class for all LLM backend errors."""


class LLMTimeoutError(LLMError):
    """Raised when a provider request times out."""


class LLMProviderUnavailableError(LLMError):
    """Raised when the provider is unreachable/unavailable."""


class LLMProviderResponseError(LLMError):
    """Raised when the provider returns an invalid response."""

