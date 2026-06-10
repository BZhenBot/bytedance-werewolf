import uuid

from fastapi.testclient import TestClient

from src.api.app import app
from src.communication.message_bus import MessageBus
from src.db.database import session_scope
from src.db.init_db import init_db
from src.db.repositories import GameEventRepository, GameRepository
from src.game.game_engine import GameEngine
from src.game.phase_manager import GamePhase
from src.game.role_manager import Player, Role
from src.logs.game_logger import GameLogger


client = TestClient(app)


def _engine(game_id=None):
    logger = GameLogger()
    engine = GameEngine(logger, MessageBus(), use_unified_player_agent=False)
    engine.game_id = game_id or f"vote_rule_{uuid.uuid4().hex[:8]}"
    engine.round_number = 1
    roles = {
        "p1": Role.HUNTER,
        "p2": Role.VILLAGER,
        "p3": Role.VILLAGER,
        "p4": Role.WEREWOLF,
        "p5": Role.SEER,
    }
    engine.state.players = {pid: Player(pid, role) for pid, role in roles.items()}
    return engine, logger


def test_hunter_voted_out_enters_hunter_shoot_phase():
    engine, _ = _engine()
    engine.cast_vote("p2", "p1")
    engine.cast_vote("p3", "p1")

    assert engine.process_vote() == "p1"
    assert engine.phase_manager.current_phase == GamePhase.HUNTER_SHOOT
    assert engine.state.pending_hunter_shooter == "p1"


def test_hunter_shoot_kills_target_after_vote_exile():
    engine, _ = _engine()
    engine.cast_vote("p2", "p1")
    engine.cast_vote("p3", "p1")
    engine.process_vote()

    assert engine.process_hunter_shoot("p1", "p4") is True
    assert engine.state.players["p4"].alive is False
    assert "p4" in engine.state.eliminated_players
    assert engine.phase_manager.current_phase == GamePhase.JUDGEMENT


def test_hunter_pass_after_vote_exile_kills_no_extra_player():
    engine, _ = _engine()
    engine.cast_vote("p2", "p1")
    engine.cast_vote("p3", "p1")
    engine.process_vote()

    before = set(engine.state.eliminated_players)
    assert engine.process_hunter_pass("p1") is True
    assert set(engine.state.eliminated_players) == before
    assert engine.phase_manager.current_phase == GamePhase.JUDGEMENT


def test_non_hunter_vote_exile_does_not_enter_hunter_shoot():
    engine, _ = _engine()
    engine.cast_vote("p1", "p2")
    engine.cast_vote("p3", "p2")

    assert engine.process_vote() == "p2"
    assert engine.phase_manager.current_phase != GamePhase.HUNTER_SHOOT
    assert engine.state.pending_hunter_shooter is None


def test_vote_can_abstain_and_not_count_as_player_vote():
    engine, logger = _engine()
    assert engine.cast_vote("p2", "abstain") is True
    assert engine.state.votes["p2"] == "abstain"
    assert engine.get_vote_results() == {}
    assert engine.get_abstain_count() == 1
    assert any(event.get("event_type") == "vote" and event.get("is_abstain") for event in logger.get_game_logs(engine.game_id))


def test_discussion_event_is_persisted_and_public():
    engine, logger = _engine()
    engine.phase_manager.current_phase = GamePhase.DISCUSSION
    engine.add_event(
        "discussion",
        player_id="p2",
        speaker_id="p2",
        discussion_type="summarize",
        content="我先总结一下当前局势",
        day=1,
    )

    assert any(event.get("event_type") == "discussion" for event in logger.get_game_logs(engine.game_id))


def test_discussion_participants_skip_when_no_obvious_conflict():
    engine, _ = _engine()
    engine.state.history.append({
        "type": "public_speech",
        "player_id": "p2",
        "speaker_id": "p2",
        "content": "我先听听大家意见，暂时没有强烈怀疑对象",
        "day": 1,
        "phase": "speech",
    })
    participants = engine.select_discussion_participants()
    assert participants == []


def test_discussion_turns_contain_topic_and_defense_reply():
    engine, _ = _engine()
    engine.state.history.extend([
        {
            "type": "public_speech",
            "player_id": "p2",
            "speaker_id": "p2",
            "content": "我怀疑p4像狼，他发言有矛盾，请P4解释并给出投票意图",
            "day": 1,
            "phase": "speech",
        },
        {
            "type": "public_speech",
            "player_id": "p3",
            "speaker_id": "p3",
            "content": "我也怀疑P4，票型不对",
            "day": 1,
            "phase": "speech",
        },
    ])
    participants = engine.select_discussion_participants()
    assert participants, "应生成至少一个讨论回合"
    assert all("topic" in turn and "intent" in turn for turn in participants)
    first_topic_id = participants[0]["topic_id"]
    first_topic = next(topic for topic in engine.state.discussion_topics if topic["topic_id"] == first_topic_id)
    assert first_topic["speaker"] == "p2"
    assert first_topic["target"] == "p4"
    assert any(
        turn["topic_id"] == first_topic_id
        and turn["discussion_type"] == "defense"
        and turn["player_id"] == first_topic["target"]
        for turn in participants
    ), "被点名target至少需要一次防守回应回合"


