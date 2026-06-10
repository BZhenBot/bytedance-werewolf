import uuid

from fastapi.testclient import TestClient

from src.api.app import app, active_games, logs
from src.game.models import Action, ActionType
from src.game.phase_manager import GamePhase


client = TestClient(app)


def _create_game(player_count: int = 9):
    resp = client.post("/api/games", json={"player_count": player_count})
    assert resp.status_code == 201
    game_id = resp.json()["game_id"]
    return game_id, active_games[game_id]


def _speak_action(player_id: str, message: str, action_type: ActionType = ActionType.SPEAK, **kwargs):
    return Action(
        player_id=player_id,
        action_type=action_type,
        public_message=message,
        reason_summary="test",
        raw_output="test",
        parsed_success=True,
        is_fallback=False,
        **kwargs,
    )


def _seed_speech_round(engine, conflict: bool = True):
    order = engine.get_alive_player_ids()
    engine.phase_manager.current_phase = GamePhase.SPEECH
    engine.set_speech_order(order)
    target = order[1]
    target_no = target.replace("player_", "")

    for index, player_id in enumerate(order):
        if conflict and index == 0:
            message = f"我怀疑P{target_no}像狼，发言前后矛盾，请P{target_no}解释，并且我会投P{target_no}。"
        elif conflict and index == 1:
            message = "我先回应一下，刚才的质疑并不成立。"
        else:
            message = "我先听一圈信息，再给明确结论。"
        ok = engine.apply_action(_speak_action(player_id, message))
        assert ok is True
    return order


def test_speech_phase_allows_exactly_one_turn_per_alive_player():
    _, engine = _create_game()
    order = _seed_speech_round(engine, conflict=False)

    assert engine.all_speech_turns_completed() is True
    assert engine.state.current_speaker is None

    replay = engine.apply_action(_speak_action(order[0], "补充发言"))
    assert replay is False


def test_advance_phase_moves_speech_to_discussion_then_vote():
    game_id, engine = _create_game()
    _seed_speech_round(engine, conflict=True)

    to_discussion = client.post(f"/api/games/{game_id}/advance")
    assert to_discussion.status_code == 200
    payload = to_discussion.json()
    assert payload["phase"] == "discussion"
    assert engine.phase_manager.current_phase == GamePhase.DISCUSSION
    assert engine.state.discussion_turns
    assert len(engine.state.discussion_turns) <= engine.state.discussion_max_messages

    # 被点名 target 至少有一次回应机会（defense）
    for topic in engine.state.discussion_topics:
        assert any(
            turn["topic_id"] == topic["topic_id"]
            and turn["discussion_type"] == "defense"
            and turn["player_id"] == topic["target"]
            for turn in engine.state.discussion_turns
        )

    log_entries = logs[game_id].get_game_logs(game_id)
    assert any(item.get("event_type") == "DISCUSSION_STARTED" for item in log_entries)
    assert any(item.get("event_type") == "DISCUSSION_TOPIC_CREATED" for item in log_entries)

    for turn in engine.state.discussion_turns:
        turn["status"] = "done"
    engine.state.current_discussion_turn = None

    to_vote = client.post(f"/api/games/{game_id}/advance")
    assert to_vote.status_code == 200
    assert to_vote.json()["phase"] == "vote"
    assert engine.phase_manager.current_phase == GamePhase.VOTE
    log_entries = logs[game_id].get_game_logs(game_id)
    assert any(item.get("event_type") == "DISCUSSION_ENDED" for item in log_entries)


def test_skip_discussion_when_no_actionable_topic():
    game_id, engine = _create_game()
    _seed_speech_round(engine, conflict=False)

    resp = client.post(f"/api/games/{game_id}/advance")
    assert resp.status_code == 200
    data = resp.json()
    assert data["phase"] == "vote"
    assert engine.phase_manager.current_phase == GamePhase.VOTE
    assert not engine.state.discussion_turns

    log_entries = logs[game_id].get_game_logs(game_id)
    assert any(item.get("event_type") == "DISCUSSION_SKIPPED" for item in log_entries)


