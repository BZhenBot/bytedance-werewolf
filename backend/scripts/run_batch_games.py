#!/usr/bin/env python3
import argparse
import contextlib
import json
import os
import time
import random
import math
from typing import List, Dict, Any, Set
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys
from datetime import datetime
from sqlalchemy import func
from dotenv import load_dotenv

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.dirname(__file__))

load_dotenv(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")))

from src.db.database import session_scope
from src.db.models import AgentMemoryUsageRecord, GameEventRecord, GameRecord

CONFIRM_REAL_LLM_FLAG = "--confirm-real-llm-cost-and-writes"


def _env_value(key: str) -> str:
    value = os.getenv(key)
    if value:
        return value
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    try:
        with open(env_path, "r", encoding="utf-8") as env_file:
            for line in env_file:
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                env_key, env_value = stripped.split("=", 1)
                if env_key.strip() == key:
                    return env_value.strip().strip('"').strip("'")
    except OSError:
        return ""
    return ""


def _normalize_batch_game_ids(game_ids: List[str]) -> List[str]:
    return [game_id for game_id in game_ids if game_id and game_id != "?"]


def _collect_batch_agent_ids(game_summaries: List[Dict[str, Any]]) -> List[str]:
    agent_ids: Set[str] = set()
    for summary in game_summaries:
        assignments = summary.get("agent_assignments") or {}
        for agent_id in assignments.values():
            if agent_id:
                agent_ids.add(agent_id)
    return sorted(agent_ids)


def _build_balanced_agent_selections(
    agent_roster: List[str],
    player_count: int,
    num_games: int,
    seed: int = None,
) -> List[List[str]]:
    """按固定轮转分配阵容，保证 preset_20 在多局中覆盖均衡且可复现。"""
    if len(agent_roster) < player_count:
        raise ValueError(f"Agent池数量不足 {player_count} 人局，当前 {len(agent_roster)}")

    roster = list(agent_roster)
    if seed is not None:
        random.Random(seed).shuffle(roster)

    selections: List[List[str]] = []
    cursor = 0
    roster_size = len(roster)
    for _ in range(num_games):
        selection = [roster[(cursor + offset) % roster_size] for offset in range(player_count)]
        selections.append(selection)
        cursor = (cursor + player_count) % roster_size
    return selections


def _required_games_for_agent_target(roster_size: int, player_count: int, target_agent_games: int) -> int:
    if target_agent_games <= 0:
        return 0
    if roster_size <= 0 or player_count <= 0:
        raise ValueError("roster_size 和 player_count 必须大于 0")
    return math.ceil((roster_size * target_agent_games) / player_count)


def _count_agent_scheduled_games(game_agent_selections: List[List[str]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for selection in game_agent_selections:
        for agent_id in selection:
            counts[agent_id] = counts.get(agent_id, 0) + 1
    return counts


def _build_batch_dry_run_plan(
    num_games: int = 5,
    use_legacy_agent: bool = False,
    use_real_llm: bool = False,
    max_days: int = 10,
    seed: int = None,
    output: str = "batch_summary.json",
    log_dir: str = "logs",
    max_workers: int = 1,
    use_harness: bool = True,
    enable_persistent_memory: bool = True,
    agent_pool: str = "preset_20",
    target_agent_games: int = 0,
) -> Dict[str, Any]:
    """生成批量运行预检计划，不调用LLM、不写DB、不写memory、不生成报告。"""
    if use_harness and use_legacy_agent:
        raise ValueError("use_harness=True 与 use_legacy_agent=True 冲突，不能同时启用")

    player_count = 12
    agent_roster = _resolve_agent_roster(agent_pool=agent_pool, player_count=player_count)
    requested_num_games = num_games
    required_games = _required_games_for_agent_target(len(agent_roster), player_count, target_agent_games)
    if target_agent_games > 0 and num_games < required_games:
        num_games = required_games

    game_agent_selections = _build_balanced_agent_selections(agent_roster, player_count, num_games, seed)
    scheduled_agent_counts = _count_agent_scheduled_games(game_agent_selections)
    min_scheduled_agent_games = min(scheduled_agent_counts.values()) if scheduled_agent_counts else 0
    api_key_configured = bool(
        _env_value("LLM_API_KEY")
        or _env_value("OPENAI_API_KEY")
        or _env_value("DEEPSEEK_API_KEY")
    )

    command_parts = [
        "cd backend && python3 scripts/run_batch_games.py",
        f"--num-games {requested_num_games}",
        f"--agent-pool {agent_pool}",
        f"--target-agent-games {target_agent_games}",
        f"--max-workers {max_workers}",
        f"--max-days {max_days}",
    ]
    if seed is not None:
        command_parts.append(f"--seed {seed}")
    if use_real_llm:
        command_parts.append("--use-real-llm")
        command_parts.append(CONFIRM_REAL_LLM_FLAG)
    if use_legacy_agent:
        command_parts.append("--use-legacy-agent")
    if not use_harness:
        command_parts.append("--no-harness")
    if not enable_persistent_memory:
        command_parts.append("--no-persistent-memory")

    return {
        "dry_run": True,
        "side_effects": {
            "calls_external_llm": False,
            "writes_database": False,
            "writes_memory": False,
            "writes_reports": False,
            "creates_directories": False,
        },
        "requested_config": {
            "num_games": requested_num_games,
            "use_legacy_agent": use_legacy_agent,
            "use_real_llm": use_real_llm,
            "max_days": max_days,
            "seed": seed,
            "output": output,
            "log_dir": log_dir,
            "max_workers": max_workers,
            "use_harness": use_harness,
            "enable_persistent_memory": enable_persistent_memory,
            "agent_pool": agent_pool,
            "target_agent_games": target_agent_games,
        },
        "resolved_plan": {
            "player_count": player_count,
            "agent_pool": agent_pool,
            "agent_roster_size": len(agent_roster),
            "agent_roster": agent_roster,
            "num_games": num_games,
            "required_games_for_target": required_games,
            "total_player_slots": num_games * player_count,
            "max_days": max_days,
            "max_workers": max_workers,
            "target_agent_games": target_agent_games,
            "min_scheduled_agent_games": min_scheduled_agent_games,
            "agent_memory_target_met_by_schedule": (
                target_agent_games <= 0 or min_scheduled_agent_games >= target_agent_games
            ),
            "scheduled_agent_counts": scheduled_agent_counts,
        },
        "model_plan": {
            "use_real_llm": use_real_llm,
            "model_name": (
                _env_value("LLM_MODEL")
                or _env_value("OPENAI_MODEL")
                or _env_value("DEEPSEEK_MODEL")
                or ("real-llm" if use_real_llm else "FakeLLM")
            ),
            "api_key_configured": api_key_configured,
            "ready_for_real_llm": (not use_real_llm) or api_key_configured,
            "safety_confirmation_required": use_real_llm,
        },
        "estimated_command": " ".join(command_parts),
        "execution_confirmation_flag": CONFIRM_REAL_LLM_FLAG if use_real_llm else None,
        "confirmation_note": (
            "真实LLM批量运行会调用外部API、产生成本，并写入DB/memory/report；执行前必须显式确认。"
            if use_real_llm
            else "离线/测试运行不满足正式游戏真实LLM要求。"
        ),
    }


def _resolve_agent_roster(agent_pool: str, player_count: int = 12) -> List[str]:
    from src.agents.registry import get_agent_registry

    registry = get_agent_registry()
    enabled_ids = [agent["agent_id"] for agent in registry.list_agents(enabled_only=True)]
    if len(enabled_ids) < player_count:
        raise ValueError(f"启用的 Agent 数量不足：需要至少 {player_count} 个，当前 {len(enabled_ids)} 个")

    if agent_pool == "default_12":
        roster = enabled_ids[:min(12, len(enabled_ids))]
    elif agent_pool == "preset_20":
        if len(enabled_ids) < 20:
            raise ValueError(f"preset_20 需要至少 20 个启用 Agent，当前 {len(enabled_ids)} 个")
        roster = enabled_ids[:20]
    elif agent_pool == "all_enabled":
        roster = enabled_ids
    else:
        raise ValueError(f"不支持的 agent_pool: {agent_pool}，可选: default_12 / preset_20 / all_enabled")

    if len(roster) < player_count:
        raise ValueError(f"Agent池 {agent_pool} 数量不足 {player_count} 人局，当前 {len(roster)}")
    return roster


def _empty_database_metrics(event_metrics: Dict[str, int]) -> Dict[str, Any]:
    return {
        "games_recorded": 0,
        "events_recorded": 0,
        "decisions_recorded": 0,
        "memories_recorded": 0,
        "memory_usage_count": 0,
        "event_metrics": event_metrics,
    }


def _estimate_real_llm_cost(total_tokens: int, prompt_tokens: int = 0, completion_tokens: int = 0) -> float:
    """用 DeepSeek Flash 展示价的中间值做批量报告估算，避免依赖调用明细。"""
    if prompt_tokens or completion_tokens:
        return round((prompt_tokens * 0.0003 + completion_tokens * 0.0006) / 1000, 6)
    return round(total_tokens * 0.00045 / 1000, 6)


def _extract_private_info_leak_examples(review: Dict[str, Any], path: str, limit: int) -> List[Dict[str, Any]]:
    examples: List[Dict[str, Any]] = []
    game_id = review.get("game_id") or os.path.basename(path).replace("_agent_review.json", "")
    player_reviews = review.get("player_reviews") or {}

    for player_id, player_review in player_reviews.items():
        if len(examples) >= limit:
            break
        role = player_review.get("role", "")
        for issue in player_review.get("issues") or []:
            if len(examples) >= limit:
                break
            if issue.get("type") != "private_info_leak":
                continue
            examples.append({
                "game_id": game_id,
                "review_path": path,
                "player_id": player_id,
                "role": role,
                "day": issue.get("day"),
                "phase": issue.get("phase"),
                "detail": issue.get("detail", ""),
                "evidence": issue.get("evidence", ""),
            })

    return examples


def _build_review_quality_summary(agent_review_paths: List[str], example_limit: int = 10) -> Dict[str, Any]:
    private_info_leak_count = 0
    reviewed_games = 0
    private_info_leak_examples: List[Dict[str, Any]] = []
    for path in agent_review_paths:
        if not path or not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as review_file:
                review = json.load(review_file)
        except (OSError, json.JSONDecodeError):
            continue
        metrics = review.get("quality_metrics") or {}
        private_info_leak_count += int(metrics.get("private_info_leak_count") or 0)
        reviewed_games += 1
        remaining_examples = max(example_limit - len(private_info_leak_examples), 0)
        if remaining_examples:
            private_info_leak_examples.extend(
                _extract_private_info_leak_examples(review, path, remaining_examples)
            )

    return {
        "reviewed_games": reviewed_games,
        "private_info_leak_count": private_info_leak_count,
        "info_leak_check_passed": private_info_leak_count == 0,
        "private_info_leak_examples": private_info_leak_examples,
    }


def _build_database_metrics_for_batch(db, batch_game_ids: List[str], tracked_event_types: List[str]) -> Dict[str, Any]:
    if not batch_game_ids:
        return _empty_database_metrics(
            {
                "discussion_count": 0,
                "vote_count": 0,
                "abstain_count": 0,
                "vote_result_count": 0,
                "vote_tie_count": 0,
                "hunter_shoot_count": 0,
            }
        )

    event_counts = dict(
        db.query(GameEventRecord.event_type, func.count(GameEventRecord.id))
        .filter(
            GameEventRecord.game_id.in_(batch_game_ids),
            GameEventRecord.event_type.in_(tracked_event_types),
        )
        .group_by(GameEventRecord.event_type)
        .all()
    )
    abstain_count = (
        db.query(GameEventRecord)
        .filter(
            GameEventRecord.game_id.in_(batch_game_ids),
            GameEventRecord.event_type == "vote",
            GameEventRecord.payload_json.like('%"is_abstain": true%'),
        )
        .count()
    )
    event_metrics = {
        "discussion_count": event_counts.get("discussion", 0),
        "vote_count": event_counts.get("vote", 0),
        "abstain_count": abstain_count,
        "vote_result_count": event_counts.get("vote_result", 0),
        "vote_tie_count": event_counts.get("vote_tie", 0),
        "hunter_shoot_count": event_counts.get("hunter_shoot", 0),
    }

    memory_event_count = (
        db.query(GameEventRecord)
        .filter(
            GameEventRecord.game_id.in_(batch_game_ids),
            GameEventRecord.event_type.in_(["memory_updated", "memory_write"]),
        )
        .count()
    )
    return {
        "games_recorded": db.query(GameRecord).filter(GameRecord.game_id.in_(batch_game_ids)).count(),
        "events_recorded": db.query(GameEventRecord).filter(GameEventRecord.game_id.in_(batch_game_ids)).count(),
        "decisions_recorded": db.query(GameEventRecord).filter(
            GameEventRecord.game_id.in_(batch_game_ids),
            GameEventRecord.event_type == "agent_decision",
        ).count(),
        "memories_recorded": memory_event_count,
        "memory_usage_count": db.query(AgentMemoryUsageRecord).filter(
            AgentMemoryUsageRecord.game_id.in_(batch_game_ids)
        ).count(),
        "event_metrics": event_metrics,
    }


def run_batch_games(
    num_games: int = 5,
    use_legacy_agent: bool = False,
    use_real_llm: bool = False,
    max_days: int = 10,
    seed: int = None,
    output: str = "batch_summary.json",
    log_dir: str = "logs",
    max_workers: int = 1,
    use_harness: bool = True,
    enable_persistent_memory: bool = True,
    agent_pool: str = "preset_20",
    target_agent_games: int = 0,
    confirm_real_llm_cost_and_writes: bool = False,
) -> Dict[str, Any]:
    """批量运行多局游戏"""
    from run_single_game import run_single_game

    # 验证：harness 开启时不允许 legacy agent
    if use_harness and use_legacy_agent:
        raise ValueError("use_harness=True 与 use_legacy_agent=True 冲突，不能同时启用")
    if use_real_llm and not confirm_real_llm_cost_and_writes:
        raise ValueError(
            "use_real_llm=True 会调用外部 API、产生成本，并写入 DB/memory/report；"
            f"请显式传入 {CONFIRM_REAL_LLM_FLAG}"
        )
    real_llm_runtime = {
        "use_real_llm": use_real_llm,
        "api_key_configured": False,
        "ready_for_real_llm": False,
        "model_name": None,
        "base_url": None,
        "fail_fast_enforced": True,
    }
    if use_real_llm:
        from src.agents.llm_integration import llm_client as llm_client_instance, require_real_llm_configured

        real_llm_runtime.update(require_real_llm_configured(llm_client_instance))
        real_llm_runtime["ready_for_real_llm"] = True

    print(f"开始批量运行 {num_games} 局游戏...")
    print(f"  Harness: {use_harness}, Legacy: {use_legacy_agent}")
    print(f"  PersistentMemory: {enable_persistent_memory}")
    print(f"  RealLLM: {use_real_llm}, AgentPool: {agent_pool}")

    if seed is not None:
        random.seed(seed)

    player_count = 12
    agent_roster = _resolve_agent_roster(agent_pool=agent_pool, player_count=player_count)
    if target_agent_games > 0:
        required_games = _required_games_for_agent_target(len(agent_roster), player_count, target_agent_games)
        if num_games < required_games:
            print(f"  TargetAgentGames: {target_agent_games} -> num_games 从 {num_games} 提升到 {required_games}")
            num_games = required_games
    print(f"  AgentRoster: {agent_pool} ({len(agent_roster)}个) -> 平衡轮转 {player_count} 个入场")

    game_summaries: List[Dict[str, Any]] = []
    game_ids: List[str] = []
    success_count = 0
    failure_count = 0
    start_time = time.time()

    game_seeds = [random.randint(1, 1000000) for _ in range(num_games)] if seed is None else [seed + i for i in range(num_games)]
    game_agent_selections = _build_balanced_agent_selections(agent_roster, player_count, num_games, seed)
    scheduled_agent_counts = _count_agent_scheduled_games(game_agent_selections)
    min_scheduled_agent_games = min(scheduled_agent_counts.values()) if scheduled_agent_counts else 0
    batch_run_config = {
        "use_real_llm": use_real_llm,
        "model_name": (
            _env_value("LLM_MODEL")
            or _env_value("OPENAI_MODEL")
            or _env_value("DEEPSEEK_MODEL")
            or ("real-llm" if use_real_llm else "FakeLLM")
        ),
        "agent_pool": agent_pool,
        "agent_roster_size": len(agent_roster),
        "game_count": num_games,
        "max_days": max_days,
        "max_workers": max_workers,
        "target_agent_games": target_agent_games,
        "min_scheduled_agent_games": min_scheduled_agent_games,
    }

    if max_workers > 1:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []
            for i in range(num_games):
                game_seed = game_seeds[i]
                future = executor.submit(
                    run_single_game,
                    use_legacy_agent=use_legacy_agent,
                    use_real_llm=use_real_llm,
                    max_days=max_days,
                    seed=game_seed,
                    log_dir=log_dir,
                    use_harness=use_harness,
                    enable_persistent_memory=enable_persistent_memory,
                    agent_ids=game_agent_selections[i],
                    run_config={**batch_run_config, "game_index": i + 1, "game_seed": game_seed},
                )
                futures.append(future)

            for i, future in enumerate(as_completed(futures)):
                try:
                    summary = future.result()
                    game_summaries.append(summary)
                    game_ids.append(summary.get("game_id", "?"))
                    if summary.get("llm_error_count", 0) == 0:
                        success_count += 1
                    else:
                        failure_count += 1
                    print(f"完成第 {i+1}/{num_games} 局游戏，获胜方: {summary.get('winner', '?')}")
                except Exception as e:
                    print(f"第 {i+1} 局游戏运行失败: {e}")
                    failure_count += 1
    else:
        for i in range(num_games):
            print(f"\n=== 第 {i+1}/{num_games} 局游戏 ===")
            try:
                game_seed = game_seeds[i]
                summary = run_single_game(
                    use_legacy_agent=use_legacy_agent,
                    use_real_llm=use_real_llm,
                    max_days=max_days,
                    seed=game_seed,
                    log_dir=log_dir,
                    use_harness=use_harness,
                    enable_persistent_memory=enable_persistent_memory,
                    agent_ids=game_agent_selections[i],
                    run_config={**batch_run_config, "game_index": i + 1, "game_seed": game_seed},
                )
                game_summaries.append(summary)
                game_ids.append(summary.get("game_id", "?"))
                if summary.get("llm_error_count", 0) == 0:
                    success_count += 1
                else:
                    failure_count += 1
            except Exception as e:
                print(f"第 {i+1} 局游戏运行失败: {e}")
                import traceback
                traceback.print_exc()
                failure_count += 1

    total_duration_ms = int((time.time() - start_time) * 1000)

    villager_wins = sum(1 for s in game_summaries if s.get("winner") == "good")
    werewolf_wins = sum(1 for s in game_summaries if s.get("winner") == "werewolf")
    draw_games = sum(1 for s in game_summaries if s.get("winner") == "draw")

    total_valid_games = villager_wins + werewolf_wins
    villager_win_rate = villager_wins / total_valid_games if total_valid_games > 0 else 0
    werewolf_win_rate = werewolf_wins / total_valid_games if total_valid_games > 0 else 0

    total_days_list = [s.get("total_days", 0) for s in game_summaries]
    average_days = sum(total_days_list) / len(total_days_list) if total_days_list else 0

    total_actions_list = [s.get("total_actions", 0) for s in game_summaries]
    average_actions = sum(total_actions_list) / len(total_actions_list) if total_actions_list else 0

    total_fallback_list = [s.get("fallback_count", 0) for s in game_summaries]
    total_fallback = sum(total_fallback_list)
    total_actions_all = sum(total_actions_list)
    fallback_rate = total_fallback / total_actions_all if total_actions_all > 0 else 0

    total_invalid = sum(s.get("invalid_action_count", 0) for s in game_summaries)
    total_prompt_tokens = sum(s.get("total_prompt_tokens", 0) for s in game_summaries)
    total_completion_tokens = sum(s.get("total_completion_tokens", 0) for s in game_summaries)
    total_tokens = sum(s.get("total_tokens", 0) for s in game_summaries)
    llm_call_count = sum(s.get("llm_call_count", 0) for s in game_summaries)
    latency_values = [
        float(s.get("average_latency_ms") or 0)
        for s in game_summaries
        if float(s.get("average_latency_ms") or 0) > 0
    ]
    avg_llm_latency = round(sum(latency_values) / len(latency_values), 2) if latency_values else 0
    estimated_cost = (
        _estimate_real_llm_cost(total_tokens, total_prompt_tokens, total_completion_tokens)
        if use_real_llm and total_tokens > 0 else 0
    )

    # P0-8: 汇总 action_resolution_stats
    aggregated_action_res_stats = {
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
    for s in game_summaries:
        ars = s.get("action_resolution_stats", {})
        for key in aggregated_action_res_stats:
            aggregated_action_res_stats[key] += ars.get(key, 0)
    # fallback_count 用 batch 层面的 total_fallback 覆盖（保持一致性）
    aggregated_action_res_stats["fallback_count"] = total_fallback

    batch_game_ids = _normalize_batch_game_ids(game_ids)
    batch_agent_ids = _collect_batch_agent_ids(game_summaries)

    # 收集 memory 文件信息（仅本批次 agent）
    memory_dir = "data/memory"
    memory_files_updated = []
    if os.path.isdir(memory_dir):
        memory_files_updated = sorted(
            f"{agent_id}_memory.json"
            for agent_id in batch_agent_ids
            if os.path.isfile(os.path.join(memory_dir, f"{agent_id}_memory.json"))
        )

    agent_review_paths = [
        s.get("agent_review_path", "") for s in game_summaries
        if s.get("agent_review_path")
    ]
    patch_suggestions_paths = [
        s.get("patch_suggestions_path", "") for s in game_summaries
        if s.get("patch_suggestions_path")
    ]
    review_quality_summary = _build_review_quality_summary(agent_review_paths)

    # 跨局分析
    cross_game_review_path = ""
    try:
        from src.agents.harness.cross_game_review import CrossGameReviewer
        from src.agents.harness.persistent_memory import PersistentMemoryStore

        reviewer = CrossGameReviewer(PersistentMemoryStore())
        agent_ids = batch_agent_ids

        if agent_ids:
            reviews = reviewer.analyze_all(agent_ids)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            cross_game_review_path = f"{log_dir}/batch_{timestamp}_cross_game_review.json"
            cross_data = {
                "timestamp": timestamp,
                "num_games": num_games,
                "game_ids": batch_game_ids,
                "agent_count": len(agent_ids),
                "reviews": {aid: r.to_dict() for aid, r in reviews.items()},
            }
            with open(cross_game_review_path, "w", encoding="utf-8") as f:
                json.dump(cross_data, f, indent=2, ensure_ascii=False)

            # 同时写入 data/memory/
            os.makedirs("data/memory", exist_ok=True)
            summary_path = "data/memory/cross_game_summary.json"
            with open(summary_path, "w", encoding="utf-8") as f:
                json.dump(cross_data, f, indent=2, ensure_ascii=False)

            print(f"\n跨局分析已生成: {cross_game_review_path}")
            print(f"  分析 {len(agent_ids)} 个agent, {len(batch_game_ids)} 局游戏")
        else:
            print("跳过跨局分析：本批次未收集到 agent_assignments")
    except Exception as e:
        print(f"跨局分析生成失败: {e}")
        import traceback
        traceback.print_exc()

    batch_summary = {
        "num_games": num_games,
        "use_real_llm": use_real_llm,
        "use_harness": use_harness,
        "use_legacy_agent": use_legacy_agent,
        "enable_persistent_memory": enable_persistent_memory,
        "agent_pool": agent_pool,
        "player_count": player_count,
        "max_days": max_days,
        "max_workers": max_workers,
        "agent_roster": agent_roster,
        "agent_roster_size": len(agent_roster),
        "roster_schedule": "balanced",
        "game_agent_selections": game_agent_selections,
        "target_agent_games": target_agent_games,
        "scheduled_agent_counts": scheduled_agent_counts,
        "min_scheduled_agent_games": min_scheduled_agent_games,
        "agent_memory_target_met_by_schedule": (
            min_scheduled_agent_games >= target_agent_games if target_agent_games > 0 else None
        ),
        "real_llm_runtime": real_llm_runtime,
        "game_ids": game_ids,
        "batch_game_ids": batch_game_ids,
        "batch_agent_ids": batch_agent_ids,
        "success_count": success_count,
        "failure_count": failure_count,
        "villager_win_count": villager_wins,
        "werewolf_win_count": werewolf_wins,
        "draw_count": draw_games,
        "villager_win_rate": round(villager_win_rate, 4),
        "werewolf_win_rate": round(werewolf_win_rate, 4),
        "average_days": round(average_days, 2),
        "average_actions": round(average_actions, 2),
        "total_fallback_count": total_fallback,
        "total_actions": total_actions_all,
        "fallback_rate_avg": round(fallback_rate, 4),
        "invalid_action_total": total_invalid,
        "info_leak_check_passed": review_quality_summary["info_leak_check_passed"],
        "total_prompt_tokens": total_prompt_tokens,
        "total_completion_tokens": total_completion_tokens,
        "total_tokens": total_tokens,
        "llm_call_count": llm_call_count,
        "estimated_cost": estimated_cost,
        "avg_llm_latency": avg_llm_latency,
        "total_duration_ms": total_duration_ms,
        "average_duration_ms": round(total_duration_ms / num_games, 2) if num_games > 0 else 0,
        "seed": seed,
        "memory_files_updated": memory_files_updated,
        "memory_file_count": len(memory_files_updated),
        "agent_review_paths": agent_review_paths,
        "patch_suggestions_paths": patch_suggestions_paths,
        "cross_game_review_path": cross_game_review_path,
        "review_quality_summary": review_quality_summary,
        "action_resolution_stats": aggregated_action_res_stats,  # P0-8
        "game_summaries": game_summaries,
    }

    tracked_event_types = [
        "discussion",
        "vote",
        "vote_result",
        "vote_tie",
        "hunter_shoot",
    ]
    event_metrics = {
        "discussion_count": 0,
        "vote_count": 0,
        "abstain_count": 0,
        "vote_result_count": 0,
        "vote_tie_count": 0,
        "hunter_shoot_count": 0,
    }

    try:
        with session_scope() as db:
            database_metrics = _build_database_metrics_for_batch(db, batch_game_ids, tracked_event_types)
            event_metrics = database_metrics["event_metrics"]
            batch_summary["database_metrics"] = database_metrics
    except Exception:
        batch_summary["database_metrics"] = _empty_database_metrics(event_metrics)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs("reports", exist_ok=True)
    metrics_path = f"reports/batch_{timestamp}_metrics.json"
    report_path = f"reports/batch_{timestamp}_report.md"
    leaderboard_path = f"reports/batch_{timestamp}_leaderboard.json"

    report_metrics = {
        "experiment_config": {
            "game_count": num_games,
            "max_days": max_days,
            "max_workers": max_workers,
            "player_count": player_count,
            "use_real_llm": use_real_llm,
            "memory_enabled": enable_persistent_memory,
            "database_enabled": True,
            "agent_pool": agent_pool,
            "agent_roster_size": len(agent_roster),
            "roster_schedule": "balanced",
            "target_agent_games": target_agent_games,
            "min_scheduled_agent_games": min_scheduled_agent_games,
            "success_count": success_count,
            "failure_count": failure_count,
            "model_name": (
                _env_value("LLM_MODEL")
                or _env_value("OPENAI_MODEL")
                or _env_value("DEEPSEEK_MODEL")
                or ("real-llm" if use_real_llm else "FakeLLM")
            ),
            "timestamp": timestamp,
        },
        "win_metrics": {
            "villager_win_rate": batch_summary["villager_win_rate"],
            "werewolf_win_rate": batch_summary["werewolf_win_rate"],
            "avg_days": batch_summary["average_days"],
            "avg_actions_per_game": batch_summary["average_actions"],
        },
        "agent_quality": {
            "fallback_rate": batch_summary["fallback_rate_avg"],
            "repair_rate": (
                aggregated_action_res_stats.get("repair_success_count", 0) / total_actions_all
                if total_actions_all else 0
            ),
            "invalid_action_rate": total_invalid / total_actions_all if total_actions_all else 0,
            "action_source_distribution": aggregated_action_res_stats,
            "fallback_root_cause_distribution": {},
        },
        "memory_metrics": {
            "memory_hit_count": batch_summary["database_metrics"].get("memory_usage_count", 0),
            "memory_hit_rate": (
                batch_summary["database_metrics"].get("memory_usage_count", 0) / total_actions_all
                if total_actions_all else 0
            ),
            "lessons_created": batch_summary["database_metrics"].get("memories_recorded", 0),
            "lessons_used": batch_summary["database_metrics"].get("memory_usage_count", 0),
            "memory_usage_count": batch_summary["database_metrics"].get("memory_usage_count", 0),
        },
        "governance_metrics": review_quality_summary,
        "real_llm_runtime": real_llm_runtime,
        "database_metrics": batch_summary["database_metrics"],
        "event_metrics": batch_summary["database_metrics"].get("event_metrics", event_metrics),
        "cost_metrics": {
            "total_prompt_tokens": total_prompt_tokens,
            "total_completion_tokens": total_completion_tokens,
            "total_tokens": total_tokens,
            "llm_call_count": llm_call_count,
            "avg_tokens_per_game": total_tokens / num_games if num_games else 0,
            "estimated_cost": estimated_cost,
            "avg_llm_latency": avg_llm_latency,
        },
        "game_count": num_games,
        "success_count": success_count,
        "failure_count": failure_count,
        "completed_game_count": success_count,
        "target_agent_games": target_agent_games,
        "min_scheduled_agent_games": min_scheduled_agent_games,
        "agent_memory_target_met_by_schedule": (
            min_scheduled_agent_games >= target_agent_games if target_agent_games > 0 else None
        ),
        "max_days": max_days,
        "max_workers": max_workers,
        "use_real_llm": use_real_llm,
        "model_name": (
            _env_value("LLM_MODEL")
            or _env_value("OPENAI_MODEL")
            or _env_value("DEEPSEEK_MODEL")
            or ("real-llm" if use_real_llm else "FakeLLM")
        ),
        "total_prompt_tokens": total_prompt_tokens,
        "total_completion_tokens": total_completion_tokens,
        "total_tokens": total_tokens,
        "llm_call_count": llm_call_count,
        "estimated_cost": estimated_cost,
        "avg_llm_latency": avg_llm_latency,
        "fallback_count": total_fallback,
        "invalid_action_count": total_invalid,
        "memory_usage_count": batch_summary["database_metrics"].get("memory_usage_count", 0),
        "info_leak_check_passed": review_quality_summary["info_leak_check_passed"],
    }

    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(report_metrics, f, indent=2, ensure_ascii=False)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# 批量评测报告\n\n")
        f.write(f"- 生成时间：{timestamp}\n")
        f.write(f"- 对局数：{num_games}\n")
        f.write(f"- max_days：{max_days}\n")
        f.write(f"- max_workers：{max_workers}\n")
        f.write(f"- 真实 LLM：{use_real_llm}\n")
        f.write(f"- 真实 LLM 预检：{real_llm_runtime['ready_for_real_llm']}\n")
        f.write(f"- LLM 模型：{real_llm_runtime.get('model_name') or report_metrics['model_name']}\n")
        f.write(f"- Memory：{enable_persistent_memory}\n")
        f.write(f"- 数据库：启用\n\n")
        f.write(f"- Agent池：{agent_pool}（{len(agent_roster)}个）\n")
        f.write(f"- 阵容调度：balanced\n")
        if target_agent_games > 0:
            f.write(f"- 每 Agent 目标局数：{target_agent_games}\n")
            f.write(f"- 每 Agent 计划最小入场局数：{min_scheduled_agent_games}\n")
        f.write(f"- 每局入场人数：{player_count}\n\n")
        f.write("## 胜负指标\n")
        f.write(f"- 好人胜率：{batch_summary['villager_win_rate']:.2%}\n")
        f.write(f"- 狼人胜率：{batch_summary['werewolf_win_rate']:.2%}\n")
        f.write(f"- 平均天数：{batch_summary['average_days']}\n")
        f.write(f"- 平均行动数：{batch_summary['average_actions']}\n\n")
        f.write("## Agent 行为质量\n")
        f.write(f"- fallback_rate：{batch_summary['fallback_rate_avg']:.2%}\n")
        f.write(f"- fallback_count：{total_fallback}\n")
        f.write(f"- invalid_action_total：{total_invalid}\n")
        f.write(f"- action_source_distribution：`{json.dumps(aggregated_action_res_stats, ensure_ascii=False)}`\n\n")
        f.write("## 安全治理\n")
        f.write(f"- info_leak_check_passed：{review_quality_summary['info_leak_check_passed']}\n")
        f.write(f"- private_info_leak_count：{review_quality_summary['private_info_leak_count']}\n")
        f.write(f"- reviewed_games：{review_quality_summary['reviewed_games']}\n\n")
        leak_examples = review_quality_summary.get("private_info_leak_examples") or []
        if leak_examples:
            f.write("### private_info_leak 样本\n")
            for index, example in enumerate(leak_examples[:10], start=1):
                f.write(
                    f"{index}. game={example.get('game_id')} player={example.get('player_id')} "
                    f"role={example.get('role')} day={example.get('day')} phase={example.get('phase')} "
                    f"detail={example.get('detail')}\n"
                )
                f.write(f"   - evidence：{example.get('evidence', '')[:180]}\n")
            f.write("\n")
        f.write("## Memory 与数据库\n")
        f.write(f"- memory_usage_count：{report_metrics['memory_metrics']['memory_usage_count']}\n")
        f.write(f"- database_metrics：`{json.dumps(batch_summary['database_metrics'], ensure_ascii=False)}`\n\n")
        f.write("## 投票与猎人事件\n")
        f.write(f"- event_metrics：`{json.dumps(report_metrics['event_metrics'], ensure_ascii=False)}`\n")
        f.write("- 说明：`abstain_count` 来自 `vote.payload_json.is_abstain=true`，不计入任何玩家得票。\n\n")
        f.write("## 成本\n")
        f.write(f"- llm_call_count：{llm_call_count}\n")
        f.write(f"- total_prompt_tokens：{total_prompt_tokens}\n")
        f.write(f"- total_completion_tokens：{total_completion_tokens}\n")
        f.write(f"- total_tokens：{total_tokens}\n")
        f.write(f"- avg_tokens_per_game：{report_metrics['cost_metrics']['avg_tokens_per_game']:.2f}\n")
        f.write(f"- estimated_cost：{estimated_cost:.6f}\n")
        f.write(f"- avg_llm_latency：{avg_llm_latency}\n")

    leaderboard_summary = {}
    try:
        from src.evolution.leaderboard import export_batch_leaderboard

        leaderboard_summary = export_batch_leaderboard(
            game_summaries=game_summaries,
            output_path=leaderboard_path,
            game_ids=batch_game_ids,
        )
    except Exception as e:
        print(f"Leaderboard 生成失败: {e}")
        leaderboard_path = ""

    batch_summary["metrics_report_path"] = metrics_path
    batch_summary["markdown_report_path"] = report_path
    batch_summary["leaderboard_path"] = leaderboard_path
    batch_summary["leaderboard_top_agents"] = leaderboard_summary.get("top_agents", [])

    with open(output, 'w') as f:
        json.dump(batch_summary, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 60)
    print("批量游戏运行完成！")
    print(f"总游戏数: {num_games}")
    print(f"成功局数: {success_count}")
    print(f"失败局数: {failure_count}")
    print(f"平局数: {draw_games}")
    print(f"好人胜率: {villager_win_rate:.2%} ({villager_wins}局)")
    print(f"狼人胜率: {werewolf_win_rate:.2%} ({werewolf_wins}局)")
    print(f"平均天数: {average_days:.1f}")
    print(f"平均行动数: {average_actions:.0f}")
    print(f"总Fallback: {total_fallback}, 总Invalid: {total_invalid}")
    print(f"Fallback率: {fallback_rate:.2%}")
    print(f"总Token: {total_tokens}")
    print(f"Memory文件: {len(memory_files_updated)}")
    print(f"Agent池: {agent_pool} ({len(agent_roster)}个), balanced轮转{player_count}人")
    if target_agent_games > 0:
        print(f"每Agent目标局数: {target_agent_games}, 计划最小覆盖: {min_scheduled_agent_games}")
    print(f"总耗时: {total_duration_ms/1000:.2f}秒")
    print(f"批量总结已保存到: {output}")
    print(f"指标JSON已保存到: {metrics_path}")
    print(f"Markdown报告已保存到: {report_path}")
    if leaderboard_path:
        print(f"Leaderboard已保存到: {leaderboard_path}")
    print("=" * 60)

    return batch_summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="批量运行狼人杀游戏")
    parser.add_argument("--num-games", type=int, default=5, help="运行游戏局数")
    parser.add_argument("--use-legacy-agent", action="store_true", default=False, help="是否使用旧角色Agent")
    parser.add_argument("--use-real-llm", action="store_true", default=False, help="是否使用真实LLM调用")
    parser.add_argument("--max-days", type=int, default=10, help="每局最大天数")
    parser.add_argument("--seed", type=int, default=None, help="随机种子")
    parser.add_argument("--output", type=str, default="batch_summary.json", help="输出总结文件路径")
    parser.add_argument("--log-dir", type=str, default="logs", help="日志目录")
    parser.add_argument("--max-workers", type=int, default=1, help="最大并行数，默认串行运行")
    parser.add_argument("--target-agent-games", type=int, default=0, help="每个Agent目标入场局数；>0时自动提高num-games满足覆盖")
    parser.add_argument("--dry-run", action="store_true", default=False, help="仅输出批量运行预检计划，不调用LLM、不写运行产物")
    parser.add_argument(
        "--confirm-real-llm-cost-and-writes",
        action="store_true",
        default=False,
        help="确认真实LLM批量运行会调用外部API、产生成本，并写入DB/memory/report",
    )
    parser.add_argument("--no-harness", action="store_true", default=False, help="禁用AgentHarness")
    parser.add_argument("--no-persistent-memory", action="store_true", default=False, help="禁用跨局记忆")
    parser.add_argument(
        "--agent-pool",
        type=str,
        default="preset_20",
        choices=["default_12", "preset_20", "all_enabled"],
        help="Agent池：default_12(固定12)、preset_20(20预设随机抽12)、all_enabled(全量随机抽12)",
    )

    args = parser.parse_args()

    use_harness = not args.no_harness
    enable_persistent_memory = not args.no_persistent_memory

    # 验证
    if use_harness and args.use_legacy_agent:
        print("错误：use_harness=True 与 use_legacy_agent=True 冲突")
        sys.exit(1)

    if args.dry_run:
        with contextlib.redirect_stdout(sys.stderr):
            dry_run_plan = _build_batch_dry_run_plan(
                num_games=args.num_games,
                use_legacy_agent=args.use_legacy_agent,
                use_real_llm=args.use_real_llm,
                max_days=args.max_days,
                seed=args.seed,
                output=args.output,
                log_dir=args.log_dir,
                max_workers=args.max_workers,
                use_harness=use_harness,
                enable_persistent_memory=enable_persistent_memory,
                agent_pool=args.agent_pool,
                target_agent_games=args.target_agent_games,
            )
        print(json.dumps(dry_run_plan, ensure_ascii=False, indent=2))
        sys.exit(0)

    os.makedirs(os.path.dirname(os.path.abspath(args.output)) if os.path.dirname(args.output) else ".", exist_ok=True)
    os.makedirs(args.log_dir, exist_ok=True)

    run_batch_games(
        num_games=args.num_games,
        use_legacy_agent=args.use_legacy_agent,
        use_real_llm=args.use_real_llm,
        max_days=args.max_days,
        seed=args.seed,
        output=args.output,
        log_dir=args.log_dir,
        max_workers=args.max_workers,
        use_harness=use_harness,
        enable_persistent_memory=enable_persistent_memory,
        agent_pool=args.agent_pool,
        target_agent_games=args.target_agent_games,
        confirm_real_llm_cost_and_writes=args.confirm_real_llm_cost_and_writes,
    )
