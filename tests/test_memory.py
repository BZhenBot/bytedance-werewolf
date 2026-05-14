"""记忆系统完整测试"""

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from memory.models import (
    PlayerProfile,
    RoleStats,
    GameSummary,
    PatternEntry,
    SelfReflection,
)
from memory.store import MemoryStore


# ─── fixtures ────────────────────────────────────────────────────


@pytest.fixture
def sample_game() -> dict:
    """返回确定性的测试样本（不使用真实文件，避免随机角色导致测试不稳定）"""
    return {
        "game_id": "game_001",
        "winner": "wolf",
        "round": 2,
        "players": {
            "player_0": {"player_id": "player_0", "role": "villager", "alive": True},
            "player_1": {"player_id": "player_1", "role": "villager", "alive": False},
            "player_2": {"player_id": "player_2", "role": "seer", "alive": False},
            "player_3": {"player_id": "player_3", "role": "werewolf", "alive": False},
            "player_4": {"player_id": "player_4", "role": "witch", "alive": False},
            "player_5": {"player_id": "player_5", "role": "werewolf", "alive": True},
        },
        "vote_history": [
            {
                "round": 1,
                "votes": {
                    "player_0": "player_5",
                    "player_1": "player_0",
                    "player_4": "player_1",
                    "player_5": "player_4",
                },
                "tally": {"player_0": 1, "player_1": 2, "player_4": 1},
                "tie": False,
            }
        ],
        "eliminated_players": [
            {"player_id": "player_2", "role": "seer", "round": 1, "phase": "night", "reason": "killed"},
            {"player_id": "player_3", "role": "werewolf", "round": 1, "phase": "night", "reason": "poisoned"},
            {"player_id": "player_1", "role": "villager", "round": 1, "phase": "day_vote", "reason": "voted_out"},
            {"player_id": "player_4", "role": "witch", "round": 1, "phase": "night", "reason": "killed"},
        ],
    }


@pytest.fixture
def temp_store():
    """使用临时目录的 MemoryStore"""
    with tempfile.TemporaryDirectory() as tmpdir:
        store = MemoryStore(output_dir=tmpdir)
        yield store


# ─── 1. Models ───────────────────────────────────────────────────


class TestRoleStats:
    def test_defaults(self):
        s = RoleStats()
        assert s.games == 0
        assert s.wins == 0
        assert s.win_rate == 0.0
        assert s.avg_survived_rounds == 0.0
        assert s.vote_accuracy == 0.0

    def test_win_rate(self):
        s = RoleStats(games=10, wins=6)
        assert s.win_rate == 0.6

    def test_avg_survived_rounds(self):
        s = RoleStats(games=3, survived_rounds_total=9)
        assert s.avg_survived_rounds == 3.0

    def test_vote_accuracy(self):
        s = RoleStats(votes_correct=7, votes_incorrect=3)
        assert s.vote_accuracy == 0.7

    def test_to_dict_and_from_dict(self):
        s = RoleStats(games=5, wins=3, survived_rounds_total=12, votes_correct=4, votes_incorrect=2)
        d = s.to_dict()
        assert d["games"] == 5
        assert d["wins"] == 3
        assert d["win_rate"] == 0.6
        assert d["vote_accuracy"] == pytest.approx(0.6667, abs=1e-4)

        s2 = RoleStats.from_dict(d)
        assert s2.games == 5
        assert s2.wins == 3
        assert s2.survived_rounds_total == 12
        assert s2.votes_correct == 4
        assert s2.votes_incorrect == 2

    def test_empty_from_dict(self):
        s = RoleStats.from_dict({})
        assert s.games == 0
        assert s.win_rate == 0.0


class TestGameSummary:
    def test_create_and_serialize(self):
        gs = GameSummary(
            game_id="game_001",
            role="werewolf",
            won=True,
            survived_rounds=3,
            eliminated_by="survived",
        )
        d = gs.to_dict()
        assert d["game_id"] == "game_001"
        assert d["role"] == "werewolf"
        assert d["won"] is True
        assert d["eliminated_by"] == "survived"

    def test_from_dict(self):
        d = {"game_id": "game_002", "role": "seer", "won": False, "survived_rounds": 2, "eliminated_by": "killed"}
        gs = GameSummary.from_dict(d)
        assert gs.game_id == "game_002"
        assert gs.eliminated_by == "killed"


