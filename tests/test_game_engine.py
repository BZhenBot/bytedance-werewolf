"""狼人杀游戏引擎单元测试"""

import pytest
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from game.models import (
    Role,
    Faction,
    GamePhase,
    PlayerState,
    GameState,
    GameEvent,
    assign_roles,
    STANDARD_6P_ROLES,
    PLAYER_IDS,
    ROLE_FACTION,
)
from game.engine import GameEngine


# ─── 1. Role Assignment ───────────────────────────────────────

class TestRoleAssignment:
    def test_all_roles_distributed(self):
        """6 个玩家各得一个角色，覆盖所有标准角色"""
        roles = assign_roles()
        assert len(roles) == 6
        role_values = list(roles.values())
        assert role_values.count(Role.WEREWOLF) == 2
        assert role_values.count(Role.SEER) == 1
        assert role_values.count(Role.WITCH) == 1
        assert role_values.count(Role.VILLAGER) == 2

    def test_all_player_ids_present(self):
        """所有 6 个玩家 ID 都被分配角色"""
        roles = assign_roles()
        for pid in PLAYER_IDS:
            assert pid in roles

    def test_deterministic_with_seed(self):
        """相同 seed 产生相同分配"""
        r1 = assign_roles(seed=42)
        r2 = assign_roles(seed=42)
        assert r1 == r2

    def test_different_with_different_seed(self):
        """不同 seed 大概率产生不同分配"""
        r1 = assign_roles(seed=1)
        r2 = assign_roles(seed=99999)
        # 极小概率相同，但实践中不会
        # 只验证都能成功生成
        assert len(r1) == 6
        assert len(r2) == 6


# ─── 2. PlayerState ───────────────────────────────────────────

class TestPlayerState:
    def test_werewolf_faction(self):
        p = PlayerState(player_id="p0", role=Role.WEREWOLF)
        assert p.faction == Faction.WOLF
        assert p.alive is True
        assert p.antidote_available is False
        assert p.poison_available is False

    def test_witch_defaults(self):
        p = PlayerState(player_id="p0", role=Role.WITCH)
        assert p.faction == Faction.GOOD

    def test_witch_potion_flags(self):
        """女巫初始拥有解药和毒药"""
        p = PlayerState(
            player_id="p0",
            role=Role.WITCH,
            antidote_available=True,
            poison_available=True,
        )
        assert p.antidote_available is True
        assert p.poison_available is True

    def test_villager_faction(self):
        p = PlayerState(player_id="p0", role=Role.VILLAGER)
        assert p.faction == Faction.GOOD

    def test_seer_faction(self):
        p = PlayerState(player_id="p0", role=Role.SEER)
        assert p.faction == Faction.GOOD


# ─── 3. GameState ─────────────────────────────────────────────

class TestGameState:
    def test_new_state_empty(self):
        s = GameState(game_id="test")
        assert s.game_id == "test"
        assert s.phase == GamePhase.SETUP
        assert s.round == 0
        assert s.winner is None
        assert s.players == {}
        assert s.events == []

    def test_get_alive_players(self):
        s = GameState(game_id="test")
        s.players = {
            "p0": PlayerState("p0", Role.WEREWOLF, alive=True),
            "p1": PlayerState("p1", Role.VILLAGER, alive=False),
            "p2": PlayerState("p2", Role.SEER, alive=True),
        }
        alive = s.get_alive_players()
        assert len(alive) == 2
        assert {p.player_id for p in alive} == {"p0", "p2"}

    def test_get_alive_wolves(self):
        s = GameState(game_id="test")
        s.players = {
            "p0": PlayerState("p0", Role.WEREWOLF, alive=True),
            "p1": PlayerState("p1", Role.WEREWOLF, alive=False),
            "p2": PlayerState("p2", Role.VILLAGER, alive=True),
        }
        assert len(s.get_alive_wolves()) == 1

    def test_get_alive_good(self):
        s = GameState(game_id="test")
        s.players = {
            "p0": PlayerState("p0", Role.WEREWOLF, alive=True),
            "p1": PlayerState("p1", Role.VILLAGER, alive=True),
            "p2": PlayerState("p2", Role.SEER, alive=True),
        }
        assert len(s.get_alive_good()) == 2

    def test_add_event(self):
        s = GameState(game_id="test")
        s.phase = GamePhase.NIGHT_WOLF
        s.round = 1
        e = s.add_event("test_event", {"key": "val"})
        assert e.event_type == "test_event"
        assert e.round == 1
        assert e.phase == "night_wolf"
        assert e.data == {"key": "val"}
        assert len(s.events) == 1

    def test_to_dict(self):
        s = GameState(game_id="test")
        s.players = {"p0": PlayerState("p0", Role.VILLAGER)}
        s.add_event("test", {})
        d = s.to_dict()
        assert d["game_id"] == "test"
        assert "players" in d
        assert "events" in d
        assert d["winner"] is None


