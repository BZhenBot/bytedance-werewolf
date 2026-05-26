#!/usr/bin/env python3
import argparse
import json
import os
import time
import random
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys
from datetime import datetime
from sqlalchemy import func

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.dirname(__file__))

from run_single_game import run_single_game
from src.db.database import session_scope
from src.db.models import AgentMemoryRecord, AgentMemoryUsageRecord, GameEventRecord, GameRecord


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
    agent_pool: str = "default_12",
) -> Dict[str, Any]:
    """批量运行多局游戏"""
    # 验证：harness 开启时不允许 legacy agent
    if use_harness and use_legacy_agent:
        raise ValueError("use_harness=True 与 use_legacy_agent=True 冲突，不能同时启用")

    print(f"开始批量运行 {num_games} 局游戏...")
    print(f"  Harness: {use_harness}, Legacy: {use_legacy_agent}")
    print(f"  PersistentMemory: {enable_persistent_memory}")
    print(f"  RealLLM: {use_real_llm}, AgentPool: {agent_pool}")

    if seed is not None:
        random.seed(seed)

    game_summaries: List[Dict[str, Any]] = []
    game_ids: List[str] = []
    success_count = 0
    failure_count = 0
    start_time = time.time()

    game_seeds = [random.randint(1, 1000000) for _ in range(num_games)] if seed is None else [seed + i for i in range(num_games)]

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
    total_tokens = sum(s.get("total_tokens", 0) for s in game_summaries)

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

    # 收集 memory 文件信息
    memory_dir = "data/memory"
    memory_files_updated = []
    if os.path.isdir(memory_dir):
        memory_files_updated = sorted(
            f for f in os.listdir(memory_dir)
            if f.endswith("_memory.json")
        )

    agent_review_paths = [
        s.get("agent_review_path", "") for s in game_summaries
        if s.get("agent_review_path")
    ]
    patch_suggestions_paths = [
        s.get("patch_suggestions_path", "") for s in game_summaries
        if s.get("patch_suggestions_path")
    ]

    # 跨局分析
    cross_game_review_path = ""
    try:
        from src.agents.harness.cross_game_review import CrossGameReviewer
        from src.agents.harness.persistent_memory import PersistentMemoryStore

        reviewer = CrossGameReviewer(PersistentMemoryStore())
        agent_ids = sorted(set(
            aid for s in game_summaries
            for aid in s.get("agent_assignments", {}).values()
        ))
        if not agent_ids and os.path.isdir("data/memory"):
            # 从memory文件中提取agent_ids
            import re
            agent_ids = sorted(set(
                re.match(r"(agent_\w+)_memory\.json", f).group(1)
                for f in os.listdir("data/memory")
                if f.endswith("_memory.json")
            ))

        if agent_ids:
            reviews = reviewer.analyze_all(agent_ids)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            cross_game_review_path = f"{log_dir}/batch_{timestamp}_cross_game_review.json"
            cross_data = {
                "timestamp": timestamp,
                "num_games": num_games,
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
            print(f"  分析 {len(agent_ids)} 个agent, {num_games} 局游戏")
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
        "game_ids": game_ids,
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
        "total_tokens": total_tokens,
        "total_duration_ms": total_duration_ms,
        "average_duration_ms": round(total_duration_ms / num_games, 2) if num_games > 0 else 0,
        "seed": seed,
        "memory_files_updated": memory_files_updated,
        "memory_file_count": len(memory_files_updated),
        "agent_review_paths": agent_review_paths,
        "patch_suggestions_paths": patch_suggestions_paths,
        "cross_game_review_path": cross_game_review_path,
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
            event_counts = dict(
                db.query(GameEventRecord.event_type, func.count(GameEventRecord.id))
                .filter(GameEventRecord.event_type.in_(tracked_event_types))
                .group_by(GameEventRecord.event_type)
                .all()
            )
            abstain_count = (
                db.query(GameEventRecord)
                .filter(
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
            batch_summary["database_metrics"] = {
                "games_recorded": db.query(GameRecord).count(),
                "events_recorded": db.query(GameEventRecord).count(),
                "decisions_recorded": db.query(GameEventRecord).filter(GameEventRecord.event_type == "agent_decision").count(),
                "memories_recorded": db.query(AgentMemoryRecord).count(),
                "memory_usage_count": db.query(AgentMemoryUsageRecord).count(),
                "event_metrics": event_metrics,
            }
    except Exception:
        batch_summary["database_metrics"] = {
            "games_recorded": 0,
            "events_recorded": 0,
            "decisions_recorded": 0,
            "memories_recorded": 0,
            "memory_usage_count": 0,
            "event_metrics": event_metrics,
        }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs("reports", exist_ok=True)
    metrics_path = f"reports/batch_{timestamp}_metrics.json"
    report_path = f"reports/batch_{timestamp}_report.md"

    report_metrics = {
        "experiment_config": {
            "game_count": num_games,
            "player_count": 12,
            "use_real_llm": use_real_llm,
            "memory_enabled": enable_persistent_memory,
            "database_enabled": True,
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
        "database_metrics": batch_summary["database_metrics"],
        "event_metrics": batch_summary["database_metrics"].get("event_metrics", event_metrics),
        "cost_metrics": {
            "total_tokens": total_tokens,
            "avg_tokens_per_game": total_tokens / num_games if num_games else 0,
            "estimated_cost": 0,
            "avg_llm_latency": 0,
        },
    }

    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(report_metrics, f, indent=2, ensure_ascii=False)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# 批量评测报告\n\n")
        f.write(f"- 生成时间：{timestamp}\n")
        f.write(f"- 对局数：{num_games}\n")
        f.write(f"- 真实 LLM：{use_real_llm}\n")
        f.write(f"- Memory：{enable_persistent_memory}\n")
        f.write(f"- 数据库：启用\n\n")
        f.write("## 胜负指标\n")
        f.write(f"- 好人胜率：{batch_summary['villager_win_rate']:.2%}\n")
        f.write(f"- 狼人胜率：{batch_summary['werewolf_win_rate']:.2%}\n")
        f.write(f"- 平均天数：{batch_summary['average_days']}\n")
        f.write(f"- 平均行动数：{batch_summary['average_actions']}\n\n")
        f.write("## Agent 行为质量\n")
        f.write(f"- fallback_rate：{batch_summary['fallback_rate_avg']:.2%}\n")
        f.write(f"- invalid_action_total：{total_invalid}\n")
        f.write(f"- action_source_distribution：`{json.dumps(aggregated_action_res_stats, ensure_ascii=False)}`\n\n")
        f.write("## Memory 与数据库\n")
        f.write(f"- memory_usage_count：{report_metrics['memory_metrics']['memory_usage_count']}\n")
        f.write(f"- database_metrics：`{json.dumps(batch_summary['database_metrics'], ensure_ascii=False)}`\n\n")
        f.write("## 投票与猎人事件\n")
        f.write(f"- event_metrics：`{json.dumps(report_metrics['event_metrics'], ensure_ascii=False)}`\n")
        f.write("- 说明：`abstain_count` 来自 `vote.payload_json.is_abstain=true`，不计入任何玩家得票。\n\n")
        f.write("## 成本\n")
        f.write(f"- total_tokens：{total_tokens}\n")
        f.write(f"- avg_tokens_per_game：{report_metrics['cost_metrics']['avg_tokens_per_game']:.2f}\n")

    batch_summary["metrics_report_path"] = metrics_path
    batch_summary["markdown_report_path"] = report_path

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
    print(f"总耗时: {total_duration_ms/1000:.2f}秒")
    print(f"批量总结已保存到: {output}")
    print(f"指标JSON已保存到: {metrics_path}")
    print(f"Markdown报告已保存到: {report_path}")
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
    parser.add_argument("--no-harness", action="store_true", default=False, help="禁用AgentHarness")
    parser.add_argument("--no-persistent-memory", action="store_true", default=False, help="禁用跨局记忆")
    parser.add_argument("--agent-pool", type=str, default="default_12", help="Agent池名称")

    args = parser.parse_args()

    use_harness = not args.no_harness
    enable_persistent_memory = not args.no_persistent_memory

    # 验证
    if use_harness and args.use_legacy_agent:
        print("错误：use_harness=True 与 use_legacy_agent=True 冲突")
        sys.exit(1)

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
    )
