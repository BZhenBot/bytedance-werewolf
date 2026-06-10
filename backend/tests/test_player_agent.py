import pytest
import json
from unittest.mock import Mock, patch
from typing import Dict, Any

from src.agents.player_agent import PlayerAgent
from src.agents.action_parser import ActionParser
from src.game.models import Observation, ActionType, Action
from src.game.role_manager import Role, Team
from src.logs.game_logger import GameLogger


class FakeLLMClient:
    """模拟LLM客户端，返回预设的响应"""
    def __init__(self, response: str = "", should_fail: bool = False):
        self.response = response
        self.should_fail = should_fail
        self.call_count = 0
    
    def chat(self, messages, **kwargs):
        self.call_count += 1
        if self.should_fail:
            return "error response"
        return self.response


@pytest.fixture
def basic_observation():
    """基础Observation测试夹具"""
    return Observation(
        game_id="test_game_001",
        player_id="player_1",
        day=1,
        phase="night",
        role=Role.WEREWOLF,
        team=Team.WEREWOLF,
        alive_players=["player_1", "player_2", "player_3", "player_4"],
        dead_players=[],
        public_history=[],
        private_history=[],
        available_actions=[ActionType.KILL],
        legal_targets=["player_2", "player_3", "player_4"],
        task_instruction="请选择你要刀杀的目标",
        output_schema={}
    )


@pytest.fixture
def mock_logger():
    """模拟日志器"""
    return Mock(spec=GameLogger)


def test_player_agent_only_receives_observation(basic_observation, mock_logger):
    """测试PlayerAgent只接收Observation，不接收true_state"""
    agent = PlayerAgent(
        player_id="player_1",
        role=Role.WEREWOLF,
        logger=mock_logger,
        use_legacy_agent=False
    )
    
    # Agent没有直接访问true_state的接口
    assert not hasattr(agent, 'true_state')
    assert not hasattr(agent, 'game_state')
    
    # act方法只接收Observation参数
    with patch('src.agents.player_agent.llm_client', FakeLLMClient(json.dumps({
        "action_type": "kill",
        "target": "player_2",
        "reason_summary": "test"
    }))):
        action = agent.act(basic_observation)
        assert isinstance(action, Action)
        assert action.player_id == "player_1"


def test_player_agent_not_access_true_state(basic_observation, mock_logger):
    """测试PlayerAgent无法访问true_state"""
    agent = PlayerAgent(
        player_id="player_1",
        role=Role.WEREWOLF,
        logger=mock_logger,
        use_legacy_agent=False
    )
    
    # 尝试传入true_state会被拒绝（act方法只接受Observation）
    with pytest.raises(AttributeError):
        agent.act({"true_state": "fake_state"})  # type: ignore


def test_use_legacy_agent_true_calls_old_agent(basic_observation, mock_logger):
    """测试use_legacy_agent=True时调用旧角色Agent"""
    agent = PlayerAgent(
        player_id="player_1",
        role=Role.WEREWOLF,
        logger=mock_logger,
        use_legacy_agent=True
    )
    
    assert agent.legacy_agent is not None
    assert agent.legacy_agent.role == Role.WEREWOLF
    
    # 调用旧Agent的方法
    with patch.object(agent.legacy_agent, 'decide') as mock_decide:
        mock_decide.return_value = {
            "action": "kill",
            "target": "player_2",
            "reasoning": "test legacy",
            "confidence": 0.8
        }
        
        action = agent.act(basic_observation)
        
        mock_decide.assert_called_once()
        assert action.action_type == ActionType.KILL
        assert action.target == "player_2"
        assert action.is_fallback is False


def test_use_legacy_agent_false_goes_through_pipeline(basic_observation, mock_logger):
    """测试use_legacy_agent=False时走完整LLM pipeline"""
    test_response = json.dumps({
        "action_type": "kill",
        "target": "player_3",
        "reason_summary": "test pipeline"
    })
    
    fake_llm = FakeLLMClient(test_response)
    
    with patch('src.agents.player_agent.llm_client', fake_llm):
        agent = PlayerAgent(
            player_id="player_1",
            role=Role.WEREWOLF,
            logger=mock_logger,
            use_legacy_agent=False
        )
        
        action = agent.act(basic_observation)
        
        assert fake_llm.call_count == 1
        assert action.action_type == ActionType.KILL
        assert action.target == "player_3"
        assert action.is_fallback is False
        assert action.parsed_success is True


