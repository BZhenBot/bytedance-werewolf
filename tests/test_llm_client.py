"""MockLLMClient 单元测试"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from llm.client import MockLLMClient


class TestMockLLMClient:
    def test_deterministic_with_seed(self):
        c1 = MockLLMClient(seed=42)
        c2 = MockLLMClient(seed=42)
        msg = [{"role": "user", "content": "请选择你的投票目标，投出你的一票。可选目标：player_0 player_1"}]
        assert c1.chat(msg) == c2.chat(msg)

    def test_kill_target_returns_xml(self):
        c = MockLLMClient(seed=1)
        response = c.chat([{"role": "user", "content": "狼人击杀目标 player_0 player_1 player_2"}])
        assert "<target>" in response

    def test_vote_returns_xml(self):
        c = MockLLMClient(seed=1)
        response = c.chat([{"role": "user", "content": "请投票放逐 投票 player_0 player_1"}])
        assert "<target>" in response

    def test_speech_returns_text(self):
        c = MockLLMClient(seed=1)
        response = c.chat([{"role": "user", "content": "你是 村民，请发表白天发言"}])
        assert len(response) > 5

    def test_antidote_returns_bool(self):
        c = MockLLMClient(seed=1)
        response = c.chat([{"role": "user", "content": "是否使用解药 antidote"}])
        assert "<antidope>" in response

    def test_poison_target_returns_xml(self):
        c = MockLLMClient(seed=1)
        response = c.chat([{"role": "user", "content": "是否使用毒药 poison_target"}])
        assert "<poison_target>" in response

    def test_suspect_returns_xml(self):
        c = MockLLMClient(seed=1)
        response = c.chat([{"role": "user", "content": "你最怀疑的玩家 suspect player_0 player_1"}])
        assert "<target>" in response

    def test_seer_check_returns_xml(self):
        c = MockLLMClient(seed=1)
        response = c.chat([{"role": "user", "content": "请选择查验目标 seer_check 查验 player_0 player_1"}])
        assert "<target>" in response