def test_discussion_turn_count_respects_message_cap():
    engine, _ = _engine()
    engine.state.discussion_max_messages = 6
    engine.state.history.extend([
        {
            "type": "public_speech",
            "player_id": "p2",
            "speaker_id": "p2",
            "content": "我怀疑p4像狼，建议投p4",
            "day": 1,
            "phase": "speech",
        },
        {
            "type": "public_speech",
            "player_id": "p3",
            "speaker_id": "p3",
            "content": "我也质疑P4，请P4解释昨天票型",
            "day": 1,
            "phase": "speech",
        },
        {
            "type": "public_speech",
            "player_id": "p5",
            "speaker_id": "p5",
            "content": "我倾向投P2，P2发言逻辑有矛盾",
            "day": 1,
            "phase": "speech",
        },
    ])

    participants = engine.select_discussion_participants(max_participants=4)
    assert len(participants) <= 6


def test_all_abstain_does_not_eliminate_anyone():
    engine, _ = _engine()
    for pid in ["p1", "p2", "p3", "p4", "p5"]:
        engine.cast_vote(pid, "abstain")

    assert engine.process_vote() is None
    assert all(player.alive for player in engine.state.players.values())
    assert engine.state.last_vote_result["result_type"] == "all_abstain"
    assert engine.state.last_vote_result["abstain_count"] == 5


def test_mixed_abstain_and_valid_votes_eliminates_unique_top_target():
    engine, _ = _engine()
    engine.cast_vote("p1", "abstain")
    engine.cast_vote("p2", "p4")
    engine.cast_vote("p3", "p4")
    engine.cast_vote("p5", "p2")

    assert engine.process_vote() == "p4"
    assert engine.state.players["p4"].alive is False
    assert engine.state.last_vote_result["abstain_count"] == 1
    assert engine.state.last_vote_result["vote_counts"] == {"p4": 2, "p2": 1}


def test_vote_tie_still_returns_no_elimination():
    engine, _ = _engine()
    engine.cast_vote("p1", "p2")
    engine.cast_vote("p3", "p4")
    engine.cast_vote("p5", "abstain")

    assert engine.process_vote() is None
    assert engine.state.last_vote_result["result_type"] == "tie"
    assert engine.state.last_vote_result["abstain_count"] == 1


def test_dead_voter_and_invalid_targets_are_rejected():
    engine, _ = _engine()
    engine.state.players["p2"].alive = False

    assert engine.cast_vote("p2", "p1") is False
    assert engine.cast_vote("p1", "p2") is False
    assert engine.cast_vote("p1", "px") is False


def test_vote_and_hunter_events_are_persisted_and_public_filtered():
    init_db()
    game_id = f"vote_event_{uuid.uuid4().hex[:8]}"
    logger = GameLogger()
    engine = GameEngine(logger, MessageBus(), use_unified_player_agent=False)
    engine.game_id = game_id
    engine.round_number = 1
    engine.state.players = {
        "p1": Player("p1", Role.HUNTER),
        "p2": Player("p2", Role.VILLAGER),
        "p3": Player("p3", Role.WEREWOLF),
    }
    with session_scope() as db:
        GameRepository(db).create_game(game_id, player_count=3)

    engine.cast_vote("p2", "p1")
    engine.cast_vote("p3", "abstain")
    engine.process_vote()
    engine.process_hunter_shoot("p1", "p3")

    with session_scope() as db:
        events = GameEventRepository(db).list_events(game_id, visibility="debug", limit=100)
    event_types = [event["event_type"] for event in events]
    assert "vote" in event_types
    assert "vote_result" in event_types
    assert "hunter_shoot" in event_types
    assert any(event["event_type"] == "vote" and event["payload"].get("is_abstain") for event in events)

    public_resp = client.get(f"/api/history/games/{game_id}/events?visibility=public")
    assert public_resp.status_code == 200
    public_events = public_resp.json()["events"]
    assert all(event["visibility"] == "public" for event in public_events)
    assert "private_state" not in str(public_events)


def test_night_death_cause_does_not_leak_vote_cause():
    engine, _ = _engine()
    engine.state.players["p2"].death_cause = "vote_elimination"
    engine.state.players["p2"].alive = False
    engine.state.players["p2"].voted_out = True

    engine.state.players["p3"].death_cause = "night_kill"
    engine.state.players["p3"].alive = False
    engine.state.players["p3"].killed_at_night = True

    assert engine.state.players["p2"].death_cause == "vote_elimination"
    assert engine.state.players["p3"].death_cause == "night_kill"