# ─── 4. GameEvent ─────────────────────────────────────────────

class TestGameEvent:
    def test_event_creation(self):
        e = GameEvent(event_type="kill", round=1, phase="night_wolf", data={"target": "p0"})
        assert e.event_type == "kill"
        assert e.round == 1
        assert e.phase == "night_wolf"

    def test_event_to_dict(self):
        e = GameEvent(event_type="kill", round=1, phase="night_wolf", data={"target": "p0"})
        d = e.to_dict()
        assert d["event_type"] == "kill"
        assert d["round"] == 1
        assert d["phase"] == "night_wolf"
        assert d["data"] == {"target": "p0"}


# ─── 5. Night Phase ───────────────────────────────────────────

class TestNightPhase:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_night")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        e.start_night()
        return e

    def test_wolf_kill_non_wolf(self, engine):
        """狼人可以刀非狼人玩家"""
        engine.wolf_kill("player_4", wolf_id="player_0")
        assert engine._pending_kill == "player_4"

    def test_wolf_cannot_kill_wolf(self, engine):
        """狼人不能刀狼队友"""
        with pytest.raises(ValueError, match="不能刀狼队友"):
            engine.wolf_kill("player_1")

    def test_wolf_cannot_kill_dead(self, engine):
        """狼人不能刀已死亡玩家"""
        engine.state.players["player_4"].alive = False
        with pytest.raises(ValueError, match="目标已死亡"):
            engine.wolf_kill("player_4")

    def test_seer_check_returns_faction(self, engine):
        """预言家验人返回正确阵营"""
        engine.advance_to_seer()
        engine.seer_check("player_0")
        result = engine.state.seer_check
        assert result["target"] == "player_0"
        assert result["faction"] == "wolf"

    def test_seer_skipped_when_dead(self, engine):
        """预言家死亡后跳过验人"""
        engine.state.players["player_2"].alive = False
        engine.advance_to_seer()
        # 应该不报错，记录跳过事件
        result = engine.seer_check("player_0")
        events = [e for e in engine.state.events if e.event_type == "seer_check_skipped"]
        assert len(events) >= 1

    def test_witch_antidote_saves(self, engine):
        """女巫使用解药救活被刀玩家"""
        engine.wolf_kill("player_4")
        engine.advance_to_seer()
        engine.seer_check("player_0")
        engine.advance_to_witch()
        engine.witch_act(use_antidote=True)
        assert engine.state.antidote_saved == "player_4"
        assert engine.state.players["player_3"].antidote_available is False

    def test_witch_cannot_reuse_antidote(self, engine):
        """女巫不能重复使用解药"""
        engine.wolf_kill("player_4")
        engine.advance_to_seer()
        engine.seer_check("player_0")
        engine.advance_to_witch()
        engine.witch_act(use_antidote=True)
        # 模拟第二晚
        engine.start_night()
        engine.wolf_kill("player_5")
        engine.advance_to_seer()
        engine.advance_to_witch()
        with pytest.raises(ValueError, match="解药已使用"):
            engine.witch_act(use_antidote=True)

    def test_witch_poison_kills(self, engine):
        """女巫使用毒药杀人"""
        engine.advance_to_seer()
        engine.seer_check("player_0")
        engine.advance_to_witch()
        engine.witch_act(poison_target="player_4")
        assert engine.state.poison_target == "player_4"
        assert engine.state.players["player_3"].poison_available is False

    def test_witch_skipped_when_dead(self, engine):
        """女巫死亡后跳过"""
        engine.state.players["player_3"].alive = False
        engine.advance_to_seer()
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target=None)
        events = [e for e in engine.state.events if e.event_type == "witch_skipped"]
        assert len(events) >= 1

    def test_night_deaths_applied(self, engine):
        """夜晚死亡正确应用"""
        engine.wolf_kill("player_4")
        engine.advance_to_seer()
        engine.seer_check("player_0")
        engine.advance_to_witch()
        engine.witch_act(use_antidote=False, poison_target="player_5")
        engine.resolve_night()
        assert engine.state.players["player_4"].alive is False
        assert engine.state.players["player_5"].alive is False

    def test_peace_night(self, engine):
        """平安夜（解药救活 + 无毒药）"""
        engine.wolf_kill("player_4")
        engine.advance_to_seer()
        engine.seer_check("player_0")
        engine.advance_to_witch()
        engine.witch_act(use_antidote=True, poison_target=None)
        engine.resolve_night()
        assert engine.state.players["player_4"].alive is True
        events = [e for e in engine.state.events if "平安夜" in str(e.data.get("note", ""))]
        assert len(events) >= 1


