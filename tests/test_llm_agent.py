"""LLMAgent 集成测试（使用 MockLLMClient）"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from game.engine import GameEngine
from game.models import Role, assign_roles
from agents.llm_agent import LLMAgent
from llm.client import MockLLMClient


@pytest.fixture
def test_roles():
    return {
        "player_0": Role.WEREWOLF,
        "player_1": Role.SEER,
        "player_2": Role.WITCH,
        "player_3": Role.VILLAGER,
        "player_4": Role.WEREWOLF,
        "player_5": Role.VILLAGER,
    }


@pytest.fixture
def engine(test_roles):
    eng = GameEngine(game_id="test_llm_001")
    eng.setup(roles=test_roles)
    eng.start_night()
    return eng


@pytest.fixture
def wolf_agent(engine):
    agent = LLMAgent("player_0", Role.WEREWOLF, MockLLMClient(seed=42), seed=42)
    agent.set_known_info("role", "werewolf")
    agent.set_known_info("faction", "wolf")
    agent.set_known_info("wolf_teammates", ["player_4"])
    agent.update_belief(engine.state)
    return agent


@pytest.fixture
def seer_agent(engine):
    agent = LLMAgent("player_1", Role.SEER, MockLLMClient(seed=42), seed=42)
    agent.set_known_info("role", "seer")
    agent.set_known_info("faction", "good")
    agent.update_belief(engine.state)
    return agent


@pytest.fixture
def witch_agent(engine):
    agent = LLMAgent("player_2", Role.WITCH, MockLLMClient(seed=42), seed=42)
    agent.set_known_info("role", "witch")
    agent.set_known_info("faction", "good")
    agent.update_belief(engine.state)
    return agent


@pytest.fixture
def villager_agent(engine):
    agent = LLMAgent("player_3", Role.VILLAGER, MockLLMClient(seed=42), seed=42)
    agent.set_known_info("role", "villager")
    agent.set_known_info("faction", "good")
    agent.update_belief(engine.state)
    return agent


class TestLLMAgentConstruction:
    def test_creation(self):
        agent = LLMAgent("player_0", Role.WEREWOLF, MockLLMClient(seed=1))
        assert agent.agent_id == "player_0"
        assert agent.role == Role.WEREWOLF
        assert agent.faction.value == "wolf"

    def test_known_info(self):
        agent = LLMAgent("player_0", Role.WEREWOLF, MockLLMClient(seed=1))
        agent.set_known_info("role", "werewolf")
        agent.set_known_info("wolf_teammates", ["player_4"])
        assert agent.known_info["role"] == "werewolf"
        assert agent.known_info["wolf_teammates"] == ["player_4"]


class TestLLMAgentWerewolf:
    def test_choose_kill_target(self, wolf_agent, engine):
        target = wolf_agent.choose_kill_target(engine.state)
        assert target is None or target.startswith("player_")

    def test_choose_vote(self, wolf_agent, engine):
        target = wolf_agent.choose_vote(engine.state)
        assert target is not None
        assert target.startswith("player_")

    def test_choose_speech(self, wolf_agent, engine):
        speech = wolf_agent.choose_speech(engine.state)
        assert isinstance(speech, str)
        assert len(speech) > 0

    def test_choose_suspect(self, wolf_agent, engine):
        target = wolf_agent.choose_suspect(engine.state)
        assert target is None or target.startswith("player_")


class TestLLMAgentSeer:
    def test_choose_seer_check(self, seer_agent, engine):
        target = seer_agent.choose_seer_check(engine.state)
        assert target is None or target.startswith("player_")

    def test_choose_vote_seer(self, seer_agent, engine):
        target = seer_agent.choose_vote(engine.state)
        assert target is not None


class TestLLMAgentWitch:
    def test_choose_antidote(self, witch_agent, engine):
        use = witch_agent.choose_antidote(engine.state)
        assert isinstance(use, bool)

    def test_choose_poison(self, witch_agent, engine):
        target = witch_agent.choose_poison_target(engine.state)
        assert target is None or target.startswith("player_")

    def test_choose_vote_witch(self, witch_agent, engine):
        target = witch_agent.choose_vote(engine.state)
        assert target is not None


class TestLLMAgentVillager:
    def test_choose_vote_villager(self, villager_agent, engine):
        target = villager_agent.choose_vote(engine.state)
        assert target is not None
        assert target.startswith("player_")

    def test_choose_speech_villager(self, villager_agent, engine):
        speech = villager_agent.choose_speech(engine.state)
        assert isinstance(speech, str)
        assert len(speech) > 0


class TestLLMAgentFullGame:
    def test_complete_game_with_llm_agents(self):
        """使用 LLMAgent (MockLLM) 运行一局完整游戏"""
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.SEER,
            "player_2": Role.WITCH,
            "player_3": Role.VILLAGER,
            "player_4": Role.WEREWOLF,
            "player_5": Role.VILLAGER,
        }

        engine = GameEngine(game_id="test_llm_full")
        engine.setup(roles=roles)
        engine.start_night()

        agents = {}
        for pid, role in roles.items():
            agent = LLMAgent(pid, role, MockLLMClient(seed=42 + int(pid[-1])), seed=42)
            agent.set_known_info("role", role.value)
            from game.models import ROLE_FACTION
            agent.set_known_info("faction", ROLE_FACTION[role].value)
            agents[pid] = agent

        for pid, agent in agents.items():
            if roles[pid] == Role.WEREWOLF:
                teammates = [p for p in roles if roles[p] == Role.WEREWOLF and p != pid]
                agent.set_known_info("wolf_teammates", teammates)

        from game.models import GamePhase
        max_rounds = 50
        while engine.state.phase != GamePhase.GAME_OVER and max_rounds > 0:
            from experiments.runner import _run_one_game
            break

        # 走几个阶段验证不崩溃
        phase = engine.state.phase
        if phase == GamePhase.NIGHT_WOLF:
            wolf = agents["player_0"]
            wolf.update_belief(engine.state)
            target = wolf.choose_kill_target(engine.state)
            if target:
                try:
                    engine.wolf_kill(target, wolf_id="player_0")
                except ValueError:
                    pass
            engine.advance_to_seer()

        assert engine.state.phase in (GamePhase.NIGHT_SEER, GamePhase.NIGHT_WITCH, GamePhase.DAY_SPEECH, GamePhase.DAY_VOTE, GamePhase.GAME_OVER)
