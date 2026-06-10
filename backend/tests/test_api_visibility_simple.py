import pytest
import json
from unittest.mock import patch, MagicMock
from typing import Dict, Any

from src.game.game_engine import GameEngine
from src.logs.game_logger import GameLogger
from src.communication.message_bus import MessageBus
from src.game.role_manager import Role, Team
from src.game.phase_manager import GamePhase


@pytest.fixture
def game_engine_setup():
    """测试夹具，创建游戏引擎"""
    logger = GameLogger(log_full_prompt=False)
    message_bus = MessageBus()
    engine = GameEngine(logger, message_bus, use_unified_player_agent=True)
    player_ids = [f"player_{i}" for i in range(1, 13)]
    game_id = "test_api_001"
    engine.initialize_game(player_ids, game_id)
    return engine


def test_public_view_no_hidden_info(game_engine_setup):
    """测试公共视角不返回隐藏信息"""
    engine = game_engine_setup
    visible_state = engine.get_visible_state(view_mode="public")
    
    assert "true_state" not in visible_state
    assert "game_id" in visible_state
    assert "phase" in visible_state
    assert "alive_players" in visible_state
    assert "public_history" in visible_state


def test_player_view_only_own_info(game_engine_setup):
    """测试玩家视角只返回自己的信息"""
    engine = game_engine_setup
    viewer_id = "player_1"
    visible_state = engine.get_visible_state(view_mode="player", viewer_id=viewer_id)
    
    assert "true_state" not in visible_state
    assert "viewer" in visible_state
    assert visible_state["viewer"]["player_id"] == viewer_id
    assert "role" in visible_state["viewer"]
    assert "team" in visible_state["viewer"]


def test_werewolf_view_wolf_team(game_engine_setup):
    """测试狼人视角包含狼队信息"""
    engine = game_engine_setup
    # 找到一个狼人玩家
    wolf_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.WEREWOLF:
            wolf_id = pid
            break
    if wolf_id:
        visible_state = engine.get_visible_state(view_mode="player", viewer_id=wolf_id)
        assert "wolf_team" in visible_state
        assert isinstance(visible_state["wolf_team"], list)


def test_debug_view_includes_full_state(game_engine_setup):
    """测试调试视角包含完整状态"""
    engine = game_engine_setup
    visible_state = engine.get_visible_state(view_mode="debug")
    
    assert "true_state" in visible_state
    assert "players" in visible_state["true_state"]
    assert len(visible_state["true_state"]["players"]) == 12
    for pid, player_info in visible_state["true_state"]["players"].items():
        assert "role" in player_info
        assert "alive" in player_info
        assert "team" in player_info


def test_information_filter_builds_observation(game_engine_setup):
    """测试信息过滤构建合法的 Observation"""
    engine = game_engine_setup
    player_id = "player_1"
    obs = engine.information_filter.build_observation(
        game_id=engine.game_id,
        true_state=engine.state,
        player_id=player_id,
        phase="night",
        day=1,
        public_history=[]
    )
    assert obs.game_id == engine.game_id
    assert obs.player_id == player_id
    assert obs.phase == "night"
    assert isinstance(obs.available_actions, list)
    assert len(obs.available_actions) > 0
