"""评估模块 — 指标计算和报告生成"""

from .metrics import (
    GameMetrics,
    AggregateMetrics,
    load_game,
    load_all_games,
    compute_all_metrics,
    compute_aggregate,
    compute_attack_rate,
    compute_follow_vote_rate,
    compute_vote_change_rate,
    compute_speech_vote_consistency,
    compute_counter_attack_rate,
    compute_avg_survival_rounds,
    compute_illegal_action_rate,
    compute_wolf_vote_accuracy,
    compute_memory_prediction_accuracy,
)
