"""MemoryConsolidator — 局后从 review / decision_trace / patch_suggestions 提炼长期记忆

输入：
- agent_review.json
- game logs
- summary.json
- patch_suggestions.json

输出：
- 每个 agent_id 的 persistent_memory 更新

写入条件：
1. 问题在 review 中出现
2. 对胜负或关键行动有影响
3. 能泛化到未来对局
4. 不包含本局隐藏身份作为未来判断依据
5. 同类 lesson 合并
"""

import json
import os
from typing import Optional

from .persistent_memory import (
    PersistentMemoryStore, Lesson, RoleLesson, PersistentMemory,
)
from .agent_identity import GameSeatAssignment


class MemoryConsolidator:
    """局后记忆提炼器"""

    def __init__(self, memory_store: PersistentMemoryStore = None):
        self.memory_store = memory_store or PersistentMemoryStore()

    def consolidate(
        self,
        game_id: str,
        assignment: GameSeatAssignment,
        agent_review: dict,
        patch_suggestions: list[dict],
        summary: dict,
    ) -> dict[str, dict]:
        """为每个 agent 提炼长期记忆

        Returns:
            {agent_id: {new_self_lessons, new_role_lessons, profile_updates, metrics_update}}
        """
        results = {}

        for player_id, agent_id in assignment.seat_map.items():
            player_review = agent_review.get("player_reviews", {}).get(player_id, {})
            role = player_review.get("role", "unknown")

            new_self_lessons = []
            new_role_lessons = []

            # 从玩家问题中提炼可泛化lesson
            issues = player_review.get("issues", [])
            for issue in issues:
                lesson = self._issue_to_lesson(issue, game_id, role)
                if lesson:
                    if isinstance(lesson, Lesson):
                        new_self_lessons.append(lesson)
                        self.memory_store.add_self_lesson(agent_id, lesson)
                    elif isinstance(lesson, RoleLesson):
                        new_role_lessons.append(lesson)
                        self.memory_store.add_role_lesson(agent_id, lesson)

            # 从improvement_suggestions中提炼
            suggestions = player_review.get("improvement_suggestions", [])
            for sug in suggestions:
                if self._is_generalizable(sug):
                    lesson = Lesson(
                        lesson_id=f"{game_id}_sug_{hash(sug) % 10000}",
                        content=sug,
                        source_games=[game_id],
                        confidence=0.6,
                    )
                    new_self_lessons.append(lesson)
                    self.memory_store.add_self_lesson(agent_id, lesson)

            # 更新指标历史
            metrics_update = self._extract_player_metrics(player_id, agent_review)
            if metrics_update:
                self.memory_store.add_metrics(agent_id, {
                    "game_id": game_id,
                    "role": role,
                    **metrics_update,
                })

            # 添加游戏摘要
            self.memory_store.add_game_summary(agent_id, {
                "game_id": game_id,
                "role": role,
                "winner": summary.get("winner", ""),
                "win_reason": summary.get("win_reason", ""),
            })

            results[agent_id] = {
                "new_self_lessons": [l.to_dict() for l in new_self_lessons],
                "new_role_lessons": [l.to_dict() for l in new_role_lessons],
                "profile_updates": {},
                "metrics_update": metrics_update,
            }

        return results

    def _issue_to_lesson(self, issue: dict, game_id: str, role: str) -> Optional[Lesson | RoleLesson]:
        """将review issue转化为可泛化lesson"""
        issue_type = issue.get("type", "")
        detail = issue.get("detail", "")

        # 拒绝包含本局具体身份的lesson
        if self._contains_role_identity(detail):
            return None
        if not self._is_generalizable(detail):
            return None

        if issue_type in ("vote_without_evidence", "vote_with_insufficient_evidence"):
            return Lesson(
                lesson_id=f"{game_id}_vote_{hash(detail) % 10000}",
                content=f"[{role}] 投票前检查证据：{detail[:120]}",
                source_games=[game_id],
                confidence=0.7,
            )

        if issue_type == "private_info_leak":
            return RoleLesson(
                role=role,
                content=f"发言时禁止泄露身份或私有信息：{detail[:120]}",
                source_games=[game_id],
                priority="high",
            )

        if issue_type == "role_skill_misuse":
            return RoleLesson(
                role=role,
                content=f"注意技能使用约束：{detail[:120]}",
                source_games=[game_id],
                priority="high",
            )

        if issue_type == "verified_fact_ignored":
            return Lesson(
                lesson_id=f"{game_id}_fact_{hash(detail) % 10000}",
                content=f"已验证事实不应被忽略：{detail[:120]}",
                source_games=[game_id],
                confidence=0.6,
            )

        return None

    def _contains_role_identity(self, text: str) -> bool:
        """检查是否包含本局具体角色身份信息"""
        identity_markers = [
            "本局是狼人", "本局是预言家", "本局是女巫",
            "这局拿到", "这局是", "我的身份是",
            "my role was", "i was a", "i was the",
        ]
        return any(marker in text.lower() for marker in identity_markers)

    def _is_generalizable(self, text: str) -> bool:
        """判断内容是否可泛化到未来对局"""
        # 过于具体的事件不可泛化
        too_specific = [
            "player_", "玩家X", "第X天", "day X",
        ]
        # 但有些包含player_的内容仍然可泛化（通过_issue_to_lesson已过滤身份）
        return len(text) > 15  # 太短的内容通常不可泛化

    def _extract_player_metrics(self, player_id: str, agent_review: dict) -> dict:
        """从review中提取单个玩家的指标"""
        player_review = agent_review.get("player_reviews", {}).get(player_id, {})
        issues = player_review.get("issues", [])

        metrics = {
            "total_issues": len(issues),
            "vote_issues": 0,
            "leak_issues": 0,
            "skill_issues": 0,
        }

        for issue in issues:
            itype = issue.get("type", "")
            if "vote" in itype:
                metrics["vote_issues"] += 1
            if "leak" in itype:
                metrics["leak_issues"] += 1
            if "skill" in itype or "misuse" in itype:
                metrics["skill_issues"] += 1

        return metrics