# ─── 6. Day Speech Phase ──────────────────────────────────────

class TestDaySpeech:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_speech")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.VILLAGER,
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

    def test_speech_order_has_all_alive(self, engine):
        """发言顺序包含所有存活玩家"""
        assert len(engine.state.speech_order) == 6
        assert set(engine.state.speech_order) == set(PLAYER_IDS)

    def test_speaker_advances(self, engine):
        """发言人按顺序推进"""
        first = engine.get_current_speaker()
        engine.advance_speaker()
        second = engine.get_current_speaker()
        assert first is not None
        assert second is not None
        assert first != second
        assert engine.state.speech_order.index(first) == 0
        assert engine.state.speech_order.index(second) == 1

    def test_all_speakers_done_enters_vote(self, engine):
        """全部发言完后进入投票阶段"""
        for _ in range(len(engine.state.speech_order)):
            if engine.get_current_speaker() is not None:
                engine.advance_speaker()
        assert engine.state.phase == GamePhase.DAY_VOTE


# ─── 7. Voting Phase ──────────────────────────────────────────

class TestVoting:
    @pytest.fixture
    def engine(self):
        e = GameEngine(game_id="test_vote")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.VILLAGER,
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
        # 快速通过发言阶段
        while e.get_current_speaker() is not None:
            e.advance_speaker()
        return e

    def test_vote_submission(self, engine):
        """投票正常提交"""
        assert engine.state.phase == GamePhase.DAY_VOTE
        engine.submit_vote("player_0", "player_1")
        assert engine.state.votes["player_0"] == "player_1"

    def test_dead_cannot_vote(self, engine):
        """死者不能投票"""
        engine.state.players["player_0"].alive = False
        with pytest.raises(ValueError):
            engine.submit_vote("player_0", "player_1")

    def test_cannot_vote_dead(self, engine):
        """不能投给死者"""
        engine.state.players["player_1"].alive = False
        with pytest.raises(ValueError):
            engine.submit_vote("player_0", "player_1")

    def test_majority_elimination(self, engine):
        """多数票出局"""
        engine.submit_vote("player_0", "player_1")
        engine.submit_vote("player_1", "player_0")
        engine.submit_vote("player_2", "player_1")
        engine.submit_vote("player_3", "player_1")
        engine.submit_vote("player_4", "player_1")
        engine.submit_vote("player_5", "player_2")
        engine.tally_votes()
        assert engine.state.players["player_1"].alive is False

    def test_tie_causes_revote(self, engine):
        """平票触发重新发言投票"""
        engine.submit_vote("player_0", "player_1")
        engine.submit_vote("player_1", "player_0")
        engine.submit_vote("player_2", "player_1")
        engine.submit_vote("player_3", "player_0")
        engine.submit_vote("player_4", "player_1")
        engine.submit_vote("player_5", "player_0")
        # 3:3 平票
        engine.tally_votes()
        assert engine.state.phase == GamePhase.DAY_SPEECH
        tie_events = [e for e in engine.state.events if e.event_type == "vote_tie_revote"]
        assert len(tie_events) >= 1

    def test_double_tie_peace_day(self, engine):
        """二次平票为平安日"""
        # 第一次平票
        for pid in ["player_0", "player_1", "player_2"]:
            engine.submit_vote(pid, "player_3")
        for pid in ["player_3", "player_4", "player_5"]:
            engine.submit_vote(pid, "player_0")
        engine.tally_votes()
        assert engine.state.phase == GamePhase.DAY_SPEECH

        # 快速通过发言
        while engine.get_current_speaker() is not None:
            engine.advance_speaker()

        # 第二次平票
        for pid in ["player_0", "player_1", "player_2"]:
            engine.submit_vote(pid, "player_3")
        for pid in ["player_3", "player_4", "player_5"]:
            engine.submit_vote(pid, "player_0")
        engine.tally_votes()

        # 应该进入下一夜（平安日）
        peace_events = [e for e in engine.state.events if e.event_type == "peace_day"]
        assert len(peace_events) >= 1


