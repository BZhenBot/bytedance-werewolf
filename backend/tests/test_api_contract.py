"""Stage 2 & 3: API contract alignment tests."""
import pytest
from fastapi.testclient import TestClient
from src.api.app import app, active_games, _visible_event_payload
from src.game.phase_manager import GamePhase, NightPhase

client = TestClient(app)


def _create_and_step(game_id=None):
    """Helper: create game and optionally advance a few steps to generate events."""
    resp = client.post("/api/games", json={"player_count": 12})
    assert resp.status_code == 201
    gid = game_id or resp.json()["game_id"]
    # advance a few phases to generate events
    for _ in range(4):
        client.post(f"/api/games/{gid}/step")
    return gid


class TestCreateGame:
    """POST /api/games — 契约接口"""

    def test_create_game_with_valid_player_count(self):
        resp = client.post("/api/games", json={"player_count": 12})
        assert resp.status_code == 201
        data = resp.json()
        assert "game_id" in data
        assert data["phase"] == "night"
        assert data["day"] == 1
        assert "players" in data

    def test_create_game_9_players(self):
        resp = client.post("/api/games", json={"player_count": 9})
        assert resp.status_code == 201
        assert "game_id" in resp.json()

    def test_create_game_invalid_player_count_returns_400(self):
        resp = client.post("/api/games", json={"player_count": 6})
        assert resp.status_code == 400
        assert "不支持的人数" in resp.json()["detail"]

    def test_create_game_default_player_count(self):
        resp = client.post("/api/games", json={})
        assert resp.status_code == 201


class TestStepPhase:
    """POST /api/games/{id}/step — 契约接口"""

    @pytest.fixture(autouse=True)
    def setup_game(self):
        resp = client.post("/api/games", json={"player_count": 12})
        assert resp.status_code == 201
        self.game_id = resp.json()["game_id"]

    def test_step_returns_game_state(self):
        resp = client.post(f"/api/games/{self.game_id}/step")
        assert resp.status_code == 200
        data = resp.json()
        # 契约 GameState 字段
        assert data["game_id"] == self.game_id
        assert data["phase"] in ("night", "day", "speech", "discussion", "vote", "judgement", "game_over")
        assert isinstance(data["day"], int)
        assert isinstance(data["round"], int)
        assert data["status"] in ("waiting", "running", "finished")
        assert "winner" in data
        assert "subphase" in data
        assert isinstance(data["votes"], dict)
        assert isinstance(data["vote_results"], dict)
        assert isinstance(data["players"], list)
        assert len(data["players"]) == 12
        # public 模式下 role 必须为 null
        for p in data["players"]:
            assert p["role"] is None
            assert "player_id" in p
            assert "alive" in p
        assert isinstance(data["recent_events"], list)
        assert data["debug"] is None

    def test_vote_state_is_exposed_in_game_state(self):
        for _ in range(12):
            state = client.get(f"/api/games/{self.game_id}").json()
            if state["phase"] == "vote":
                break
            client.post(f"/api/games/{self.game_id}/step")

        vote_resp = client.post(
            f"/api/games/{self.game_id}/vote",
            params={"voter_id": "player_1", "target_id": "player_2"}
        )
        assert vote_resp.status_code == 200
        assert vote_resp.json()["success"] is True

        state_resp = client.get(f"/api/games/{self.game_id}")
        assert state_resp.status_code == 200
        data = state_resp.json()
        assert data["votes"]["player_1"] == "player_2"
        assert data["vote_results"]["player_2"] == 1

    def test_step_non_existent_game(self):
        resp = client.post("/api/games/nonexistent/step")
        assert resp.status_code == 200
        assert "error" in resp.json()


