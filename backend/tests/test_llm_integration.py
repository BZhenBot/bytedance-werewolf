from unittest.mock import Mock, patch
from types import SimpleNamespace

import pytest

from src.agents.llm_integration import LLMAPIError, LLMClient, require_real_llm_configured


def test_require_real_llm_configured_rejects_missing_api_key():
    client = SimpleNamespace(api_key=None, base_url="https://example.invalid", model="test-model")

    with pytest.raises(LLMAPIError, match="不得静默降级为 FakeLLM"):
        require_real_llm_configured(client)


def test_require_real_llm_configured_returns_runtime_metadata():
    client = LLMClient(api_key="test-key", base_url="https://example.invalid", model="test-model")

    status = require_real_llm_configured(client)

    assert status == {
        "model_name": "test-model",
        "base_url": "https://example.invalid",
        "api_key_configured": True,
    }


def test_configured_llm_api_error_does_not_fallback_to_mock():
    client = LLMClient(
        api_key="test-key",
        base_url="https://example.invalid",
        model="test-model",
    )

    response = Mock()
    response.status_code = 500
    response.text = "server exploded"

    with patch("requests.post", return_value=response), patch("time.sleep"):
        with pytest.raises(LLMAPIError):
            client.chat([{"role": "user", "content": "请发言"}], max_tokens=8)