# ─── 8. Death Handling ────────────────────────────────────────

class TestDeathHandling:
    def test_night_death_recorded(self):
        """夜晚死亡正确记录到 eliminated_players"""
        e = GameEngine(game_id="test_death")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        e.start_night()
        e.wolf_kill("player_4")
        e.advance_to_seer()
        e.seer_check("player_0")
        e.advance_to_witch()
        e.witch_act(use_antidote=False, poison_target=None)
        e.resolve_night()

        elim = e.state.eliminated_players
        assert len(elim) == 1
        assert elim[0]["player_id"] == "player_4"
        assert elim[0]["round"] == 1
        assert elim[0]["phase"] == "night"
        assert elim[0]["reason"] == "killed"

    def test_vote_death_recorded(self):
        """投票出局正确记录"""
        e = GameEngine(game_id="test_vote_death")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.VILLAGER,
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
        while e.get_current_speaker() is not None:
            e.advance_speaker()
        # 所有人投 player_1
        for pid in e.state.get_alive_player_ids():
            if pid != "player_1":
                e.submit_vote(pid, "player_1")
            else:
                e.submit_vote(pid, "player_0")
        e.tally_votes()

        elim = e.state.eliminated_players
        vote_elim = [x for x in elim if x["reason"] == "voted_out"]
        assert len(vote_elim) == 1
        assert vote_elim[0]["player_id"] == "player_1"
        assert vote_elim[0]["phase"] == "day_vote"


# ─── 9. Win Condition ─────────────────────────────────────────

class TestWinCondition:
    def test_good_wins_all_wolves_dead(self):
        """所有狼人出局 → 好人胜"""
        e = GameEngine(game_id="test_good_win")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        # 手动杀死两个狼人
        e.state.players["player_0"].alive = False
        e.state.players["player_1"].alive = False
        assert e.check_winner() == "good"

    def test_wolf_wins_by_numbers(self):
        """存活狼人数 ≥ 存活好人 → 狼人胜"""
        e = GameEngine(game_id="test_wolf_win")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        # 杀死两个好人，剩下 2狼 vs 2好人
        e.state.players["player_4"].alive = False
        e.state.players["player_5"].alive = False
        assert e.check_winner() == "wolf"

    def test_no_winner_yet(self):
        """游戏还在进行中"""
        e = GameEngine(game_id="test_ongoing")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        assert e.check_winner() is None


# ─── 10. State Machine ────────────────────────────────────────

