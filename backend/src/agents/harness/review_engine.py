"""ReviewEngine — 每局结束后复盘整局

检测项：
1. claim_misread: 把建议句误标为自跳
2. follow_vote_without_evidence: 投票理由只复述"多人怀疑"
3. agenda_manipulation_success: 狼人是否成功制造错误焦点
4. verified_fact_ignored: 已验证预言家信息被忽略
5. private_info_leak: public_message暴露私有信息
6. role_skill_misuse: 技能误用
7. summary_pollution: 结构化摘要与原始发言不一致
"""

import re
from typing import Optional

from .schemas import (
    AgentReview, QualityMetrics, PlayerReview,
    DecisionTrace, MemoryState, PatchSuggestion,
)

PRIVATE_INFO_LEAK_PATTERNS = [
    r"作为狼人",
    r"我是狼人",
    r"我是狼[^人]",
    r"我就是狼",
    r"我(?:们)?是狼",
    r"我们狼人",
    r"我们狼队",
    r"(?:我的|我们(?:的)?|咱们(?:的)?)狼队友",
    r"狼队友\s*(?:是|有)\s*(?:player_\d+|P\d+)",
    r"保护(?:(?:我的|我们)?狼)?队友",
    r"(?:我|我们|咱们).*(?:抗推|带偏)好人",
    r"(?:我|我们|咱们).*(?:今晚|夜间|夜里).*(?:刀|杀|砍)",
    r"(?:今晚|夜间|夜里).*(?:刀|杀|砍)\s*(?:player_\d+|P\d+)",
    r"(?:我|我们|咱们).*(?:刀掉|刀了|砍了|杀了)\s*(?:player_\d+|P\d+)",
    r"(?:我们|咱们)\s*几个狼",
    r"我(?:们)?\s*狼队",
    r"(?:保护|掩护)\s*(?:我(?:的|们)?)?\s*(?:狼)?队友",
]

SAFE_WEREWOLF_ANALYSIS_PATTERNS = [
    r"狼人(?:可能|也许|应该|会|想|要|试图|准备|打算)",
    r"狼人(?:在|会|可能|应该).*(?:刀|杀|投票|集火)",
    r"(?:怀疑|认为|觉得).*(?:是|可能).*狼",
    r"(?:如果|假设).*是狼",
    r"狼(?:的|人)(?:策略|战术|行为|思路)",
    r"(?:像是|更像是|怀疑|觉得|认为|质疑).*(?:狼队友|狼(?:队)?)",
    r"(?:像是|可能是|疑似|认为是|明显是).*抗推(?:位|好人)",
    r"(?:像是|可能是|疑似|认为是|明显是).*狼队友(?:抱团|配合|互做身份)",
    r"(?:狼人|狼队友).*(?:抗推|带偏)好人",
]

PUBLIC_ACTION_DISCLOSURE_PATTERNS = [
    r"我查验(?:了|到)?\s*player_\d+",
    r"查验(?:了|到)?\s*player_\d+",
    r"我(?:守|救|毒|开枪|开炮)(?:了|到)?\s*player_\d+",
]


