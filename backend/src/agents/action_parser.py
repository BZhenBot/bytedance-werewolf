"""ActionParser — LLM 输出解析器

从原始输出中提取 Action 并校验合法性。

ActionResolution 元数据 (P0-1):
- action_source: 标记 action 来源路径
- repair_applied: 是否应用了修复
- fallback_used: 是否走了 fallback
- modified_fields: 被系统修改的字段列表
- original_action / final_action: 可审计的原始/最终 action
"""

import json
import re
from typing import Dict, Any, Optional, List, Tuple
import time
from datetime import datetime
from copy import deepcopy

from ..game.models import Action, ActionType, Observation
from .llm_integration import llm_client
from .harness.fallback_policy import FallbackPolicy


class ActionParser:
    """LLM输出解析器，负责从原始输出中提取Action并校验合法性"""

    JSON_PATTERN = re.compile(r'```json\s*(.*?)\s*```', re.DOTALL)
    BRACE_PATTERN = re.compile(r'\{[^{}]*\}')

    # 默认 FallbackPolicy
    _fallback_policy = FallbackPolicy(allow_wolf_kill_teammate=True)

    @classmethod
    def set_fallback_policy(cls, policy: FallbackPolicy):
        cls._fallback_policy = policy

    # ==================================================================
    # JSON 提取 (不变)
    # ==================================================================

    @classmethod
    def _is_json_complete(cls, text: str) -> bool:
        text = text.strip()
        if not text:
            return False
        if text.startswith('```json'):
            text = text[7:]
        elif text.startswith('```'):
            text = text[3:]
        if text.endswith('```'):
            text = text[:-3]
        text = text.strip()
        if not text.startswith('{'):
            return False
        brace_count = 0
        in_string = False
        escape = False
        for char in text:
            if escape:
                escape = False
                continue
            if char == '\\':
                escape = True
                continue
            if char == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
        return brace_count == 0

    @classmethod
    def extract_json(cls, raw_output: str) -> Optional[Dict[str, Any]]:
        if not raw_output or not raw_output.strip():
            return None
        return cls._extract_json_level1(raw_output.strip())

    @classmethod
    def _extract_json_level1(cls, raw_output: str) -> Optional[Dict[str, Any]]:
        try:
            return json.loads(raw_output)
        except json.JSONDecodeError:
            return cls._extract_json_level2(raw_output)

    @classmethod
    def _extract_json_level2(cls, raw_output: str) -> Optional[Dict[str, Any]]:
        match = cls.JSON_PATTERN.search(raw_output)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass
        brace_matches = list(cls.BRACE_PATTERN.finditer(raw_output))
        if brace_matches:
            for match in brace_matches:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    continue
        return cls._extract_json_level3(raw_output)

    @classmethod
    def _extract_json_level3(cls, raw_output: str) -> Optional[Dict[str, Any]]:
        cleaned = raw_output
        if cleaned.startswith('`'):
            cleaned = cleaned[1:]
        if cleaned.endswith('`'):
            cleaned = cleaned[:-1]
        if cleaned.startswith('```json'):
            cleaned = cleaned[7:]
        elif cleaned.startswith('```'):
            cleaned = cleaned[3:]
        if cleaned.endswith('```'):
            cleaned = cleaned[:-3]
        cleaned = re.sub(r',\s*([}\]])', r'\1', cleaned)
        try:
            return json.loads(cleaned.strip())
        except json.JSONDecodeError:
            pass
        return None

    @classmethod
    def log_invalid_output(cls, raw_output: str, error: str, context: Optional[str] = None,
                          finish_reason: Optional[str] = None, fallback_action: Optional[Dict] = None) -> None:
        import os
        log_dir = 'logs'
        os.makedirs(log_dir, exist_ok=True)
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'raw_output': raw_output,
            'error': error,
            'context': context or '',
            'output_length': len(raw_output),
            'is_empty': raw_output.strip() == '',
            'finish_reason': finish_reason or 'unknown',
            'fallback_action': fallback_action or {}
        }
        log_path = os.path.join(log_dir, 'llm_output_invalid.json')
        try:
            if os.path.exists(log_path):
                with open(log_path, 'r') as f:
                    logs = json.load(f)
            else:
                logs = []
            logs.append(log_entry)
            with open(log_path, 'w') as f:
                json.dump(logs, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"❌ 记录LLM无效输出日志失败: {e}")

    # ==================================================================
    # validate_action — 纯读，绝不修改 action_data (P0-2)
    # ==================================================================

    @classmethod
    def validate_action(
        cls,
        action_data: Dict[str, Any],
        observation: Observation,
        strict: bool = False,
        allow_wolf_kill_teammate: bool = True,
    ) -> Tuple[bool, List[str], Dict[str, Any]]:
        """校验Action是否合法（只读，不修改 action_data）

        返回: (ok, errors, normalized_data)
        - ok: 是否通过校验
        - errors: 错误列表
        - normalized_data: 规范化后的数据（字段名/大小写修正），不修改原始 dict

        strict=False 时只降级 error severity，不注入默认值。
        """
        errors = []
        normalized = dict(action_data)  # shallow copy，不修改原始 dict

        action_type = normalized.get('action_type')
        if not action_type:
            errors.append("缺少action_type字段")
        else:
            try:
                # 大小写规范化 (parser_normalized)
                at_lower = str(action_type).lower()
                if at_lower == "discuss":
                    has_discuss = any(a.value.lower() == "discuss" for a in observation.available_actions)
                    has_speak = any(a.value.lower() == "speak" for a in observation.available_actions)
                    if has_discuss:
                        normalized['action_type'] = ActionType.DISCUSS.value
                        at_lower = ActionType.DISCUSS.value
                    elif observation.phase == "discussion" and has_speak:
                        normalized['action_type'] = ActionType.SPEAK.value
                        at_lower = ActionType.SPEAK.value
                matched_at = None
                for available_action in observation.available_actions:
                    if available_action.value.lower() == at_lower:
                        matched_at = available_action
                        break

                if matched_at:
                    normalized['action_type'] = matched_at.value
                else:
                    errors.append(
                        f"action_type '{action_type}' 不在当前可用行动列表中："
                        f"{[a.value for a in observation.available_actions]}"
                    )
            except ValueError:
                errors.append(f"无效的action_type: {action_type}")

        # target 大小写规范化
        target = normalized.get('target')
        is_vote_abstain = (
            str(normalized.get('action_type', '')).lower() == "vote"
            and (target is None or str(target).strip().lower() in {"", "abstain", "pass", "弃票"})
        )

        if target and observation.legal_targets and not is_vote_abstain:
            target_lower = str(target).lower()
            for legal in observation.legal_targets:
                if legal.lower() == target_lower:
                    normalized['target'] = legal
                    break
            else:
                # 没匹配到，但 target 可能不在 legal_targets 中 → 后续校验报错
                pass

        # target 合法性检查 (不注入默认值)
        if target and observation.legal_targets and normalized.get('target') not in observation.legal_targets and not is_vote_abstain:
            errors.append(f"target '{target}' 不在合法目标列表中：{observation.legal_targets}")

        # 需要target的行动缺少target → 报错 (不注入)
        at_enum = None
        if 'action_type' in normalized:
            for possible_at in observation.available_actions:
                if possible_at.value == normalized['action_type']:
                    at_enum = possible_at
                    break

        if at_enum:
            needs_target = at_enum in (
                ActionType.KILL, ActionType.CHECK, ActionType.HEAL,
                ActionType.POISON, ActionType.GUARD, ActionType.SHOOT,
            )
            if needs_target and not normalized.get('target'):
                errors.append(f"{at_enum.value} 行动需要指定target")

            if at_enum in (ActionType.SPEAK, ActionType.DISCUSS) and not normalized.get('public_message'):
                errors.append("speak/discuss行动需要指定public_message")

            # 预言家不能查验自己
            if at_enum == ActionType.CHECK and normalized.get('target') == observation.player_id:
                errors.append("预言家不能查验自己")

            # 狼人刀队友：根据配置决定 (P0-10)
            if at_enum == ActionType.KILL and not allow_wolf_kill_teammate:
                wolf_team = observation.role_specific_info.get('wolf_team', [])
                if normalized.get('target') in wolf_team:
                    errors.append(f"狼人不能刀队友 {normalized['target']}")

        return len(errors) == 0, errors, normalized

    # ==================================================================
    # deterministic_repair — 根据 rules 修复 action (P0-3)
    # ==================================================================

    @classmethod
    def _deterministic_repair(
        cls,
        action_data: dict,
        observation: Observation,
        validation_errors: list,
    ) -> Tuple[Optional[dict], list, str]:
        """尝试确定性修复 action

        Returns:
            (repaired_dict, modified_fields, repair_reason) 或 (None, [], "") 如果无法修复
        """
        modified = []
        repaired = dict(action_data)

        # 1. 如果 target 缺失但 action_type 需要 target → 用 legal_targets[0]
        at_enum = None
        at_value = repaired.get('action_type', '')
        for a in observation.available_actions:
            if a.value.lower() == str(at_value).lower():
                at_enum = a
                break

        needs_target = at_enum and at_enum in (
            ActionType.KILL, ActionType.CHECK, ActionType.HEAL,
            ActionType.POISON, ActionType.GUARD, ActionType.SHOOT,
        )
        if needs_target and not repaired.get('target') and observation.legal_targets:
            repaired['target'] = observation.legal_targets[0]
            modified.append('target')

        # 2. 如果 target 不在 legal_targets 中 → 用 legal_targets[0]
        if repaired.get('target') and observation.legal_targets:
            if repaired['target'] not in observation.legal_targets:
                repaired['target'] = observation.legal_targets[0]
                if 'target' not in modified:
                    modified.append('target')

        # 3. 如果 speak 缺少 public_message → 尝试从原始输出提取或注入角色特定默认
        if at_enum in (ActionType.SPEAK, ActionType.DISCUSS) and not repaired.get('public_message'):
            extracted_msg = cls._extract_chinese_text(repaired, observation)
            if extracted_msg:
                repaired['public_message'] = extracted_msg
            else:
                role = observation.role.value if hasattr(observation.role, 'value') else str(observation.role)
                defaults = {
                    'seer': "我是预言家，昨晚查验了信息，现在分享给大家。请大家发言理性分析。",
                    'werewolf': "我是普通村民，目前信息有限，先观察一下大家的发言再做判断。",
                    'witch': "目前没有太多线索，希望大家积极发言提供信息。",
                    'guard': "我是普通村民，暂时没有特别怀疑的对象，先听听大家分析。",
                    'hunter': "我是普通村民，希望能从发言中找到一些线索。",
                }
                repaired['public_message'] = defaults.get(role, "我是好人，目前信息不多，先听听其他人发言。")
            modified.append('public_message')

        if modified:
            reason = "validation_failed: " + "; ".join(validation_errors[:2])
            return repaired, modified, reason

        return None, [], ""

    # ==================================================================
    # _normalize_action_data_fields — P0-4: 验证前规范化
    # ==================================================================

    # ==================================================================
    # _normalize_action_data_fields — P0-4: 验证前规范化
    # ==================================================================

    @classmethod
    def _extract_chinese_text(cls, repaired: dict, observation: Observation) -> Optional[str]:
        """从原始输出的非JSON部分提取有意义的中文文本作为public_message"""
        import re

        # 尝试从reason_summary中提取（有时LLM把发言放在reason里）
        reason = repaired.get('reason_summary', '')
        if reason and len(reason) > 20 and re.search(r'[一-鿿]', reason):
            return reason[:200]

        # 尝试从observation的task_instruction中获取提示
        if hasattr(observation, 'task_instruction') and observation.task_instruction:
            # 不直接使用，但这是一个备选
            pass

        return None

    @classmethod
    def _normalize_action_data_fields(cls, action_data: dict, observation: Observation):
        """在验证前对 action_data 进行规范化处理

        - 单元素数组 action_type → 字符串
        - 备选字段名 (action/actions/action_types) → action_type
        - 备选字段名 (message/speech/content/text/msg) → public_message
        """
        at_raw = action_data.get('action_type')

        # 单元素数组规范化: {"action_type": ["kill"]} → {"action_type": "kill"}
        if isinstance(at_raw, list) and len(at_raw) == 1:
            action_data['action_type'] = str(at_raw[0])
            return

        # 备选字段名提取
        if at_raw is None:
            for alt_key in ('action', 'actions', 'action_types', 'type'):
                alt_val = action_data.pop(alt_key, None)
                if alt_val:
                    if isinstance(alt_val, list) and len(alt_val) == 1:
                        alt_val = str(alt_val[0])
                    action_data['action_type'] = str(alt_val) if alt_val else alt_val
                    break

        # public_message 备选字段恢复（DSv4 Flash常用错误字段名）
        if not action_data.get('public_message'):
            for alt_key in ('message', 'speech', 'content', 'text', 'msg', 'statement'):
                alt_val = action_data.pop(alt_key, None)
                if alt_val and isinstance(alt_val, str) and len(alt_val) > 2:
                    action_data['public_message'] = alt_val
                    break

    # ==================================================================
    # generate_fallback_action — 使用统一 FallbackPolicy (P0-6)
    # ==================================================================

    @classmethod
    def generate_fallback_action(cls, observation: Observation, fallback_reason: str = "解析失败") -> Action:
        """生成fallback行动，使用统一的FallbackPolicy"""
        available_actions = [a.value for a in observation.available_actions]
        legal_targets = observation.legal_targets
        wolf_team = observation.role_specific_info.get('wolf_team', [])
        role_value = observation.role.value if hasattr(observation.role, 'value') else str(observation.role)

        fb = cls._fallback_policy.generate(
            player_id=observation.player_id,
            available_actions=available_actions,
            legal_targets=legal_targets,
            role=role_value,
            reason=fallback_reason,
            wolf_teammates=wolf_team,
        )

        try:
            at_enum = ActionType(fb['action_type'])
        except (ValueError, KeyError):
            at_enum = ActionType.PASS

        return Action(
            player_id=observation.player_id,
            action_type=at_enum,
            target=fb.get('target'),
            public_message=fb.get('public_message'),
            reason_summary=fb.get('reason_summary', fallback_reason),
            confidence=fb.get('confidence', 0.3),
            raw_output="",
            is_fallback=True,
            parsed_success=False,
            validation_errors=fb.get('validation_errors', [fallback_reason]),
            action_source="fallback",
            repair_applied=False,
            modified_fields=[],
            repair_reason=fallback_reason,
            warnings=[],
        )

    # ==================================================================
    # _build_action_from_data — 统一构造 Action
    # ==================================================================

    @classmethod
    def _build_action(
        cls,
        action_data: dict,
        observation: Observation,
        raw_output: str = "",
        action_source: str = "llm_raw",
        repair_applied: bool = False,
        modified_fields: list = None,
        repair_reason: str = None,
        original_action: dict = None,
        validation_errors: list = None,
        warnings: list = None,
        is_fallback: bool = False,
        parsed_success: bool = True,
    ) -> Action:
        """统一构造 Action 对象"""
        at_value = action_data.get('action_type', 'pass')
        try:
            at_enum = ActionType(at_value)
        except ValueError:
            at_enum = ActionType.PASS

        final_action = {
            "action_type": at_enum.value,
            "target": action_data.get('target'),
            "public_message": action_data.get('public_message'),
            "discussion_type": action_data.get('discussion_type'),
            "intent": action_data.get('intent'),
            "topic": action_data.get('topic'),
            "discussion_turn_id": action_data.get('discussion_turn_id'),
            "reason_summary": action_data.get('reason_summary', ''),
        }

        return Action(
            player_id=observation.player_id,
            action_type=at_enum,
            target=action_data.get('target'),
            targets=action_data.get('targets'),
            public_message=action_data.get('public_message'),
            private_message=action_data.get('private_message'),
            discussion_type=action_data.get('discussion_type'),
            intent=action_data.get('intent'),
            topic=action_data.get('topic'),
            discussion_turn_id=action_data.get('discussion_turn_id'),
            reason_summary=action_data.get('reason_summary', ''),
            confidence=action_data.get('confidence', 0.5),
            raw_output=raw_output,
            is_fallback=is_fallback,
            parsed_success=parsed_success,
            validation_errors=validation_errors or [],
            action_source=action_source,
            repair_applied=repair_applied,
            modified_fields=modified_fields or [],
            repair_reason=repair_reason,
            original_action=original_action,
            final_action=final_action,
            warnings=warnings or [],
        )

    # ==================================================================
    # parse — 主解析方法 (P0-1 to P0-4, P0-6)
    # ==================================================================

    @classmethod
    def _build_retry_context(cls, observation: Observation) -> str:
        """为重试提示构建包含上下文的描述，让LLM能生成有意义的回复"""
        parts = []
        parts.append(f"角色: {observation.role.value if hasattr(observation.role, 'value') else observation.role}")
        parts.append(f"阶段: {observation.phase}")
        parts.append(f"可用行动: {[a.value for a in observation.available_actions]}")
        if observation.legal_targets:
            parts.append(f"合法目标: {observation.legal_targets}")

        # 发言阶段需要包含公开摘要，让LLM知道该说什么
        if observation.phase == "speech" and hasattr(observation, 'public_summary') and observation.public_summary:
            parts.append(f"场上摘要: {observation.public_summary[:300]}")

        if hasattr(observation, 'task_instruction') and observation.task_instruction:
            parts.append(f"任务: {observation.task_instruction[:200]}")

        return " | ".join(parts)

    @classmethod
    def _build_repair_system_prompt(cls, errors: list[str], observation: Observation) -> str:
        """构建修复用的system prompt，针对发言阶段给出特殊指引"""
        base = f"输出校验失败: {errors}。请修正！"
        if observation.phase == "speech":
            base += " public_message字段必须包含你的完整发言（50-200字中文）。"
        base += " 必须严格使用字段名action_type（不是actions）。只输出JSON，不要解释。"
        return base

    @classmethod
    def parse(
        cls,
        raw_output: str,
        observation: Observation,
        retry_on_failure: bool = True,
        max_retries: int = 1,
        strict: bool = False,
        allow_wolf_kill_teammate: bool = True,
    ) -> Tuple[Action, int, bool]:
        """解析LLM输出为Action

        Returns:
            (Action, retry_count, fallback_used)
        """
        retry_count = 0
        current_output = raw_output
        context_info = (
            f"player_id={observation.player_id}, phase={observation.phase}, "
            f"available_actions={[a.value for a in observation.available_actions]}"
        )
        finish_reason = None

        while retry_count <= max_retries:
            # --- 空输出 ---
            if not current_output or not current_output.strip():
                finish_reason = "empty_output"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  LLM输出为空，进行第 {retry_count} 次重试...")
                    system_prompt = "输出为空，请严格按照JSON格式返回结果！"
                    user_prompt = cls._build_retry_context(observation)
                    current_output = llm_client.chat(
                        [{"role": "system", "content": system_prompt},
                         {"role": "user", "content": user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    fallback_action = cls.generate_fallback_action(observation, "LLM输出为空")
                    fallback_action.raw_output = current_output
                    cls._log_fallback_output(raw_output, "LLM输出为空", context_info, finish_reason, fallback_action)
                    return fallback_action, retry_count, True

            # --- JSON不完整 ---
            if not cls._is_json_complete(current_output):
                finish_reason = "truncated_json"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  JSON不完整，进行第 {retry_count} 次重试...")
                    system_prompt = "JSON格式不完整，请重新输出完整的JSON！"
                    user_prompt = cls._build_retry_context(observation)
                    current_output = llm_client.chat(
                        [{"role": "system", "content": system_prompt},
                         {"role": "user", "content": user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    fallback_action = cls.generate_fallback_action(observation, "JSON不完整")
                    fallback_action.raw_output = current_output
                    cls._log_fallback_output(raw_output, "JSON格式不完整", context_info, finish_reason, fallback_action)
                    return fallback_action, retry_count, True

            # --- JSON解析 ---
            action_data = cls.extract_json(current_output)
            if not action_data:
                finish_reason = "json_parse_error"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  JSON解析失败，进行第 {retry_count} 次重试...")
                    system_prompt = "JSON解析失败，请重新输出正确的JSON格式！"
                    user_prompt = cls._build_retry_context(observation)
                    current_output = llm_client.chat(
                        [{"role": "system", "content": system_prompt},
                         {"role": "user", "content": user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    fallback_action = cls.generate_fallback_action(observation, "JSON解析失败")
                    fallback_action.raw_output = current_output
                    cls._log_fallback_output(raw_output, "JSON解析失败", context_info, finish_reason, fallback_action)
                    return fallback_action, retry_count, True

            # --- 保存原始 action_data (deep copy) ---
            original_action_data = deepcopy(action_data)

            # --- P0-4: 在验证前规范化 action_type（数组/备选字段名）---
            cls._normalize_action_data_fields(action_data, observation)

            # --- 校验 (P0-2: validate_action 不再修改 action_data) ---
            is_valid, errors, normalized = cls.validate_action(
                action_data, observation, strict, allow_wolf_kill_teammate,
            )

            if not is_valid:
                finish_reason = "validation_error"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  Action校验失败，进行第 {retry_count} 次重试...")
                    system_prompt = cls._build_repair_system_prompt(errors, observation)
                    user_prompt = cls._build_retry_context(observation)
                    current_output = llm_client.chat(
                        [{"role": "system", "content": system_prompt},
                         {"role": "user", "content": user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    # --- retries 用尽，尝试 deterministic_repair (P0-3) ---
                    cls.log_invalid_output(raw_output, f"Action校验失败: {errors}", context_info, finish_reason)

                    repaired, modified, repair_reason = cls._deterministic_repair(
                        normalized, observation, errors,
                    )

                    if repaired and modified:
                        # 确定性修复 → 标记为 deterministic_repair
                        final_errors = [e for e in errors if not any(
                            (m == 'target' and 'target' in e.lower()) or
                            (m == 'public_message' and 'public_message' in e.lower())
                            for m in modified
                        )]
                        return cls._build_action(
                            action_data=repaired,
                            observation=observation,
                            raw_output=current_output,
                            action_source="deterministic_repair",
                            repair_applied=True,
                            modified_fields=modified,
                            repair_reason=repair_reason,
                            original_action=original_action_data,
                            validation_errors=final_errors,
                            is_fallback=False,
                            parsed_success=True,
                        ), retry_count, False

                    # 无法修复 → true fallback
                    fallback_action = cls.generate_fallback_action(observation, f"校验失败: {errors}")
                    fallback_action.raw_output = current_output
                    fallback_action.validation_errors = errors
                    fallback_action.original_action = original_action_data
                    cls._log_fallback_output(raw_output, f"Action校验失败，使用fallback", context_info, finish_reason, fallback_action)
                    return fallback_action, retry_count, True

            # --- 校验通过，使用 normalized 数据 ---
            # 检测有无 parser_normalized 修改（对比 original 和 normalized）
            parser_modified = []

            # 检测 action_type 规范化
            orig_at = original_action_data.get('action_type')
            if isinstance(orig_at, list):
                parser_modified.append('action_type')
            elif orig_at is None and action_data.get('action_type'):
                parser_modified.append('action_type')
            elif orig_at and normalized.get('action_type') and str(orig_at).lower() != str(normalized['action_type']).lower():
                parser_modified.append('action_type')

            # 检测 target 规范化
            orig_target = original_action_data.get('target')
            if orig_target and normalized.get('target') and orig_target != normalized['target']:
                parser_modified.append('target')

            # 确定 action_source
            if parser_modified:
                source = "parser_normalized"
            else:
                source = "llm_raw"

            # P0-4: 如果 action_type 不在 available_actions 中 → 进入 repair
            final_action_type = normalized.get('action_type')
            at_found = False
            for a in observation.available_actions:
                if a.value.lower() == str(final_action_type).lower():
                    final_action_type = a.value
                    at_found = True
                    break

            if not at_found:
                # 尝试从 action_data 中寻找替代字段名
                alt_field = cls._try_extract_alt_action_type(action_data, observation)
                if alt_field:
                    normalized['action_type'] = alt_field
                    parser_modified.append('action_type')
                    source = "parser_normalized"
                else:
                    # action_type 不合法且无法修复 → entering deterministic_repair
                    errors = [f"action_type '{final_action_type}' 不在可用行动列表中"]
                    repaired, modified, repair_reason = cls._deterministic_repair(
                        normalized, observation, errors,
                    )
                    if repaired and modified:
                        return cls._build_action(
                            action_data=repaired,
                            observation=observation,
                            raw_output=current_output,
                            action_source="deterministic_repair",
                            repair_applied=True,
                            modified_fields=modified,
                            repair_reason=repair_reason,
                            original_action=original_action_data,
                            validation_errors=errors,
                            is_fallback=False,
                            parsed_success=True,
                        ), retry_count, False
                    else:
                        # 无法修复 → fallback
                        fallback_action = cls.generate_fallback_action(
                            observation, f"action_type不可用: {final_action_type}"
                        )
                        fallback_action.raw_output = current_output
                        fallback_action.original_action = original_action_data
                        return fallback_action, retry_count, True

            # --- 构建最终 Action ---
            normalized['action_type'] = final_action_type

            # target 大小写规范化
            if normalized.get('target') and observation.legal_targets:
                t_lower = str(normalized['target']).lower()
                for legal in observation.legal_targets:
                    if legal.lower() == t_lower:
                        if normalized['target'] != legal:
                            parser_modified.append('target')
                        normalized['target'] = legal
                        break

            action = cls._build_action(
                action_data=normalized,
                observation=observation,
                raw_output=current_output,
                action_source=source,
                repair_applied=False,
                modified_fields=parser_modified,
                original_action=original_action_data,
                is_fallback=False,
                parsed_success=True,
            )
            return action, retry_count, False

        # Should never reach here
        fallback_action = cls.generate_fallback_action(observation, "解析循环异常退出")
        return fallback_action, retry_count, True

    # ==================================================================
    # _try_extract_alt_action_type — P0-4 辅助方法
    # ==================================================================

    @classmethod
    def _try_extract_alt_action_type(cls, action_data: dict, observation: Observation) -> Optional[str]:
        """从非标准字段名提取 action_type"""
        # 单元素数组: {"action_type": ["speak"]}
        at_raw = action_data.get('action_type')
        if isinstance(at_raw, list) and len(at_raw) == 1:
            at_val = str(at_raw[0])
            for a in observation.available_actions:
                if a.value.lower() == at_val.lower():
                    return a.value

        # 备选字段名: action / actions / action_types
        for alt_key in ('action', 'actions', 'action_types'):
            alt_val = action_data.get(alt_key)
            if alt_val:
                if isinstance(alt_val, list):
                    alt_val = alt_val[0] if alt_val else None
                if alt_val:
                    for a in observation.available_actions:
                        if a.value.lower() == str(alt_val).lower():
                            return a.value
        return None

    # ==================================================================
    # _log_fallback_output — 记录 fallback
    # ==================================================================

    @classmethod
    def _log_fallback_output(cls, raw_output: str, error: str, context: str,
                             finish_reason: str, fallback_action: Action):
        fallback_dict = {
            'action_type': fallback_action.action_type.value,
            'target': fallback_action.target,
            'reason_summary': fallback_action.reason_summary,
        }
        cls.log_invalid_output(raw_output, error, context, finish_reason, fallback_dict)
