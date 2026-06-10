from fastapi.testclient import TestClient
import uuid

from src.api.app import app
from src.db.init_db import init_db
from src.db.database import session_scope
from src.db.repositories import AgentMemoryRepository, GameEventRepository, GameRepository
from src.agents.registry import get_agent_registry


client = TestClient(app)


def _registry_agent_ids(count: int = 12) -> list[str]:
    return [
        agent["agent_id"]
        for agent in get_agent_registry().list_agents(enabled_only=True)[:count]
    ]


def test_history_api_filters_public_events():
    init_db()
    game_id = f"test_history_api_game_{uuid.uuid4().hex[:8]}"
    with session_scope() as db:
        GameRepository(db).create_game(game_id, player_count=12)
        events = GameEventRepository(db)
        events.append_event(game_id, "speech", visibility="public", content="公开发言")
        events.append_event(game_id, "discussion", visibility="public", content="自由讨论")
        events.append_event(game_id, "agent_decision", visibility="debug", payload={"private_state": "hidden"})

    public_resp = client.get(f"/api/history/games/{game_id}/events?visibility=public")
    assert public_resp.status_code == 200
    public_events = public_resp.json()["events"]
    assert [event["event_type"] for event in public_events] == ["speech", "discussion"]
    assert "private_state" not in str(public_events)

    debug_resp = client.get(f"/api/history/games/{game_id}/events?visibility=debug")
    assert debug_resp.status_code == 200
    assert {event["event_type"] for event in debug_resp.json()["events"]} >= {"speech", "agent_decision"}


def test_history_decisions_require_debug_visibility():
    init_db()
    game_id = f"test_history_decision_game_{uuid.uuid4().hex[:8]}"
    with session_scope() as db:
        GameRepository(db).create_game(game_id, player_count=12)
        GameEventRepository(db).append_event(
            game_id,
            "agent_decision",
            actor_id="agent_alpha_001",
            visibility="debug",
            payload={
                "llm_raw_output": "{\"action_type\":\"vote\"}",
                "final_action": {"action_type": "vote", "target": "player_2"},
                "fallback_reason": None,
                "memory_ids_used": ["memory_1"],
                "private_state": "hidden",
            },
        )

    public_resp = client.get(f"/api/history/games/{game_id}/decisions")
    assert public_resp.status_code == 200
    assert public_resp.json()["visibility"] == "public"
    assert public_resp.json()["decisions"] == []

    debug_resp = client.get(f"/api/history/games/{game_id}/decisions?visibility=debug")
    assert debug_resp.status_code == 200
    decisions = debug_resp.json()["decisions"]
    assert len(decisions) == 1
    assert decisions[0]["payload"]["private_state"] == "hidden"


def test_history_completed_status_maps_to_finished_real_llm_game():
    init_db()
    game_id = f"demo_real_completed_{uuid.uuid4().hex[:8]}"
    agent_ids = _registry_agent_ids()
    with session_scope() as db:
        repo = GameRepository(db)
        repo.create_game(
            game_id,
            player_count=12,
            status="finished",
            config={
                "use_real_llm": True,
                "model_name": "deepseek-v4-flash",
                "max_days": 10,
                "agent_ids": agent_ids,
            },
        )

    resp = client.get("/api/history/games?status=completed&real_llm_only=true&include_test_data=false")
    assert resp.status_code == 200
    games = resp.json()["games"]
    assert any(game["game_id"] == game_id for game in games)


def test_game_repository_update_game_config_merges_existing_config():
    init_db()
    game_id = f"test_config_merge_{uuid.uuid4().hex[:8]}"
    with session_scope() as db:
        repo = GameRepository(db)
        repo.create_game(game_id, player_count=12, config={"created_by": "game_logger"})
        repo.update_game_config(game_id, {"use_real_llm": True, "max_days": 10})
        game = repo.serialize_game(repo.get_game(game_id))

    assert game["config"]["created_by"] == "game_logger"
    assert game["config"]["use_real_llm"] is True
    assert game["config"]["max_days"] == 10