def test_step_phase_returns_discussion_content_for_frontend_feed():
    game_id, engine = _create_game()
    _seed_speech_round(engine, conflict=True)

    to_discussion = client.post(f"/api/games/{game_id}/step")
    assert to_discussion.status_code == 200
    assert to_discussion.json()["phase"] == "discussion"

    to_vote = client.post(f"/api/games/{game_id}/step")
    assert to_vote.status_code == 200
    vote_state = to_vote.json()
    assert vote_state["phase"] == "vote"

    speech_log = vote_state.get("speech_log", [])
    assert any(item.get("event_type") == "discussion" for item in speech_log)
    assert any((item.get("content") or "").strip() for item in speech_log if item.get("event_type") == "discussion")


def test_discussion_turn_event_contains_required_payload_fields():
    game_id, engine = _create_game()
    engine.phase_manager.current_phase = GamePhase.DISCUSSION
    alive = engine.get_alive_player_ids()
    speaker = alive[0]
    target = alive[1]
    turn_id = f"day1_topic1_challenge_{uuid.uuid4().hex[:6]}"

    engine.state.discussion_turns = [{
        "turn_id": turn_id,
        "topic_id": "day1_topic_1",
        "player_id": speaker,
        "target": target,
        "intent": "challenge",
        "topic": f"{speaker}质疑{target}的投票逻辑",
        "discussion_type": "challenge",
        "status": "pending",
    }]
    engine.state.discussion_order = list(engine.state.discussion_turns)
    engine.state.current_discussion_turn = dict(engine.state.discussion_turns[0])

    action = _speak_action(
        speaker,
        "你的票型前后不一致，请给出更具体解释。",
        action_type=ActionType.DISCUSS,
        target=target,
        discussion_type="challenge",
        intent="challenge",
        topic=engine.state.discussion_turns[0]["topic"],
        discussion_turn_id=turn_id,
    )
    assert engine.apply_action(action) is True

    event = engine.state.history[-1]
    assert event["type"] == "discussion"
    assert event["speaker_id"] == speaker
    assert event["target_id"] == target
    assert event["intent"] == "challenge"
    assert event["topic"]
    assert event["content"]

    discussion_turn_log = next(
        item for item in logs[game_id].get_game_logs(game_id)
        if item.get("event_type") == "DISCUSSION_TURN"
    )
    payload = discussion_turn_log.get("payload") or {}
    for key in ("speaker", "target", "intent", "topic", "content"):
        assert key in payload and payload[key]


def test_discussion_observation_contains_topic_but_not_private_identity_leak():
    _, engine = _create_game()
    engine.phase_manager.current_phase = GamePhase.DISCUSSION
    alive = engine.get_alive_player_ids()
    speaker = alive[0]
    target = alive[1]
    engine.state.current_discussion_turn = {
        "turn_id": "day1_topic_1_challenge_1",
        "topic_id": "day1_topic_1",
        "player_id": speaker,
        "target": target,
        "intent": "question",
        "topic": "请解释你对P3的归票依据",
        "discussion_type": "challenge",
        "status": "pending",
    }
    engine.state.discussion_turns = [dict(engine.state.current_discussion_turn)]
    engine.state.discussion_order = [dict(engine.state.current_discussion_turn)]

    villager_id = next(pid for pid, p in engine.state.players.items() if p.role.value == "villager")
    observation = engine.information_filter.build_observation(
        game_id=engine.game_id,
        true_state=engine.state,
        player_id=villager_id,
        phase="discussion",
        day=engine.phase_manager.day_count,
        public_history=engine.get_public_history(),
    )

    action_values = {action.value for action in observation.available_actions}
    assert "discuss" in action_values
    assert observation.role_specific_info.get("discussion_topic")
    assert observation.role_specific_info.get("discussion_target")
    assert "wolf_team" not in observation.role_specific_info
    assert "seer_results" not in observation.role_specific_info
