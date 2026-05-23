from __future__ import annotations

from unittest.mock import Mock, patch

import httpx

from app.interfaces import ModelConfig
from app.llm.backend import LLMBackend
from app.llm.errors import LLMTimeoutError
from app.llm.factory import create_provider
from app.llm.models import LLMRequest
from app.llm.providers import MockLLMProvider, OllamaProvider


def test_mock_provider_is_deterministic() -> None:
    p = MockLLMProvider()
    req = LLMRequest(prompt="hello", model="m", temperature=0.2, max_tokens=10, task_type="general", timeout_seconds=5)
    r1 = p.generate(req)
    r2 = p.generate(req)
    assert r1.text == r2.text
    assert r1.provider == "mock"


def test_provider_factory_registry() -> None:
    assert isinstance(create_provider("mock"), MockLLMProvider)
    assert isinstance(create_provider("ollama"), OllamaProvider)
    # unknown should degrade to mock for MVP stability
    assert isinstance(create_provider("unknown"), MockLLMProvider)


def test_ollama_request_formatting_without_network() -> None:
    provider = OllamaProvider(base_url="http://localhost:11434", retries=0)
    req = LLMRequest(prompt="hi", model="llama3", temperature=0.1, max_tokens=12, task_type="general", timeout_seconds=2)

    fake_resp = Mock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {"response": "ok", "model": "llama3", "done": True}

    with patch.object(httpx.Client, "post", return_value=fake_resp) as post:
        out = provider.generate(req)
        assert out.text == "ok"
        assert out.provider == "ollama"
        assert out.model == "llama3"
        assert post.call_count == 1
        called_url = post.call_args.args[0]
        called_json = post.call_args.kwargs["json"]
        assert called_url.endswith("/api/generate")
        assert called_json["model"] == "llama3"
        assert called_json["prompt"] == "hi"
        assert called_json["stream"] is False
        assert called_json["options"]["temperature"] == 0.1
        assert called_json["options"]["num_predict"] == 12


def test_timeout_handling_is_graceful() -> None:
    provider = OllamaProvider(base_url="http://localhost:11434", retries=0)
    req = LLMRequest(prompt="hi", model="llama3", temperature=0.1, max_tokens=12, task_type="general", timeout_seconds=1)

    with patch.object(httpx.Client, "post", side_effect=httpx.TimeoutException("timeout")):
        try:
            provider.generate(req)
            assert False, "expected timeout"
        except LLMTimeoutError:
            pass


def test_backend_wraps_model_config() -> None:
    backend = LLMBackend(provider=MockLLMProvider())
    cfg = ModelConfig(model_name="m", max_tokens=10, temperature=0.2, task_type="summarize", provider="mock", timeout_seconds=5)
    resp = backend.generate("hello", cfg)
    assert resp.provider == "mock"
    assert resp.model == "m"

