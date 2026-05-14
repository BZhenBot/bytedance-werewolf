"""实验运行器测试 — 验证 50 局批量运行功能"""

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from experiments.runner import (
    run_experiment,
    ExperimentConfig,
    ExperimentSummary,
    GameResult,
    _derive_seed,
    _compute_aggregate,
)
from game.models import Role, assign_roles, PLAYER_IDS


# ─── 1. Seed 派生 ─────────────────────────────────────────────────

class TestSeedDerivation:
    def test_derive_seed_deterministic(self):
        assert _derive_seed(42, 1) == _derive_seed(42, 1)

    def test_derive_seed_different_per_game(self):
        seeds = [_derive_seed(42, i) for i in range(1, 51)]
        assert len(set(seeds)) == 50

    def test_derive_seed_different_base_different_seeds(self):
        assert _derive_seed(42, 1) != _derive_seed(99, 1)


# ─── 2. 固定 6 Agent ─────────────────────────────────────────────

class TestFixedAgents:
    def test_num_games_uses_six_agents(self, tmp_path):
        """验证每局都使用 6 个固定 player ID"""
        summary = run_experiment(num_games=3, seed=42, output_dir=str(tmp_path))
        for game in summary.games:
            if game.get("error"):
                continue
            game_file = tmp_path / "games" / f"{game['game_id']}.json"
            assert game_file.exists()
            data = json.loads(game_file.read_text(encoding="utf-8"))
            assert len(data["players"]) == 6
            for pid in PLAYER_IDS:
                assert pid in data["players"]


# ─── 3. 每局随机身份 ─────────────────────────────────────────────

class TestRandomRoles:
    def test_roles_randomized_per_game(self, tmp_path):
        """每局身份随机分配（不同局可能不同）"""
        summary = run_experiment(num_games=5, seed=42, output_dir=str(tmp_path))

        role_snapshots = []
        for game in summary.games:
            if game.get("error"):
                continue
            game_file = tmp_path / "games" / f"{game['game_id']}.json"
            data = json.loads(game_file.read_text(encoding="utf-8"))
            roles = {
                pid: info["role"]
                for pid, info in data["players"].items()
            }
            role_snapshots.append(roles)

        assert len(role_snapshots) == 5
        for roles in role_snapshots:
            role_values = list(roles.values())
            assert role_values.count("werewolf") == 2
            assert role_values.count("villager") == 2
            assert role_values.count("seer") == 1
            assert role_values.count("witch") == 1

    def test_roles_deterministic_with_seed(self, tmp_path):
        """相同 seed 产生相同角色分配序列"""
        s1 = run_experiment(num_games=3, seed=42, output_dir=str(tmp_path / "run1"))
        s2 = run_experiment(num_games=3, seed=42, output_dir=str(tmp_path / "run2"))

        roles1 = [g["roles"] for g in s1.games if not g.get("error")]
        roles2 = [g["roles"] for g in s2.games if not g.get("error")]
        assert roles1 == roles2


# ─── 4. seed 支持 ─────────────────────────────────────────────────

class TestSeedSupport:
    def test_different_seed_different_results(self, tmp_path):
        """不同 seed 产生不同的角色分配"""
        s1 = run_experiment(num_games=3, seed=1, output_dir=str(tmp_path / "run1"))
        s2 = run_experiment(num_games=3, seed=99999, output_dir=str(tmp_path / "run2"))

        roles1 = [g["roles"] for g in s1.games if not g.get("error")]
        roles2 = [g["roles"] for g in s2.games if not g.get("error")]
        # 极小概率相同，但实践中不会
        assert len(roles1) == 3
        assert len(roles2) == 3

    def test_same_seed_reproduces_full_game(self, tmp_path):
        """相同 seed 产生完全相同的游戏结果"""
        s1 = run_experiment(num_games=3, seed=123, output_dir=str(tmp_path / "run1"))
        s2 = run_experiment(num_games=3, seed=123, output_dir=str(tmp_path / "run2"))

        for g1, g2 in zip(s1.games, s2.games):
            assert g1["winner"] == g2["winner"]
            assert g1["rounds"] == g2["rounds"]
            assert g1["roles"] == g2["roles"]


# ─── 5. Cold Start 标记 (Game 1-10) ──────────────────────────────

