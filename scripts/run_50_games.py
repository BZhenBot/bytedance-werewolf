#!/usr/bin/env python3
"""批量运行狼人杀对局实验

用法:
    python scripts/run_50_games.py --num-games 50
    python scripts/run_50_games.py --num-games 10 --seed 123
    python scripts/run_50_games.py --num-games 50 --output-dir outputs/
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from experiments.runner import run_experiment


def main():
    parser = argparse.ArgumentParser(description="批量运行狼人杀对局实验")
    parser.add_argument(
        "--num-games",
        type=int,
        default=50,
        help="运行局数（默认 50）",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="基础随机种子（默认 42）",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="输出目录（默认 outputs/）",
    )
    parser.add_argument(
        "--cold-start-games",
        type=int,
        default=10,
        help="前 N 局为 cold start，不启用记忆（默认 10）",
    )
    parser.add_argument(
        "--agent-type",
        type=str,
        default="heuristic",
        choices=["heuristic", "llm_mock", "llm"],
        help="Agent 类型: heuristic（规则）、llm_mock（Mock LLM）或 llm（真实 LLM API）",
    )
    parser.add_argument(
        "--use-chroma",
        action="store_true",
        default=False,
        help="启用 Chroma 向量索引（首次运行需下载嵌入模型，较慢）",
    )

    args = parser.parse_args()

    print(f"Starting experiment: {args.num_games} games, seed={args.seed}")
    print(f"Agent type: {args.agent_type}")
    print(f"Cold start: first {args.cold_start_games} games")
    print(f"Memory enabled: games {args.cold_start_games + 1}+")
    print("-" * 60)

    t0 = time.time()
    summary = run_experiment(
        num_games=args.num_games,
        seed=args.seed,
        output_dir=args.output_dir,
        cold_start_games=args.cold_start_games,
        agent_type=args.agent_type,
        use_chroma=args.use_chroma,
    )
    elapsed = time.time() - t0

    print(f"\nExperiment complete: {summary.experiment_id}")
    print(f"  Total:   {summary.total_games}")
    print(f"  Success: {summary.completed}")
    print(f"  Failed:  {summary.failed}")
    print(f"  Time:    {elapsed:.1f}s ({elapsed / max(summary.total_games, 1):.1f}s/game)")
    print()

    agg = summary.aggregate
    if agg:
        print(f"Aggregate:")
        print(f"  Good wins: {agg.get('good_wins', 0)} ({agg.get('good_win_rate', 0):.2%})")
        print(f"  Wolf wins: {agg.get('wolf_wins', 0)} ({agg.get('wolf_win_rate', 0):.2%})")
        print(f"  Avg rounds: {agg.get('avg_rounds', 0)}")
        print(f"  Total completed: {agg.get('total_completed', 0)}")

    output_dir = args.output_dir or os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "outputs"
    )
    print(f"\nOutput: {output_dir}/")
    print(f"  games/                  — {summary.completed} game JSON files")
    print(f"  experiment_summary.json — Experiment metadata")

    if summary.failed > 0:
        print(f"\nFailed games:")
        for g in summary.games:
            if g.get("error"):
                print(f"  {g['game_id']}: {g['error']}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
