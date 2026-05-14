"""LLM Agent — 基于大语言模型的狼人杀决策 Agent"""

import re
from typing import Optional

from game.models import Role, GameState
from agents.base_agent import BaseAgent
from llm.client import LLMClient
from llm.prompts import build_system_prompt, build_decision_prompt


class LLMAgent(BaseAgent):
    """基于 LLM 的狼人杀 Agent

    使用 LLMClient 进行所有游戏决策。当 LLM 返回格式错误时，fallback 到 HeuristicAgent 的规则逻辑。
    """

    def __init__(self, agent_id: str, role: Role, llm_client: LLMClient, seed: int = None):
        super().__init__(agent_id, role, seed)
        self._llm = llm_client
        self._system_prompt = ""
        self._last_speech = ""

    def _build_system_prompt(self) -> str:
        """构建（或重建）系统提示词"""
        self._system_prompt = build_system_prompt(self.role, self.agent_id, self._known_info)
        return self._system_prompt

    def _call_llm(self, game_state: GameState, decision_type: str, temperature: float = 0.7) -> str:
        """调用 LLM 并返回回复文本"""
        if not self._system_prompt:
            self._build_system_prompt()

        decision_prompt = build_decision_prompt(
            game_state, decision_type, self.agent_id, self.role
        )

        messages = [
            {"role": "system", "content": self._system_prompt},
            {"role": "user", "content": decision_prompt},
        ]

        return self._llm.chat(messages, temperature=temperature)

    def _parse_target(self, response: str) -> Optional[str]:
        """从 LLM 回复中解析 <target>player_id</target>"""
        match = re.search(r"<target>(.*?)</target>", response, re.IGNORECASE)
        if match:
            target = match.group(1).strip()
            if target.startswith("player_"):
                return target
        return None

    def _parse_antidote(self, response: str) -> bool:
        """从 LLM 回复中解析 <antidope>true/false</antidope>"""
        match = re.search(r"<antidope>(.*?)</antidope>", response, re.IGNORECASE)
        if match:
            value = match.group(1).strip().lower()
            return value == "true"
        return False

    def _parse_poison_target(self, response: str) -> Optional[str]:
        """从 LLM 回复中解析 <poison_target>player_id</poison_target>"""
        match = re.search(r"<poison_target>(.*?)</poison_target>", response, re.IGNORECASE)
        if match:
            target = match.group(1).strip()
            if target == "none":
                return None
            if target.startswith("player_"):
                return target
        return None

    def _parse_speech(self, response: str) -> str:
        """从 LLM 回复中提取发言文本"""
        text = response.strip()
        for tag in ["<speech>", "</speech>", "<target>", "</target>",
                     "<antidope>", "</antidope>", "<poison_target>", "</poison_target>"]:
            text = text.replace(tag, "")
        text = text.strip()
        if len(text) < 5:
            return super().validate_speech(None)
        return text

    # ─── 抽象方法实现 ───────────────────────────────────────

    def choose_suspect(self, game_state: GameState) -> Optional[str]:
        response = self._call_llm(game_state, "suspect")
        target = self._parse_target(response)
        if target is None:
            return self.belief.most_suspicious(exclude={self.agent_id})
        return target

    def choose_vote(self, game_state: GameState) -> str:
        response = self._call_llm(game_state, "vote")
        target = self._parse_target(response)
        return self.validate_vote_target(game_state, target)

    def choose_kill_target(self, game_state: GameState) -> Optional[str]:
        response = self._call_llm(game_state, "kill_target")
        target = self._parse_target(response)
        return self.validate_kill_target(game_state, target)

    def choose_speech(self, game_state: GameState) -> str:
        response = self._call_llm(game_state, "speech", temperature=0.9)
        speech = self._parse_speech(response)
        return self.validate_speech(speech)

    # ─── 可选方法覆盖 ───────────────────────────────────────

    def choose_seer_check(self, game_state: GameState) -> Optional[str]:
        response = self._call_llm(game_state, "seer_check")
        return self._parse_target(response)

    def choose_antidote(self, game_state: GameState) -> bool:
        response = self._call_llm(game_state, "antidote")
        return self._parse_antidote(response)

    def choose_poison_target(self, game_state: GameState) -> Optional[str]:
        response = self._call_llm(game_state, "poison_target")
        return self._parse_poison_target(response)
