"""PatchSuggester — 根据ReviewEngine输出生成改进建议，不自动修改代码

输出类型：
- prompt_patch: 提示词修改建议
- role_policy_patch: 角色策略修改建议
- memory_patch: 记忆提取修改建议
- validator_patch: 校验器修改建议
- observation_patch: 观察构造修改建议
- harness_patch: Harness流程修改建议
"""

import json
import os
from typing import Optional

from .schemas import AgentReview, PatchSuggestion, PatchType


class PatchSuggester:
    """自进化建议生成器，只建议不自动修改"""

    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir

    def generate(self, review: AgentReview) -> list[PatchSuggestion]:
        """根据复盘报告生成改进建议"""
        suggestions = []

        # 1. 基于quality_metrics生成建议
        metrics = review.quality_metrics

        if metrics.claim_misread_count > 0:
            suggestions.append(PatchSuggestion(
                type=PatchType.MEMORY,
                target="claim_extraction",
                problem=f"检测到{metrics.claim_misread_count}次身份声明误读，建议句被标为自跳",
                evidence=self._collect_evidence(review, "claim_misread"),
                suggestion="self_claim检测规则：必须包含第一人称('我')+ 身份声明或查验动作。"
                           "'建议预言家报验人'、'如果有预言家请跳'等建议句不计入claimed_roles。"
                           "在_extract_self_claims中增加否定模式：若content包含'建议'/'如果'/'请'且非第一人称声明，"
                           "则跳过self_claim。",
            ))

        if metrics.follow_vote_without_evidence_count > 0:
            suggestions.append(PatchSuggestion(
                type=PatchType.ROLE_POLICY,
                target="villager_vote_policy",
                problem=f"检测到{metrics.follow_vote_without_evidence_count}次无证据跟风投票",
                evidence=self._collect_evidence(review, "follow_vote_without_evidence"),
                suggestion="VillagerPolicy._plan_vote中增加证据检查："
                           "若suspicion_evidence中目标证据数<2且reason仅含'多人怀疑'等弱理由，"
                           "降低该目标优先级。优先投有verified_seer引导的目标或跳过。"
                           "同时降低echo-only target权重，提高agenda_initiator可疑度。",
            ))

        if metrics.private_info_leak_count > 0:
            suggestions.append(PatchSuggestion(
                type=PatchType.VALIDATOR,
                target="werewolf_speech_validator",
                problem=f"检测到{metrics.private_info_leak_count}次狼人私有信息泄露",
                evidence=self._collect_evidence(review, "private_info_leak"),
                suggestion="扩展WEREWOLF_LEAK_PATTERNS关键词库，增加'我们几个'、'同伙'、'自己人'等变体。"
                           "对狼人public_message进行逐句扫描，检测是否包含狼队友player_id。",
            ))

        if metrics.verified_fact_ignored_count > 0:
            suggestions.append(PatchSuggestion(
                type=PatchType.PROMPT,
                target="vote_prompt",
                problem=f"检测到{metrics.verified_fact_ignored_count}次已验证事实被忽略",
                evidence=self._collect_evidence(review, "verified_fact_ignored"),
                suggestion="在投票prompt中增加已验证事实检查步骤："
                           "投票前检查target是否在verified_facts中为已验证好人，"
                           "若verified_seer查target为好人且已翻牌验证，则不应投票该target。",
            ))

        if metrics.role_skill_misuse_count > 0:
            suggestions.append(PatchSuggestion(
                type=PatchType.ROLE_POLICY,
                target="role_skill_validation",
                problem=f"检测到{metrics.role_skill_misuse_count}次技能误用",
                evidence=self._collect_evidence(review, "role_skill_misuse"),
                suggestion="在RolePolicy各子类中增加硬约束检查："
                           "GuardPolicy检查连守、WitchPolicy检查同夜双药、"
                           "SeerPolicy检查查验自己、WerewolfPolicy检查刀队友。",
            ))

        # 2. 全局问题建议 — 去重聚合
        agenda_issues = [
            i for i in review.global_issues
            if i.get("type") == "agenda_manipulation_success"
        ]
        if agenda_issues:
            # 聚合所有agenda_manipulation为1条建议
            all_targets = list(set(
                i.get("target", "?") for i in agenda_issues
            ))
            all_evidence = [
                f"game={review.game_id}, day={i.get('day', '?')}, "
                f"manipulator={i.get('manipulator', '?')}, target={i.get('target', '?')}"
                for i in agenda_issues[:5]
            ]
            suggestions.append(PatchSuggestion(
                type=PatchType.HARNESS,
                target="agenda_detection",
                problem=f"检测到{len(agenda_issues)}次狼人操控议程成功，"
                        f"影响目标: {', '.join(all_targets[:5])}",
                evidence=all_evidence,
                suggestion="在ReasoningPipeline中增加agenda_manipulation运行时检测："
                           "当echoer数量远超initiator且独立证据不足时，标记该焦点为possible_manipulation，"
                           "降低其在VillagerPolicy中的投票优先级，提高agenda_initiator可疑度。",
            ))

        return suggestions

    def save(self, suggestions: list[PatchSuggestion], game_id: str) -> str:
        """保存patch建议到文件"""
        os.makedirs(self.log_dir, exist_ok=True)
        filepath = os.path.join(self.log_dir, f"{game_id}_patch_suggestions.json")

        data = {
            "game_id": game_id,
            "suggestions": [s.to_dict() for s in suggestions],
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return filepath

    def _collect_evidence(self, review: AgentReview, issue_type: str) -> list[str]:
        """从review中收集特定类型问题的证据"""
        evidence = []
        for pid, pr in review.player_reviews.items():
            for issue in pr.issues:
                if issue.get("type") == issue_type:
                    detail = issue.get("detail", "")
                    if detail and detail not in evidence:
                        evidence.append(detail)
        return evidence[:5]  # 最多5条
