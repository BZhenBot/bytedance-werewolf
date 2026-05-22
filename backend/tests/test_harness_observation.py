import pytest
from typing import Dict, List
from src.game.game_engine import GameEngine
from src.game.models import GameState
from src.game.role_manager import Role, RoleManager, Player
from src.communication.information_filter import InformationFilter
from src.communication.information_control import InformationControl
from src.logs.game_logger import GameLogger
from src.communication.message_bus import MessageBus


@pytest.fixture
def game_setup():
    """测试夹具，创建一个初始化好的游戏"""
    logger = GameLogger()
    message_bus = MessageBus()
    engine = GameEngine(logger, message_bus)
    
    player_ids = [f"player_{i}" for i in range(1, 13)]
    game_id = "test_game_001"
    engine.initialize_game(player_ids, game_id)
    
    return engine


def test_villager_observation_no_hidden_info(game_setup):
    """测试村民Observation不包含隐藏信息"""
    engine = game_setup
    info_filter = InformationFilter(InformationControl())
    
    # 找到一个村民玩家
    villager_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.VILLAGER:
            villager_id = pid
            break
    
    assert villager_id is not None
    
    observation = info_filter.build_observation(
        game_id="test_game_001",
        true_state=engine.state,
        player_id=villager_id,
        phase="night",
        day=1,
        public_history=[]
    )
    
    # 村民看不到狼队友
    assert "wolf_team" not in observation.role_specific_info
    # 村民看不到预言家查验结果
    assert "seer_results" not in observation.role_specific_info
    # 村民看不到女巫药品状态
    assert "has_antidote" not in observation.role_specific_info
    assert "has_potion" not in observation.role_specific_info
    # 村民看不到守卫守护记录
    assert "last_guard_target" not in observation.role_specific_info
    # 村民看不到猎人开枪状态
    assert "has_shoot_ability" not in observation.role_specific_info
    # Observation不包含完整true_state
    assert not hasattr(observation, 'true_state')


def test_werewolf_observation_includes_wolf_team(game_setup):
    """测试狼人Observation包含狼队友信息"""
    engine = game_setup
    info_filter = InformationFilter(InformationControl())
    
    # 找到一个狼人玩家
    wolf_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.WEREWOLF:
            wolf_id = pid
            break
    
    assert wolf_id is not None
    
    observation = info_filter.build_observation(
        game_id="test_game_001",
        true_state=engine.state,
        player_id=wolf_id,
        phase="night",
        day=1,
        public_history=[]
    )
    
    # 狼人能看到狼队友
    assert "wolf_team" in observation.role_specific_info
    wolf_team = observation.role_specific_info["wolf_team"]
    assert len(wolf_team) == 4  # 12人局4个狼人
    assert wolf_id in wolf_team
    # 狼人看不到其他角色的私有信息
    assert "seer_results" not in observation.role_specific_info


def test_seer_observation_includes_check_results(game_setup):
    """测试预言家Observation包含自己的查验结果"""
    engine = game_setup
    info_filter = InformationFilter(InformationControl())
    
    # 找到预言家
    seer_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.SEER:
            seer_id = pid
            break
    
    assert seer_id is not None
    
    # 添加一个查验结果
    test_target = "player_1"
    engine.state.seer_results[test_target] = Role.WEREWOLF
    
    observation = info_filter.build_observation(
        game_id="test_game_001",
        true_state=engine.state,
        player_id=seer_id,
        phase="night",
        day=1,
        public_history=[]
    )
    
    # 预言家能看到自己的查验结果
    assert "seer_results" in observation.role_specific_info
    assert test_target in observation.role_specific_info["seer_results"]
    assert observation.role_specific_info["seer_results"][test_target] == "werewolf"


def test_witch_observation_includes_potion_status(game_setup):
    """测试女巫Observation包含药品状态"""
    engine = game_setup
    info_filter = InformationFilter(InformationControl())
    
    # 找到女巫
    witch_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.WITCH:
            witch_id = pid
            break
    
    assert witch_id is not None
    
    # 设置夜晚被杀目标
    engine.state.night_kill_target = "player_2"
    
    observation = info_filter.build_observation(
        game_id="test_game_001",
        true_state=engine.state,
        player_id=witch_id,
        phase="night",
        day=1,
        public_history=[]
    )
    
    # 女巫能看到药品状态
    assert "has_antidote" in observation.role_specific_info
    assert "has_potion" in observation.role_specific_info
    assert observation.role_specific_info["has_antidote"] is True
    assert observation.role_specific_info["has_potion"] is True
    # 女巫能看到夜晚被杀目标
    assert "night_kill_target" in observation.role_specific_info
    assert observation.role_specific_info["night_kill_target"] == "player_2"


def test_guard_observation_includes_last_guard_target(game_setup):
    """测试守卫Observation包含上次守护目标"""
    engine = game_setup
    info_filter = InformationFilter(InformationControl())
    
    # 找到守卫
    guard_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.GUARD:
            guard_id = pid
            break
    
    assert guard_id is not None
    
    # 设置上次守护目标
    engine.state.guard_last_target = "player_3"
    
    observation = info_filter.build_observation(
        game_id="test_game_001",
        true_state=engine.state,
        player_id=guard_id,
        phase="night",
        day=2,
        public_history=[]
    )
    
    # 守卫能看到上次守护目标
    assert "last_guard_target" in observation.role_specific_info
    assert observation.role_specific_info["last_guard_target"] == "player_3"


def test_public_view_no_hidden_info(game_setup):
    """测试public视角不返回隐藏信息"""
    engine = game_setup
    
    public_state = engine.get_visible_state(view_mode="public")
    
    # public视角没有玩家角色信息
    assert "players" not in public_state
    assert "true_state" not in public_state
    # 只有基础公开信息
    assert "game_id" in public_state
    assert "day" in public_state
    assert "phase" in public_state
    assert "alive_players" in public_state
    assert "dead_players" in public_state
    assert "public_history" in public_state


def test_player_view_only_own_info(game_setup):
    """测试player视角只返回自己的信息"""
    engine = game_setup
    
    # 找一个村民
    villager_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.VILLAGER:
            villager_id = pid
            break
    
    assert villager_id is not None
    
    player_state = engine.get_visible_state(view_mode="player", viewer_id=villager_id)
    
    # 能看到自己的身份
    assert "viewer" in player_state
    assert player_state["viewer"]["player_id"] == villager_id
    assert player_state["viewer"]["role"] == "villager"
    # 看不到其他玩家的身份
    assert "players" not in player_state
    assert "true_state" not in player_state


def test_debug_view_includes_full_state(game_setup):
    """测试debug视角返回完整信息"""
    engine = game_setup
    
    debug_state = engine.get_visible_state(view_mode="debug")
    
    # debug视角有完整true_state
    assert "true_state" in debug_state
    assert "players" in debug_state["true_state"]
    # 能看到所有玩家的身份
    assert len(debug_state["true_state"]["players"]) == 12
    for pid, player_info in debug_state["true_state"]["players"].items():
        assert "role" in player_info
        assert "alive" in player_info
        assert "team" in player_info
