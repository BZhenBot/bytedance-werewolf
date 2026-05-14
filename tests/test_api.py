"""REST API 端点测试"""

import os
import sys
import json

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.main import app

client = TestClient(app)


class TestHealth:
    def test_health_ok(self):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


class TestGamesAPI:
    def test_list_games(self):
        r = client.get("/api/games")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        if data:
            g = data[0]
            assert "game_id" in g
            assert "winner" in g
            assert "total_rounds" in g
            assert "player_count" in g

    def test_list_games_with_limit(self):
        r = client.get("/api/games?limit=5")
        assert r.status_code == 200
        data = r.json()
        assert len(data) <= 5

    def test_get_game_detail(self):
        r = client.get("/api/games/game_001")
        assert r.status_code == 200
        g = r.json()
        assert g["game_id"] == "game_001"
        assert "winner" in g
        assert "players" in g
        assert len(g["players"]) == 6
        assert "events" in g

    def test_get_game_404(self):
        r = client.get("/api/games/nonexistent_999")
        assert r.status_code == 404

    def test_get_game_events(self):
        r = client.get("/api/games/game_001/events")
        assert r.status_code == 200
        events = r.json()
        assert isinstance(events, list)
        if events:
            e = events[0]
            assert "event_type" in e
            assert "round" in e
            assert "phase" in e
            assert "data" in e

    def test_get_game_events_404(self):
        r = client.get("/api/games/nonexistent_999/events")
        assert r.status_code == 404


class TestAgentsAPI:
    def test_list_agents(self):
        r = client.get("/api/agents")
        assert r.status_code == 200
        agents = r.json()
        assert isinstance(agents, list)
        assert len(agents) == 6
        for a in agents:
            assert "agent_id" in a
            assert "total_games" in a
            assert "win_rate" in a
            assert "roles_played" in a

    def test_get_agent_profile(self):
        r = client.get("/api/agents/player_0/profile")
        assert r.status_code == 200
        p = r.json()
        assert p["agent_id"] == "player_0"
        assert "total_games" in p
        assert "overall_win_rate" in p
        assert "role_stats" in p

    def test_get_agent_profile_404(self):
        r = client.get("/api/agents/player_X/profile")
        assert r.status_code == 404

    def test_all_agent_ids_work(self):
        for pid in ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]:
            r = client.get(f"/api/agents/{pid}/profile")
            assert r.status_code == 200
            assert r.json()["agent_id"] == pid


class TestMemoryAPI:
    def test_get_memory_overview(self):
        r = client.get("/api/memory")
        assert r.status_code == 200
        data = r.json()
        assert "total_entries" in data
        assert "entries_by_agent" in data
        assert "entries_by_category" in data
        assert "recent_entries" in data

    def test_get_memory_with_agent_filter(self):
        r = client.get("/api/memory?agent_id=player_0")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data["recent_entries"], list)

    def test_get_memory_with_limit(self):
        r = client.get("/api/memory?limit=5")
        assert r.status_code == 200
        data = r.json()
        assert len(data["recent_entries"]) <= 5


class TestMetricsAPI:
    def test_get_summary(self):
        r = client.get("/api/metrics/summary")
        assert r.status_code == 200
        data = r.json()
        assert "total_games" in data
        assert "good_win_rate" in data
        assert "wolf_win_rate" in data
        assert "avg_rounds_per_game" in data
        assert "games_by_winner" in data

    def test_summary_values_plausible(self):
        r = client.get("/api/metrics/summary")
        assert r.status_code == 200
        data = r.json()
        assert data["total_games"] >= 0
        assert 0.0 <= data["good_win_rate"] <= 1.0
        assert 0.0 <= data["wolf_win_rate"] <= 1.0
        total_wins = data["games_by_winner"]["good"] + data["games_by_winner"]["wolf"]
        assert total_wins == data["total_games"]


class TestReportsAPI:
    def test_get_final_report(self):
        r = client.get("/api/reports/final")
        assert r.status_code == 200
        data = r.json()
        assert "total_games" in data
        assert "good_wins" in data
        assert "wolf_wins" in data
        assert "agent_profiles" in data
        assert "generated_at" in data
        assert len(data["agent_profiles"]) == 6

    def test_get_final_report_md(self):
        r = client.get("/api/reports/final-report")
        assert r.status_code == 200
        assert len(r.text) > 0
        assert "狼人杀" in r.text

    def test_get_memory_summary_md(self):
        r = client.get("/api/reports/memory-summary")
        assert r.status_code == 200
        assert len(r.text) > 0
