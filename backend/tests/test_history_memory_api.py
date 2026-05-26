from fastapi.testclient import TestClient
import uuid

from src.api.app import app
from src.db.init_db import init_db
from src.db.database import session_scope
from src.db.repositories import AgentMemoryRepository, GameEventRepository, GameRepository


client = TestClient(app)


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

    agents = client.get("/api/memory/agents").json()["agents"]
    assert any(agent["agent_id"] == agent_id for agent in agents)

    memories = client.get(f"/api/memory/agents/{agent_id}").json()["memories"]
    assert memories[0]["memory_type"] == "role_lesson"

    usage = client.get(f"/api/memory/agents/{agent_id}/usage").json()["usage"]
    assert usage[0]["usage_type"] == "injected_to_prompt"
