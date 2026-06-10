"""ActionValidator — 本地硬校验，不依赖LLM

校验项：
1. action_type in available_actions
2. target in legal_targets
3. speech 必须有 public_message
4. public_message 40-200字
5. reason_summary 20-200字
6. 狼人 public_message 不得泄露私有信息
7. 好人 public_message 不得使用不可见信息
8. 角色技能合法（守卫不能连守、女巫不能同夜双药等）
9. vote reason 必须有 evidence
10. 预言家不能查验自己
11. 狼人不能刀队友
"""

import re
from typing import Optional

from .schemas import AgentObservation, ValidationResult, MemoryState


# 狼人泄露检测关键词（仅适用于狼人角色的 public_message）
WEREWOLF_LEAK_PATTERNS = [
    # 直接身份暴露
    r"作为狼人",
    r"我是狼人",
    r"我是狼[^人]",  # "我是狼"但不匹配"我是狼人"以避免重复
    r"我就是狼",
    r"我(?:们)?是狼",
    r"我们狼人",
    r"我们狼队",
    # 队友暴露
    r"(?:我的|我们(?:的)?|咱们(?:的)?)狼队友",
    r"狼队友\s*(?:是|有)\s*(?:player_\d+|P\d+)",
    r"保护(?:(?:我的|我们)?狼)?队友",  # "保护队友" / "保护狼队友"
    # 私有策略暴露
    r"(?:我|我们|咱们).*(?:抗推|带偏)好人",
    r"(?:我|我们|咱们).*(?:今晚|夜间|夜里).*(?:刀|杀|砍)",
    r"(?:今晚|夜间|夜里).*(?:刀|杀|砍)\s*(?:player_\d+|P\d+)",
    r"(?:我|我们|咱们).*(?:刀掉|刀了|砍了|杀了)\s*(?:player_\d+|P\d+)",
    # 狼人内部视角
    r"(?:我们|咱们)\s*几个狼",
    r"我(?:们)?\s*狼队",
    r"狼队友\s*是",
    r"(?:保护|掩护)\s*(?:我(?:的|们)?)?\s*(?:狼)?队友",
]

# 好人分析狼人的正常表述白名单（不应被误伤）
GOOD_PLAYER_SAFE_PATTERNS = [
    r"狼人(?:可能|也许|应该|会|想|要|试图|准备|打算)",
    r"狼人(?:在|会|可能|应该).*(?:刀|杀|投票|集火)",
    r"(?:怀疑|认为|觉得).*(?:是|可能).*狼",
    r"(?:如果|假设).*是狼",
    r"狼(?:的|人)(?:策略|战术|行为|思路)",
    r"(?:像是|可能是|疑似|认为是|明显是).*抗推(?:位|好人)",  # 分析狼人行为，非承认身份
]

# 狼队友名字泄露检测（动态注入）
WEREWOLF_TEAMMATE_NAME_PATTERNS = [
    r"(?:player_\d+|我)\s*(?:和|与|跟)\s*(player_\d+)\s*(?:是|都是|就是)\s*(?:狼|一伙|队友)",
]

PUBLIC_MESSAGE_DISCLOSURE_PATTERNS = [
    r"查验(?:结果|了)?",
    r"我查验(?:了|到)?\s*player_\d+",
    r"查验(?:了|到)?\s*player_\d+",
    r"我(?:守|救|毒|开枪|开炮)(?:了|到)?\s*player_\d+",
]