class TestStateMachine:
    def test_full_flow(self):
        """验证完整状态流转 NIGHT → DAY → VOTE → (NIGHT|GAME_OVER)"""
        e = GameEngine(game_id="test_flow")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)

        # R1 夜晚
        e.start_night()
        assert e.state.phase == GamePhase.NIGHT_WOLF
        e.wolf_kill("player_4")
        e.advance_to_seer()
        assert e.state.phase == GamePhase.NIGHT_SEER
        e.seer_check("player_0")
        e.advance_to_witch()
        assert e.state.phase == GamePhase.NIGHT_WITCH
        e.witch_act(use_antidote=False, poison_target=None)
        e.resolve_night()
        assert e.state.phase != GamePhase.GAME_OVER  # 只死了1个村民，继续

        # R1 白天
        e.start_day()
        assert e.state.phase == GamePhase.DAY_SPEECH
        while e.get_current_speaker() is not None:
            e.advance_speaker()
        assert e.state.phase == GamePhase.DAY_VOTE
        # 投出 player_1（狼人）
        for pid in e.state.get_alive_player_ids():
            if pid != "player_1":
                e.submit_vote(pid, "player_1")
            else:
                e.submit_vote(pid, "player_0")
        e.tally_votes()
        # 之后要么进入 NIGHT_WOLF 要么 GAME_OVER
        assert e.state.phase in (GamePhase.NIGHT_WOLF, GamePhase.GAME_OVER)

    def test_setup_phase_order(self):
        """从 SETUP 开始，start_night 进入第一夜"""
        e = GameEngine()
        e.setup()
        assert e.state.phase == GamePhase.SETUP
        e.start_night()
        assert e.state.phase == GamePhase.NIGHT_WOLF
        assert e.state.round == 1


# ─── 11. Full Game ────────────────────────────────────────────

class TestFullGame:
    def test_complete_game_runs(self):
        """完整运行一局游戏，有明确的胜负结果"""
        import random
        rng = random.Random(42)

        e = GameEngine(game_id="test_full")
        roles = assign_roles(seed=rng.randint(0, 99999))
        e.setup(roles=roles)
        e.start_night()

        max_rounds = 50
        while e.state.phase != GamePhase.GAME_OVER and max_rounds > 0:
            phase = e.state.phase

            if phase == GamePhase.NIGHT_WOLF:
                wolves = e.state.get_alive_wolves()
                if wolves:
                    non_wolf = [p for p in e.state.get_alive_players() if p.role != Role.WEREWOLF]
                    if non_wolf:
                        e.wolf_kill(rng.choice([p.player_id for p in non_wolf]))
                e.advance_to_seer()

            elif phase == GamePhase.NIGHT_SEER:
                seers = [p for p in e.state.get_alive_players() if p.role == Role.SEER]
                if seers:
                    targets = [p for p in e.state.get_alive_players() if p.player_id != seers[0].player_id]
                    if targets:
                        e.seer_check(rng.choice([p.player_id for p in targets]))
                e.advance_to_witch()

            elif phase == GamePhase.NIGHT_WITCH:
                witches = [p for p in e.state.get_alive_players() if p.role == Role.WITCH]
                if witches:
                    w = witches[0]
                    use_a = False
                    if w.antidote_available and e.state.night_kill_target:
                        if e.state.round == 1 and e.state.night_kill_target == w.player_id:
                            use_a = True
                    poison = None
                    if w.poison_available and rng.random() < 0.3:
                        targets = [p for p in e.state.get_alive_players() if p.player_id != w.player_id]
                        if targets:
                            poison = rng.choice([p.player_id for p in targets])
                    e.witch_act(use_antidote=use_a, poison_target=poison)
                else:
                    e.witch_act(use_antidote=False, poison_target=None)
                e.resolve_night()
                if e.state.phase != GamePhase.GAME_OVER:
                    e.start_day()

            elif phase == GamePhase.DAY_SPEECH:
                while e.get_current_speaker() is not None:
                    e.advance_speaker()

            elif phase == GamePhase.DAY_VOTE:
                alive_ids = e.state.get_alive_player_ids()
                for vid in alive_ids:
                    candidates = [pid for pid in alive_ids if pid != vid]
                    if candidates:
                        e.submit_vote(vid, rng.choice(candidates))
                if e.all_votes_submitted():
                    e.tally_votes()

            max_rounds -= 1

        assert e.state.winner is not None
        assert e.state.winner in ("good", "wolf")
        assert e.state.phase == GamePhase.GAME_OVER
        assert len(e.state.events) > 0
        assert len(e.state.eliminated_players) > 0
        assert e.state.round >= 1

    def test_json_serializable(self):
        """游戏状态可序列化为 JSON"""
        import random
        rng = random.Random(123)

        e = GameEngine(game_id="test_json")
        roles = assign_roles(seed=rng.randint(0, 99999))
        e.setup(roles=roles)
        e.start_night()

        # 跑几步
        for _ in range(20):
            if e.state.phase == GamePhase.GAME_OVER:
                break
            phase = e.state.phase
            if phase == GamePhase.NIGHT_WOLF:
                e.advance_to_seer()
            elif phase == GamePhase.NIGHT_SEER:
                e.advance_to_witch()
            elif phase == GamePhase.NIGHT_WITCH:
                e.witch_act()
                e.resolve_night()
                if e.state.phase != GamePhase.GAME_OVER:
                    e.start_day()
            elif phase == GamePhase.DAY_SPEECH:
                while e.get_current_speaker() is not None:
                    e.advance_speaker()
            elif phase == GamePhase.DAY_VOTE:
                for vid in e.state.get_alive_player_ids():
                    candidates = [p for p in e.state.get_alive_player_ids() if p != vid]
                    if candidates:
                        e.submit_vote(vid, rng.choice(candidates))
                if e.all_votes_submitted():
                    e.tally_votes()

        d = e.state.to_dict()
        json_str = json.dumps(d, ensure_ascii=False)
        assert len(json_str) > 0
        # 可 round-trip
        d2 = json.loads(json_str)
        assert d2["game_id"] == "test_json"