class TestPlayerProfile:
    def test_default_profile(self):
        p = PlayerProfile(agent_id="player_0")
        assert p.agent_id == "player_0"
        assert p.total_games == 0
        assert p.games_won == 0
        assert p.overall_win_rate == 0.0
        assert p.as_werewolf.games == 0
        assert p.as_good.games == 0

    def test_get_role_stats(self):
        p = PlayerProfile(agent_id="player_0")
        assert p.get_role_stats("werewolf") is p.as_werewolf
        assert p.get_role_stats("seer") is p.as_seer
        assert p.get_role_stats("unknown") is not None  # falls back to empty RoleStats

    def test_to_dict_and_from_dict(self):
        p = PlayerProfile(agent_id="player_0", total_games=5, games_won=3)
        p.as_werewolf = RoleStats(games=2, wins=1)
        p.recent_games.append(GameSummary("game_001", "werewolf", True, 3, "survived"))
        p.behavioral_patterns = ["喜欢首夜刀预言家"]

        d = p.to_dict()
        assert d["agent_id"] == "player_0"
        assert d["total_games"] == 5
        assert d["overall_win_rate"] == 0.6
        assert d["as_werewolf"]["games"] == 2
        assert len(d["recent_games"]) == 1
        assert d["behavioral_patterns"] == ["喜欢首夜刀预言家"]

        p2 = PlayerProfile.from_dict(d)
        assert p2.agent_id == "player_0"
        assert p2.total_games == 5
        assert p2.games_won == 3
        assert p2.as_werewolf.games == 2
        assert len(p2.recent_games) == 1


class TestPatternEntry:
    def test_create_and_serialize(self):
        pe = PatternEntry(
            pattern="首夜击杀预言家",
            category="killing",
            evidence_games=["game_001", "game_002"],
            confidence=0.8,
        )
        d = pe.to_dict()
        assert d["pattern"] == "首夜击杀预言家"
        assert d["category"] == "killing"
        assert len(d["evidence_games"]) == 2

    def test_from_dict(self):
        d = {"pattern": "test", "category": "voting", "evidence_games": [], "confidence": 1.0}
        pe = PatternEntry.from_dict(d)
        assert pe.pattern == "test"
        assert pe.confidence == 1.0


class TestSelfReflection:
    def test_create_and_serialize(self):
        sr = SelfReflection(
            agent_id="player_0",
            game_id="game_001",
            role="werewolf",
            won=True,
            reflection="测试反思内容",
        )
        d = sr.to_dict()
        assert d["agent_id"] == "player_0"
        assert d["game_id"] == "game_001"
        assert d["role"] == "werewolf"
        assert d["reflection"] == "测试反思内容"
        assert "timestamp" in d

    def test_from_dict(self):
        d = {
            "agent_id": "player_1",
            "game_id": "game_002",
            "role": "villager",
            "won": False,
            "reflection": "反思",
            "timestamp": "2026-01-01T00:00:00",
        }
        sr = SelfReflection.from_dict(d)
        assert sr.agent_id == "player_1"
        assert sr.timestamp == "2026-01-01T00:00:00"


# ─── 2. MemoryStore ──────────────────────────────────────────────


class TestMemoryStoreInit:
    def test_creates_output_dir(self, temp_store):
        assert temp_store.output_dir.exists()
        assert temp_store.profiles == {}
        assert temp_store.patterns == []
        assert temp_store.reflections == []

    def test_get_nonexistent_profile(self, temp_store):
        assert temp_store.get_profile("player_X") is None

    def test_get_all_profiles_empty(self, temp_store):
        assert temp_store.get_all_profiles() == {}


