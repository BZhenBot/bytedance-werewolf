from src.db.init_db import init_db
from src.db.database import session_scope
from src.db.repositories import AgentMemoryRepository, GameEventRepository, GameRepository
import uuid


def test_database_init_and_basic_persistence():
    init_db()
    game_id = f"test_db_persistence_game_{uuid.uuid4().hex[:8]}"
    with session_scope() as db:
        game_repo = GameRepository(db)
        event_repo = GameEventRepository(db)
        game_repo.create_game(game_id, player_count=12, current_day=1, current_phase="night")
        event_repo.append_event(
            game_id=game_id,
            event_type="speech",
            day=1,
            phase="day",
            actor_id="player_1",
            visibility="public",
            content="测试发言",
            payload={"content": "测试发言"},
        )
        event_repo.append_event(
            game_id=game_id,
            event_type="agent_decision",
            day=1,
            phase="day",
            actor_id="agent_1",
            visibility="debug",
            payload={"action_source": "llm_raw"},
        )

    with session_scope() as db:
        events_public = GameEventRepository(db).list_events(game_id, visibility="public")
        events_debug = GameEventRepository(db).list_events(game_id, visibility="debug")
        assert [event["event_type"] for event in events_public] == ["speech"]
        assert {event["event_type"] for event in events_debug} >= {"speech", "agent_decision"}


def test_agent_memory_and_usage_persistence():
    init_db()
    agent_id = f"agent_memory_test_{uuid.uuid4().hex[:8]}"
    with session_scope() as db:
        repo = AgentMemoryRepository(db)
        memory = repo.upsert_memory(
            agent_id=agent_id,
            memory_type="self_lesson",
            content="投票前必须先列出公开证据，避免无证据跟票。",
            confidence=0.8,
            importance=0.7,
            metadata={"do_not_use_as_identity_evidence": True},
        )
        repo.record_usage(
            game_id=f"test_db_persistence_game_{uuid.uuid4().hex[:8]}",
            agent_id=agent_id,
            memory_id=memory.id,
            usage_type="retrieved",
            score=0.9,
        )

    with session_scope() as db:
        repo = AgentMemoryRepository(db)
        memories = repo.query_memories(agent_id=agent_id)
        usage = repo.list_usage(agent_id=agent_id)
        assert memories[0]["memory_type"] == "self_lesson"
        assert usage[0]["usage_type"] == "retrieved"