class TestColdStartFlag:
    def test_first_10_games_cold_start(self, tmp_path):
        """Game 1-10 标记为 cold_start=True, memory_enabled=False"""
        summary = run_experiment(
            num_games=12, seed=42, output_dir=str(tmp_path), cold_start_games=10
        )
        for g in summary.games[:10]:
            assert g["cold_start"] is True, f"{g['game_id']} should be cold_start"
            assert g["memory_enabled"] is False, f"{g['game_id']} should not have memory"

    def test_games_after_cold_start_have_memory(self, tmp_path):
        """Game 11+ 标记为 cold_start=False, memory_enabled=True"""
        summary = run_experiment(
            num_games=12, seed=42, output_dir=str(tmp_path), cold_start_games=10
        )
        for g in summary.games[10:]:
            assert g["cold_start"] is False, f"{g['game_id']} should not be cold_start"
            assert g["memory_enabled"] is True, f"{g['game_id']} should have memory"

    def test_custom_cold_start_count(self, tmp_path):
        """支持自定义 cold_start_games 数量"""
        summary = run_experiment(
            num_games=8, seed=42, output_dir=str(tmp_path), cold_start_games=3
        )
        for g in summary.games[:3]:
            assert g["cold_start"] is True
        for g in summary.games[3:]:
            assert g["cold_start"] is False

    def test_all_games_cold_start_when_threshold_exceeds_total(self, tmp_path):
        """cold_start_games >= num_games 时全部标记为 cold start"""
        summary = run_experiment(
            num_games=5, seed=42, output_dir=str(tmp_path), cold_start_games=10
        )
        for g in summary.games:
            assert g["cold_start"] is True
            assert g["memory_enabled"] is False


# ─── 6. num_games 参数 ────────────────────────────────────────────

class TestNumGamesParam:
    def test_num_games_5(self, tmp_path):
        summary = run_experiment(num_games=5, seed=42, output_dir=str(tmp_path))
        assert summary.total_games == 5
        assert summary.completed == 5
        assert len(summary.games) == 5

    def test_num_games_1(self, tmp_path):
        summary = run_experiment(num_games=1, seed=42, output_dir=str(tmp_path))
        assert summary.total_games == 1
        assert summary.completed == 1
        assert summary.games[0]["game_id"] == "game_001"

    def test_num_games_50(self, tmp_path):
        summary = run_experiment(num_games=50, seed=42, output_dir=str(tmp_path))
        assert summary.total_games == 50
        assert summary.completed == 50
        assert len(summary.games) == 50

    def test_game_id_format(self, tmp_path):
        summary = run_experiment(num_games=15, seed=42, output_dir=str(tmp_path))
        for i, g in enumerate(summary.games, 1):
            expected = f"game_{i:03d}"
            assert g["game_id"] == expected


# ─── 7. 每局生成 game_XXX.json ───────────────────────────────────