class TestMemoryStoreUpdateAfterGame:
    def test_updates_profiles_from_sample(self, temp_store, sample_game):
        temp_store.update_after_game(sample_game)

        # 所有 6 个玩家都应创建 profile
        assert len(temp_store.profiles) == 6
        for pid in ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]:
            assert pid in temp_store.profiles

    def test_profile_has_correct_counts(self, temp_store, sample_game):
        temp_store.update_after_game(sample_game)

        # player_0: villager, survived → good faction, wolf won → loss
        p0 = temp_store.get_profile("player_0")
        assert p0 is not None
        assert p0.total_games == 1
        assert p0.games_won == 0  # wolf won
        assert p0.as_villager.games == 1
        assert p0.as_villager.wins == 0
        assert p0.as_good.games == 1

        # player_5: werewolf, survived → wolf faction, wolf won → win
        p5 = temp_store.get_profile("player_5")
        assert p5 is not None
        assert p5.total_games == 1
        assert p5.games_won == 1
        assert p5.as_werewolf.games == 1
        assert p5.as_werewolf.wins == 1

    def test_game_summary_added(self, temp_store, sample_game):
        temp_store.update_after_game(sample_game)

        p0 = temp_store.get_profile("player_0")
        assert len(p0.recent_games) == 1
        assert p0.recent_games[0].game_id == sample_game["game_id"]
        assert p0.recent_games[0].role == "villager"

    def test_reflections_generated(self, temp_store, sample_game):
        temp_store.update_after_game(sample_game)

        # 每个玩家都应有一份反思
        assert len(temp_store.reflections) == 6
        agent_ids = {r.agent_id for r in temp_store.reflections}
        assert agent_ids == {"player_0", "player_1", "player_2", "player_3", "player_4", "player_5"}

        # 狼人获胜的反思
        p5_reflection = next(r for r in temp_store.reflections if r.agent_id == "player_5")
        assert p5_reflection.won is True
        assert "胜利" in p5_reflection.reflection

    def test_patterns_extracted(self, temp_store, sample_game):
        temp_store.update_after_game(sample_game)
        # 至少提取了某个模式（取决于具体数据）
        assert isinstance(temp_store.patterns, list)

    def test_save_creates_all_files(self, temp_store, sample_game):
        temp_store.update_after_game(sample_game)

        assert (temp_store.output_dir / "player_profiles.json").exists()
        assert (temp_store.output_dir / "pattern_memory.json").exists()
        assert (temp_store.output_dir / "agent_self_reflections.json").exists()


class TestAsWerewolfVsAsGood:
    """验证 as_werewolf 和 as_good 行为统计分离"""

    def test_good_role_only_counts_as_good(self, temp_store):
        """好人角色只计入 as_good，不计入 as_werewolf"""
        game = {
            "game_id": "test_good",
            "winner": "good",
            "round": 3,
            "players": {
                "player_0": {"player_id": "player_0", "role": "villager", "alive": True},
            },
            "vote_history": [],
            "eliminated_players": [],
        }
        temp_store.update_after_game(game)

        p = temp_store.get_profile("player_0")
        assert p.as_villager.games == 1
        assert p.as_villager.wins == 1
        assert p.as_werewolf.games == 0
        assert p.as_good.games == 1
        assert p.as_good.wins == 1

    def test_werewolf_role_not_counts_as_good(self, temp_store):
        """狼人角色不计入 as_good"""
        game = {
            "game_id": "test_wolf",
            "winner": "wolf",
            "round": 2,
            "players": {
                "player_0": {"player_id": "player_0", "role": "werewolf", "alive": True},
            },
            "vote_history": [],
            "eliminated_players": [],
        }
        temp_store.update_after_game(game)

        p = temp_store.get_profile("player_0")
        assert p.as_werewolf.games == 1
        assert p.as_werewolf.wins == 1
        assert p.as_good.games == 0

    def test_multi_role_multi_game(self, temp_store):
        """同一玩家不同角色多局后统计分离正确"""
        games = [
            {
                "game_id": "game_w1",
                "winner": "wolf",
                "round": 3,
                "players": {"player_0": {"player_id": "player_0", "role": "werewolf", "alive": True}},
                "vote_history": [],
                "eliminated_players": [],
            },
            {
                "game_id": "game_g1",
                "winner": "good",
                "round": 4,
                "players": {"player_0": {"player_id": "player_0", "role": "seer", "alive": True}},
                "vote_history": [],
                "eliminated_players": [],
            },
            {
                "game_id": "game_w2",
                "winner": "good",
                "round": 2,
                "players": {"player_0": {"player_id": "player_0", "role": "werewolf", "alive": False}},
                "vote_history": [],
                "eliminated_players": [
                    {"player_id": "player_0", "role": "werewolf", "round": 2, "phase": "day_vote", "reason": "voted_out"}
                ],
            },
        ]
        for g in games:
            temp_store.update_after_game(g)

        p = temp_store.get_profile("player_0")
        assert p.total_games == 3
        assert p.games_won == 2  # game_w1 (wolf win) + game_g1 (good win)

        # Wolf stats: 2 games, 1 win (game_w1)
        assert p.as_werewolf.games == 2
        assert p.as_werewolf.wins == 1
        assert p.as_werewolf.survived_rounds_total == 3 + 2  # 3 + 2

        # Seer stats: 1 game, 1 win
        assert p.as_seer.games == 1
        assert p.as_seer.wins == 1
        assert p.as_seer.survived_rounds_total == 4

        # Good stats: only seer game
        assert p.as_good.games == 1
        assert p.as_good.wins == 1
        assert p.as_good.survived_rounds_total == 4

        # Villager: no games
        assert p.as_villager.games == 0
        assert p.as_witch.games == 0