class ActionValidator:
    """本地硬校验器"""

    # 最大发言长度（字符）
    MAX_SPEECH_LENGTH = 300
    MIN_SPEECH_LENGTH = 15
    MAX_REASON_LENGTH = 300
    MIN_REASON_LENGTH = 5

    def validate(
        self,
        action_data: dict,
        observation: AgentObservation,
        memory: Optional[MemoryState] = None,
        guard_last_target: Optional[str] = None,
        witch_used_antidote: bool = False,
        witch_used_poison: bool = False,
        allow_wolf_kill_teammate: bool = True,
    ) -> ValidationResult:
        """对解析后的action进行完整校验（只读，不修改 action_data）"""
        result = ValidationResult(ok=True)

        # 1. action_type 校验
        self._validate_action_type(action_data, observation, result)

        # 2. target 校验
        self._validate_target(action_data, observation, result, allow_wolf_kill_teammate)

        # 3. speech 校验
        self._validate_speech(action_data, observation, result)

        # 4. 私有信息泄露检测
        self._validate_no_private_leak(action_data, observation, result)

        # 5. 角色技能合法性
        self._validate_role_skill(action_data, observation, result,
                                  guard_last_target, witch_used_antidote, witch_used_poison)

        # 6. vote evidence 要求
        self._validate_vote_evidence(action_data, observation, memory, result)

        if result.errors:
            result.ok = False
            result.repair_hint = "; ".join(result.errors)

        return result

    def _validate_action_type(self, action_data: dict, obs: AgentObservation, result: ValidationResult):
        action_type = action_data.get("action_type")
        if not action_type:
            result.errors.append("缺少action_type字段")
            return

        normalized = str(action_type).lower()
        # discussion阶段允许使用 discuss，若available_actions仅含speak则按兼容别名处理
        if normalized == "discuss" and obs.phase == "discussion" and "speak" in [a.lower() for a in obs.available_actions]:
            normalized = "speak"

        available = [a.lower() for a in obs.available_actions]
        if normalized not in available:
            result.errors.append(
                f"action_type '{action_type}' 不在可用行动列表中：{obs.available_actions}"
            )

    def _validate_target(self, action_data: dict, obs: AgentObservation, result: ValidationResult,
                         allow_wolf_kill_teammate: bool = True):
        """校验target合法性（只读，不修改 action_data）"""
        action_type = str(action_data.get("action_type", "")).lower()
        target = action_data.get("target")

        actions_needing_target = {"kill", "check", "heal", "poison", "guard", "shoot"}

        if action_type in actions_needing_target:
            if not target:
                result.errors.append(f"{action_type}行动需要指定target")
            elif obs.legal_targets and target not in obs.legal_targets:
                # 大小写不敏感匹配
                matched = None
                target_lower = target.lower()
                for lt in obs.legal_targets:
                    if lt.lower() == target_lower:
                        matched = lt
                        break
                if matched:
                    # P0-2: 不修改 action_data，只记录 repair_suggestion
                    result.repair_suggestion["target"] = matched
                    result.warnings.append(f"target '{target}' 大小写规范化 → '{matched}'")
                else:
                    result.errors.append(
                        f"target '{target}' 不在合法目标列表中：{obs.legal_targets[:10]}..."
                    )
        elif action_type == "vote" and target:
            is_abstain = str(target).strip().lower() in {"abstain", "pass", "弃票"}
            if obs.legal_targets and target not in obs.legal_targets and not is_abstain:
                result.errors.append(
                    f"target '{target}' 不在合法目标列表中：{obs.legal_targets[:10]}..."
                )

        # 预言家不能查验自己
        if action_type == "check" and target == obs.player_id:
            result.errors.append("预言家不能查验自己")

        # P0-10: 狼人刀队友仅在 allow_wolf_kill_teammate=False 时报错
        if action_type == "kill" and not allow_wolf_kill_teammate:
            teammates = obs.private_state.known_teammates
            if target in teammates:
                result.errors.append(f"狼人不能刀队友 {target}")
        elif action_type == "kill" and allow_wolf_kill_teammate and target:
            teammates = obs.private_state.known_teammates
            if target in teammates:
                result.warnings.append(f"wolf_kill_teammate_high_risk: {target} 是狼队友")

    def _validate_speech(self, action_data: dict, obs: AgentObservation, result: ValidationResult):
        """校验发言内容"""
        action_type = str(action_data.get("action_type", "")).lower()

        if action_type in ("speak", "discuss"):
            public_message = action_data.get("public_message", "")
            if not public_message or not public_message.strip():
                result.errors.append("speak/discuss行动必须包含非空的public_message")
                return

            msg_len = len(public_message)
            if msg_len < self.MIN_SPEECH_LENGTH:
                result.warnings.append(f"发言过短({msg_len}字)，建议至少{self.MIN_SPEECH_LENGTH}字")
            if msg_len > self.MAX_SPEECH_LENGTH:
                result.warnings.append(f"发言过长({msg_len}字)，建议不超过{self.MAX_SPEECH_LENGTH}字")

        # reason_summary 检查
        reason = action_data.get("reason_summary", "")
        if reason:
            if len(reason) < self.MIN_REASON_LENGTH:
                result.warnings.append(f"reason_summary过短({len(reason)}字)")
            if len(reason) > self.MAX_REASON_LENGTH:
                result.warnings.append(f"reason_summary过长({len(reason)}字)")

    def _validate_no_private_leak(self, action_data: dict, obs: AgentObservation, result: ValidationResult):
        """检测私有信息泄露
        只检查狼人public_message，reason_summary不在公开范围不检查"""
        public_message = action_data.get("public_message", "") or ""
        role = obs.role

        if role == "werewolf" and public_message.strip():
            # 检查狼人public_message是否匹配安全模式（好人视角分析狼人行为）
            # 如果public_message整体是好人视角分析，则不触发泄露检测
            is_safe = any(
                re.search(pattern, public_message, re.IGNORECASE)
                for pattern in GOOD_PLAYER_SAFE_PATTERNS
            )

            if not is_safe:
                # 检测狼人关键词泄露
                for pattern in WEREWOLF_LEAK_PATTERNS:
                    if re.search(pattern, public_message, re.IGNORECASE):
                        result.errors.append(f"狼人public_message泄露私有信息：匹配模式 '{pattern}'")
                        break

            # 检测狼队友名字泄露
            teammates = obs.private_state.known_teammates
            for teammate in teammates:
                if teammate and teammate in public_message:
                    result.errors.append(f"狼人public_message泄露狼队友名字: {teammate}")

        # 好人不能使用不可见信息
        if role in ("seer", "witch", "guard", "hunter", "villager"):
            if role != "seer" and "查验" in public_message:
                if re.search(r"我查(?:验|了)\s*\d+", public_message):
                    result.errors.append("非预言家角色在public_message中提及查验信息")

            if role != "seer":
                for pattern in PUBLIC_MESSAGE_DISCLOSURE_PATTERNS:
                    if re.search(pattern, public_message, re.IGNORECASE):
                        result.errors.append(f"public_message泄露未公开行动信息：匹配模式 '{pattern}'")
                        break

    def _validate_role_skill(
        self,
        action_data: dict,
        obs: AgentObservation,
        result: ValidationResult,
        guard_last_target: Optional[str] = None,
        witch_used_antidote: bool = False,
        witch_used_poison: bool = False,
    ):
        """校验角色技能合法性"""
        action_type = str(action_data.get("action_type", "")).lower()
        target = action_data.get("target")
        role = obs.role

        # 守卫不能连守
        if action_type == "guard" and guard_last_target and target == guard_last_target:
            result.errors.append(f"守卫不能连续两晚守护同一人({target})，上次守护目标为{guard_last_target}")

        # 女巫不能同夜双药
        if role == "witch":
            if action_type == "heal" and witch_used_antidote:
                result.errors.append("女巫已使用解药，不能再次使用")
            if action_type == "poison" and witch_used_poison:
                result.errors.append("女巫已使用毒药，不能再次使用")
            if action_type == "heal" and target and target != obs.private_state.witch_state.get("night_kill_target"):
                result.errors.append(f"女巫heal目标({target})与刀口目标不一致")

        # 猎人开枪合法性
        if action_type == "shoot":
            if role != "hunter":
                result.errors.append("只有猎人能开枪")
            if not obs.private_state.hunter_state.get("has_shoot_ability", False):
                result.errors.append("猎人已使用开枪能力或尚未触发")

        # 预言家查验
        if action_type == "check" and role != "seer":
            result.errors.append("只有预言家能查验")

    def _validate_vote_evidence(
        self,
        action_data: dict,
        obs: AgentObservation,
        memory: Optional[MemoryState],
        result: ValidationResult,
    ):
        """校验投票是否有证据支撑"""
        action_type = str(action_data.get("action_type", "")).lower()
        if action_type != "vote":
            return

        reason = action_data.get("reason_summary", "")
        target = action_data.get("target", "")
        if not target or str(target).strip().lower() in {"abstain", "pass", "弃票"}:
            return

        # 检测无证据跟风投票
        weak_reasons = [
            r"多人怀疑",
            r"大家(?:都)?说",
            r"跟(?:着|随)(?:大家|多数)",
            r"看(?:大家|多数人)",
            r"随大流",
            r"我也觉得",
            r"同意.*意见",
            r"没(?:什么|啥)意见",
            r"大家都觉得",
            r"跟票",
            r"先出他",
            r"稳定局势",
            r"没有新证据但大家都投",
            r"说不出.*理由",
            r"就跟.*投",
            r"随便投",
            r"随便选",
            r"不太清楚",
            r"不知道.*投谁",
        ]

        has_strong_reason = True
        for pattern in weak_reasons:
            if re.search(pattern, reason, re.IGNORECASE):
                has_strong_reason = False
                break

        # 检查reason是否仅为弱理由或过短
        if not has_strong_reason and len(reason) < 20:
            result.warnings.append(f"投票理由缺乏具体证据：'{reason}'")
            result.warnings.append("vote reason必须基于suspicion_evidence，不允许仅复述'多人怀疑'")

        # 检查memory中是否有对target的怀疑证据
        if memory and target:
            has_evidence = target in memory.suspicion_evidence
            if not has_evidence and (not has_strong_reason or len(reason) < 15):
                result.warnings.append(f"投票目标{target}在memory中无suspicion_evidence记录")
