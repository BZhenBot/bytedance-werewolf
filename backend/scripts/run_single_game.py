#!/usr/bin/env python3
import argparse
import json
import uuid
import time
import random
from typing import Dict, Any
from unittest.mock import patch
import sys
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.game.game_engine import GameEngine
from src.logs.game_logger import GameLogger
from src.communication.message_bus import MessageBus
from src.game.models import ActionType, Observation
from src.game.role_manager import Role, Team
from src.game.phase_manager import GamePhase


class SmartFakeLLMClient:
    """模拟LLM客户端，智能地根据Observation返回合法响应"""
    def __init__(self, seed: int = None):
        if seed is not None:
            random.seed(seed)
        self.call_count = 0
        self.last_observation: Optional[Observation] = None
    
    def set_observation(self, observation: Observation):
        self.last_observation = observation
    
    def chat(self, messages, **kwargs):
        self.call_count += 1
        
        if not self.last_observation:
            return json.dumps({
                "action_type": "pass",
                "reason_summary": "no action needed"
            }, ensure_ascii=False)
        
        obs = self.last_observation
        
        available_str = str([a.value for a in obs.available_actions])
        
        action_type = obs.available_actions[0]
        
        result = {"action_type": action_type.value, "reason_summary": "auto generated fake LLM action"}
        
        if action_type in [ActionType.KILL, ActionType.CHECK, ActionType.HEAL, ActionType.POISON, ActionType.GUARD, ActionType.SHOOT, ActionType.VOTE]:
            if obs.legal_targets:
                target = random.choice(obs.legal_targets)
                result["target"] = target
        
        if action_type == ActionType.SPEAK:
            result["public_message"] = "我是好人，目前还没有太多信息，先听听其他人的发言。"
        
        return json.dumps(result, ensure_ascii=False)


