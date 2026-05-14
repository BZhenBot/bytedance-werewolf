"""Pytest 配置和公共 fixtures"""

import pytest


@pytest.fixture
def mock_llm_client():
    """返回 Mock LLM 客户端，不调用真实 API"""
    # Session 3 实现
    pass
