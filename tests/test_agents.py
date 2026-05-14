"""Agent 系统单元测试和集成测试"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from game.models import (
    Role,
    Faction,
    GamePhase,
    PlayerState,
    GameState,
    assign_roles,
    PLAYER_IDS,
    ROLE_FACTION,
)
from game.engine import GameEngine
from agents.base_agent import BaseAgent, BeliefState
from agents.heuristic_agent import HeuristicAgent


# ─── 1. BeliefState ─────────────────────────────────────────────

class TestBeliefState:
    def test_init_players(self):
        b = BeliefState()
        b.init_players(["p0", "p1", "p2"])
        assert b.suspicion["p0"] == 0.0
        assert b.trust["p1"] == 0.5
        assert b.suspicion.get("p9", 1.0) == 1.0

    def test_update_suspicion_clamped(self):
        b = BeliefState()
        b.init_players(["p0"])
        b.update_suspicion("p0", 0.3)
        assert b.suspicion["p0"] == 0.3
        b.update_suspicion("p0", 1.0)
        assert b.suspicion["p0"] == 1.0
        b.update_suspicion("p0", -2.0)
        assert b.suspicion["p0"] == 0.0

    def test_update_trust_clamped(self):
        b = BeliefState()
        b.init_players(["p0"])
        b.update_trust("p0", 0.3)
        assert b.trust["p0"] == 0.8
        b.update_trust("p0", -1.0)
        assert b.trust["p0"] == 0.0

    def test_record_vote(self):
        b = BeliefState()
        b.round = 1
        b.record_vote("p0", "p1")
        assert len(b.observed_votes) == 1
        assert b.observed_votes[0]["voter"] == "p0"
        assert b.observed_votes[0]["target"] == "p1"
        assert b.observed_votes[0]["round"] == 1

    def test_record_death(self):
        b = BeliefState()
        b.record_death("p3")
        assert "p3" in b.night_deaths

    def test_most_suspicious(self):
        b = BeliefState()
        b.init_players(["p0", "p1", "p2"])
        b.update_suspicion("p1", 0.8)
        b.update_suspicion("p2", 0.4)
        assert b.most_suspicious() == "p1"

    def test_most_suspicious_with_exclude(self):
        b = BeliefState()
        b.init_players(["p0", "p1", "p2"])
        b.update_suspicion("p1", 0.8)
        b.update_suspicion("p2", 0.4)
        assert b.most_suspicious(exclude={"p1"}) == "p2"

    def test_most_suspicious_empty(self):
        b = BeliefState()
        b.init_players(["p0"])
        assert b.most_suspicious(exclude={"p0"}) is None

    def test_is_suspicious(self):
        b = BeliefState()
        b.init_players(["p0"])
        b.update_suspicion("p0", 0.6)
        assert b.is_suspicious("p0", 0.5) is True
        assert b.is_suspicious("p0", 0.7) is False


# ─── 2. BaseAgent ───────────────────────────────────────────────

class TestBaseAgent:
    def test_creation(self):
        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        assert agent.agent_id == "player_0"
        assert agent.role == Role.VILLAGER
        assert agent.faction == Faction.GOOD
        assert isinstance(agent.belief, BeliefState)

    def test_known_info_default(self):
        agent = HeuristicAgent("player_0", Role.VILLAGER)
        assert agent.known_info == {}

    def test_set_known_info(self):
        agent = HeuristicAgent("player_0", Role.WEREWOLF)
        agent.set_known_info("wolf_teammate", "player_1")
        assert agent.known_info["wolf_teammate"] == "player_1"

    def test_update_belief_from_state(self):
        engine = GameEngine(game_id="test")
        roles = {
            "player_0": Role.VILLAGER,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.WEREWOLF,
        }
        engine.setup(roles=roles)
        agent = HeuristicAgent("player_0", Role.VILLAGER)
        agent.update_belief(engine.state)
        for pid in PLAYER_IDS:
            assert pid in agent.belief.suspicion

    def test_perceive_events_vote(self):
        engine = GameEngine(game_id="test")
        engine.setup()
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        engine.resolve_night()
        engine.start_day()
        while engine.get_current_speaker() is not None:
            engine.advance_speaker()
        engine.submit_vote("player_0", "player_3")
        engine.submit_vote("player_1", "player_3")
        engine.submit_vote("player_2", "player_3")

        agent = HeuristicAgent("player_0", Role.VILLAGER)
        agent.update_belief(engine.state)
        agent.perceive_events(engine.state)

    def test_repr(self):
        agent = HeuristicAgent("player_0", Role.WEREWOLF)
        r = repr(agent)
        assert "HeuristicAgent" in r
        assert "player_0" in r
        assert "werewolf" in r


# ─── 3. HeuristicAgent — Werewolf ───────────────────────────────

class TestHeuristicAgentWerewolf:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_wolf")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        return e

    def test_kill_target_is_non_wolf(self, engine):
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        agent.update_belief(engine.state)
        target = agent.choose_kill_target(engine.state)
        assert target is not None
        assert target != "player_0"
        assert target != "player_1"
        assert engine.state.players[target].role != Role.WEREWOLF

    def test_kill_target_priority(self, engine):
        """击杀优先级：预言家 > 女巫 > 村民"""
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        agent.update_belief(engine.state)
        target = agent.choose_kill_target(engine.state)
        assert target is not None
        target_role = engine.state.players[target].role
        assert target_role == Role.SEER

    def test_kill_with_no_valid_target(self, engine):
        """无合法目标时返回 None"""
        for pid in PLAYER_IDS:
            if pid not in ("player_0", "player_1"):
                engine.state.players[pid].alive = False
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        agent.update_belief(engine.state)
        target = agent.choose_kill_target(engine.state)
        assert target is None

    def test_vote_excludes_teammates(self, engine):
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        engine.resolve_night()
        engine.start_day()
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        agent.update_belief(engine.state)
        target = agent.choose_vote(engine.state)
        assert target != "player_0"
        assert target != "player_1"

    def test_suspect_excludes_self(self, engine):
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        agent.update_belief(engine.state)
        sus = agent.choose_suspect(engine.state)
        if sus is not None:
            assert sus != "player_0"

    def test_speech_not_empty(self, engine):
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        agent.update_belief(engine.state)
        speech = agent.choose_speech(engine.state)
        assert len(speech) > 0

    def test_villager_agent_kill_returns_none(self):
        """非狼人 Agent 调 choose_kill_target 返回 None"""
        agent = HeuristicAgent("player_2", Role.VILLAGER)
        engine = GameEngine()
        engine.setup()
        assert agent.choose_kill_target(engine.state) is None


# ─── 4. HeuristicAgent — Villager ───────────────────────────────

class TestHeuristicAgentVillager:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_vil")
        roles = {
            "player_0": Role.VILLAGER,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.WEREWOLF,
        }
        e.setup(roles=roles)
        e.start_night()
        e.advance_to_seer()
        e.advance_to_witch()
        e.witch_act(use_antidote=False, poison_target=None)
        e.resolve_night()
        e.start_day()
        return e

    def test_vote_not_self(self, engine):
        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        agent.update_belief(engine.state)
        target = agent.choose_vote(engine.state)
        assert target != "player_0"
        assert target in engine.state.get_alive_player_ids()

    def test_suspect_not_self(self, engine):
        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        agent.update_belief(engine.state)
        sus = agent.choose_suspect(engine.state)
        if sus is not None:
            assert sus != "player_0"

    def test_speech_not_empty(self, engine):
        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        agent.update_belief(engine.state)
        speech = agent.choose_speech(engine.state)
        assert len(speech) > 0

    def test_seer_check_returns_none(self, engine):
        """非预言家调用 choose_seer_check 返回 None"""
        agent = HeuristicAgent("player_0", Role.VILLAGER)
        assert agent.choose_seer_check(engine.state) is None


# ─── 5. HeuristicAgent — Seer ───────────────────────────────────

class TestHeuristicAgentSeer:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_seer")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        return e

    def test_seer_check_returns_non_self(self, engine):
        agent = HeuristicAgent("player_2", Role.SEER, seed=42)
        agent.update_belief(engine.state)
        target = agent.choose_seer_check(engine.state)
        assert target is not None
        assert target != "player_2"
        assert target in PLAYER_IDS

    def test_seer_check_no_duplicates(self, engine):
        agent = HeuristicAgent("player_2", Role.SEER, seed=42)
        agent.update_belief(engine.state)

        targets = set()
        for _ in range(5):
            t = agent.choose_seer_check(engine.state)
            if t:
                targets.add(t)
                agent.belief.checked_players[t] = "good"
        assert 1 <= len(targets) <= 5

    def test_vote_prioritizes_confirmed_wolf(self, engine):
        agent = HeuristicAgent("player_2", Role.SEER, seed=42)
        agent.update_belief(engine.state)
        agent.belief.checked_players["player_0"] = "wolf"
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        engine.resolve_night()
        engine.start_day()
        target = agent.choose_vote(engine.state)
        assert target == "player_0"

    def test_speech_may_reveal_result(self, engine):
        agent = HeuristicAgent("player_2", Role.SEER, seed=42)
        agent.update_belief(engine.state)
        agent.belief.checked_players["player_0"] = "wolf"
        speech = agent.choose_speech(engine.state)
        assert len(speech) > 0


# ─── 6. HeuristicAgent — Witch ──────────────────────────────────

class TestHeuristicAgentWitch:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_witch")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        return e

    def test_antidote_self_night1(self, engine):
        engine.start_night()
        engine.wolf_kill("player_3")
        engine.advance_to_seer()
        engine.advance_to_witch()
        agent = HeuristicAgent("player_3", Role.WITCH, seed=42)
        agent.update_belief(engine.state)
        assert agent.choose_antidote(engine.state) is True

    def test_antidote_returns_bool(self, engine):
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        agent = HeuristicAgent("player_3", Role.WITCH, seed=42)
        agent.update_belief(engine.state)
        result = agent.choose_antidote(engine.state)
        assert isinstance(result, bool)

    def test_poison_returns_none_or_player(self, engine):
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        agent = HeuristicAgent("player_3", Role.WITCH, seed=42)
        agent.update_belief(engine.state)
        result = agent.choose_poison_target(engine.state)
        assert result is None or result in PLAYER_IDS

    def test_non_witch_antidote_false(self, engine):
        agent = HeuristicAgent("player_0", Role.WEREWOLF)
        assert agent.choose_antidote(engine.state) is False

    def test_non_witch_poison_none(self, engine):
        agent = HeuristicAgent("player_0", Role.WEREWOLF)
        assert agent.choose_poison_target(engine.state) is None

    def test_vote_not_self(self, engine):
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        engine.resolve_night()
        engine.start_day()
        agent = HeuristicAgent("player_3", Role.WITCH, seed=42)
        agent.update_belief(engine.state)
        target = agent.choose_vote(engine.state)
        assert target != "player_3"
        assert target in engine.state.get_alive_player_ids()

    def test_speech_not_empty(self, engine):
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        engine.resolve_night()
        engine.start_day()
        agent = HeuristicAgent("player_3", Role.WITCH, seed=42)
        agent.update_belief(engine.state)
        speech = agent.choose_speech(engine.state)
        assert len(speech) > 0


# ─── 7. Fallback / Degradation ──────────────────────────────────

class TestFallback:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_fallback")
        roles = {
            "player_0": Role.VILLAGER,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.WEREWOLF,
        }
        e.setup(roles=roles)
        e.start_night()
        e.advance_to_seer()
        e.advance_to_witch()
        e.witch_act(use_antidote=False, poison_target=None)
        e.resolve_night()
        e.start_day()
        return e

    def test_kill_fallback_on_dead_target(self, engine):
        """刀已死亡目标时降级为随机非狼人"""
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        dead_target = "player_4"
        engine.state.players[dead_target].alive = False
        result = agent.validate_kill_target(engine.state, dead_target)
        assert result is None or result != dead_target
        if result is not None:
            assert engine.state.players[result].alive is True

    def test_kill_fallback_on_wolf_target(self, engine):
        """刀狼队友时降级"""
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        result = agent.validate_kill_target(engine.state, "player_1")
        assert result != "player_1"

    def test_kill_fallback_on_none(self, engine):
        agent = HeuristicAgent("player_0", Role.WEREWOLF, seed=42)
        result = agent.validate_kill_target(engine.state, None)
        if result is not None:
            assert engine.state.players[result].role != Role.WEREWOLF

    def test_vote_fallback_on_dead_target(self, engine):
        """投已死亡目标时降级"""
        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        agent.update_belief(engine.state)
        dead_target = "player_4"
        engine.state.players[dead_target].alive = False
        result = agent.validate_vote_target(engine.state, dead_target)
        assert result != dead_target
        assert result in engine.state.get_alive_player_ids()

    def test_vote_fallback_on_self(self, engine):
        """投自己时降级"""
        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        result = agent.validate_vote_target(engine.state, "player_0")
        assert result != "player_0"

    def test_vote_fallback_on_none(self, engine):
        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        result = agent.validate_vote_target(engine.state, None)
        assert result in engine.state.get_alive_player_ids()

    def test_speech_fallback_on_none(self):
        agent = HeuristicAgent("player_0", Role.VILLAGER)
        result = agent.validate_speech(None)
        assert len(result) > 0

    def test_speech_fallback_on_empty(self):
        agent = HeuristicAgent("player_0", Role.VILLAGER)
        result = agent.validate_speech("   ")
        assert len(result) > 0


# ─── 8. Info Boundary (信息泄漏检查) ────────────────────────────

class TestInfoBoundary:
    def test_villager_known_info_no_wolf_teammate(self):
        agent = HeuristicAgent("player_4", Role.VILLAGER)
        assert "wolf_teammate" not in agent.known_info

    def test_villager_known_info_no_seer_results(self):
        agent = HeuristicAgent("player_4", Role.VILLAGER)
        assert "seer_results" not in agent.known_info

    def test_wolf_knows_teammate(self):
        agent = HeuristicAgent("player_0", Role.WEREWOLF)
        agent.set_known_info("wolf_teammate", "player_1")
        assert agent.known_info["wolf_teammate"] == "player_1"

    def test_seer_knows_check_results(self):
        agent = HeuristicAgent("player_2", Role.SEER)
        agent.set_known_info("checked_players", {"player_0": "wolf"})
        assert "checked_players" in agent.known_info


# ─── 9. Full Game with HeuristicAgents ──────────────────────────

class TestFullGameWithAgents:
    def test_complete_game_with_agents(self):
        """6 个 HeuristicAgent 驱动完成一局游戏"""
        import random

        rng = random.Random(42)
        engine = GameEngine(game_id="test_agent_game")
        roles = assign_roles(seed=rng.randint(0, 99999))
        engine.setup(roles=roles)

        agents = {}
        for pid in PLAYER_IDS:
            role = roles[pid]
            agent = HeuristicAgent(pid, role, seed=rng.randint(0, 99999))
            agent.set_known_info("role", role.value)
            agent.set_known_info("faction", ROLE_FACTION[role].value)
            agents[pid] = agent

        for pid, agent in agents.items():
            if agent.role == Role.WEREWOLF:
                teammates = [
                    p for p in PLAYER_IDS
                    if roles[p] == Role.WEREWOLF and p != pid
                ]
                agent.set_known_info("wolf_teammates", teammates)

        engine.start_night()

        max_rounds = 50
        while engine.state.phase != GamePhase.GAME_OVER and max_rounds > 0:
            phase = engine.state.phase

            if phase == GamePhase.NIGHT_WOLF:
                alive_wolves = engine.state.get_alive_wolves()
                if alive_wolves:
                    for wolf in alive_wolves:
                        agent = agents[wolf.player_id]
                        agent.update_belief(engine.state)
                        target = agent.choose_kill_target(engine.state)
                        if target:
                            try:
                                engine.wolf_kill(target, wolf_id=wolf.player_id)
                            except ValueError:
                                pass
                engine.advance_to_seer()

            elif phase == GamePhase.NIGHT_SEER:
                seers = [p for p in engine.state.get_alive_players() if p.role == Role.SEER]
                if seers:
                    seer = seers[0]
                    agent = agents[seer.player_id]
                    agent.update_belief(engine.state)
                    target = agent.choose_seer_check(engine.state)
                    if target:
                        try:
                            engine.seer_check(target)
                            checked = engine.state.seer_check
                            if checked:
                                agent.belief.checked_players[checked["target"]] = checked["faction"]
                                agent.set_known_info("checked_players", dict(agent.belief.checked_players))
                        except ValueError:
                            pass
                engine.advance_to_witch()

            elif phase == GamePhase.NIGHT_WITCH:
                witches = [p for p in engine.state.get_alive_players() if p.role == Role.WITCH]
                if witches:
                    witch = witches[0]
                    agent = agents[witch.player_id]
                    agent.update_belief(engine.state)
                    use_a = agent.choose_antidote(engine.state)
                    poison = agent.choose_poison_target(engine.state)
                    try:
                        engine.witch_act(use_antidote=use_a, poison_target=poison)
                    except ValueError:
                        engine.witch_act(use_antidote=False, poison_target=None)
                else:
                    engine.witch_act(use_antidote=False, poison_target=None)
                engine.resolve_night()
                if engine.state.phase != GamePhase.GAME_OVER:
                    engine.start_day()

            elif phase == GamePhase.DAY_SPEECH:
                while engine.get_current_speaker() is not None:
                    speaker = engine.get_current_speaker()
                    agent = agents[speaker]
                    agent.update_belief(engine.state)
                    speech = agent.choose_speech(engine.state)
                    engine.state.add_event("speech", {
                        "player_id": speaker,
                        "content": speech,
                    })
                    engine.advance_speaker()
                    if engine.state.phase == GamePhase.DAY_VOTE:
                        break

            elif phase == GamePhase.DAY_VOTE:
                alive_ids = engine.state.get_alive_player_ids()
                for voter_id in alive_ids:
                    agent = agents[voter_id]
                    agent.update_belief(engine.state)
                    vote = agent.choose_vote(engine.state)
                    vote = agent.validate_vote_target(engine.state, vote)
                    try:
                        engine.submit_vote(voter_id, vote)
                    except ValueError:
                        fallback = agent._fallback_vote(engine.state)
                        try:
                            engine.submit_vote(voter_id, fallback)
                        except ValueError:
                            pass
                if engine.all_votes_submitted():
                    engine.tally_votes()

            max_rounds -= 1

        assert engine.state.winner is not None
        assert engine.state.winner in ("good", "wolf")
        assert engine.state.phase == GamePhase.GAME_OVER
        assert len(engine.state.events) > 0
        assert len(engine.state.eliminated_players) > 0
        assert engine.state.round >= 1

    def test_agents_deterministic_with_seed(self):
        """相同 seed 产生相同决策"""
        a1 = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        a2 = HeuristicAgent("player_0", Role.VILLAGER, seed=42)

        engine = GameEngine()
        engine.setup()
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        engine.resolve_night()
        engine.start_day()

        v1 = a1.choose_vote(engine.state)
        v2 = a2.choose_vote(engine.state)
        assert v1 == v2

    def test_all_roles_have_agents(self):
        """每种角色都能创建 HeuristicAgent 并做出基本决策"""
        engine = GameEngine()
        engine.setup()
        engine.start_night()
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        engine.resolve_night()
        engine.start_day()

        for role in [Role.WEREWOLF, Role.SEER, Role.WITCH, Role.VILLAGER]:
            agent = HeuristicAgent("player_0", role, seed=42)
            agent.update_belief(engine.state)
            speech = agent.choose_speech(engine.state)
            vote = agent.choose_vote(engine.state)
            assert len(speech) > 0
            assert vote is not None

    def test_game_over_handling(self):
        """游戏结束后 Agent 也能正常响应"""
        engine = GameEngine()
        engine.setup()
        engine.state.phase = GamePhase.GAME_OVER
        engine.state.winner = "good"

        agent = HeuristicAgent("player_0", Role.VILLAGER, seed=42)
        agent.update_belief(engine.state)
        speech = agent.choose_speech(engine.state)
        assert len(speech) > 0