def test_history_real_llm_only_excludes_test_residue_but_keeps_real_pending_game():
    init_db()
    residue_game_id = f"test_config_merge_{uuid.uuid4().hex[:8]}"
    real_game_id = f"demo_real_live_{uuid.uuid4().hex[:8]}"
    agent_ids = _registry_agent_ids()
    with session_scope() as db:
        repo = GameRepository(db)
        repo.create_game(
            residue_game_id,
            player_count=12,
            status="running",
            config={"created_by": "game_logger", "use_real_llm": True, "max_days": 10},
        )
        repo.create_game(
            real_game_id,
            player_count=12,
            status="running",
            config={
                "use_real_llm": True,
                "model_name": "deepseek-v4-flash",
                "max_days": 10,
                "agent_ids": agent_ids,
            },
        )

    resp = client.get("/api/history/games?real_llm_only=true&include_test_data=false")
    assert resp.status_code == 200
    games = resp.json()["games"]
    game_ids = {game["game_id"] for game in games}
    assert real_game_id in game_ids
    assert residue_game_id not in game_ids


def test_memory_api_returns_agents_and_usage():
    init_db()
    agent_id = f"agent_api_test_{uuid.uuid4().hex[:8]}"
    with session_scope() as db:
        repo = AgentMemoryRepository(db)
        memory = repo.upsert_memory(
            agent_id=agent_id,
            memory_type="role_lesson",
            source_role="seer",
            content="预言家发言时只报告真实查验链，不编造额外查验。",
        )
        repo.record_usage(f"test_history_api_game_{uuid.uuid4().hex[:8]}", agent_id, memory.id, "injected_to_prompt", 0.8)

    hidden_agents = client.get("/api/memory/agents").json()["agents"]
    assert not any(agent["agent_id"] == agent_id for agent in hidden_agents)
    registry_agent_ids = {
        agent["agent_id"]
        for agent in get_agent_registry().list_agents(enabled_only=True)
    }
    assert len(hidden_agents) == len(registry_agent_ids)
    assert {agent["agent_id"] for agent in hidden_agents} == registry_agent_ids

    memory_agents_resp = client.get("/api/memory/agents?include_test_data=true").json()
    assert memory_agents_resp["real_llm_memory_target_games"] == 10
    assert "real_llm_memory_ready_count" in memory_agents_resp
    agents = memory_agents_resp["agents"]
    assert any(agent["agent_id"] == agent_id for agent in agents)
    agent_summary = next(agent for agent in agents if agent["agent_id"] == agent_id)
    assert agent_summary["target_real_llm_games"] == 10
    assert agent_summary["remaining_real_llm_games"] == 10
    assert agent_summary["real_llm_memory_ready"] is False

    memories = client.get(f"/api/memory/agents/{agent_id}").json()["memories"]
    assert memories[0]["memory_type"] == "role_lesson"

    usage = client.get(f"/api/memory/agents/{agent_id}/usage").json()["usage"]
    assert usage[0]["usage_type"] == "injected_to_prompt"


def test_real_llm_memory_preflight_reports_ten_game_target_without_running_llm():
    init_db()

    resp = client.get("/api/memory/real-llm-preflight")

    assert resp.status_code == 200
    data = resp.json()
    assert data["use_real_llm"] is True
    assert data["agent_pool"] == "preset_20"
    assert data["agent_roster_size"] == 20
    assert data["player_count"] == 12
    assert data["target_agent_games"] == 10
    assert data["required_games"] == 17
    assert data["max_days"] == 10
    assert data["max_workers"] == 1
    assert data["min_scheduled_agent_games"] >= 10
    assert data["agent_memory_target_met_by_schedule"] is True
    assert data["external_api_call_required"] is True
    assert data["safety_confirmation_required"] is True
    assert data["no_auto_execute"] is True
    assert "--target-agent-games 10" in data["command"]
    assert "--max-days 10" in data["command"]
    assert len(data["agent_statuses"]) == 20


def test_real_llm_memory_coverage_falls_back_to_game_config_agent_ids():
    init_db()
    agent_id = _registry_agent_ids(count=1)[0]
    with session_scope() as db:
        repo = GameRepository(db)
        for index in range(10):
            repo.create_game(
                f"demo_real_memory_config_{uuid.uuid4().hex[:8]}_{index}",
                player_count=12,
                status="finished",
                config={
                    "use_real_llm": True,
                    "model_name": "deepseek-v4-flash",
                    "max_days": 10,
                    "agent_ids": [agent_id],
                },
            )

    resp = client.get("/api/memory/real-llm-preflight")

    assert resp.status_code == 200
    agent_status = next(
        item for item in resp.json()["agent_statuses"]
        if item["agent_id"] == agent_id
    )
    assert agent_status["current_real_llm_games"] >= 10
    assert agent_status["remaining_real_llm_games"] == 0
    assert agent_status["real_llm_memory_ready"] is True