class TestVoteAnalysis:
    def test_good_votes_for_eliminated_wolf_is_correct(self, temp_store):
        """好人投票给被放逐的狼人 → 正确投票"""
        game = {
            "game_id": "test_vote_good",
            "winner": "good",
            "round": 2,
            "players": {
                "player_0": {"player_id": "player_0", "role": "villager", "alive": True},
                "player_1": {"player_id": "player_1", "role": "werewolf", "alive": False},
                "player_2": {"player_id": "player_2", "role": "villager", "alive": True},
            },
            "vote_history": [
                {
                    "round": 1,
                    "votes": {"player_0": "player_1", "player_2": "player_1"},
                    "tally": {"player_1": 2},
                    "tie": False,
                }
            ],
            "eliminated_players": [
                {"player_id": "player_1", "role": "werewolf", "round": 1, "phase": "day_vote", "reason": "voted_out"}
            ],
        }
        temp_store.update_after_game(game)

        p0 = temp_store.get_profile("player_0")
        assert p0.as_villager.votes_correct == 1
        assert p0.as_villager.votes_incorrect == 0
        assert p0.as_good.votes_correct == 1

    def test_good_votes_for_eliminated_good_is_incorrect(self, temp_store):
        """好人投票给被放逐的好人 → 错误投票"""
        game = {
            "game_id": "test_vote_bad",
            "winner": "wolf",
            "round": 2,
            "players": {
                "player_0": {"player_id": "player_0", "role": "villager", "alive": True},
                "player_1": {"player_id": "player_1", "role": "villager", "alive": False},
                "player_2": {"player_id": "player_2", "role": "werewolf", "alive": True},
            },
            "vote_history": [
                {
                    "round": 1,
                    "votes": {"player_0": "player_1", "player_2": "player_1"},
                    "tally": {"player_1": 2},
                    "tie": False,
                }
            ],
            "eliminated_players": [
                {"player_id": "player_1", "role": "villager", "round": 1, "phase": "day_vote", "reason": "voted_out"}
            ],
        }
        temp_store.update_after_game(game)

        p0 = temp_store.get_profile("player_0")
        assert p0.as_villager.votes_correct == 0
        assert p0.as_villager.votes_incorrect == 1
        assert p0.as_good.votes_incorrect == 1

    def test_wolf_votes_for_eliminated_good_is_correct(self, temp_store):
        """狼人投票给被放逐的好人 → 正确投票"""
        game = {
            "game_id": "test_vote_wolf",
            "winner": "wolf",
            "round": 2,
            "players": {
                "player_0": {"player_id": "player_0", "role": "werewolf", "alive": True},
                "player_1": {"player_id": "player_1", "role": "villager", "alive": False},
                "player_2": {"player_id": "player_2", "role": "villager", "alive": True},
            },
            "vote_history": [
                {
                    "round": 1,
                    "votes": {"player_0": "player_1", "player_2": "player_1"},
                    "tally": {"player_1": 2},
                    "tie": False,
                }
            ],
            "eliminated_players": [
                {"player_id": "player_1", "role": "villager", "round": 1, "phase": "day_vote", "reason": "voted_out"}
            ],
        }
        temp_store.update_after_game(game)

        p0 = temp_store.get_profile("player_0")
        assert p0.as_werewolf.votes_correct == 1
        assert p0.as_werewolf.votes_incorrect == 0

    def test_votes_not_counted_in_tie_round(self, temp_store):
        """平票轮次无人被放逐 → 不计算投票正确性"""
        game = {
            "game_id": "test_tie",
            "winner": "good",
            "round": 3,
            "players": {
                "player_0": {"player_id": "player_0", "role": "villager", "alive": True},
                "player_1": {"player_id": "player_1", "role": "werewolf", "alive": True},
            },
            "vote_history": [
                {
                    "round": 1,
                    "votes": {"player_0": "player_1", "player_1": "player_0"},
                    "tally": {"player_0": 1, "player_1": 1},
                    "tie": True,
                }
            ],
            "eliminated_players": [],  # 无人被放逐
        }
        temp_store.update_after_game(game)

        p0 = temp_store.get_profile("player_0")
        assert p0.as_villager.votes_correct == 0
        assert p0.as_villager.votes_incorrect == 0


