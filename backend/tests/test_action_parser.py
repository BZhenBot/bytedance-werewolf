import pytest
import json
from src.agents.action_parser import ActionParser
from src.game.models import Observation, ActionType
from src.game.role_manager import Role, Team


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


def test_parse_valid_json(basic_observation):
    """测试合法JSON可以正确解析"""
    raw_output = json.dumps({
        "action_type": "kill",
        "target": "player_2",
        "reason_summary": "player_2看起来像预言家，优先刀杀"
    }, ensure_ascii=False)
    
    action, retry_count, fallback_used = ActionParser.parse(raw_output, basic_observation, retry_on_failure=False)
    
    assert fallback_used is False
    assert retry_count == 0
    assert action.action_type == ActionType.KILL
    assert action.target == "player_2"
    assert action.parsed_success is True
    assert len(action.validation_errors) == 0


def test_parse_markdown_json(basic_observation):
    """测试Markdown格式的JSON可以正确解析"""
    raw_output = '''```json
{
    "action_type": "kill",
    "target": "player_3",
    "reason_summary": "player_3发言有问题，应该是神职"
}
```'''
    
    action, retry_count, fallback_used = ActionParser.parse(raw_output, basic_observation, retry_on_failure=False)
    
    assert fallback_used is False
    assert action.action_type == ActionType.KILL
    assert action.target == "player_3"


def test_parse_non_json_fallback(basic_observation):
    """测试非JSON输出触发fallback"""
    raw_output = "我觉得应该杀player_2，他是预言家。"
    
    action, retry_count, fallback_used = ActionParser.parse(raw_output, basic_observation, retry_on_failure=False)
    
    assert fallback_used is True
    assert action.is_fallback is True
    assert action.action_type == ActionType.KILL  # 应该是可用行动中的第一个
    assert action.target in basic_observation.legal_targets


def test_invalid_action_type_fallback(basic_observation):
    """测试非法action_type触发fallback"""
    raw_output = json.dumps({
        "action_type": "vote",  # 夜晚阶段不能投票
        "target": "player_2",
        "reason_summary": "我要投票出player_2"
    })
    
    action, retry_count, fallback_used = ActionParser.parse(raw_output, basic_observation, retry_on_failure=False, strict=True)
    
    assert fallback_used is True
    assert "不在当前可用行动列表中" in action.validation_errors[0]


def test_invalid_target_fallback(basic_observation):
    """测试非法target会被确定性修复（deterministic_repair）"""
    raw_output = json.dumps({
        "action_type": "kill",
        "target": "player_1",  # player_1不在legal_targets中
        "reason_summary": "我要杀player_1"
    })

    action, retry_count, fallback_used = ActionParser.parse(raw_output, basic_observation, retry_on_failure=False, strict=True)

    # 确定性修复：target被替换为legal_targets[0]
    assert fallback_used is False
    assert action.action_source == "deterministic_repair"
    assert action.repair_applied is True
    assert "target" in action.modified_fields
    assert action.target in basic_observation.legal_targets


def test_missing_required_field_fallback(basic_observation):
    """测试缺少必填字段被确定性修复（deterministic_repair）"""
    raw_output = json.dumps({
        "action_type": "kill",
        # 缺少target字段
        "reason_summary": "我要杀一个人"
    })

    action, retry_count, fallback_used = ActionParser.parse(raw_output, basic_observation, retry_on_failure=False, strict=True)

    # 确定性修复：target被注入legal_targets[0]
    assert fallback_used is False
    assert action.action_source == "deterministic_repair"
    assert action.repair_applied is True
    assert action.target in basic_observation.legal_targets


def test_fallback_action_is_valid(basic_observation):
    """测试fallback action属于可用行动"""
    # 测试多可用行动场景
    obs = Observation(
        game_id="test_game_001",
        player_id="player_1",
        day=1,
        phase="night",
        role=Role.WITCH,
        team=Team.GOOD,
        alive_players=["player_1", "player_2", "player_3", "player_4"],
        dead_players=[],
        public_history=[],
        private_history=[],
        available_actions=[ActionType.HEAL, ActionType.POISON, ActionType.PASS],
        legal_targets=["player_2", "player_3", "player_4"],
        task_instruction="请决定是否使用解药或毒药",
        output_schema={}
    )
    
    # 非法输出
    raw_output = "我不想做决定"
    
    action, _, _ = ActionParser.parse(raw_output, obs, retry_on_failure=False)
    
    assert action.action_type in obs.available_actions
    if action.target:
        assert action.target in obs.legal_targets


def test_speak_action_validation():
    """测试发言行动校验"""
    obs = Observation(
        game_id="test_game_001",
        player_id="player_1",
        day=1,
        phase="speech",
        role=Role.VILLAGER,
        team=Team.GOOD,
        alive_players=["player_1", "player_2", "player_3"],
        dead_players=[],
        public_history=[],
        private_history=[],
        available_actions=[ActionType.SPEAK],
        legal_targets=[],
        task_instruction="请发表你的发言",
        output_schema={}
    )
    
    # 缺少public_message → deterministic_repair 注入默认消息
    raw_output = json.dumps({
        "action_type": "speak",
        "reason_summary": "我是好人"
    })

    action, _, fallback_used = ActionParser.parse(raw_output, obs, retry_on_failure=False, strict=True)

    # 确定性修复：注入默认public_message
    assert fallback_used is False
    assert action.action_source == "deterministic_repair"
    assert "public_message" in action.modified_fields
    assert action.public_message is not None
    
    # 合法发言
    raw_output = json.dumps({
        "action_type": "speak",
        "public_message": "我是平民，我觉得player_2有问题",
        "reason_summary": "我怀疑player_2是狼人"
    })
    
    action, _, fallback_used = ActionParser.parse(raw_output, obs, retry_on_failure=False)
    
    assert fallback_used is False
    assert action.public_message == "我是平民，我觉得player_2有问题"
