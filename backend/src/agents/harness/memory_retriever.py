"""MemoryRetriever — 行动前检索少量相关长期记忆

限制：
- self_lessons 最多 3 条
- role_lessons 最多 3 条
- opponent_style_notes 每个对手最多 1 条
- 不返回历史身份判断
- 每条 memory 必须有 reason_for_retrieval
"""

from typing import Optional

from .persistent_memory import PersistentMemoryStore, PersistentMemory


class MemoryRetriever:
    """长期记忆检索器"""

    def __init__(self, memory_store: PersistentMemoryStore = None):
        self.memory_store = memory_store or PersistentMemoryStore()

    def retrieve(
        self,
        agent_id: str,
        role: str,
        phase: str,
        current_focus: list[str] = None,
        visible_agent_ids: list[str] = None,
    ) -> dict:
        """检索与当前上下文相关的长期记忆

        Args:
            agent_id: 当前agent的ID
            role: 当前角色
            phase: 当前阶段
            current_focus: 当前焦点玩家ID列表
            visible_agent_ids: 可见的其他agent_id列表

        Returns:
            {self_lessons, role_lessons, opponent_style_notes}
        """
        memory = self.memory_store.get_or_create(agent_id)

        result = {
            "self_lessons": [],
            "role_lessons": [],
            "opponent_style_notes": [],
        }

        # 检索与当前阶段相关的self_lessons（最多3条）
        self_lessons = self._retrieve_self_lessons(memory, role, phase)
        result["self_lessons"] = self_lessons[:3]

        # 检索与当前角色相关的role_lessons（最多3条，按priority排序）
        role_lessons = self._retrieve_role_lessons(memory, role, phase)
        result["role_lessons"] = role_lessons[:3]

        # 检索对手风格（最多每个对手1条）
        if visible_agent_ids:
            opponent_notes = self._retrieve_opponent_style(memory, visible_agent_ids)
            result["opponent_style_notes"] = opponent_notes

        # 标记已使用
        for lesson_data in result["self_lessons"]:
            self._mark_used(memory, lesson_data.get("lesson_id", ""))

        return result

    def _retrieve_self_lessons(self, memory: PersistentMemory, role: str, phase: str) -> list[dict]:
        """检索相关自我经验"""
        relevant = []

        phase_keywords = {
            "vote": ["投票", "vote", "放逐", "跟票", "证据"],
            "speech": ["发言", "speech", "分析", "讨论"],
            "night": ["技能", "skill", "夜晚", "查验", "刀", "守护"],
        }

        keywords = phase_keywords.get(phase, []) + [role]

        for lesson in memory.self_lessons:
            relevance = self._calculate_relevance(lesson.content, keywords)
            if relevance > 0:
                relevant.append({
                    "lesson_id": lesson.lesson_id,
                    "content": lesson.content,
                    "confidence": lesson.confidence,
                    "source_games": lesson.source_games,
                    "reason_for_retrieval": f"匹配关键词(phase={phase}, role={role})",
                })

        # 按confidence和relevance排序
        relevant.sort(key=lambda x: x["confidence"], reverse=True)
        return relevant

    def _retrieve_role_lessons(self, memory: PersistentMemory, role: str, phase: str) -> list[dict]:
        """检索角色相关经验"""
        relevant = []

        # 当前角色的lessons
        role_lessons = memory.role_lessons.get(role, [])
        for rl in role_lessons:
            relevance = self._calculate_relevance(rl.content, [phase])
            if relevance >= 0 or rl.priority == "high":
                relevant.append({
                    "role": rl.role,
                    "content": rl.content,
                    "priority": rl.priority,
                    "source_games": rl.source_games,
                    "reason_for_retrieval": f"role={role}" + ("(high priority)" if rl.priority == "high" else ""),
                })

        # 按priority排序：high > medium > low
        priority_order = {"high": 0, "medium": 1, "low": 2}
        relevant.sort(key=lambda x: priority_order.get(x["priority"], 1))
        return relevant

    def _retrieve_opponent_style(self, memory: PersistentMemory, visible_agent_ids: list[str]) -> list[dict]:
        """检索对手风格记忆（每个对手最多1条）"""
        notes = []

        for opp_id in visible_agent_ids:
            if opp_id == memory.agent_id:
                continue
            entry = memory.opponent_style_memory.get(opp_id)
            if entry and entry.notes:
                notes.append({
                    "agent_id": opp_id,
                    "observed_style": entry.observed_style,
                    "notes": entry.notes[-2:],  # 最近2条
                    "games_observed": entry.games_observed,
                    "do_not_use_as_identity_evidence": True,
                    "reason_for_retrieval": f"历史观察({entry.games_observed}局)：风格参考，非身份信息",
                })

        return notes

    def _calculate_relevance(self, content: str, keywords: list[str]) -> int:
        """简单关键词匹配计算相关性"""
        content_lower = content.lower()
        score = 0
        for kw in keywords:
            if kw.lower() in content_lower:
                score += 1
        return score

    def _mark_used(self, memory: PersistentMemory, lesson_id: str):
        """标记lesson为已使用"""
        from datetime import datetime
        for lesson in memory.self_lessons:
            if lesson.lesson_id == lesson_id:
                lesson.last_used_at = datetime.now().isoformat()
                lesson.times_used += 1
                break