def run_single_game(
    use_legacy_agent: bool = False,
    use_real_llm: bool = False,
    max_days: int = 10,
    seed: int = None,
    log_dir: str = "logs"
) -> Dict[str, Any]:
    """运行单局游戏"""
    game_id = str(uuid.uuid4())[:8]
    print(f"开始游戏，Game ID: {game_id}")
    
    # 初始化组件
    logger = GameLogger(log_dir=log_dir, log_full_prompt=False)
    message_bus = MessageBus()
    engine = GameEngine(
        logger=logger,
        message_bus=message_bus,
        use_unified_player_agent=True,
        use_legacy_agent=use_legacy_agent
    )
    
    # 初始化12人局
    player_ids = [f"player_{i}" for i in range(1, 13)]
    engine.initialize_game(player_ids, game_id)
    
    # 替换LLM客户端
    fake_llm = SmartFakeLLMClient(seed=seed)
    llm_patch = None
    if not use_real_llm:
        llm_patch = patch('src.agents.player_agent.llm_client', fake_llm)
        llm_patch.start()
    
    start_time = time.time()
    winner = None
    total_days = 0
    total_actions = 0
    fallback_count = 0
    invalid_action_count = 0
    llm_error_count = 0
    
    try:
        for day in range(1, max_days + 1):
            total_days = day
            print(f"\n=== 第 {day} 天 ===")
            
            # 夜晚阶段
            print("进入夜晚阶段...")
            engine.phase_manager.current_phase = GamePhase.NIGHT
            engine.round_number = day
            
            # 处理夜间行动
            alive_players = engine.get_alive_player_ids()
            for player_id in alive_players:
                player = engine.state.players[player_id]
                if not player.alive:
                    continue
                
                # 生成Observation
                obs = engine.information_filter.build_observation(
                    game_id=game_id,
                    true_state=engine.state,
                    player_id=player_id,
                    phase="night",
                    day=day,
                    public_history=engine.get_public_history()
                )
                fake_llm.set_observation(obs)
                
                # 只处理有夜间技能的角色
                if player.role in [Role.WEREWOLF, Role.SEER, Role.WITCH, Role.GUARD]:
                    print(f"\n🎯 {player_id} ({player.role.value}) 正在行动...")
                    action = engine.player_agents[player_id].act(obs)
                    total_actions += 1
                    
                    # 打印行动详情
                    print(f"   🔸 行动类型: {action.action_type.value}")
                    if action.target:
                        print(f"   🎯 目标: {action.target}")
                    if action.reason_summary:
                        print(f"   💭 推理: {action.reason_summary}")
                    
                    if action.is_fallback:
                        fallback_count += 1
                        print(f"   ⚠️  使用了Fallback")
                    if not action.parsed_success:
                        invalid_action_count += 1
                        print(f"   ⚠️  行动解析失败")
                    
                    success = engine.apply_action(action)
                    if not success:
                        invalid_action_count += 1
                        print(f"   ❌ 行动应用失败")
                    else:
                        print(f"   ✅ 行动应用成功")
            
            # 结算夜晚
            eliminated = engine.process_night_actions()
            print(f"夜晚结束，出局玩家: {eliminated}")
            
            # 检查游戏结束
            winner = engine.check_game_end()
            if winner:
                print(f"游戏结束！{winner.value} 获胜")
                break
            
            # 白天阶段
            print("进入白天阶段...")
            engine.phase_manager.current_phase = GamePhase.DAY
            
            # 发言阶段
            print("\n📢 进入发言阶段...")
            engine.phase_manager.current_phase = GamePhase.SPEECH
            for player_id in engine.get_alive_player_ids():
                player = engine.state.players[player_id]
                print(f"\n🎤 {player_id} ({player.role.value}) 正在发言...")
                
                obs = engine.information_filter.build_observation(
                    game_id=game_id,
                    true_state=engine.state,
                    player_id=player_id,
                    phase="speech",
                    day=day,
                    public_history=engine.get_public_history()
                )
                fake_llm.set_observation(obs)
                
                action = engine.player_agents[player_id].act(obs)
                total_actions += 1
                
                if action.reason_summary:
                    print(f"   💭 推理: {action.reason_summary}")
                
                if action.is_fallback:
                    fallback_count += 1
                    print(f"   ⚠️  使用了Fallback")
                if not action.parsed_success:
                    invalid_action_count += 1
                    print(f"   ⚠️  行动解析失败")
                
                success = engine.apply_action(action)
                if success and action.public_message:
                    print(f"   📢 发言内容: {action.public_message}")
            
            # 投票阶段
            print("\n🗳️  进入投票阶段...")
            engine.phase_manager.current_phase = GamePhase.VOTE
            engine.clear_votes()
            
            for player_id in engine.get_alive_player_ids():
                player = engine.state.players[player_id]
                print(f"\n📋 {player_id} ({player.role.value}) 正在投票...")
                
                obs = engine.information_filter.build_observation(
                    game_id=game_id,
                    true_state=engine.state,
                    player_id=player_id,
                    phase="vote",
                    day=day,
                    public_history=engine.get_public_history()
                )
                fake_llm.set_observation(obs)
                
                action = engine.player_agents[player_id].act(obs)
                total_actions += 1
                
                print(f"   🔸 行动类型: {action.action_type.value}")
                if action.target:
                    print(f"   🎯 投票目标: {action.target}")
                if action.reason_summary:
                    print(f"   💭 推理: {action.reason_summary}")
                
                if action.is_fallback:
                    fallback_count += 1
                    print(f"   ⚠️  使用了Fallback")
                if not action.parsed_success:
                    invalid_action_count += 1
                    print(f"   ⚠️  行动解析失败")
                
                success = engine.apply_action(action)
                if not success:
                    invalid_action_count += 1
                    print(f"   ❌ 投票失败")
                else:
                    print(f"   ✅ 投票成功")
            
            # 结算投票
            eliminated = engine.process_vote()
            print(f"投票结束，出局玩家: {eliminated}")
            
            if eliminated:
                # 处理猎人开枪
                eliminated_player = engine.state.players[eliminated]
                if eliminated_player.role == Role.HUNTER and engine.state.hunter_has_shoot:
                    print(f"{eliminated}是猎人，正在选择开枪目标...")
                    engine.phase_manager.current_phase = GamePhase.HUNTER_SHOOT
                    obs = engine.information_filter.build_observation(
                        game_id=game_id,
                        true_state=engine.state,
                        player_id=eliminated,
                        phase="hunter_shoot",
                        day=day,
                        public_history=engine.get_public_history()
                    )
                    fake_llm.set_observation(obs)
                    
                    action = engine.player_agents[eliminated].act(obs)
                    total_actions += 1
                    
                    if action.action_type == ActionType.SHOOT and action.target:
                        engine.process_hunter_shoot(eliminated, action.target)
                        print(f"猎人开枪带走了: {action.target}")
            
            # 检查游戏结束
            winner = engine.check_game_end()
            if winner:
                print(f"游戏结束！{winner.value} 获胜")
                break
        
        if not winner:
            print(f"游戏超过最大天数{max_days}，强制结束")
    
    except Exception as e:
        print(f"游戏运行出错: {e}")
        import traceback
        traceback.print_exc()
        llm_error_count += 1
    
    finally:
        if llm_patch:
            llm_patch.stop()
    
    # 计算统计信息
    duration_ms = int((time.time() - start_time) * 1000)
    winner_value = winner.value if winner else "draw"
    
    # 保存游戏总结
    summary = {
        "game_id": game_id,
        "winner": winner_value,
        "total_days": total_days,
        "total_actions": total_actions,
        "fallback_count": fallback_count,
        "invalid_action_count": invalid_action_count,
        "llm_error_count": llm_error_count,
        "duration_ms": duration_ms,
        "use_legacy_agent": use_legacy_agent,
        "use_real_llm": use_real_llm,
        "seed": seed,
        "log_path": f"{log_dir}/{game_id}.json"
    }
    
    # 如果使用真实 LLM，添加 token 和费用统计
    if use_real_llm:
        from src.agents.llm_integration import llm_client
        llm_stats = llm_client.get_statistics()
        summary.update(llm_stats)
    
    # 写入总结文件
    summary_path = f"{log_dir}/{game_id}_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    # 如果使用了真实 LLM，保存 LLM 调用日志
    if use_real_llm:
        from src.agents.llm_integration import llm_client
        
        # 保存完整版本（包含输入输出）
        full_llm_log_path = f"{log_dir}/{game_id}_llm_full.json"
        with open(full_llm_log_path, 'w') as f:
            json.dump({
                'game_id': game_id,
                'total_prompt_tokens': llm_client.total_prompt_tokens,
                'total_completion_tokens': llm_client.total_completion_tokens,
                'total_tokens': llm_client.total_tokens,
                'calls': llm_client.llm_call_history
            }, f, indent=2, ensure_ascii=False)
        
        # 保存只包含输出的版本
        output_only_log_path = f"{log_dir}/{game_id}_llm_output.json"
        output_only_calls = []
        for call in llm_client.llm_call_history:
            output_only_calls.append({
                'timestamp': call['timestamp'],
                'model': call['model'],
                'output': call['output'],
                'prompt_tokens': call['prompt_tokens'],
                'completion_tokens': call['completion_tokens'],
                'total_tokens': call['total_tokens'],
                'latency_ms': call['latency_ms']
            })
        
        with open(output_only_log_path, 'w') as f:
            json.dump({
                'game_id': game_id,
                'total_prompt_tokens': llm_client.total_prompt_tokens,
                'total_completion_tokens': llm_client.total_completion_tokens,
                'total_tokens': llm_client.total_tokens,
                'calls': output_only_calls
            }, f, indent=2, ensure_ascii=False)
    
    # 获取 token 统计
    from src.agents.llm_integration import llm_client
    print(f"\n{'='*80}")
    print(f"🎮 游戏结束！")
    print(f"{'='*80}")
    print(f"📁 日志文件:")
    print(f"   📊 游戏总结: {summary_path}")
    print(f"   📜 完整日志: {log_dir}/{game_id}.json")
    if use_real_llm:
        print(f"   🧠 LLM完整日志: {log_dir}/{game_id}_llm_full.json")
        print(f"   🧠 LLM输出日志: {log_dir}/{game_id}_llm_output.json")
    print(f"🏆 获胜方: {winner_value}")
    print(f"📅 总天数: {total_days}")
    print(f"🎯 总行动数: {total_actions}")
    print(f"⚠️  Fallback次数: {fallback_count}")
    print(f"❌ 非法行动次数: {invalid_action_count}")
    print(f"⏱️  耗时: {duration_ms}ms")
    
    if use_real_llm:
        from src.agents.llm_integration import llm_client
        llm_stats = llm_client.get_statistics()
        print(f"\n💰 Token 使用统计:")
        print(f"   📥 输入 Token: {llm_stats['total_prompt_tokens']}")
        print(f"   📤 输出 Token: {llm_stats['total_completion_tokens']}")
        print(f"   📊 总 Token: {llm_stats['total_tokens']}")
        print(f"   📞 调用次数: {llm_stats['llm_call_count']}")
        print(f"   ⏱️  平均延迟: {llm_stats['average_latency_ms']}ms")
        print(f"   💡 平均每次调用 Token: {llm_stats['average_tokens_per_action']}")
        print(f"   💸 估算费用: ¥{llm_stats['estimated_cost']:.4f}")
    
    print(f"{'='*80}\n")
    
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="运行单局狼人杀游戏")
    parser.add_argument("--use-legacy-agent", action="store_true", default=False, help="是否使用旧角色Agent")
    parser.add_argument("--use-real-llm", action="store_true", default=False, help="是否使用真实LLM调用")
    parser.add_argument("--max-days", type=int, default=10, help="最大天数")
    parser.add_argument("--seed", type=int, default=None, help="随机种子")
    parser.add_argument("--log-dir", type=str, default="logs", help="日志目录")
    
    args = parser.parse_args()
    
    run_single_game(
        use_legacy_agent=args.use_legacy_agent,
        use_real_llm=args.use_real_llm,
        max_days=args.max_days,
        seed=args.seed,
        log_dir=args.log_dir
    )