class TestPublicGameState:
    """GET /api/games/{id}/public-state — 普通观战状态"""

    def test_public_state_contains_12_players_with_personas(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]

        state_resp = client.get(f"/api/games/{game_id}/public-state")
        assert state_resp.status_code == 200
        data = state_resp.json()

        assert data["game_id"] == game_id
        assert data["status"] == "running"
        assert data["game_over"] is False
        assert data["debug"] is None
        assert data["speed"] == 1
        assert data["is_paused"] is False
        assert isinstance(data["players"], list)
        assert len(data["players"]) == 12

        for player in data["players"]:
            assert player["id"].startswith("player_")
            assert player["player_id"] == player["id"]
            assert isinstance(player["seat"], int)
            assert player["display_name"]
            assert player["avatar_key"]
            assert player["title"]
            assert player["personality"]
            assert player["speech_style"]
            assert player["short_bio"]

    def test_public_state_does_not_reveal_alive_roles_or_private_night_data(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]

        state_resp = client.get(f"/api/games/{game_id}/public-state")
        data = state_resp.json()

        forbidden_top_level = {
            "true_state",
            "seer_results",
            "wolf_team",
            "witch_has_antidote",
            "witch_has_potion",
            "night_kill_target",
            "night_heal_target",
            "night_poison_target",
            "night_guard_target",
            "wolf_votes",
        }
        assert forbidden_top_level.isdisjoint(data.keys())

        for player in data["players"]:
            assert player["role"] is None
            assert player["public_role"] is None
            assert player["role_revealed"] is False

    def test_public_state_reveals_only_eliminated_roles(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]
        engine = active_games[game_id]
        engine.state.players["player_1"].alive = False
        engine.state.eliminated_players.append("player_1")

        state_resp = client.get(f"/api/games/{game_id}/public-state")
        data = state_resp.json()
        players = {p["id"]: p for p in data["players"]}

        assert players["player_1"]["role_revealed"] is True
        assert players["player_1"]["public_role"] is not None
        assert players["player_2"]["role_revealed"] is False
        assert players["player_2"]["public_role"] is None

    def test_public_state_speech_log_focuses_on_current_day(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]
        engine = active_games[game_id]

        engine.add_event("public_speech", player_id="player_1", content="day1", day=1)
        engine.add_event("public_speech", player_id="player_2", content="day2", day=2)
        engine.phase_manager.advance_to_day()
        engine.phase_manager.day_count = 2

        state_resp = client.get(f"/api/games/{game_id}/public-state")
        data = state_resp.json()

        assert data["current_speech_day"] == 2
        assert len(data["speech_log"]) == 1
        assert data["speech_log"][0]["content"] == "day2"

    def test_public_night_end_payload_hides_private_night_actions(self):
        payload = {
            "eliminated": ["player_3"],
            "message": "夜晚结算完成",
            "night_actions": {
                "kill_target": "player_3",
                "guard_target": "player_5",
                "seer_target": "player_1",
                "wolf_votes": {"player_1": "player_3"},
            },
        }

        public_payload = _visible_event_payload("night_end", payload, "public")
        debug_payload = _visible_event_payload("night_end", payload, "debug")

        assert "night_actions" not in public_payload
        assert debug_payload["night_actions"]["kill_target"] == "player_3"

    def test_auto_night_returns_single_role_actor_for_werewolf_subphase(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]
        engine = active_games[game_id]

        engine.phase_manager.current_phase = engine.phase_manager.current_phase.__class__.NIGHT
        engine.phase_manager.night_subphase = engine.phase_manager.night_subphase.__class__.WEREWOLF_ACTION

        result = client.post(f"/api/games/{game_id}/ai/auto-night").json()

        assert result["success"] is True
        assert result["subphase"] == "werewolf_action"
        assert len(result["acted_players"]) == 1

    def test_night_resolve_eliminates_unprotected_wolf_kill_target(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]
        engine = active_games[game_id]

        engine.phase_manager.current_phase = GamePhase.NIGHT
        engine.phase_manager.night_subphase = NightPhase.NIGHT_RESOLVE
        engine.state.night_kill_target = "player_7"
        engine.state.night_heal_target = None
        engine.state.night_guard_target = None

        result = client.post(f"/api/games/{game_id}/step").json()

        assert result["phase"] == "day"
        assert "player_7" in result["eliminated_players"]
        assert "player_7" not in result["alive_players"]


class TestGameControls:
    """12 人观战控制接口"""

    def test_pause_resume_and_speed_update_public_state(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]

        pause_resp = client.post(f"/api/games/{game_id}/pause")
        assert pause_resp.status_code == 200
        assert pause_resp.json()["is_paused"] is True

        resume_resp = client.post(f"/api/games/{game_id}/resume")
        assert resume_resp.status_code == 200
        assert resume_resp.json()["is_paused"] is False

        speed_resp = client.post(f"/api/games/{game_id}/speed", json={"speed": 4})
        assert speed_resp.status_code == 200
        assert speed_resp.json()["speed"] == 4

        state_resp = client.get(f"/api/games/{game_id}/public-state")
        assert state_resp.json()["speed"] == 4

    def test_speed_rejects_unsupported_values(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]

        speed_resp = client.post(f"/api/games/{game_id}/speed", json={"speed": 3})
        assert speed_resp.status_code == 400

    def test_restart_returns_new_12_player_public_state(self):
        resp = client.post("/api/games", json={"player_count": 12})
        old_game_id = resp.json()["game_id"]

        restart_resp = client.post(f"/api/games/{old_game_id}/restart")
        assert restart_resp.status_code == 200
        data = restart_resp.json()
        assert data["game_id"] != old_game_id
        assert len(data["players"]) == 12
        assert data["phase"] == "night"
        assert data["speed"] == 1
        assert data["is_paused"] is False


class TestGameSummary:
    """GET /api/games/{id}/summary — 局后战报"""

    def test_summary_returns_shareable_report_shape(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]

        summary_resp = client.get(f"/api/games/{game_id}/summary")
        assert summary_resp.status_code == 200
        data = summary_resp.json()
        summary = data["summary"]

        assert data["game_id"] == game_id
        assert "winner" in summary
        assert isinstance(summary["key_turning_points"], list)
        assert "mvp" in summary
        assert "scapegoat" in summary
        assert "best_speech" in summary
        assert "decisive_vote" in summary
        assert isinstance(summary["role_performance"], list)
        assert len(summary["role_performance"]) == 12