class TestEliminationTracking:
    def test_survived_player(self, temp_store):
        game = {
            "game_id": "test_survive",
            "winner": "good",
            "round": 3,
            "players": {
                "player_0": {"player_id": "player_0", "role": "villager", "alive": True},
            },
            "vote_history": [],
            "eliminated_players": [],
        }
        temp_store.update_after_game(game)

        p0 = temp_store.get_profile("player_0")
        assert p0.recent_games[0].eliminated_by == "survived"
        assert p0.recent_games[0].survived_rounds == 3

    def test_killed_player(self, temp_store):
        game = {
            "game_id": "test_killed",
            "winner": "wolf",
            "round": 1,
            "players": {
                "player_0": {"player_id": "player_0", "role": "seer", "alive": False},
            },
            "vote_history": [],
            "eliminated_players": [
                {"player_id": "player_0", "role": "seer", "round": 1, "phase": "night", "reason": "killed"}
            ],
        }
        temp_store.update_after_game(game)

        p0 = temp_store.get_profile("player_0")
        assert p0.recent_games[0].eliminated_by == "killed"
        assert p0.recent_games[0].survived_rounds == 1

    def test_voted_out_player(self, temp_store):
        game = {
            "game_id": "test_voted_out",
            "winner": "good",
            "round": 2,
            "players": {
                "player_0": {"player_id": "player_0", "role": "werewolf", "alive": False},
            },
            "vote_history": [],
            "eliminated_players": [
                {"player_id": "player_0", "role": "werewolf", "round": 2, "phase": "day_vote", "reason": "voted_out"}
            ],
        }
        temp_store.update_after_game(game)

        p0 = temp_store.get_profile("player_0")
        assert p0.recent_games[0].eliminated_by == "voted_out"
        assert p0.recent_games[0].survived_rounds == 2


# ─── 3. Save / Load ──────────────────────────────────────────────


