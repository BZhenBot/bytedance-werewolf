#!/usr/bin/env python3
"""指标统计和报告生成脚本

从 outputs/games/ 加载所有对局记录，计算 11 个核心指标，
生成 JSON 指标文件和 Markdown 报告。

用法:
    python scripts/generate_report.py

输出:
    outputs/metrics/50_games_metrics.json
    outputs/reports/final_report.md
    outputs/reports/memory_summary.md
"""

import os
import sys

# 项目根目录
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
GAMES_DIR = os.path.join(ROOT_DIR, "outputs", "games")
METRICS_DIR = os.path.join(ROOT_DIR, "outputs", "metrics")
REPORTS_DIR = os.path.join(ROOT_DIR, "outputs", "reports")

sys.path.insert(0, BACKEND_DIR)

from evaluation.metrics import load_all_games, compute_aggregate
from evaluation.report import generate_metrics_json, generate_final_report, generate_memory_summary


def main():
    print(f"加载游戏记录: {GAMES_DIR}")

    games = load_all_games(GAMES_DIR)
    if not games:
        print("⚠️ 未找到任何对局记录（outputs/games/game_*.json）")
        print("请先运行游戏生成数据，或至少保留 game_001.json")
        sys.exit(1)

    print(f"已加载 {len(games)} 局游戏记录")

    # 计算聚合指标
    print("计算指标...")
    metrics = compute_aggregate(games)

    # 确保输出目录存在
    os.makedirs(METRICS_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)

    # 1. JSON 指标文件
    metrics_path = os.path.join(METRICS_DIR, "50_games_metrics.json")
    print(f"生成: {metrics_path}")
    generate_metrics_json(metrics, metrics_path)

    # 2. 最终报告
    report_path = os.path.join(REPORTS_DIR, "final_report.md")
    print(f"生成: {report_path}")
    generate_final_report(metrics, report_path)

    # 3. 记忆系统总结
    memory_path = os.path.join(REPORTS_DIR, "memory_summary.md")
    print(f"生成: {memory_path}")
    generate_memory_summary(metrics, memory_path)

    print("\n✅ 所有报告生成完毕")
    _print_summary(metrics)


def _print_summary(metrics):
    """命令行简要输出"""
    m = metrics
    print(f"\n─── 核心指标摘要 ───")
    print(f"总局数:     {m.total_games}")
    print(f"狼人胜率:   {m.werewolf_win_rate:.2%}  ({m.werewolf_wins}/{m.total_games})")
    print(f"好人胜率:   {m.good_win_rate:.2%}  ({m.good_wins}/{m.total_games})")
    print(f"攻击率:     {m.avg_attack_rate:.2%}")
    print(f"跟票率:     {m.avg_follow_vote_rate:.2%}")
    print(f"改票率:     {m.avg_vote_change_rate:.2%}")
    print(f"言行一致率: {m.avg_speech_vote_consistency:.2%}")
    print(f"反打率:     {m.avg_counter_attack_rate:.2%}")
    print(f"平均存活:   {m.avg_survival_rounds:.2f} 轮")
    print(f"非法动作率: {m.avg_illegal_action_rate:.2%}")
    print(f"投狼命中率: {m.avg_wolf_vote_accuracy:.2%}")
    print(f"记忆预测:   {m.avg_memory_prediction_accuracy:.2%}")


if __name__ == "__main__":
    main()
