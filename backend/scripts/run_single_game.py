#!/usr/bin/env python3
import argparse
import json
import uuid
import time
import random
from typing import Dict, Any, Optional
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
from src.agents.harness import AgentHarness
from src.agents.harness.agent_identity import GameSeatAssignment
from src.agents.player_agent import PlayerAgent
from src.agents.registry import get_agent_registry
from src.db.repositories import GameRepository, safe_db_write


def _persist_game_run_config(game_id: str, config: Dict[str, Any]) -> None:
    def write(db):
        GameRepository(db).update_game_config(game_id, config)

    safe_db_write(write)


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
    log_dir: str = "logs",
    use_harness: bool = True,
    enable_persistent_memory: bool = True,
    agent_ids: Optional[list[str]] = None,
    run_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """运行单局游戏"""
    # 验证冲突
    if use_harness and use_legacy_agent:
        raise ValueError("use_harness=True 与 use_legacy_agent=True 冲突")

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

    # 初始化AgentHarness
    from src.agents.llm_integration import llm_client as llm_client_instance, require_real_llm_configured
    if use_real_llm:
        require_real_llm_configured(llm_client_instance)
    harness = AgentHarness(
        log_dir=log_dir,
        witch_can_see_kill_target=True,
        llm_client=llm_client_instance if use_real_llm else None,
        logger=logger,
    )

    # 初始化12人局 + 预设Agent分配
    player_ids = [f"player_{i}" for i in range(1, 13)]
    registry = get_agent_registry()
    selected_agent_ids, selection_warnings = registry.validate_selection(
        agent_ids,
        len(player_ids),
        allow_duplicates=False,
    )
    agent_assignments = dict(zip(player_ids, selected_agent_ids))
    agent_profiles = {agent_id: registry.get_agent(agent_id) or {} for agent_id in selected_agent_ids}

    engine.initialize_game(
        player_ids,
        game_id,
        agent_assignments=agent_assignments,
        agent_profiles=agent_profiles,
        player_types={player_id: "ai" for player_id in player_ids},
    )

    # 创建座位分配并设置到harness
    seat_assignment = GameSeatAssignment(game_id=game_id, seat_map=agent_assignments)
    harness.set_seat_assignment(seat_assignment)
    harness.set_agent_metadata(agent_profiles)
    if selection_warnings:
        print(f"Agent选择提示: {selection_warnings}")

    # 替换PlayerAgent为harness版本
    for pid in player_ids:
        role = engine.state.players[pid].role
        engine.player_agents[pid] = PlayerAgent(
            player_id=pid,
            role=role,
            logger=logger,
            use_legacy_agent=use_legacy_agent,
            harness=harness,
        )

    # 替换LLM客户端
    fake_llm = SmartFakeLLMClient(seed=seed)
    if not use_real_llm:
        harness.llm_client = fake_llm
    llm_patch = None
    if not use_real_llm:
        llm_patch = patch('src.agents.player_agent.llm_client', fake_llm)
        llm_patch.start()

    from src.agents.llm_integration import llm_client
    _persist_game_run_config(game_id, {
        "use_real_llm": use_real_llm,
        "model_name": getattr(llm_client, "model", None) if use_real_llm else "FakeLLM",
        "llm_base_url": getattr(llm_client, "base_url", None) if use_real_llm else None,
        "max_days": max_days,
        "use_harness": use_harness,
        "use_legacy_agent": use_legacy_agent,
        "enable_persistent_memory": enable_persistent_memory,
        "agent_ids": selected_agent_ids,
        "agent_assignments": agent_assignments,
        **(run_config or {}),
    })
    llm_baseline = {
        "total_prompt_tokens": getattr(llm_client, "total_prompt_tokens", 0),
        "total_completion_tokens": getattr(llm_client, "total_completion_tokens", 0),
        "total_tokens": getattr(llm_client, "total_tokens", 0),
        "call_count": len(getattr(llm_client, "llm_call_history", [])),
        "latency_count": len(getattr(llm_client, "latency_list", [])),
    }

    start_time = time.time()
    winner = None
    total_days = 0
    total_actions = 0
    fallback_count = 0
    invalid_action_count = 0
    llm_error_count = 0
    # P0-8: ActionResolution 统计
    action_res_stats = {
        "llm_raw_valid_count": 0,
        "parser_normalized_count": 0,
        "manual_json_recovery_count": 0,
        "deterministic_repair_count": 0,
        "llm_repair_count": 0,
        "policy_default_count": 0,
        "fallback_count": 0,
        "repair_success_count": 0,
        "repair_failed_count": 0,
        "silent_mutation_count": 0,
    }

    def _count_action_resolution(action, fallback_used):
        """P0-8: 统计action_source"""
        source = getattr(action, 'action_source', 'llm_raw') if hasattr(action, 'action_source') else 'llm_raw'
        if source == "llm_raw" and action.parsed_success and not action.is_fallback:
            action_res_stats["llm_raw_valid_count"] += 1
        elif source == "parser_normalized":
            action_res_stats["parser_normalized_count"] += 1
        elif source == "manual_json_recovery":
            action_res_stats["manual_json_recovery_count"] += 1
        elif source == "deterministic_repair":
            action_res_stats["deterministic_repair_count"] += 1
        elif source == "llm_repair":
            action_res_stats["llm_repair_count"] += 1
        elif source == "policy_default":
            action_res_stats["policy_default_count"] += 1
        elif source == "fallback":
            action_res_stats["fallback_count"] += 1

        repair = getattr(action, 'repair_applied', False) if hasattr(action, 'repair_applied') else False
        if repair and not getattr(action, 'is_fallback', False):
            action_res_stats["repair_success_count"] += 1
        if fallback_used and repair:
            action_res_stats["repair_failed_count"] += 1

    try:
        for day in range(1, max_days + 1):
            total_days = day
            print(f"\n=== 第 {day} 天 ===")

            # 夜晚阶段
            print("进入夜晚阶段...")
            engine.phase_manager.current_phase = GamePhase.NIGHT
            engine.round_number = day

            # 处理夜间行动
            night_role_order = [Role.WEREWOLF, Role.SEER, Role.WITCH, Role.GUARD]
            for role_to_act in night_role_order:
                alive_players = engine.get_alive_player_ids()
                for player_id in alive_players:
                    player = engine.state.players[player_id]
                    if not player.alive or player.role != role_to_act:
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

                    print(f"\n🎯 {player_id} ({player.role.value}) 正在行动...")
                    action = engine.player_agents[player_id].act(
                        obs, game_state=engine.state,
                        public_history=engine.get_public_history()
                    )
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
                    _count_action_resolution(action, action.is_fallback)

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
            game_result = engine.check_game_end_detailed()
            winner = game_result.get('winner')
            if winner:
                print(f"游戏结束！{winner.value} 获胜")
                break

            # 白天阶段
            print("进入白天阶段...")
            engine.phase_manager.current_phase = GamePhase.DAY

            # 发言阶段
            print("\n📢 进入发言阶段...")
            engine.phase_manager.current_phase = GamePhase.SPEECH
            engine.set_speech_order(engine.get_alive_player_ids())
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

                action = engine.player_agents[player_id].act(
                    obs, game_state=engine.state,
                    public_history=engine.get_public_history()
                )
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

            # 自由讨论阶段
            discussion_participants = engine.select_discussion_participants()
            if discussion_participants:
                print("\n🗣️  进入选择性自由讨论阶段...")
                engine.phase_manager.current_phase = GamePhase.DISCUSSION
            else:
                print("\n🗣️  本轮无明显质疑或局势变化，跳过自由讨论阶段。")
            for item in discussion_participants:
                player_id = item["player_id"]
                player = engine.state.players[player_id]
                print(f"\n🗣️  {player_id} ({player.role.value}) 正在自由讨论...")
                engine.state.current_discussion_turn = dict(item)

                obs = engine.information_filter.build_observation(
                    game_id=game_id,
                    true_state=engine.state,
                    player_id=player_id,
                    phase="discussion",
                    day=day,
                    public_history=engine.get_public_history()
                )
                fake_llm.set_observation(obs)

                action = engine.player_agents[player_id].act(
                    obs, game_state=engine.state,
                    public_history=engine.get_public_history()
                )
                action.discussion_type = item.get("discussion_type")
                action.target = item.get("target")
                action.intent = item.get("intent")
                action.topic = item.get("topic")
                action.discussion_turn_id = item.get("turn_id")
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
                    discussion_type = getattr(action, "discussion_type", None) or "summarize"
                    print(f"   🗣️  讨论类型: {discussion_type}")
                    print(f"   🗣️  讨论内容: {action.public_message}")
            engine.state.current_discussion_turn = None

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

                action = engine.player_agents[player_id].act(
                    obs, game_state=engine.state,
                    public_history=engine.get_public_history()
                )
                total_actions += 1

                print(f"   🔸 行动类型: {action.action_type.value}")
                if action.action_type == ActionType.PASS or engine.is_abstain_target(action.target):
                    print(f"   🚫 选择弃票")
                elif action.target:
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

                    action = engine.player_agents[eliminated].act(
                        obs, game_state=engine.state,
                        public_history=engine.get_public_history()
                    )
                    total_actions += 1

                    if action.action_type == ActionType.SHOOT and action.target:
                        engine.process_hunter_shoot(eliminated, action.target)
                        print(f"猎人开枪带走了: {action.target}")
                    elif action.action_type == ActionType.PASS or engine.is_abstain_target(action.target):
                        engine.process_hunter_pass(eliminated)
                        print("猎人选择不开枪")

            # 检查游戏结束
            game_result = engine.check_game_end_detailed()
            winner = game_result.get('winner')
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

    # 获取详细胜负信息
    game_result = engine.check_game_end_detailed()
    winner_value = game_result.get('winner')
    winner_value = winner_value.value if winner_value else "draw"
    win_reason = game_result.get('win_reason', 'unknown')
    win_condition_mode = game_result.get('win_condition_mode', 'unknown')
    alive_roles = game_result.get('alive_roles', {})
    dead_roles = game_result.get('dead_roles', {})

    # 获取token统计
    fallback_rate = round(fallback_count / total_actions, 4) if total_actions > 0 else 0
    raw_stats = llm_client.get_statistics()
    game_latencies = getattr(llm_client, "latency_list", [])[llm_baseline["latency_count"]:]
    stats = {
        **raw_stats,
        "total_prompt_tokens": max(0, getattr(llm_client, "total_prompt_tokens", 0) - llm_baseline["total_prompt_tokens"]),
        "total_completion_tokens": max(0, getattr(llm_client, "total_completion_tokens", 0) - llm_baseline["total_completion_tokens"]),
        "total_tokens": max(0, getattr(llm_client, "total_tokens", 0) - llm_baseline["total_tokens"]),
        "llm_call_count": max(0, len(getattr(llm_client, "llm_call_history", [])) - llm_baseline["call_count"]),
        "average_latency_ms": round(sum(game_latencies) / len(game_latencies), 2) if game_latencies else 0,
    }

    # 生成AgentHarness复盘和patch建议
    decision_trace_count = len(harness.reflection_engine.traces) if harness else 0
    if harness:
        try:
            review_path, patch_path = harness.save_review_and_patches(
                game_id, winner_value,
                summary={"winner": winner_value, "win_reason": win_reason},
            )
        except Exception as e:
            print(f"生成review/patch失败: {e}")
            review_path = ""
            patch_path = ""
    else:
        review_path = ""
        patch_path = ""

    # 收集 memory 更新摘要
    memory_update_summary = {}
    if enable_persistent_memory:
        try:
            import os as _os
            memory_dir = "data/memory"
            if _os.path.isdir(memory_dir):
                mem_files = [f for f in _os.listdir(memory_dir) if f.endswith("_memory.json")]
                total_lessons = 0
                for mf in mem_files[:3]:  # 采样前3个
                    try:
                        d = json.load(open(_os.path.join(memory_dir, mf)))
                        total_lessons += len(d.get("self_lessons", []))
                        total_lessons += sum(len(v) for v in d.get("role_lessons", {}).values())
                    except Exception:
                        pass
                memory_update_summary = {
                    "memory_files_updated": len(mem_files),
                    "sample_lesson_count": total_lessons,
                }
        except Exception:
            pass

    # 保存游戏总结
    summary = {
        "game_id": game_id,
        "winner": winner_value,
        "win_reason": win_reason,
        "win_condition_mode": win_condition_mode,
        "alive_roles": alive_roles,
        "dead_roles": dead_roles,
        "total_days": total_days,
        "total_actions": total_actions,
        "fallback_count": fallback_count,
        "invalid_action_count": invalid_action_count,
        "llm_error_count": llm_error_count,
        "fallback_rate": fallback_rate,
        "total_prompt_tokens": stats.get('total_prompt_tokens', 0),
        "total_completion_tokens": stats.get('total_completion_tokens', 0),
        "total_tokens": stats.get('total_tokens', 0),
        "llm_call_count": stats.get('llm_call_count', 0),
        "average_latency_ms": stats.get('average_latency_ms', 0),
        "duration_ms": duration_ms,
        "use_legacy_agent": use_legacy_agent,
        "use_real_llm": use_real_llm,
        "use_harness": use_harness,
        "agent_harness_enabled": use_harness,
        "enable_persistent_memory": enable_persistent_memory,
        "seed": seed,
        "log_path": f"{log_dir}/{game_id}.json",
        "decision_trace_count": decision_trace_count,
        "selected_agent_ids": selected_agent_ids,
        "agent_selection_warnings": selection_warnings,
        "agent_assignments": agent_assignments,
        "role_assignments": {
            pid: player.role.value for pid, player in engine.state.players.items()
        },
        "agent_review_path": review_path,
        "patch_suggestions_path": patch_path,
        "memory_update_summary": memory_update_summary,
        "action_resolution_stats": action_res_stats,  # P0-8
    }

    # 记录游戏结束日志（含详细胜负信息）
    logger.log_game_end(
        game_id=game_id,
        winner=winner_value,
        reason=win_reason,
        win_condition_mode=win_condition_mode,
        alive_roles=alive_roles,
        dead_roles=dead_roles,
        alive_players=engine.get_alive_player_ids(),
        dead_players=[pid for pid in engine.state.players if not engine.state.players[pid].alive],
        total_tokens=stats.get('total_tokens', 0),
        average_latency_ms=stats.get('average_latency_ms', 0),
        fallback_rate=fallback_rate,
        agent_assignments=agent_assignments,
    )

    # 写入富总结文件（覆盖logger生成的简版summary）
    summary_path = f"{log_dir}/{game_id}_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # 如果使用了真实 LLM，保存 LLM 调用日志
    if use_real_llm:
        game_llm_calls = llm_client.llm_call_history[llm_baseline["call_count"]:]
        # 保存完整版本（包含输入输出）
        full_llm_log_path = f"{log_dir}/{game_id}_llm_full.json"
        with open(full_llm_log_path, 'w') as f:
            json.dump({
                'game_id': game_id,
                'total_prompt_tokens': stats.get('total_prompt_tokens', 0),
                'total_completion_tokens': stats.get('total_completion_tokens', 0),
                'total_tokens': stats.get('total_tokens', 0),
                'calls': game_llm_calls
            }, f, indent=2, ensure_ascii=False)

        # 保存只包含输出的版本
        output_only_log_path = f"{log_dir}/{game_id}_llm_output.json"
        output_only_calls = []
        for call in game_llm_calls:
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
                'total_prompt_tokens': stats.get('total_prompt_tokens', 0),
                'total_completion_tokens': stats.get('total_completion_tokens', 0),
                'total_tokens': stats.get('total_tokens', 0),
                'calls': output_only_calls
            }, f, indent=2, ensure_ascii=False)

    # 输出统计
    print(f"\n{'='*80}")
    print(f"🎮 游戏结束！")
    print(f"{'='*80}")
    print(f"📁 日志文件:")
    print(f"   📊 游戏总结: {summary_path}")
    print(f"   📜 完整日志: {log_dir}/{game_id}.json")
    if use_real_llm:
        print(f"   🧠 LLM完整日志: {log_dir}/{game_id}_llm_full.json")
        print(f"   🧠 LLM输出日志: {log_dir}/{game_id}_llm_output.json")
    if review_path:
        print(f"   📋 Agent复盘: {review_path}")
    if patch_path:
        print(f"   💡 Patch建议: {patch_path}")
    print(f"🏆 获胜方: {winner_value}")
    print(f"📝 获胜原因: {win_reason}")
    print(f"⚙️  胜利条件模式: {win_condition_mode}")
    print(f"👥 存活角色: {alive_roles}")
    print(f"💀 死亡角色: {dead_roles}")
    print(f"📅 总天数: {total_days}")
    print(f"🎯 总行动数: {total_actions}")
    print(f"⚠️  Fallback次数: {fallback_count} (比率: {fallback_rate:.2%})")
    print(f"❌ 非法行动次数: {invalid_action_count}")
    print(f"📊 决策轨迹数: {decision_trace_count}")
    print(f"⏱️  耗时: {duration_ms}ms")

    if use_real_llm:
        print(f"\n💰 Token 使用统计:")
        print(f"   📥 输入 Token: {stats.get('total_prompt_tokens', 0)}")
        print(f"   📤 输出 Token: {stats.get('total_completion_tokens', 0)}")
        print(f"   📊 总 Token: {stats.get('total_tokens', 0)}")

        # 估算费用 (DeepSeek V4 Flash 价格: 约 ¥0.0003/1K 输入, ¥0.0006/1K 输出)
        input_cost = stats.get('total_prompt_tokens', 0) * 0.0003 / 1000
        output_cost = stats.get('total_completion_tokens', 0) * 0.0006 / 1000
        total_cost = input_cost + output_cost
        print(f"   💸 估算费用: ¥{total_cost:.4f}")

    print(f"{'='*80}\n")

    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="运行单局狼人杀游戏")
    parser.add_argument("--use-legacy-agent", action="store_true", default=False, help="是否使用旧角色Agent")
    parser.add_argument("--use-real-llm", action="store_true", default=False, help="是否使用真实LLM调用")
    parser.add_argument("--use-fake-llm", action="store_true", default=False, help="显式使用FakeLLM（默认行为）")
    parser.add_argument("--max-days", type=int, default=10, help="最大天数")
    parser.add_argument("--seed", type=int, default=None, help="随机种子")
    parser.add_argument("--log-dir", type=str, default="logs", help="日志目录")
    parser.add_argument("--agent-ids", type=str, default="", help="逗号分隔的agent_id列表，数量不足会自动补齐")

    args = parser.parse_args()
    cli_agent_ids = [item.strip() for item in args.agent_ids.split(",") if item.strip()]

    run_single_game(
        use_legacy_agent=args.use_legacy_agent,
        use_real_llm=args.use_real_llm,
        max_days=args.max_days,
        seed=args.seed,
        log_dir=args.log_dir,
        agent_ids=cli_agent_ids or None,
    )
