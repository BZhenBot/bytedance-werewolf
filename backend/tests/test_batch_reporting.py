import json
import subprocess
import sys
import uuid
from types import SimpleNamespace

import pytest

from scripts.run_batch_games import (
    _build_balanced_agent_selections,
    _build_batch_dry_run_plan,
    _build_database_metrics_for_batch,
    _build_review_quality_summary,
    _count_agent_scheduled_games,
    _required_games_for_agent_target,
    _resolve_agent_roster,
    run_batch_games,
)
from src.agents.llm_integration import LLMAPIError
from src.db.database import session_scope
from src.db.init_db import init_db
from src.db.models import AgentMemoryUsageRecord, GameEventRecord, GameRecord
from src.evolution.leaderboard import build_batch_leaderboard


def test_build_database_metrics_filters_by_batch_game_ids():
    init_db()
    batch_game_id = f"batch_{uuid.uuid4().hex[:8]}"
    history_game_id = f"history_{uuid.uuid4().hex[:8]}"
    tracked_event_types = ["discussion", "vote", "vote_result", "vote_tie", "hunter_shoot"]

    with session_scope() as db:
        db.add(GameRecord(game_id=batch_game_id, status="finished", player_count=12, current_day=1, current_phase="vote"))
        db.add(GameRecord(game_id=history_game_id, status="finished", player_count=12, current_day=1, current_phase="vote"))
        db.flush()

        db.add(GameEventRecord(
            game_id=batch_game_id,
            event_index=1,
            event_type="vote",
            visibility="public",
            payload_json='{"is_abstain": true}',
        ))
        db.add(GameEventRecord(
            game_id=batch_game_id,
            event_index=2,
            event_type="discussion",
            visibility="public",
            payload_json="{}",
        ))
        db.add(GameEventRecord(
            game_id=batch_game_id,
            event_index=3,
            event_type="agent_decision",
            visibility="debug",
            payload_json="{}",
        ))

        db.add(GameEventRecord(
            game_id=history_game_id,
            event_index=1,
            event_type="vote",
            visibility="public",
            payload_json='{"is_abstain": true}',
        ))
        db.add(GameEventRecord(
            game_id=history_game_id,
            event_index=2,
            event_type="discussion",
            visibility="public",
            payload_json="{}",
        ))
        db.add(AgentMemoryUsageRecord(game_id=batch_game_id, agent_id="agent_batch", usage_type="retrieve"))
        db.add(AgentMemoryUsageRecord(game_id=history_game_id, agent_id="agent_history", usage_type="retrieve"))
        db.flush()

        metrics = _build_database_metrics_for_batch(db, [batch_game_id], tracked_event_types)
        assert metrics["games_recorded"] == 1
        assert metrics["events_recorded"] == 3
        assert metrics["decisions_recorded"] == 1
        assert metrics["memory_usage_count"] == 1
        assert metrics["event_metrics"]["vote_count"] == 1
        assert metrics["event_metrics"]["discussion_count"] == 1
        assert metrics["event_metrics"]["abstain_count"] == 1

        db.query(AgentMemoryUsageRecord).filter(
            AgentMemoryUsageRecord.game_id.in_([batch_game_id, history_game_id])
        ).delete(synchronize_session=False)
        db.query(GameEventRecord).filter(
            GameEventRecord.game_id.in_([batch_game_id, history_game_id])
        ).delete(synchronize_session=False)
        db.query(GameRecord).filter(
            GameRecord.game_id.in_([batch_game_id, history_game_id])
        ).delete(synchronize_session=False)


def test_build_batch_leaderboard_scopes_to_selected_game_ids():
    summaries = [
        {
            "game_id": "g1",
            "winner": "good",
            "agent_assignments": {"player_1": "agent_a", "player_2": "agent_b"},
            "role_assignments": {"player_1": "seer", "player_2": "werewolf"},
        },
        {
            "game_id": "g2",
            "winner": "werewolf",
            "agent_assignments": {"player_1": "agent_a", "player_2": "agent_b"},
            "role_assignments": {"player_1": "guard", "player_2": "werewolf"},
        },
    ]

    leaderboard = build_batch_leaderboard(summaries, game_ids=["g1"])
    assert leaderboard["game_count"] == 1
    assert leaderboard["game_ids"] == ["g1"]

    agents = {item["agent_id"]: item for item in leaderboard["agents"]}
    assert agents["agent_a"]["games_played"] == 1
    assert agents["agent_a"]["wins"] == 1
    assert agents["agent_b"]["games_played"] == 1
    assert agents["agent_b"]["wins"] == 0


def test_build_review_quality_summary_keeps_private_leak_examples(tmp_path):
    review_path = tmp_path / "game_a_agent_review.json"
    review_path.write_text(
        """
        {
          "game_id": "game_a",
          "quality_metrics": {"private_info_leak_count": 2},
          "player_reviews": {
            "player_1": {
              "role": "werewolf",
              "issues": [
                {
                  "type": "private_info_leak",
                  "day": 1,
                  "phase": "speech",
                  "detail": "公开夜刀意图",
                  "evidence": "我建议今晚刀player_6"
                },
                {
                  "type": "vote_without_evidence",
                  "day": 1,
                  "phase": "vote",
                  "detail": "无证据"
                }
              ]
            },
            "player_2": {
              "role": "villager",
              "issues": [
                {
                  "type": "private_info_leak",
                  "day": 2,
                  "phase": "speech",
                  "detail": "公开查验",
                  "evidence": "我查验了player_3"
                }
              ]
            }
          }
        }
        """,
        encoding="utf-8",
    )

    summary = _build_review_quality_summary([str(review_path)], example_limit=1)

    assert summary["reviewed_games"] == 1
    assert summary["private_info_leak_count"] == 2
    assert summary["info_leak_check_passed"] is False
    assert len(summary["private_info_leak_examples"]) == 1
    example = summary["private_info_leak_examples"][0]
    assert example["game_id"] == "game_a"
    assert example["player_id"] == "player_1"
    assert example["role"] == "werewolf"
    assert example["detail"] == "公开夜刀意图"
    assert "今晚刀" in example["evidence"]


