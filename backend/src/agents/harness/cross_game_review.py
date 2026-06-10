"""CrossGameReview — 跨局趋势分析

为每个 agent_id 生成多局趋势报告，包括：
- games_played
- win_rate_by_role
- common_issues
- improving_metrics / regressing_metrics
- recommended_training_focus
"""

import json
import os
from typing import Optional
from dataclasses import dataclass, field

from .persistent_memory import PersistentMemoryStore


@dataclass
class CrossGameReview:
    """跨局聚合分析"""
    agent_id: str = ""
    games_played: int = 0
    win_rate_by_role: dict[str, float] = field(default_factory=dict)
    common_issues: list[dict] = field(default_factory=list)
    improving_metrics: list[str] = field(default_factory=list)
    regressing_metrics: list[str] = field(default_factory=list)
    recommended_training_focus: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "games_played": self.games_played,
            "win_rate_by_role": self.win_rate_by_role,
            "common_issues": self.common_issues,
            "improving_metrics": self.improving_metrics,
            "regressing_metrics": self.regressing_metrics,
            "recommended_training_focus": self.recommended_training_focus,
        }


class CrossGameReviewer:
    """跨局趋势分析器"""

    def __init__(self, memory_store: PersistentMemoryStore = None):
        self.memory_store = memory_store or PersistentMemoryStore()

    def analyze(self, agent_id: str) -> CrossGameReview:
        """分析单个agent的跨局趋势"""
        memory = self.memory_store.get_or_create(agent_id)
        review = CrossGameReview(agent_id=agent_id)
        review.games_played = memory.games_played

        # 统计胜率
        review.win_rate_by_role = self._calc_win_rate_by_role(memory)

        # 统计常见问题
        review.common_issues = self._aggregate_issues(memory)

        # 检测改进/退步趋势
        improving, regressing = self._detect_trends(memory)
        review.improving_metrics = improving
        review.regressing_metrics = regressing

        # 推荐训练重点
        review.recommended_training_focus = self._recommend_focus(memory, review)

        return review

    def analyze_all(self, agent_ids: list[str]) -> dict[str, CrossGameReview]:
        """批量分析所有agent"""
        return {aid: self.analyze(aid) for aid in agent_ids}

    def _calc_win_rate_by_role(self, memory) -> dict[str, float]:
        """按角色统计胜率"""
        role_stats = {}
        for summary in memory.recent_game_summaries:
            role = summary.get("role", "unknown")
            winner = summary.get("winner", "")
            if role not in role_stats:
                role_stats[role] = {"wins": 0, "total": 0}
            role_stats[role]["total"] += 1
            # 判断该agent的阵营是否赢了
            agent_team = "werewolf" if role == "werewolf" else "good"
            if winner == agent_team:
                role_stats[role]["wins"] += 1

        return {
            role: round(stats["wins"] / stats["total"], 2) if stats["total"] > 0 else 0
            for role, stats in role_stats.items()
        }

    def _aggregate_issues(self, memory) -> list[dict]:
        """聚合所有游戏中的问题"""
        issue_counts = {}
        for metrics_entry in memory.metrics_history:
            game_id = metrics_entry.get("game_id", "?")
            for key in ["vote_issues", "leak_issues", "skill_issues"]:
                count = metrics_entry.get(key, 0)
                if count > 0:
                    if key not in issue_counts:
                        issue_counts[key] = {"count": 0, "games": []}
                    issue_counts[key]["count"] += count
                    issue_counts[key]["games"].append(game_id)

        result = []
        for issue_type, data in sorted(issue_counts.items(), key=lambda x: -x[1]["count"]):
            result.append({
                "issue_type": issue_type,
                "total_count": data["count"],
                "affected_games": list(set(data["games"]))[:5],
                "average_per_game": round(data["count"] / memory.games_played, 1) if memory.games_played > 0 else 0,
            })

        return result

    def _detect_trends(self, memory) -> tuple[list[str], list[str]]:
        """检测指标趋势"""
        if len(memory.metrics_history) < 2:
            return [], []

        # 按时间排序
        sorted_metrics = sorted(memory.metrics_history, key=lambda m: m.get("timestamp", ""))

        # 比较前半与后半
        mid = len(sorted_metrics) // 2
        first_half = sorted_metrics[:mid]
        second_half = sorted_metrics[mid:]

        improving = []
        regressing = []

        metrics_keys = ["total_issues", "vote_issues", "leak_issues", "skill_issues"]
        for key in metrics_keys:
            first_avg = sum(m.get(key, 0) for m in first_half) / len(first_half)
            second_avg = sum(m.get(key, 0) for m in second_half) / len(second_half)

            if first_avg > second_avg + 0.5:
                improving.append(f"{key}（{first_avg:.1f}→{second_avg:.1f}）")
            elif second_avg > first_avg + 0.5:
                regressing.append(f"{key}（{first_avg:.1f}→{second_avg:.1f}）")

        return improving, regressing

    def _recommend_focus(self, memory, review: CrossGameReview) -> list[str]:
        """推荐训练重点"""
        focus = []

        # 从common_issues提取最频繁的问题
        if review.common_issues:
            top_issue = review.common_issues[0]
            if top_issue["issue_type"] == "vote_issues":
                focus.append("减少无证据投票：投票前检查suspicion_evidence是否充分")
            elif top_issue["issue_type"] == "leak_issues":
                focus.append("加强信息隔离意识：发言前检查是否包含私有信息")
            elif top_issue["issue_type"] == "skill_issues":
                focus.append("技能使用检查：使用技能前确认硬约束（不能连守、不能同夜双药等）")

        # 从regressing_metrics提取需要改进的
        for reg in review.regressing_metrics[:2]:
            metric_name = reg.split("（")[0] if "（" in reg else reg
            focus.append(f"关注退步指标: {metric_name}")

        # 从self_lessons提取高频lesson
        high_confidence_lessons = [l for l in memory.self_lessons if l.confidence > 0.7]
        if high_confidence_lessons:
            # 使用次数最少的lesson优先级最高（需要强化）
            least_used = sorted(high_confidence_lessons, key=lambda l: l.times_used)[:2]
            for lesson in least_used:
                focus.append(f"强化经验: {lesson.content[:80]}")

        return focus[:5]

    def export(self, agent_id: str, output_dir: str = "reports") -> str:
        """导出跨局分析报告"""
        review = self.analyze(agent_id)
        os.makedirs(output_dir, exist_ok=True)
        path = os.path.join(output_dir, f"{agent_id}_cross_game_review.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(review.to_dict(), f, indent=2, ensure_ascii=False)
        return path