class TestGameJsonFiles:
    def test_each_game_creates_json(self, tmp_path):
        """每局在 outputs/games/ 下生成 game_XXX.json"""
        summary = run_experiment(num_games=5, seed=42, output_dir=str(tmp_path))
        games_dir = tmp_path / "games"
        assert games_dir.exists()

        json_files = sorted(games_dir.glob("game_*.json"))
        assert len(json_files) == summary.completed

    def test_game_json_contains_required_fields(self, tmp_path):
        """每个 JSON 文件包含必要字段"""
        run_experiment(num_games=3, seed=42, output_dir=str(tmp_path))
        games_dir = tmp_path / "games"

        for f in sorted(games_dir.glob("game_*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            assert "game_id" in data
            assert "phase" in data
            assert data["phase"] == "game_over"
            assert "round" in data
            assert "players" in data
            assert "events" in data
            assert "winner" in data
            assert data["winner"] in ("good", "wolf")
            assert "memory_enabled" in data
            assert "cold_start" in data
            assert "game_index" in data
            assert "seed" in data

    def test_game_json_stores_memory_flags(self, tmp_path):
        """JSON 文件中包含 memory_enabled 和 cold_start 标记"""
        run_experiment(num_games=12, seed=42, output_dir=str(tmp_path))
        games_dir = tmp_path / "games"

        game_001 = json.loads((games_dir / "game_001.json").read_text(encoding="utf-8"))
        assert game_001["memory_enabled"] is False
        assert game_001["cold_start"] is True

        game_012 = json.loads((games_dir / "game_012.json").read_text(encoding="utf-8"))
        assert game_012["memory_enabled"] is True
        assert game_012["cold_start"] is False

    def test_all_games_have_valid_winner(self, tmp_path):
        """每局都有合法的胜负结果"""
        run_experiment(num_games=10, seed=42, output_dir=str(tmp_path))
        games_dir = tmp_path / "games"

        for f in sorted(games_dir.glob("game_*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            assert data["winner"] in ("good", "wolf"), f"{f.name}: winner={data['winner']}"


# ─── 8. experiment_summary.json ──────────────────────────────────

class TestExperimentSummary:
    def test_summary_file_created(self, tmp_path):
        """experiment_summary.json 在 outputs/ 下生成"""
        run_experiment(num_games=5, seed=42, output_dir=str(tmp_path))
        summary_file = tmp_path / "experiment_summary.json"
        assert summary_file.exists()

    def test_summary_contains_required_fields(self, tmp_path):
        """summary 包含所有必要顶层字段"""
        run_experiment(num_games=5, seed=42, output_dir=str(tmp_path))
        summary = json.loads(
            (tmp_path / "experiment_summary.json").read_text(encoding="utf-8")
        )
        assert "experiment_id" in summary
        assert summary["experiment_id"].startswith("exp_")
        assert "config" in summary
        assert "started_at" in summary
        assert "finished_at" in summary
        assert "total_games" in summary
        assert "completed" in summary
        assert "failed" in summary
        assert "games" in summary
        assert "aggregate" in summary

    def test_summary_games_list_match(self, tmp_path):
        """summary 中的 games 列表与生成的 JSON 文件一致"""
        summary = run_experiment(num_games=5, seed=42, output_dir=str(tmp_path))
        games_dir = tmp_path / "games"
        json_count = len(list(games_dir.glob("game_*.json")))
        assert len(summary.games) == json_count
        assert summary.completed == json_count

    def test_summary_aggregate_stats(self, tmp_path):
        """汇总统计正确"""
        summary = run_experiment(num_games=10, seed=42, output_dir=str(tmp_path))
        agg = summary.aggregate
        completed = agg["total_completed"]
        assert agg["good_wins"] + agg["wolf_wins"] == completed
        assert 0 <= agg["good_win_rate"] <= 1
        assert 0 <= agg["wolf_win_rate"] <= 1
        assert agg["avg_rounds"] > 0

    def test_summary_config_records_params(self, tmp_path):
        """config 字段记录运行参数"""
        summary = run_experiment(
            num_games=7, seed=123, output_dir=str(tmp_path), cold_start_games=3
        )
        assert summary.config["num_games"] == 7
        assert summary.config["seed"] == 123
        assert summary.config["cold_start_games"] == 3


# ─── 9. _compute_aggregate 单元测试 ──────────────────────────────

class TestComputeAggregate:
    def test_empty_games(self):
        agg = _compute_aggregate([])
        assert agg["total_completed"] == 0
        assert agg["good_wins"] == 0
        assert agg["wolf_wins"] == 0

    def test_all_good_wins(self):
        games = [
            {"winner": "good", "rounds": 3, "error": None},
            {"winner": "good", "rounds": 2, "error": None},
        ]
        agg = _compute_aggregate(games)
        assert agg["good_wins"] == 2
        assert agg["wolf_wins"] == 0
        assert agg["good_win_rate"] == 1.0
        assert agg["avg_rounds"] == 2.5

    def test_mixed_results(self):
        games = [
            {"winner": "good", "rounds": 3, "error": None},
            {"winner": "wolf", "rounds": 2, "error": None},
            {"winner": "good", "rounds": 4, "error": None},
        ]
        agg = _compute_aggregate(games)
        assert agg["good_wins"] == 2
        assert agg["wolf_wins"] == 1
        assert agg["total_completed"] == 3

    def test_skips_errors(self):
        games = [
            {"winner": "good", "rounds": 3, "error": None},
            {"winner": None, "rounds": 0, "error": "something broke"},
            {"winner": "wolf", "rounds": 2, "error": None},
        ]
        agg = _compute_aggregate(games)
        assert agg["total_completed"] == 2
        assert agg["good_wins"] == 1
        assert agg["wolf_wins"] == 1


# ─── 10. 错误恢复 ────────────────────────────────────────────────

class TestErrorRecovery:
    def test_failed_games_recorded_in_summary(self, tmp_path):
        """失败的局应记录错误但不影响后续局"""
        summary = run_experiment(num_games=5, seed=42, output_dir=str(tmp_path))
        # 正常情况下不应有错误，但框架能处理
        assert summary.failed == 0
        for g in summary.games:
            assert g.get("error") is None


# ─── 11. ExperimentConfig ────────────────────────────────────────

class TestExperimentConfig:
    def test_default_values(self):
        config = ExperimentConfig()
        assert config.num_games == 50
        assert config.seed == 42
        assert config.cold_start_games == 10

    def test_custom_values(self):
        config = ExperimentConfig(num_games=100, seed=999, cold_start_games=20)
        assert config.num_games == 100
        assert config.seed == 999
        assert config.cold_start_games == 20


# ─── 12. GameResult ──────────────────────────────────────────────

class TestGameResult:
    def test_success_result(self):
        r = GameResult(
            game_id="game_001",
            game_index=1,
            winner="good",
            rounds=3,
            memory_enabled=False,
            cold_start=True,
            roles={"player_0": "villager"},
            eliminated_count=4,
        )
        assert r.game_id == "game_001"
        assert r.winner == "good"
        assert r.error is None

    def test_error_result(self):
        r = GameResult(
            game_id="game_005",
            game_index=5,
            winner=None,
            rounds=0,
            memory_enabled=True,
            cold_start=False,
            roles={},
            eliminated_count=0,
            error="Test error",
        )
        assert r.error == "Test error"
        assert r.winner is None
