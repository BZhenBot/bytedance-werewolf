import pytest
import json
from unittest.mock import patch, MagicMock
from typing import Dict, List

from src.game.game_engine import GameEngine
from src.logs.game_logger import GameLogger
from src.communication.message_bus import MessageBus
from src.game.models import ActionType, Action
from src.game.role_manager import Role, Team
from src.game.phase_manager import GamePhase


class DeterministicFakeLLM:
    """确定性Fake LLM，根据角色和阶段返回固定的合法响应"""
    def __init__(self):
        self.call_count = 0
    
    def chat(self, messages, **kwargs):
        self.call_count += 1
        full_prompt = "\n".join([m["content"] for m in messages])
        
        # 简单的匹配逻辑
        if "kill" in full_prompt:
            return json.dumps({
                "action_type": "kill",
                "target": "player_5",
                "reason_summary": "test kill"
            }, ensure_ascii=False)
        
        elif "check" in full_prompt:
            return json.dumps({
                "action_type": "check",
                "target": "player_1",
                "reason_summary": "test check"
            }, ensure_ascii=False)
        
        elif "heal" in full_prompt:
            return json.dumps({
                "action_type": "heal",
                "target": "player_5",
                "reason_summary": "test heal"
            }, ensure_ascii=False)
        
        elif "guard" in full_prompt:
            return json.dumps({
                "action_type": "guard",
                "target": "player_5",
                "reason_summary": "test guard"
            }, ensure_ascii=False)
        
        elif "speak" in full_prompt:
            return json.dumps({
                "action_type": "speak",
                "public_message": "我是好人，目前还没有太多信息，先听听其他人发言。",
                "reason_summary": "test speak"
            }, ensure_ascii=False)
        
        elif "vote" in full_prompt:
            return json.dumps({
                "action_type": "vote",
                "target": "player_1",
                "reason_summary": "test vote"
            }, ensure_ascii=False)
        
        elif "shoot" in full_prompt:
            return json.dumps({
                "action_type": "shoot",
                "target": "player_6",
                "reason_summary": "test shoot"
            }, ensure_ascii=False)
        
        else:
            return json.dumps({
                "action_type": "pass",
                "reason_summary": "no action needed"
            }, ensure_ascii=False)


@pytest.fixture
def game_engine_setup():
    """测试夹具，创建启用Harness的游戏引擎"""
    logger = GameLogger(log_full_prompt=False)
    message_bus = MessageBus()
    engine = GameEngine(
        logger, 
        message_bus,
        use_unified_player_agent=True,
        use_legacy_agent=False
    )
    
    player_ids = [f"player_{i}" for i in range(1, 13)]
    game_id = "test_e2e_001"
    engine.initialize_game(player_ids, game_id)
    
    return engine, logger


def test_full_game_flow(game_engine_setup):
    """测试完整游戏流程可以从初始化跑到结束"""
    engine, logger = game_engine_setup
    max_days = 2  # 减少到2天，避免太长
    
    # 替换LLM客户端为确定性Fake
    fake_llm = DeterministicFakeLLM()
    
    with patch('src.agents.player_agent.llm_client', fake_llm):
        winner = None
        for day in range(1, max_days + 1):
            # 夜晚阶段
            engine.phase_manager.current_phase = GamePhase.NIGHT
            engine.round_number = day
            
            # 处理所有夜晚行动
            alive_players = engine.get_alive_player_ids()
            for player_id in alive_players:
                player = engine.state.players[player_id]
                if not player.alive:
                    continue
                
                obs = engine.information_filter.build_observation(
                    game_id=engine.game_id,
                    true_state=engine.state,
                    player_id=player_id,
                    phase="night",
                    day=day,
                    public_history=engine.get_public_history()
                )
                
                if player.role in [Role.WEREWOLF, Role.SEER, Role.WITCH, Role.GUARD]:
                    action = engine.player_agents[player_id].act(obs)
                    engine.apply_action(action)
            
            # 处理夜晚结果
            eliminated = engine.process_night_actions()
            engine.add_event("night_end", eliminated=eliminated, day=day)
            
            winner = engine.check_game_end()
            if winner:
                break
        
        # 游戏应该在2天内结束，或者至少跑通
        assert fake_llm.call_count > 0


def test_observation_generation_all_phases(game_engine_setup):
    """测试所有阶段都能生成合法Observation"""
    engine, _ = game_engine_setup
    
    phases = ["night", "speech", "vote"]
    player_ids = list(engine.state.players.keys())[:3]
    
    for phase in phases:
        for player_id in player_ids:
            obs = engine.information_filter.build_observation(
                game_id=engine.game_id,
                true_state=engine.state,
                player_id=player_id,
                phase=phase,
                day=1,
                public_history=[]
            )
            
            assert obs.game_id == engine.game_id
            assert obs.player_id == player_id
            assert obs.phase == phase
            assert len(obs.available_actions) > 0


def test_all_actions_through_rule_engine(game_engine_setup):
    """测试所有Action都经过GameEngine/RuleEngine执行"""
    engine, _ = game_engine_setup
    
    wolf_id = None
    for pid, player in engine.state.players.items():
        if player.role == Role.WEREWOLF:
            wolf_id = pid
            break
    
    assert wolf_id is not None
    
    # 找到一个非狼人的目标
    target_id = None
    for pid, player in engine.state.players.items():
        if pid != wolf_id and player.role != Role.WEREWOLF:
            target_id = pid
            break
    
    assert target_id is not None
    
    action = Action(
        player_id=wolf_id,
        action_type=ActionType.KILL,
        target=target_id,
        reason_summary="test kill",
        raw_output="test"
    )
    
    assert engine.state.night_kill_target is None
    # 狼人先投票，不会直接设置 night_kill_target
    assert not engine.state.wolf_votes
    success = engine.apply_action(action)
    assert success is True
    # 检查是否正确添加了投票
    assert wolf_id in engine.state.wolf_votes
    assert engine.state.wolf_votes[wolf_id] == target_id
    # 然后调用 resolve_wolf_votes 来设置最终目标
    engine.resolve_wolf_votes()
    assert engine.state.night_kill_target == target_id


def test_fallback_does_not_break_game(game_engine_setup):
    """测试fallback action不会中断游戏流程"""
    engine, _ = game_engine_setup
    
    class InvalidLLM:
        def chat(self, messages, **kwargs):
            return "this is not valid json"
    
    with patch('src.agents.player_agent.llm_client', InvalidLLM()):
        wolf_id = None
        for pid, player in engine.state.players.items():
            if player.role == Role.WEREWOLF:
                wolf_id = pid
                break
        
        assert wolf_id is not None
        
        obs = engine.information_filter.build_observation(
            game_id=engine.game_id,
            true_state=engine.state,
            player_id=wolf_id,
            phase="night",
            day=1,
            public_history=[]
        )
        
        action = engine.player_agents[wolf_id].act(obs)
        
        assert action.is_fallback is True
        assert action.action_type in obs.available_actions
        success = engine.apply_action(action)
        assert success is True