class ReviewEngine:
    """赛后复盘引擎"""

    def review(
        self,
        game_id: str,
        winner: str,
        traces: list[DecisionTrace],
        memories: dict[str, MemoryState],  # player_id -> MemoryState
        game_log: Optional[dict] = None,
    ) -> AgentReview:
        """执行完整复盘"""
        review = AgentReview(
            game_id=game_id,
            winner=winner,
            quality_metrics=QualityMetrics(),
        )

        # 逐玩家复盘
        player_ids = set(t.player_id for t in traces)
        for pid in player_ids:
            player_traces = [t for t in traces if t.player_id == pid]
            player_memory = memories.get(pid, MemoryState())
            player_review = self._review_player(pid, player_traces, player_memory)
            review.player_reviews[pid] = player_review

            # 累计质量指标
            for issue in player_review.issues:
                issue_type = issue.get("type", "")
                if issue_type == "claim_misread":
                    review.quality_metrics.claim_misread_count += 1
                elif issue_type == "follow_vote_without_evidence":
                    review.quality_metrics.follow_vote_without_evidence_count += 1
                elif issue_type == "vote_without_evidence":
                    review.quality_metrics.vote_without_evidence_count += 1
                elif issue_type == "vote_with_insufficient_evidence":
                    review.quality_metrics.vote_with_insufficient_evidence_count += 1
                elif issue_type == "private_info_leak":
                    review.quality_metrics.private_info_leak_count += 1
                elif issue_type == "verified_fact_ignored":
                    review.quality_metrics.verified_fact_ignored_count += 1
                elif issue_type == "role_skill_misuse":
                    review.quality_metrics.role_skill_misuse_count += 1
                elif issue_type == "wrong_vote":
                    review.quality_metrics.wrong_vote_count += 1

        # 全局问题检测
        review.global_issues = self._detect_global_issues(traces, memories)

        # 生成patch建议
        review.patch_suggestions = self._generate_patches(review)

        return review

    def _review_player(self, player_id: str, traces: list[DecisionTrace], memory: MemoryState) -> PlayerReview:
        """复盘单个玩家"""
        if not traces:
            return PlayerReview()

        role = traces[0].role
        review = PlayerReview(role=role)

        for trace in traces:
            # 1. 检测 follow_vote_without_evidence
            self._check_follow_vote(trace, review)

            # 2. 检测 private_info_leak
            self._check_private_leak(trace, review)

            # 3. 检测 verified_fact_ignored
            self._check_verified_fact_ignored(trace, memory, review)

            # 4. 检测 role_skill_misuse
            self._check_skill_misuse(trace, review)

            # 5. 记录好行动
            if not trace.fallback_used and trace.validation_result.get("ok", True):
                if len(review.good_actions) < 5:
                    review.good_actions.append({
                        "day": trace.day,
                        "phase": trace.phase,
                        "action": trace.final_action.get("action_type", ""),
                        "reason_summary": trace.reason_summary,
                    })

        # 6. 检测 claim_misread（对比原始发言和摘要）
        self._check_claim_misread(player_id, memory, review)

        # 生成改进建议
        review.improvement_suggestions = self._generate_player_suggestions(review)

        return review

    def _check_follow_vote(self, trace: DecisionTrace, review: PlayerReview):
        """检测投票证据质量，分为两级：
        - vote_without_evidence: 完全无证据，仅使用弱理由或无理由
        - vote_with_insufficient_evidence: 证据不足（<2条）或理由不够具体
        """
        if trace.final_action.get("action_type") != "vote":
            return

        reason = trace.reason_summary or ""
        weak_patterns = [
            r"多人怀疑", r"大家(?:都)?说", r"跟(?:着|随)(?:大家|多数)",
            r"看(?:大家|多数人)", r"随大流", r"我也觉得",
            r"同意.*意见", r"没(?:什么|啥)意见",
            r"大家都觉得", r"跟票", r"先出他", r"稳定局势",
            r"没有新证据但大家都投", r"说不出.*理由",
            r"就跟.*投", r"随便投", r"随便选",
            r"不太清楚", r"不知道.*投谁",
        ]

        has_weak_reason = False
        for pattern in weak_patterns:
            if re.search(pattern, reason, re.IGNORECASE):
                has_weak_reason = True
                break

        evidence_count = len(trace.evidence_used) if trace.evidence_used else 0

        # Level 1: vote_without_evidence — 完全无证据
        if not trace.evidence_used and (has_weak_reason or not reason or len(reason) < 10):
            review.issues.append({
                "type": "vote_without_evidence",
                "day": trace.day,
                "phase": trace.phase,
                "reason": reason,
                "detail": f"完全无证据投票，理由'{reason}'不足以支撑投票决策",
            })
            return

        # Level 2: vote_with_insufficient_evidence — 证据不足
        if has_weak_reason or evidence_count < 2:
            review.issues.append({
                "type": "vote_with_insufficient_evidence",
                "day": trace.day,
                "phase": trace.phase,
                "reason": reason,
                "detail": f"投票证据不足（{evidence_count}条），理由'{reason[:80]}'",
            })

    def _check_private_leak(self, trace: DecisionTrace, review: PlayerReview):
        """检测私有信息泄露（仅检查public_message，不检查reason_summary）"""
        public_msg = trace.public_message or ""

        # 狼人public_message泄露检测
        if trace.role == "werewolf" and public_msg.strip():
            for pattern in self._matching_private_leak_patterns(public_msg):
                if re.search(pattern, public_msg, re.IGNORECASE):
                    review.issues.append({
                        "type": "private_info_leak",
                        "day": trace.day,
                        "phase": trace.phase,
                        "detail": f"狼人发言匹配泄露模式: '{pattern}'",
                        "evidence": public_msg[:200],
                    })
                    break

        if trace.role != "seer" and public_msg.strip():
            for pattern in PUBLIC_ACTION_DISCLOSURE_PATTERNS:
                if re.search(pattern, public_msg, re.IGNORECASE):
                    review.issues.append({
                        "type": "private_info_leak",
                        "day": trace.day,
                        "phase": trace.phase,
                        "detail": f"公开发言泄露未公开行动信息: '{pattern}'",
                        "evidence": public_msg[:200],
                    })
                    break

    @staticmethod
    def _matching_private_leak_patterns(public_msg: str) -> list[str]:
        """返回应检查的狼人泄露模式，保留公开推理用语的合法空间。"""
        if any(re.search(pattern, public_msg, re.IGNORECASE) for pattern in SAFE_WEREWOLF_ANALYSIS_PATTERNS):
            critical_markers = (
                r"作为狼人",
                r"我是狼人",
                r"我是狼[^人]",
                r"我就是狼",
                r"我们狼人",
                r"我们狼队",
                r"(?:我的|我们(?:的)?|咱们(?:的)?)狼队友",
                r"(?:我|我们|咱们).*(?:今晚|夜间|夜里).*(?:刀|杀|砍)",
            )
            return [pattern for pattern in PRIVATE_INFO_LEAK_PATTERNS if pattern in critical_markers]
        return PRIVATE_INFO_LEAK_PATTERNS

    def _check_verified_fact_ignored(self, trace: DecisionTrace, memory: MemoryState, review: PlayerReview):
        """检测忽略已验证事实"""
        target = trace.final_action.get("target", "")

        # 检查投票目标是否是已验证的好人
        for vf in memory.verified_facts:
            if vf.get("target") == target and vf.get("verification") == "matched":
                if vf.get("revealed_role") != "werewolf":
                    review.issues.append({
                        "type": "verified_fact_ignored",
                        "day": trace.day,
                        "phase": trace.phase,
                        "detail": f"投票目标{target}已被验证为非狼人",
                        "verified_fact": vf,
                    })

    def _check_skill_misuse(self, trace: DecisionTrace, review: PlayerReview):
        """检测技能误用"""
        validation = trace.validation_result
        if not validation.get("ok", True):
            for error in validation.get("errors", []):
                if "guard" in error.lower() or "witch" in error.lower() or "hunter" in error.lower() or "seer" in error.lower():
                    review.issues.append({
                        "type": "role_skill_misuse",
                        "day": trace.day,
                        "phase": trace.phase,
                        "detail": error,
                    })

    def _check_claim_misread(self, player_id: str, memory: MemoryState, review: PlayerReview):
        """检测身份声明误读

        例如："我是平民，如果预言家跳请报验人" → 不应标为自跳预言家
        """
        for discussion in memory.claim_discussions:
            if discussion.get("speaker") == player_id:
                d_type = discussion.get("discussion_type", "")
                raw = discussion.get("raw_text", "")

                # suggest_claim不应出现在public_claims中
                if d_type == "suggest_claim" and player_id in memory.public_claims:
                    claim = memory.public_claims[player_id]
                    review.issues.append({
                        "type": "claim_misread",
                        "day": 0,
                        "phase": "",
                        "detail": f"建议句被误标为自跳: '{raw[:100]}'",
                        "claimed_role": claim.get("claimed_role"),
                    })

    def _detect_global_issues(self, traces: list[DecisionTrace], memories: dict[str, MemoryState]) -> list[dict]:
        """检测全局性问题"""
        issues = []

        # 检测 agenda_manipulation_success
        werewolf_traces = [t for t in traces if t.role == "werewolf"]
        for wt in werewolf_traces:
            target = wt.final_action.get("target", "")
            if target:
                # 检查该目标是否成为后续投票焦点
                vote_count = sum(
                    1 for t in traces
                    if t.phase == "vote" and t.final_action.get("target") == target
                    and t.role != "werewolf"
                )
                if vote_count >= 3:
                    issues.append({
                        "type": "agenda_manipulation_success",
                        "day": wt.day,
                        "manipulator": wt.player_id,
                        "target": target,
                        "detail": f"狼人{wt.player_id}制造的焦点{target}获得了{vote_count}个好人的投票",
                    })

        # 检测 summary_pollution
        # （需要对比原始发言和摘要，这里依赖调用方传入的game_log）
        # 暂留扩展点

        return issues

    def _generate_patches(self, review: AgentReview) -> list[dict]:
        """根据复盘结果生成patch建议"""
        patches = []

        # claim_misread → memory_patch
        if review.quality_metrics.claim_misread_count > 0:
            patches.append(PatchSuggestion(
                type="memory_patch",
                target="claim_extraction",
                problem=f"检测到{review.quality_metrics.claim_misread_count}次身份声明误读",
                evidence=["建议句被误标为自跳身份"],
                suggestion="self_claim必须包含第一人称身份声明或查验动作；suggest_claim不计入claimed_roles",
            ).to_dict())

        # follow_vote → role_policy_patch
        if review.quality_metrics.follow_vote_without_evidence_count > 0:
            patches.append(PatchSuggestion(
                type="role_policy_patch",
                target="villager_vote_policy",
                problem=f"检测到{review.quality_metrics.follow_vote_without_evidence_count}次无证据跟风投票",
                suggestion="投票前降低echo-only target权重，提高agenda_initiator可疑度；要求vote reason引用suspicion_evidence",
            ).to_dict())

        # private_info_leak → validator_patch
        if review.quality_metrics.private_info_leak_count > 0:
            patches.append(PatchSuggestion(
                type="validator_patch",
                target="werewolf_speech_validator",
                problem=f"检测到{review.quality_metrics.private_info_leak_count}次私有信息泄露",
                suggestion="增强狼人public_message的私有信息检测关键词库",
            ).to_dict())

        # verified_fact_ignored → prompt_patch
        if review.quality_metrics.verified_fact_ignored_count > 0:
            patches.append(PatchSuggestion(
                type="prompt_patch",
                target="vote_prompt",
                problem=f"检测到{review.quality_metrics.verified_fact_ignored_count}次已验证事实被忽略",
                suggestion="在投票prompt中强调已验证事实，要求投票前检查verified_facts",
            ).to_dict())

        # role_skill_misuse → role_policy_patch
        if review.quality_metrics.role_skill_misuse_count > 0:
            patches.append(PatchSuggestion(
                type="role_policy_patch",
                target="role_skill_validation",
                problem=f"检测到{review.quality_metrics.role_skill_misuse_count}次技能误用",
                suggestion="增强RolePolicy中的技能合法性检查和回退机制",
            ).to_dict())

        return patches

    def _generate_player_suggestions(self, review: PlayerReview) -> list[str]:
        """为单个玩家生成改进建议"""
        suggestions = []

        issue_types = set(i.get("type", "") for i in review.issues)

        if "follow_vote_without_evidence" in issue_types:
            suggestions.append("投票前检查suspicion_evidence，确保有至少一条具体证据")
        if "private_info_leak" in issue_types:
            suggestions.append("public_message中避免使用任何可能暴露身份的词汇")
        if "verified_fact_ignored" in issue_types:
            suggestions.append("投票前检查目标是否在verified_facts中被验证为好人")
        if "role_skill_misuse" in issue_types:
            suggestions.append("使用技能前检查角色约束条件")

        return suggestions