def test_build_review_quality_summary_passes_without_leaks(tmp_path):
    review_path = tmp_path / "game_b_agent_review.json"
    review_path.write_text(
        """
        {
          "game_id": "game_b",
          "quality_metrics": {"private_info_leak_count": 0},
          "player_reviews": {
            "player_1": {"role": "villager", "issues": []}
          }
        }
        """,
        encoding="utf-8",
    )

    summary = _build_review_quality_summary([str(review_path)])

    assert summary["reviewed_games"] == 1
    assert summary["private_info_leak_count"] == 0
    assert summary["info_leak_check_passed"] is True
    assert summary["private_info_leak_examples"] == []


def test_resolve_agent_roster_supports_preset_20():
    roster = _resolve_agent_roster("preset_20", player_count=12)
    assert len(roster) == 20
    assert len(set(roster)) == 20


def test_balanced_agent_selections_can_cover_ten_games_per_agent():
    roster = [f"agent_{index:02d}" for index in range(20)]
    required_games = _required_games_for_agent_target(
        roster_size=len(roster),
        player_count=12,
        target_agent_games=10,
    )

    selections = _build_balanced_agent_selections(roster, player_count=12, num_games=required_games)
    counts = _count_agent_scheduled_games(selections)

    assert required_games == 17
    assert set(counts) == set(roster)
    for selection in selections:
        assert len(selection) == 12
        assert len(set(selection)) == 12

    assert min(counts.values()) >= 10
    assert max(counts.values()) <= 11


def test_build_batch_dry_run_plan_resolves_real_llm_batch_without_side_effects(tmp_path):
    output_path = tmp_path / "missing-output" / "summary.json"
    log_dir = tmp_path / "missing-logs"

    plan = _build_batch_dry_run_plan(
        num_games=1,
        use_real_llm=True,
        max_days=10,
        output=str(output_path),
        log_dir=str(log_dir),
        max_workers=1,
        agent_pool="preset_20",
        target_agent_games=10,
    )

    assert plan["dry_run"] is True
    assert plan["side_effects"] == {
        "calls_external_llm": False,
        "writes_database": False,
        "writes_memory": False,
        "writes_reports": False,
        "creates_directories": False,
    }
    assert plan["requested_config"]["num_games"] == 1
    assert plan["resolved_plan"]["num_games"] == 17
    assert plan["resolved_plan"]["required_games_for_target"] == 17
    assert plan["resolved_plan"]["min_scheduled_agent_games"] >= 10
    assert plan["resolved_plan"]["agent_memory_target_met_by_schedule"] is True
    assert plan["model_plan"]["use_real_llm"] is True
    assert "api_key_configured" in plan["model_plan"]
    assert plan["model_plan"]["ready_for_real_llm"] == plan["model_plan"]["api_key_configured"]
    assert plan["model_plan"]["safety_confirmation_required"] is True
    assert "--use-real-llm" in plan["estimated_command"]
    assert "--confirm-real-llm-cost-and-writes" in plan["estimated_command"]
    assert plan["execution_confirmation_flag"] == "--confirm-real-llm-cost-and-writes"
    assert not output_path.parent.exists()
    assert not log_dir.exists()


def test_run_batch_games_requires_real_llm_execution_confirmation():
    with pytest.raises(ValueError, match="confirm-real-llm-cost-and-writes"):
        run_batch_games(num_games=0, use_real_llm=True)


def test_run_batch_games_requires_real_llm_api_key(monkeypatch):
    import src.agents.llm_integration as llm_integration

    monkeypatch.setattr(
        llm_integration,
        "llm_client",
        SimpleNamespace(api_key=None, base_url="https://example.invalid", model="test-model"),
    )

    with pytest.raises(LLMAPIError, match="不得静默降级为 FakeLLM"):
        run_batch_games(
            num_games=0,
            use_real_llm=True,
            confirm_real_llm_cost_and_writes=True,
        )


def test_batch_dry_run_cli_exits_before_creating_output_dirs(tmp_path):
    output_path = tmp_path / "cli-output" / "summary.json"
    log_dir = tmp_path / "cli-logs"

    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_batch_games.py",
            "--dry-run",
            "--use-real-llm",
            "--num-games",
            "1",
            "--agent-pool",
            "preset_20",
            "--target-agent-games",
            "10",
            "--output",
            str(output_path),
            "--log-dir",
            str(log_dir),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    plan = json.loads(result.stdout)
    assert plan["dry_run"] is True
    assert plan["resolved_plan"]["num_games"] == 17
    assert plan["model_plan"]["safety_confirmation_required"] is True
    assert "--confirm-real-llm-cost-and-writes" in plan["estimated_command"]
    assert not output_path.parent.exists()
    assert not log_dir.exists()
