from unittest.mock import Mock, patch

import pytest

from src.agents.llm_integration import LLMAPIError, LLMClient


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