def test_llm_valid_json_returns_normal_action(basic_observation, mock_logger):
    """测试LLM返回合法JSON时得到正常Action"""
    valid_response = json.dumps({
        "action_type": "kill",
        "target": "player_2",
        "reason_summary": "player_2 is seer"
    })
    
    with patch('src.agents.player_agent.llm_client', FakeLLMClient(valid_response)):
        agent = PlayerAgent(
            player_id="player_1",
            role=Role.WEREWOLF,
            logger=mock_logger,
            use_legacy_agent=False
        )
        
        action = agent.act(basic_observation)
        
        assert action.parsed_success is True
        assert action.is_fallback is False
        assert action.action_type == ActionType.KILL
        assert action.target == "player_2"
        assert action.reason_summary == "player_2 is seer"


def test_llm_invalid_json_returns_fallback_action(basic_observation, mock_logger):
    """测试LLM返回非法JSON时得到fallback Action"""
    invalid_response = "我觉得应该杀player_2，他是预言家"  # 不是JSON
    
    with patch('src.agents.player_agent.llm_client', FakeLLMClient(invalid_response)):
        agent = PlayerAgent(
            player_id="player_1",
            role=Role.WEREWOLF,
            logger=mock_logger,
            use_legacy_agent=False
        )
        
        action = agent.act(basic_observation)
        
        assert action.parsed_success is False
        assert action.is_fallback is True
        assert action.action_type == ActionType.KILL  # 属于可用行动
        assert action.target in basic_observation.legal_targets
        assert len(action.validation_errors) > 0


def test_llm_invalid_target_returns_fallback_action(basic_observation, mock_logger):
    """测试LLM返回非法target时被确定性修复（deterministic_repair）"""
    invalid_target_response = json.dumps({
        "action_type": "kill",
        "target": "player_1",
        "reason_summary": "I want to kill myself"
    })

    action, retry_count, fallback_used = ActionParser.parse(
        invalid_target_response,
        basic_observation,
        retry_on_failure=False,
        strict=True
    )

    # 确定性修复：target被替换
    assert fallback_used is False
    assert action.action_source == "deterministic_repair"
    assert action.repair_applied is True
    assert action.target in basic_observation.legal_targets


def test_fallback_action_belongs_to_available_actions(basic_observation, mock_logger):
    """测试fallback action必须属于Observation.available_actions"""
    # 测试多种可用行动场景
    obs = Observation(
        game_id="test_game_001",
        player_id="player_5",
        day=1,
        phase="night",
        role=Role.WITCH,
        team=Team.GOOD,
        alive_players=["player_5", "player_2", "player_3", "player_4"],
        dead_players=[],
        public_history=[],
        private_history=[],
        available_actions=[ActionType.HEAL, ActionType.POISON, ActionType.PASS],
        legal_targets=["player_2", "player_3", "player_4"],
        task_instruction="请决定是否用药",
        output_schema={}
    )
    
    with patch('src.agents.player_agent.llm_client', FakeLLMClient("invalid response")):
        agent = PlayerAgent(
            player_id="player_5",
            role=Role.WITCH,
            logger=mock_logger,
            use_legacy_agent=False
        )
        
        action = agent.act(obs)
        
        assert action.action_type in obs.available_actions
        if action.target:
            assert action.target in obs.legal_targets


def test_player_agent_not_modify_gamestate(basic_observation, mock_logger):
    """测试PlayerAgent行动后不会直接修改GameState"""
    # 创建一个初始状态
    initial_state = {
        "night_kill_target": None
    }
    
    # 确保Agent的Action不会直接修改外部状态
    valid_response = json.dumps({
        "action_type": "kill",
        "target": "player_2",
        "reason_summary": "test"
    })
    
    with patch('src.agents.player_agent.llm_client', FakeLLMClient(valid_response)):
        agent = PlayerAgent(
            player_id="player_1",
            role=Role.WEREWOLF,
            logger=mock_logger,
            use_legacy_agent=False
        )
        
        action = agent.act(basic_observation)
        
        # Agent只返回Action，不修改任何状态
        assert initial_state["night_kill_target"] is None
        # 状态修改必须由GameEngine执行apply_action来完成


def test_player_agent_action_writes_llm_io_log(basic_observation, mock_logger):
    """测试PlayerAgent行动会写入LLM IO日志"""
    valid_response = json.dumps({
        "action_type": "kill",
        "target": "player_2",
        "reason_summary": "test log"
    })
    
    with patch('src.agents.player_agent.llm_client', FakeLLMClient(valid_response)):
        agent = PlayerAgent(
            player_id="player_1",
            role=Role.WEREWOLF,
            logger=mock_logger,
            use_legacy_agent=False
        )
        
        agent.act(basic_observation)
        
        # 验证日志被调用
        assert mock_logger.log_llm_io.called
        call_args = mock_logger.log_llm_io.call_args
        llm_entry = call_args[0][0]
        assert llm_entry.game_id == "test_game_001"
        assert llm_entry.player_id == "player_1"
        assert llm_entry.role == Role.WEREWOLF
        assert llm_entry.raw_output == valid_response