class TestSaveLoad:
    def test_round_trip(self, temp_store, sample_game):
        """保存后加载，数据一致"""
        temp_store.update_after_game(sample_game)
        paths = temp_store.save()

        assert "profiles" in paths
        assert "patterns" in paths
        assert "reflections" in paths

        # 从同一个输出目录重新加载
        store2 = MemoryStore.load(output_dir=str(temp_store.output_dir))

        assert len(store2.profiles) == 6
        for pid in temp_store.profiles:
            assert pid in store2.profiles
            original = temp_store.profiles[pid]
            loaded = store2.profiles[pid]
            assert loaded.agent_id == original.agent_id
            assert loaded.total_games == original.total_games
            assert loaded.games_won == original.games_won
            assert loaded.as_werewolf.games == original.as_werewolf.games
            assert loaded.as_good.games == original.as_good.games

        assert len(store2.reflections) == len(temp_store.reflections)

    def test_load_empty(self, temp_store):
        """加载不存在的文件不会报错"""
        store = MemoryStore.load(output_dir=str(temp_store.output_dir))
        assert store.profiles == {}
        assert store.patterns == []
        assert store.reflections == []

    def test_save_profiles_json_structure(self, temp_store, sample_game):
        """验证 player_profiles.json 的 JSON 结构符合预期"""
        temp_store.update_after_game(sample_game)
        temp_store.save()

        profiles_path = temp_store.output_dir / "player_profiles.json"
        with open(profiles_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 应为 6 个玩家
        assert len(data) == 6

        for pid in ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]:
            assert pid in data
            profile = data[pid]
            assert profile["agent_id"] == pid
            assert "total_games" in profile
            assert "games_won" in profile
            assert "overall_win_rate" in profile
            assert "as_werewolf" in profile
            assert "as_seer" in profile
            assert "as_witch" in profile
            assert "as_villager" in profile
            assert "as_good" in profile
            assert "recent_games" in profile
            assert "behavioral_patterns" in profile

            # 子结构校验
            for role_key in ["as_werewolf", "as_seer", "as_witch", "as_villager", "as_good"]:
                rs = profile[role_key]
                assert "games" in rs
                assert "wins" in rs
                assert "win_rate" in rs
                assert "avg_survived_rounds" in rs
                assert "votes_correct" in rs
                assert "votes_incorrect" in rs
                assert "vote_accuracy" in rs

    def test_load_then_update_preserves_history(self, temp_store, sample_game):
        """加载已有记忆后再更新，保留历史数据"""
        # 第一次更新
        temp_store.update_after_game(sample_game)
        temp_store.save()

        # 重新加载
        store2 = MemoryStore.load(output_dir=str(temp_store.output_dir))

        # 再次更新同一局（模拟第 2 局）
        game2 = {
            "game_id": "game_002",
            "winner": "good",
            "round": 4,
            "players": {
                "player_0": {"player_id": "player_0", "role": "werewolf", "alive": False},
            },
            "vote_history": [],
            "eliminated_players": [
                {"player_id": "player_0", "role": "werewolf", "round": 2, "phase": "day_vote", "reason": "voted_out"}
            ],
        }
        store2.update_after_game(game2)

        p0 = store2.get_profile("player_0")
        assert p0.total_games == 2
        assert len(p0.recent_games) == 2
        assert p0.recent_games[0].game_id == "game_001"
        assert p0.recent_games[1].game_id == "game_002"
        assert p0.as_werewolf.games == 1
        assert p0.as_villager.games == 1


# ─── 4. 50-Game Scenario ─────────────────────────────────────────


