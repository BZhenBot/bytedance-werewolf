#!/usr/bin/env python3
import argparse
import json
import os
import time
import random
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from run_single_game import run_single_game


def run_batch_games(
    num_games: int = 5,
    use_legacy_agent: bool = False,
    use_real_llm: bool = False,
    max_days: int = 10,
    seed: int = None,
    output: str = "batch_summary.json",
    log_dir: str = "logs",
    max_workers: int = 1  # 默认串行运行，避免并发问题
) -> Dict[str, Any]:
    """批量运行多局游戏"""
    print(f"开始批量运行 {num_games} 局游戏...")
    
    if seed is not None:
        random.seed(seed)
    
    game_summaries: List[Dict[str, Any]] = []
    success_count = 0
    failure_count = 0
    start_time = time.time()
    
    # 生成每个游戏的随机种子
    game_seeds = [random.randint(1, 1000000) for _ in range(num_games)] if seed is None else [seed + i for i in range(num_games)]
    
    if max_workers > 1:
        # 并行运行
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
                    log_dir=log_dir
                )
                futures.append(future)
            
            for i, future in enumerate(as_completed(futures)):
                try:
                    summary = future.result()
                    game_summaries.append(summary)
                    if summary["llm_error_count"] == 0 and summary["winner"] != "draw":
                        success_count += 1
                    else:
                        failure_count += 1
                    print(f"完成第 {i+1}/{num_games} 局游戏，获胜方: {summary['winner']}")
                except Exception as e:
                    print(f"第 {i+1} 局游戏运行失败: {e}")
                    failure_count += 1
    else:
        # 串行运行
        for i in range(num_games):
            print(f"\n=== 第 {i+1}/{num_games} 局游戏 ===")
            try:
                game_seed = game_seeds[i]
                summary = run_single_game(
                    use_legacy_agent=use_legacy_agent,
                    use_real_llm=use_real_llm,
                    max_days=max_days,
                    seed=game_seed,
                    log_dir=log_dir
                )
                game_summaries.append(summary)
                if summary["llm_error_count"] == 0 and summary["winner"] != "draw":
                    success_count += 1
                else:
                    failure_count += 1
            except Exception as e:
                print(f"第 {i+1} 局游戏运行失败: {e}")
                import traceback
                traceback.print_exc()
                failure_count += 1
    
    # 计算统计信息
    total_duration_ms = int((time.time() - start_time) * 1000)
    
    # 计算各阵营胜率
    villager_wins = sum(1 for s in game_summaries if s["winner"] == "good")
    werewolf_wins = sum(1 for s in game_summaries if s["winner"] == "werewolf")
    draw_games = sum(1 for s in game_summaries if s["winner"] == "draw")
    
    total_valid_games = villager_wins + werewolf_wins
    villager_win_rate = villager_wins / total_valid_games if total_valid_games > 0 else 0
    werewolf_win_rate = werewolf_wins / total_valid_games if total_valid_games > 0 else 0
    
    # 计算平均指标
    total_days_list = [s["total_days"] for s in game_summaries]
    average_days = sum(total_days_list) / len(total_days_list) if total_days_list else 0
    
    total_actions_list = [s["total_actions"] for s in game_summaries]
    average_actions = sum(total_actions_list) / len(total_actions_list) if total_actions_list else 0
    
    total_fallback_list = [s["fallback_count"] for s in game_summaries]
    total_fallback = sum(total_fallback_list)
    total_actions_all = sum(total_actions_list)
    fallback_rate = total_fallback / total_actions_all if total_actions_all > 0 else 0
    
    # 生成批量总结
    batch_summary = {
        "num_games": num_games,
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
        "fallback_rate": round(fallback_rate, 4),
        "total_duration_ms": total_duration_ms,
        "average_duration_ms": round(total_duration_ms / num_games, 2) if num_games > 0 else 0,
        "use_legacy_agent": use_legacy_agent,
        "use_real_llm": use_real_llm,
        "seed": seed,
        "game_summaries": game_summaries
    }
    
    # 写入总结文件
    with open(output, 'w') as f:
        json.dump(batch_summary, f, indent=2, ensure_ascii=False)
    
    # 打印统计结果
    print("\n" + "="*50)
    print("批量游戏运行完成！")
    print(f"总游戏数: {num_games}")
    print(f"成功局数: {success_count}")
    print(f"失败局数: {failure_count}")
    print(f"平局数: {draw_games}")
    print(f"好人胜率: {villager_win_rate:.2%} ({villager_wins}局)")
    print(f"狼人胜率: {werewolf_win_rate:.2%} ({werewolf_wins}局)")
    print(f"平均天数: {average_days:.1f}")
    print(f"平均行动数: {average_actions:.0f}")
    print(f"总Fallback次数: {total_fallback}")
    print(f"Fallback率: {fallback_rate:.2%}")
    print(f"总耗时: {total_duration_ms/1000:.2f}秒")
    print(f"平均每局耗时: {total_duration_ms/num_games/1000:.2f}秒")
    print(f"批量总结已保存到: {output}")
    print("="*50)
    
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
    
    args = parser.parse_args()
    
    # 确保输出目录存在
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
        max_workers=args.max_workers
    )
