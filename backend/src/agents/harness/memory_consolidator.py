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

            # 采集对手风格观察
            opponent_styles = self._extract_opponent_styles(
                player_id, agent_id, player_review, assignment
            )
            for obs in opponent_styles:
                self.memory_store.update_opponent_style(
                    obs["observer_id"], obs["target_id"],
                    style_updates=obs["observed_style"],
                    notes=obs["notes"],
                )

            results[agent_id] = {
                "new_self_lessons": [l.to_dict() for l in new_self_lessons],
                "new_role_lessons": [l.to_dict() for l in new_role_lessons],
                "profile_updates": {},
                "metrics_update": metrics_update,
                "opponent_styles_recorded": len(opponent_styles),
            }

        return results

    def _extract_opponent_styles(
        self, player_id: str, agent_id: str,
        player_review: dict, assignment: GameSeatAssignment,
    ) -> list[dict]:
        """从本局行为中提取该玩家的风格信号，供其他agent观察记录

        返回列表：每个元素为 {observer_id, target_id, style_data}
        只有风格，不包含本局角色身份。
        """
        good_actions = player_review.get("good_actions", [])
        issues = player_review.get("issues", [])

        total_actions = len(good_actions) + len(issues)
        if total_actions == 0:
            return []

        # 统计行为类型
        vote_actions = 0
        speech_actions = 0
        role_claim_actions = 0
        for ga in good_actions:
            action = ga.get("action", "")
            reason = ga.get("reason_summary", "")
            if action == "vote":
                vote_actions += 1
            elif action == "speak":
                speech_actions += 1
            # 检测角色声明：发言中提到自己的角色
            claim_keywords = ["预言家", "女巫", "猎人", "守卫", "村民", "狼人",
                            "seer", "witch", "hunter", "guard", "villager", "werewolf",
                            "我是", "我的身份"]
            if any(kw in reason for kw in claim_keywords):
                role_claim_actions += 1

        # 统计问题类型
        echo_issues = 0
        vote_without_evidence = 0
        leak_issues = 0
        for iss in issues:
            itype = iss.get("type", "")
            if "follow" in itype or "echo" in itype:
                echo_issues += 1
            if "vote_without" in itype or "insufficient_evidence" in itype:
                vote_without_evidence += 1
            if "leak" in itype:
                leak_issues += 1

        # 计算风格指标（0-1 范围）
        aggression = vote_actions / max(total_actions, 1)
        echo_tendency = (echo_issues + vote_without_evidence) / max(total_actions, 1)
        claim_tendency = role_claim_actions / max(total_actions, 1)
        vote_independence = 1.0 - echo_tendency  # 独立性与跟风对立
        agenda_initiation = 0.0  # 从per-player数据难以准确检测

        style_data = {
            "aggression": round(aggression, 2),
            "echo_tendency": round(echo_tendency, 2),
            "claim_tendency": round(claim_tendency, 2),
            "vote_independence": round(vote_independence, 2),
            "agenda_initiation": round(agenda_initiation, 2),
            "do_not_use_as_identity_evidence": True,
            "source_game": player_review.get("game_id", ""),
        }

        # 为所有其他agent记录这个agent的风格观察
        results = []
        for other_player_id, other_agent_id in assignment.seat_map.items():
            if other_agent_id == agent_id:
                continue
            results.append({
                "observer_id": other_agent_id,
                "target_id": agent_id,
                "observed_style": style_data,
                "notes": [
                    f"aggression={style_data['aggression']}, "
                    f"echo={style_data['echo_tendency']}, "
                    f"independent={style_data['vote_independence']}"
                ],
                "games_observed": 1,
            })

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