class TestMultiGameScenario:
    """模拟 50 局运行场景"""

    def _make_game(self, game_id: str, roles: dict[str, str], winner: str, rng_seed: int = 0) -> dict:
        """快速构造一局游戏记录"""
        import random
        rng = random.Random(rng_seed)

        players = {
            pid: {"player_id": pid, "role": role, "alive": True}
            for pid, role in roles.items()
        }

        eliminated = []
        player_ids = list(roles.keys())

        # 随机淘汰若干玩家
        elim_count = rng.randint(1, len(player_ids) - 1)
        elim_pids = rng.sample(player_ids, elim_count)
        for i, pid in enumerate(elim_pids):
            players[pid]["alive"] = False
            eliminated.append({
                "player_id": pid,
                "role": roles[pid],
                "round": rng.randint(1, 3),
                "phase": rng.choice(["night", "day_vote"]),
                "reason": rng.choice(["killed", "voted_out", "poisoned"]),
            })

        # 生成一些投票记录
        vote_history = []
        for r in range(1, rng.randint(1, 4)):
            alive = [pid for pid in player_ids if players[pid]["alive"]]
            if len(alive) < 2:
                break
            target = rng.choice([pid for pid in player_ids if pid not in alive or True])
            votes = {}
            for pid in alive:
                votes[pid] = rng.choice([p for p in player_ids if p != pid])
            vote_history.append({
                "round": r,
                "votes": votes,
                "tally": {pid: 0 for pid in player_ids},
                "tie": False,
            })

        return {
            "game_id": game_id,
            "winner": winner,
            "round": rng.randint(1, 5),
            "players": players,
            "vote_history": vote_history,
            "eliminated_players": eliminated,
        }

    def test_50_games_all_profiles_exist(self, temp_store):
        """50 局后，P0-P5 全部有 profile"""
        player_ids = ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]
        roles_pool = ["werewolf", "werewolf", "seer", "witch", "villager", "villager"]

        import random
        rng = random.Random(42)

        for game_idx in range(1, 51):
            # 洗牌角色
            shuffled = list(roles_pool)
            rng.shuffle(shuffled)
            roles = dict(zip(player_ids, shuffled))

            winner = rng.choice(["good", "wolf"])
            game = self._make_game(
                game_id=f"game_{game_idx:03d}",
                roles=roles,
                winner=winner,
                rng_seed=rng.randint(0, 99999),
            )
            temp_store.update_after_game(game)

        # 保存
        temp_store.save()

        # 验证所有 6 个玩家都有 profile
        profiles = temp_store.get_all_profiles()
        assert len(profiles) == 6
        for pid in player_ids:
            assert pid in profiles
            p = profiles[pid]
            assert p.total_games == 50
            assert p.games_won >= 0
            assert p.as_werewolf.games + p.as_seer.games + p.as_witch.games + p.as_villager.games == 50

        # 验证 JSON 文件存在
        assert (temp_store.output_dir / "player_profiles.json").exists()
        assert (temp_store.output_dir / "pattern_memory.json").exists()
        assert (temp_store.output_dir / "agent_self_reflections.json").exists()

        # 验证 profile 的 JSON 有效性
        profiles_path = temp_store.output_dir / "player_profiles.json"
        with open(profiles_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert len(data) == 6
        for pid in player_ids:
            assert pid in data

    def test_profile_stats_are_consistent(self, temp_store):
        """画像统计数据内部一致性：total_games = sum(各角色games)"""
        player_ids = ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]
        roles_pool = ["werewolf", "werewolf", "seer", "witch", "villager", "villager"]

        import random
        rng = random.Random(99)

        for game_idx in range(1, 31):
            shuffled = list(roles_pool)
            rng.shuffle(shuffled)
            roles = dict(zip(player_ids, shuffled))
            winner = rng.choice(["good", "wolf"])
            game = self._make_game(f"game_{game_idx:03d}", roles, winner, rng_seed=rng.randint(0, 99999))
            temp_store.update_after_game(game)

        for pid in player_ids:
            p = temp_store.get_profile(pid)
            role_total = p.as_werewolf.games + p.as_seer.games + p.as_witch.games + p.as_villager.games
            assert role_total == p.total_games, f"{pid}: {role_total} != {p.total_games}"

            # as_good 应 = seer + witch + villager
            good_total = p.as_seer.games + p.as_witch.games + p.as_villager.games
            assert p.as_good.games == good_total, f"{pid}: as_good {p.as_good.games} != {good_total}"


# ─── 5. Integration with Real Data ───────────────────────────────


class TestIntegrationWithRealGame:
    def test_process_real_game_file(self, temp_store):
        """处理真实的 game_001.json 文件"""
        game_path = Path(__file__).parent.parent / "outputs" / "games" / "game_001.json"
        if not game_path.exists():
            pytest.skip("game_001.json 不存在")

        with open(game_path, "r", encoding="utf-8") as f:
            game_record = json.load(f)

        temp_store.update_after_game(game_record)
        paths = temp_store.save()

        # 所有 6 个玩家都有 profile
        for pid in ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]:
            p = temp_store.get_profile(pid)
            assert p is not None, f"{pid} 缺少 profile"
            assert p.total_games == 1
            assert len(p.recent_games) == 1

        # 验证生成的 JSON 文件
        with open(paths["profiles"], "r", encoding="utf-8") as f:
            profiles = json.load(f)
        assert len(profiles) == 6
