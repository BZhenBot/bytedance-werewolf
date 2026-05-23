import json
import re
from typing import Dict, Any, Optional, List, Tuple
import time
from datetime import datetime

from ..game.models import Action, ActionType, Observation
from .llm_integration import llm_client


class ActionParser:
    """LLM输出解析器，负责从原始输出中提取Action并校验合法性"""
    
    JSON_PATTERN = re.compile(r'```json\s*(.*?)\s*```', re.DOTALL)
    BRACE_PATTERN = re.compile(r'\{[^{}]*\}')
    
    @classmethod
    def _is_json_complete(cls, text: str) -> bool:
        """检查JSON是否完整闭合"""
        text = text.strip()
        if not text:
            return False
        
        # 处理Markdown格式的JSON
        if text.startswith('```json'):
            text = text[7:]
        elif text.startswith('```'):
            text = text[3:]
        if text.endswith('```'):
            text = text[:-3]
        
        text = text.strip()
        
        # 检查是否以{开头，以}结尾
        if not text.startswith('{'):
            return False
        
        # 检查括号是否匹配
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
        """从原始输出中提取JSON内容"""
        if not raw_output or not raw_output.strip():
            return None
        
        return cls._extract_json_level1(raw_output.strip())
    
    @classmethod
    def _extract_json_level1(cls, raw_output: str) -> Optional[Dict[str, Any]]:
        """第一级：标准json.loads解析"""
        try:
            return json.loads(raw_output)
        except json.JSONDecodeError:
            return cls._extract_json_level2(raw_output)
    
    @classmethod
    def _extract_json_level2(cls, raw_output: str) -> Optional[Dict[str, Any]]:
        """第二级：提取markdown格式或第一个完整JSON对象"""
        # 尝试提取markdown格式的JSON
        match = cls.JSON_PATTERN.search(raw_output)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass
        
        # 尝试提取第一个完整的JSON对象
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
        """第三级：尝试修复常见的JSON格式问题"""
        cleaned = raw_output
        
        # 移除前后的反引号
        if cleaned.startswith('`'):
            cleaned = cleaned[1:]
        if cleaned.endswith('`'):
            cleaned = cleaned[:-1]
        
        # 移除markdown代码块标记
        if cleaned.startswith('```json'):
            cleaned = cleaned[7:]
        elif cleaned.startswith('```'):
            cleaned = cleaned[3:]
        if cleaned.endswith('```'):
            cleaned = cleaned[:-3]
        
        # 移除多余的逗号（常见问题）
        cleaned = re.sub(r',\s*([}\]])', r'\1', cleaned)
        
        # 尝试解析清理后的内容
        try:
            return json.loads(cleaned.strip())
        except json.JSONDecodeError:
            pass
        
        return None
    
    @classmethod
    def log_invalid_output(cls, raw_output: str, error: str, context: Optional[str] = None, 
                          finish_reason: Optional[str] = None, fallback_action: Optional[Dict] = None) -> None:
        """
        记录无效的LLM输出到日志文件
        :param raw_output: 原始输出内容
        :param error: 错误信息
        :param context: 上下文信息
        :param finish_reason: 输出结束原因（如：empty, truncated, json_error等）
        :param fallback_action: 使用的fallback行动
        """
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
    
    @classmethod
    def validate_action(cls, action_data: Dict[str, Any], observation: Observation, strict: bool = False) -> Tuple[bool, List[str]]:
        """校验Action是否合法"""
        errors = []
        
        action_type = action_data.get('action_type')
        if not action_type:
            errors.append("缺少action_type字段")
        else:
            try:
                if not strict:
                    action_type_normalized = str(action_type).lower()
                    matched = False
                    for available_action in observation.available_actions:
                        if available_action.value.lower() == action_type_normalized:
                            action_data['action_type'] = available_action.value
                            matched = True
                            break
                    
                    if not matched:
                        errors.append(f"action_type '{action_type}' 不在当前可用行动列表中：{[a.value for a in observation.available_actions]}")
                else:
                    action_type_enum = ActionType(action_type)
                    if action_type_enum not in observation.available_actions:
                        errors.append(f"action_type '{action_type}' 不在当前可用行动列表中")
            except ValueError:
                errors.append(f"无效的action_type: {action_type}")
        
        target = action_data.get('target')
        
        if target and observation.legal_targets and target not in observation.legal_targets:
            if not strict:
                normalized_target = str(target).lower()
                matched_target = None
                for legal in observation.legal_targets:
                    if legal.lower() == normalized_target:
                        matched_target = legal
                        break
                if matched_target:
                    action_data['target'] = matched_target
                else:
                    errors.append(f"target '{target}' 不在合法目标列表中：{observation.legal_targets}")
            else:
                errors.append(f"target '{target}' 不在合法目标列表中")
        
        if not strict:
            try:
                at = None
                if 'action_type' in action_data:
                    for possible_at in observation.available_actions:
                        if str(possible_at.value).lower() == str(action_data['action_type']).lower():
                            at = possible_at
                            break
                    
                    if at:
                        if at in [ActionType.KILL, ActionType.CHECK, ActionType.HEAL, ActionType.POISON, ActionType.GUARD, ActionType.SHOOT, ActionType.VOTE]:
                            if not target and observation.legal_targets:
                                action_data['target'] = observation.legal_targets[0]
                        
                        if at == ActionType.SPEAK and not action_data.get('public_message'):
                            action_data['public_message'] = "我是好人，目前没有太多信息，先听听其他人发言。"
            except Exception:
                pass
        
        if strict:
            action_type_str = action_type
            at_enum = None
            for possible_at in observation.available_actions:
                if possible_at.value == action_type_str:
                    at_enum = possible_at
                    break
            if at_enum:
                if at_enum in [ActionType.KILL, ActionType.CHECK, ActionType.HEAL, ActionType.POISON, ActionType.GUARD, ActionType.SHOOT, ActionType.VOTE]:
                    if not target:
                        errors.append(f"{at_enum} 行动需要指定target")
                if at_enum == ActionType.SPEAK and not action_data.get('public_message'):
                    errors.append("speak行动需要指定public_message")
        
        return len(errors) == 0, errors
    
    @classmethod
    def generate_fallback_action(cls, observation: Observation, fallback_reason: str = "解析失败") -> Action:
        """生成fallback行动，当解析或校验失败时使用"""
        action_type = observation.available_actions[0] if observation.available_actions else ActionType.PASS
        target = None
        fallback_reason_detail = fallback_reason
        
        if action_type in [ActionType.KILL, ActionType.CHECK, ActionType.HEAL, ActionType.POISON, ActionType.GUARD, ActionType.SHOOT, ActionType.VOTE]:
            if observation.legal_targets:
                if action_type == ActionType.GUARD:
                    target = observation.player_id
                    fallback_reason_detail = f"{fallback_reason}，默认守护自己"
                elif action_type == ActionType.KILL:
                    target = cls._get_first_non_wolf_target(observation)
                    fallback_reason_detail = f"{fallback_reason}，默认刀第一个非狼目标"
                else:
                    target = observation.legal_targets[0]
                    fallback_reason_detail = f"{fallback_reason}，默认选择第一个合法目标"
        
        public_message = None
        if action_type == ActionType.SPEAK:
            public_message = "我是好人，目前信息不多，继续观察局势。"
        
        return Action(
            player_id=observation.player_id,
            action_type=action_type,
            target=target,
            public_message=public_message,
            reason_summary=fallback_reason_detail,
            confidence=0.5,
            raw_output="",
            is_fallback=True,
            parsed_success=False,
            validation_errors=[fallback_reason_detail]
        )
    
    @classmethod
    def _get_first_non_wolf_target(cls, observation: Observation) -> Optional[str]:
        """获取第一个非狼人的合法目标"""
        wolf_team = observation.role_specific_info.get('wolf_team', [])
        for target in observation.legal_targets:
            if target not in wolf_team:
                return target
        return observation.legal_targets[0] if observation.legal_targets else None
    
    @classmethod
    def parse(
        cls, 
        raw_output: str, 
        observation: Observation, 
        retry_on_failure: bool = True,
        max_retries: int = 1,
        strict: bool = False
    ) -> Tuple[Action, int, bool]:
        """
        解析LLM输出为Action
        返回：(Action对象, 重试次数, 是否使用了fallback)
        """
        retry_count = 0
        current_output = raw_output
        context_info = f"player_id={observation.player_id}, phase={observation.phase}, available_actions={[a.value for a in observation.available_actions]}"
        finish_reason = None
        
        while retry_count <= max_retries:
            if not current_output or not current_output.strip():
                finish_reason = "empty_output"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  LLM输出为空，进行第 {retry_count} 次重试...")
                    system_prompt = "输出为空，请严格按照JSON格式返回结果！"
                    user_prompt = f"行动类型: {[a.value for a in observation.available_actions]}"
                    current_output = llm_client.chat(
                        [{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    fallback_action = cls.generate_fallback_action(observation, "LLM输出为空")
                    fallback_action_dict = {
                        'action_type': fallback_action.action_type.value,
                        'target': fallback_action.target,
                        'reason_summary': fallback_action.reason_summary
                    }
                    cls.log_invalid_output(raw_output, "LLM输出为空", context_info, finish_reason, fallback_action_dict)
                    fallback_action.raw_output = current_output
                    return fallback_action, retry_count, True
            
            if not cls._is_json_complete(current_output):
                finish_reason = "truncated_json"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  JSON不完整，进行第 {retry_count} 次重试...")
                    system_prompt = "JSON格式不完整，请重新输出完整的JSON！"
                    user_prompt = f"行动类型: {[a.value for a in observation.available_actions]}"
                    current_output = llm_client.chat(
                        [{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    fallback_action = cls.generate_fallback_action(observation, "JSON不完整")
                    fallback_action_dict = {
                        'action_type': fallback_action.action_type.value,
                        'target': fallback_action.target,
                        'reason_summary': fallback_action.reason_summary
                    }
                    cls.log_invalid_output(raw_output, "JSON格式不完整", context_info, finish_reason, fallback_action_dict)
                    fallback_action.raw_output = current_output
                    return fallback_action, retry_count, True
            
            action_data = cls.extract_json(current_output)
            if not action_data:
                finish_reason = "json_parse_error"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  JSON解析失败，进行第 {retry_count} 次重试...")
                    system_prompt = "JSON解析失败，请重新输出正确的JSON格式！"
                    user_prompt = f"行动类型: {[a.value for a in observation.available_actions]}"
                    current_output = llm_client.chat(
                        [{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    fallback_action = cls.generate_fallback_action(observation, "JSON解析失败")
                    fallback_action_dict = {
                        'action_type': fallback_action.action_type.value,
                        'target': fallback_action.target,
                        'reason_summary': fallback_action.reason_summary
                    }
                    cls.log_invalid_output(raw_output, "JSON解析失败，所有级别都无法解析", context_info, finish_reason, fallback_action_dict)
                    fallback_action.raw_output = current_output
                    return fallback_action, retry_count, True
            
            is_valid, errors = cls.validate_action(action_data, observation, strict)
            if not is_valid:
                finish_reason = "validation_error"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    print(f"⚠️  Action校验失败，进行第 {retry_count} 次重试...")
                    system_prompt = f"输出校验失败: {errors}。请修正！"
                    user_prompt = f"可用行动: {[a.value for a in observation.available_actions]}, 合法目标: {observation.legal_targets}"
                    current_output = llm_client.chat(
                        [{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}],
                        context='repair_json'
                    )
                    continue
                else:
                    cls.log_invalid_output(raw_output, f"Action校验失败: {errors}", context_info, finish_reason)
                    if not strict and action_data and 'action_type' in action_data:
                        try:
                            at_value = str(action_data['action_type']).lower()
                            at_enum = None
                            for available in observation.available_actions:
                                if available.value.lower() == at_value:
                                    at_enum = available
                                    break
                            if at_enum:
                                targ = action_data.get('target')
                                if at_enum in [ActionType.KILL, ActionType.CHECK, ActionType.HEAL, ActionType.POISON, ActionType.GUARD, ActionType.SHOOT, ActionType.VOTE]:
                                    if not targ and observation.legal_targets:
                                        targ = observation.legal_targets[0]
                                
                                return Action(
                                    player_id=observation.player_id,
                                    action_type=at_enum,
                                    target=targ,
                                    public_message=action_data.get('public_message'),
                                    reason_summary=action_data.get('reason_summary', 'auto fixed fallback'),
                                    confidence=0.5,
                                    raw_output=current_output,
                                    is_fallback=False,
                                    parsed_success=True,
                                    validation_errors=errors
                                ), retry_count, False
                        except Exception as e:
                            cls.log_invalid_output(raw_output, f"自动修复失败: {str(e)}", context_info)
                            pass
                    fallback_action = cls.generate_fallback_action(observation, f"校验失败: {errors}")
                    fallback_action.raw_output = current_output
                    fallback_action.validation_errors = errors
                    fallback_action_dict = {
                        'action_type': fallback_action.action_type.value,
                        'target': fallback_action.target,
                        'reason_summary': fallback_action.reason_summary
                    }
                    cls.log_invalid_output(raw_output, f"Action校验失败，使用fallback", context_info, finish_reason, fallback_action_dict)
                    return fallback_action, retry_count, True
            
            try:
                final_action_type = None
                for available in observation.available_actions:
                    if available.value.lower() == str(action_data['action_type']).lower():
                        final_action_type = available
                        break
                if not final_action_type and observation.available_actions:
                    final_action_type = observation.available_actions[0]
                
                final_target = action_data.get('target')
                if final_target and observation.legal_targets:
                    normalized_t = str(final_target).lower()
                    for legal in observation.legal_targets:
                        if legal.lower() == normalized_t:
                            final_target = legal
                            break
                
                action = Action(
                    player_id=observation.player_id,
                    action_type=final_action_type,
                    target=final_target,
                    targets=action_data.get('targets'),
                    public_message=action_data.get('public_message'),
                    private_message=action_data.get('private_message'),
                    reason_summary=action_data.get('reason_summary', ''),
                    confidence=action_data.get('confidence', 0.5),
                    raw_output=current_output,
                    is_fallback=False,
                    parsed_success=True,
                    validation_errors=[]
                )
                return action, retry_count, False
            except Exception as e:
                finish_reason = "action_construction_error"
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    continue
                else:
                    fallback_action = cls.generate_fallback_action(observation, f"构造Action失败: {str(e)}")
                    fallback_action.raw_output = current_output
                    fallback_action.validation_errors = [f"构造Action失败: {str(e)}"]
                    fallback_action_dict = {
                        'action_type': fallback_action.action_type.value,
                        'target': fallback_action.target,
                        'reason_summary': fallback_action.reason_summary
                    }
                    cls.log_invalid_output(raw_output, f"构造Action失败: {str(e)}", context_info, finish_reason, fallback_action_dict)
                    return fallback_action, retry_count, True