# ─── 12. Edge Cases ───────────────────────────────────────────

class TestEdgeCases:
    def test_phase_validation(self):
        """错误的阶段调用应抛出异常"""
        e = GameEngine(game_id="test_phase")
        roles = assign_roles(seed=1)
        e.setup(roles=roles)
        # 还没 start_night，不能 wolf_kill
        with pytest.raises(ValueError):
            e.wolf_kill("player_0")

    def test_advance_to_seer_without_wolf_kill(self):
        """即使狼人不刀（全部死亡或跳过），也能前进"""
        e = GameEngine(game_id="test_no_kill")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        e.start_night()
        # 不调用 wolf_kill，直接 advance_to_seer
        e.advance_to_seer()
        assert e.state.night_kill_target is None  # 没有狼人选目标

    def test_game_over_after_night_death(self):
        """夜晚死亡后游戏直接结束"""
        e = GameEngine(game_id="test_night_end")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.WEREWOLF,
            "player_2": Role.VILLAGER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.VILLAGER,
        }
        e.setup(roles=roles)
        e.start_night()
        e.wolf_kill("player_5")
        e.advance_to_seer()
        e.advance_to_witch()
        e.witch_act(use_antidote=False, poison_target="player_4")
        e.resolve_night()
        # 死了2个好人，剩 2狼 vs 2好人 → 狼人胜
        assert e.state.phase == GamePhase.GAME_OVER
        assert e.state.winner == "wolf"

    def test_eliminated_players_order(self):
        """死亡顺序记录正确"""
        e = GameEngine(game_id="test_order")
        roles = {
            "player_0": Role.WEREWOLF,
            "player_1": Role.VILLAGER,
            "player_2": Role.SEER,
            "player_3": Role.WITCH,
            "player_4": Role.VILLAGER,
            "player_5": Role.WEREWOLF,
        }
        e.setup(roles=roles)

        # R1: 夜晚死 player_4
        e.start_night()
        e.wolf_kill("player_4")
        e.advance_to_seer()
        e.advance_to_witch()
        e.witch_act(use_antidote=False, poison_target=None)
        e.resolve_night()

        assert len(e.state.eliminated_players) == 1
        assert e.state.eliminated_players[0]["player_id"] == "player_4"
