"""MemoryRetriever — 行动前检索少量相关长期记忆

限制：
- self_lessons 最多 3 条
- role_lessons 最多 3 条
- opponent_style_notes 每个对手最多 1 条
- 总记忆条目不超过 8 条
- 不返回历史身份判断
- 每条 memory 必须有 score 和 reason_for_retrieval
"""

from datetime import datetime, timezone
from typing import Optional

from .persistent_memory import PersistentMemoryStore, PersistentMemory
from ...db.database import session_scope
from ...db.repositories import AgentMemoryRepository


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryRetriever:
    """长期记忆检索器（带相关性评分）"""

    # 评分权重
    ROLE_MATCH_WEIGHT = 0.35
    PHASE_MATCH_WEIGHT = 0.20
    ISSUE_MATCH_WEIGHT = 0.25
    RECENCY_WEIGHT = 0.10
    CONFIDENCE_WEIGHT = 0.10

    # 最低分数阈值
    MIN_SCORE = 0.10

    # 全局限制
    MAX_TOTAL_ITEMS = 8
    MAX_SELF_LESSONS = 3
    MAX_ROLE_LESSONS = 3

    def __init__(self, memory_store: PersistentMemoryStore = None):
        self.memory_store = memory_store or PersistentMemoryStore()

    def retrieve(
        self,
        agent_id: str,
        role: str,
        phase: str,
        current_focus: list[str] = None,
        visible_agent_ids: list[str] = None,
        game_id: str = None,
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
        current_focus = current_focus or []

        result = {
            "self_lessons": [],
            "role_lessons": [],
            "opponent_style_notes": [],
        }

        # 检索self_lessons（带评分、排序、截断）
        scored_self = self._retrieve_self_lessons(memory, role, phase, current_focus)
        result["self_lessons"] = scored_self[:self.MAX_SELF_LESSONS]

        # 检索role_lessons（带评分、排序、截断）
        scored_role = self._retrieve_role_lessons(memory, role, phase, current_focus)
        result["role_lessons"] = scored_role[:self.MAX_ROLE_LESSONS]

        # 检索对手风格（每个对手最多1条）。最终是否注入由 prompt 层按阶段过滤。
        if visible_agent_ids:
            opponent_notes = self._retrieve_opponent_style(memory, visible_agent_ids)
            result["opponent_style_notes"] = opponent_notes

        # 全局上限：总记忆不超过 MAX_TOTAL_ITEMS
        total_so_far = len(result["self_lessons"]) + len(result["role_lessons"]) + len(result["opponent_style_notes"])
        if total_so_far > self.MAX_TOTAL_ITEMS:
            # 先从opponent中裁减
            excess = total_so_far - self.MAX_TOTAL_ITEMS
            while excess > 0 and len(result["opponent_style_notes"]) > 0:
                result["opponent_style_notes"].pop()
                excess -= 1
            # 再从role中裁减
            while excess > 0 and len(result["role_lessons"]) > 0:
                result["role_lessons"].pop()
                excess -= 1
            # 最后从self中裁减
            while excess > 0 and len(result["self_lessons"]) > 0:
                result["self_lessons"].pop()
                excess -= 1

        # 标记已使用
        self._record_retrieval_usage(game_id, agent_id, result)

        return result

    def record_prompt_injection(self, game_id: str, agent_id: str, memory_context: dict) -> None:
        self._record_retrieval_usage(game_id, agent_id, memory_context, usage_type="injected_to_prompt")

    # ------------------------------------------------------------------
    # score_memory — 多维评分
    # ------------------------------------------------------------------

    def score_memory(
        self,
        content: str,
        role: str,
        phase: str,
        confidence: float = 0.5,
        last_used_at: Optional[str] = None,
        times_used: int = 0,
        focus: list[str] = None,
    ) -> tuple[float, list[str]]:
        """计算记忆内容与当前上下文的相关性分数

        Returns:
            (score, reason_parts) — score ∈ [0.0, 1.0], reason_parts 解释各项得分
        """
        focus = focus or []
        reasons: list[str] = []
        content_lower = content.lower()
        score = 0.0
        content_hit = 0.0  # role+phase+issue 的内容匹配分数

        # --- role_match (0.35) ---
        role_keywords_map = {
            "werewolf": ["狼人", "狼", "刀", "杀", "队友", "werewolf", "wolf"],
            "villager": ["村民", "平民", "villager", "好人", "投票"],
            "seer": ["预言家", "查验", "查", "金水", "查杀", "seer"],
            "witch": ["女巫", "解药", "毒药", "救", "毒", "witch"],
            "guard": ["守卫", "守护", "守", "guard"],
            "hunter": ["猎人", "开枪", "带", "hunter"],
        }
        role_kws = role_keywords_map.get(role, [role])
        role_hits = sum(1 for kw in role_kws if kw.lower() in content_lower)
        if role_hits > 0:
            role_score = min(self.ROLE_MATCH_WEIGHT, role_hits * 0.12)
            score += role_score
            content_hit += role_score
            reasons.append(f"角色匹配({role}):+{role_score:.2f}")
        else:
            reasons.append(f"角色匹配({role}):+0.00")

        # --- phase_match (0.20) ---
        phase_keywords_map = {
            "night": ["夜晚", "技能", "night", "查验", "刀", "解药", "毒药", "守护", "skill"],
            "speech": ["发言", "speech", "讨论", "分析", "表水", "聊"],
            "vote": ["投票", "vote", "放逐", "归票", "证据", "票"],
        }
        phase_kws = phase_keywords_map.get(phase, [phase])
        phase_hits = sum(1 for kw in phase_kws if kw.lower() in content_lower)
        if phase_hits > 0:
            phase_score = min(self.PHASE_MATCH_WEIGHT, phase_hits * 0.08)
            score += phase_score
            content_hit += phase_score
            reasons.append(f"阶段匹配({phase}):+{phase_score:.2f}")
        else:
            reasons.append(f"阶段匹配({phase}):+0.00")

        # --- issue_match (0.25) ---
        issue_keywords = [
            "证据不足", "跟票", "盲投", "泄露", "信息", "矛盾",
            "忽略", "事实", "验证", "confirmed", "evidence", "insufficient",
            "leak", "contradiction", "private_info", "verified_fact",
        ]
        issue_hits = sum(1 for kw in issue_keywords if kw.lower() in content_lower)
        if issue_hits > 0:
            issue_score = min(self.ISSUE_MATCH_WEIGHT, issue_hits * 0.10)
            score += issue_score
            content_hit += issue_score
            reasons.append(f"问题匹配:+{issue_score:.2f}")
        else:
            reasons.append("问题匹配:+0.00")

        # recency/confidence 仅在内容有匹配时生效
        if content_hit > 0.0:
            # --- recency (0.10) ---
            recency_score = 0.0
            if last_used_at:
                try:
                    last_dt = datetime.fromisoformat(last_used_at.replace("Z", "+00:00"))
                    now = datetime.now(timezone.utc)
                    hours_ago = (now - last_dt).total_seconds() / 3600
                    if hours_ago > 48:
                        recency_score = self.RECENCY_WEIGHT
                    elif hours_ago > 24:
                        recency_score = self.RECENCY_WEIGHT * 0.7
                    elif hours_ago > 1:
                        recency_score = self.RECENCY_WEIGHT * 0.3
                    else:
                        recency_score = 0.0
                except (ValueError, TypeError):
                    recency_score = self.RECENCY_WEIGHT * 0.5
            else:
                recency_score = self.RECENCY_WEIGHT * 0.8
            score += recency_score
            reasons.append(f"时效性:+{recency_score:.2f}")

            # --- confidence (0.10) ---
            conf_score = min(self.CONFIDENCE_WEIGHT, confidence * self.CONFIDENCE_WEIGHT)
            score += conf_score
            reasons.append(f"置信度(conf={confidence:.2f}):+{conf_score:.2f}")
        else:
            reasons.append("时效性:+0.00 (无内容匹配)")
            reasons.append("置信度:+0.00 (无内容匹配)")

        # --- 负面过滤 ---
        if score < self.MIN_SCORE:
            reasons.append(f"分数{score:.2f}<阈值{self.MIN_SCORE},已过滤")

        return (round(score, 4), reasons)

    # ------------------------------------------------------------------
    # 各类型检索
    # ------------------------------------------------------------------

    def _retrieve_self_lessons(
        self, memory: PersistentMemory, role: str, phase: str, focus: list[str],
    ) -> list[dict]:
        """检索相关自我经验（带评分）"""
        scored = []

        for lesson in memory.self_lessons:
            score, reasons = self.score_memory(
                content=lesson.content,
                role=role,
                phase=phase,
                confidence=lesson.confidence,
                last_used_at=lesson.last_used_at,
                times_used=lesson.times_used,
                focus=focus,
            )
            if score >= self.MIN_SCORE:
                scored.append({
                    "memory_id": int(lesson.lesson_id) if str(lesson.lesson_id).isdigit() else None,
                    "lesson_id": lesson.lesson_id,
                    "content": lesson.content,
                    "confidence": lesson.confidence,
                    "source_games": lesson.source_games,
                    "score": score,
                    "reason_for_retrieval": " | ".join(reasons),
                })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored

    def _retrieve_role_lessons(
        self, memory: PersistentMemory, role: str, phase: str, focus: list[str],
    ) -> list[dict]:
        """检索角色相关经验（带评分）"""
        scored = []

        role_lessons = memory.role_lessons.get(role, [])
        for rl in role_lessons:
            score, reasons = self.score_memory(
                content=rl.content,
                role=role,
                phase=phase,
                confidence=1.0 if rl.priority == "high" else 0.7 if rl.priority == "medium" else 0.4,
            )
            # high-priority 即使低分也保留
            if score >= self.MIN_SCORE or rl.priority == "high":
                scored.append({
                    "memory_id": None,
                    "role": rl.role,
                    "content": rl.content,
                    "priority": rl.priority,
                    "source_games": rl.source_games,
                    "score": score,
                    "reason_for_retrieval": " | ".join(reasons),
                })

        # 双重排序：priority 优先，score 其次
        priority_order = {"high": 0, "medium": 1, "low": 2}
        scored.sort(key=lambda x: (priority_order.get(x.get("priority", "medium"), 1), -x["score"]))
        return scored

    def _retrieve_opponent_style(self, memory: PersistentMemory, visible_agent_ids: list[str]) -> list[dict]:
        """检索对手风格记忆（每个对手最多1条）"""
        notes = []

        for opp_id in visible_agent_ids:
            if opp_id == memory.agent_id:
                continue
            entry = memory.opponent_style_memory.get(opp_id)
            if entry and entry.notes:
                observed = entry.observed_style
                style_summary_parts = []
                if observed.get("aggression", 0) > 0.5:
                    style_summary_parts.append("高攻击性")
                else:
                    style_summary_parts.append("低攻击性")
                if observed.get("echo_tendency", 0) > 0.5:
                    style_summary_parts.append("易跟风")
                if observed.get("vote_independence", 0) > 0.5:
                    style_summary_parts.append("投票独立")
                if observed.get("agenda_initiation", 0) > 0.3:
                    style_summary_parts.append("常主导议程")
                if observed.get("claim_tendency", 0) > 0.3:
                    style_summary_parts.append("频繁跳身份")

                notes.append({
                    "memory_id": None,
                    "agent_id": opp_id,
                    "observed_style": entry.observed_style,
                    "notes": entry.notes[-2:],
                    "games_observed": entry.games_observed,
                    "do_not_use_as_identity_evidence": True,
                    "score": round(observed.get("aggression", 0.5) * 0.3 + observed.get("agenda_initiation", 0.3) * 0.3 + (1 - observed.get("echo_tendency", 0.5)) * 0.2 + 0.2, 4),
                    "reason_for_retrieval": f"历史风格({entry.games_observed}局):{','.join(style_summary_parts)}，仅供行为参考",
                })

        # 按 games_observed 降序排列
        notes.sort(key=lambda x: x.get("games_observed", 0), reverse=True)
        return notes

    def _mark_used(self, memory: PersistentMemory, lesson_id: str):
        """标记lesson为已使用"""
        for lesson in memory.self_lessons:
            if lesson.lesson_id == lesson_id:
                lesson.last_used_at = _now_iso()
                lesson.times_used += 1
                break

    def _record_retrieval_usage(
        self,
        game_id: str,
        agent_id: str,
        memory_context: dict,
        usage_type: str = "retrieved",
    ) -> None:
        try:
            with session_scope() as db:
                repo = AgentMemoryRepository(db)
                for key in ("self_lessons", "role_lessons", "opponent_style_notes"):
                    for item in memory_context.get(key, []) or []:
                        memory_id = item.get("memory_id")
                        repo.record_usage(
                            game_id=game_id,
                            agent_id=agent_id,
                            memory_id=memory_id,
                            usage_type=usage_type,
                            score=item.get("score"),
                        )
        except Exception:
            return