class TestHealthCheck:
    def test_health_check_exposes_llm_configuration_state(self):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "llm_api_key_configured" in data
        assert "llm_model" in data
        assert "llm_base_url" in data

    def test_public_state_includes_summary_when_game_has_winner(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]
        engine = active_games[game_id]
        for player in engine.state.players.values():
            if player.role.value == "werewolf":
                player.alive = False
                engine.state.eliminated_players.append(player.player_id)

        state_resp = client.get(f"/api/games/{game_id}/public-state")
        assert state_resp.status_code == 200
        data = state_resp.json()
        assert data["game_over"] is True
        assert data["winner"] == "good"
        assert data["summary"] is not None
        assert data["summary"]["winner"] == "good"
        assert "share_text" in data["summary"]


class TestBackwardCompatibility:
    """旧接口保留兼容"""

    def test_start_endpoint_still_works(self):
        resp = client.post("/api/games/start", json={"player_count": 12})
        assert resp.status_code == 200
        assert "game_id" in resp.json()

    def test_advance_endpoint_still_works(self):
        resp = client.post("/api/games", json={"player_count": 12})
        game_id = resp.json()["game_id"]
        resp2 = client.post(f"/api/games/{game_id}/advance")
        assert resp2.status_code == 200
        assert resp2.json()["success"] is True


class TestGameEvents:
    """GET /api/games/{id}/events — 契约接口"""

    CONTRACT_TYPES = {'game_created', 'phase_changed', 'speech', 'discussion', 'vote',
                      'vote_result', 'hunter_shoot',
                      'night_action', 'death', 'memory_write', 'fallback', 'system',
                      'role_assignment'}
    CONTRACT_VISIBILITIES = {'public', 'private', 'debug'}

    def test_events_returns_normalized_format(self):
        gid = _create_and_step()
        resp = client.get(f"/api/games/{gid}/events")
        assert resp.status_code == 200
        data = resp.json()
        assert data["game_id"] == gid
        assert isinstance(data["events"], list)
        assert len(data["events"]) > 0
        for e in data["events"]:
            assert "event_id" in e
            assert e["game_id"] == gid
            assert isinstance(e["turn"], int)
            assert isinstance(e["day"], int)
            assert isinstance(e["phase"], str)
            # type 必须在契约枚举内
            assert e["type"] in self.CONTRACT_TYPES, f"unexpected type: {e['type']}"
            assert e["visibility"] in self.CONTRACT_VISIBILITIES
            assert isinstance(e["payload"], dict)
            # created_at 必须是字符串
            assert isinstance(e["created_at"], str), f"expected str, got {type(e['created_at'])}"

    def test_events_visibility_filter(self):
        gid = _create_and_step()
        resp = client.get(f"/api/games/{gid}/events?visibility=public")
        assert resp.status_code == 200
        for e in resp.json()["events"]:
            assert e["visibility"] == "public"

    def test_events_limit(self):
        gid = _create_and_step()
        resp = client.get(f"/api/games/{gid}/events?limit=5")
        assert resp.status_code == 200
        assert len(resp.json()["events"]) <= 5

    def test_events_non_existent_game(self):
        resp = client.get("/api/games/nonexistent/events")
        assert resp.status_code == 200
        assert "error" in resp.json()


class TestGameDebug:
    """GET /api/games/{id}/debug — 契约接口"""

    def test_debug_returns_contract_fields(self):
        gid = _create_and_step()
        resp = client.get(f"/api/games/{gid}/debug")
        assert resp.status_code == 200
        data = resp.json()
        assert "game_id" in data
        assert "fallback_count" in data
        assert isinstance(data["fallback_count"], int)
        assert "memory_write_count" in data
        assert isinstance(data["memory_write_count"], int)
        assert "agent_action_count" in data
        assert isinstance(data["agent_action_count"], int)
        assert "warnings" in data
        assert isinstance(data["warnings"], list)
        assert "last_agent_action" in data

    def test_debug_non_existent_game(self):
        resp = client.get("/api/games/nonexistent/debug")
        assert resp.status_code == 200
        assert "error" in resp.json()


class TestGameReview:
    """POST/GET /api/games/{id}/review — 复盘报告接口"""

    def test_generate_review_returns_summary(self):
        gid = _create_and_step()
        resp = client.post(f"/api/games/{gid}/review")
        assert resp.status_code == 200
        data = resp.json()
        assert data["game_id"] == gid
        assert "winner" in data
        assert "turning_points" in data
        assert "suggestions" in data
        assert "report_paths" in data

    def test_get_review_before_generation(self):
        gid = _create_and_step()
        resp = client.get(f"/api/games/{gid}/review")
        assert resp.status_code == 200
        data = resp.json()
        assert data["review"] is None
        assert "message" in data

    def test_get_review_after_generation(self):
        gid = _create_and_step()
        client.post(f"/api/games/{gid}/review")
        resp = client.get(f"/api/games/{gid}/review")
        assert resp.status_code == 200
        data = resp.json()
        assert data["review"] is not None
        assert "game_summary" in data["review"]

    def test_review_non_existent_game(self):
        resp = client.post("/api/games/nonexistent/review")
        assert resp.status_code == 200
        assert "error" in resp.json()
