import json
import re
from typing import Dict, Any, Optional, List, Tuple
import time
import random

from ..game.models import Action, ActionType, Observation
from .llm_integration import llm_client


class ActionParser:
    """LLM输出解析器，负责从原始输出中提取Action并校验合法性"""
    
    JSON_PATTERN = re.compile(r'```json\s*(.*?)\s*```', re.DOTALL)
    
    @classmethod
    def extract_json(cls, raw_output: str) -> Optional[Dict[str, Any]]:
        """从原始输出中提取JSON内容"""
        # 先尝试直接解析
        try:
            return json.loads(raw_output.strip())
        except json.JSONDecodeError:
            pass
        
        # 尝试提取markdown格式的JSON
        match = cls.JSON_PATTERN.search(raw_output)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass
        
        # 尝试提取所有花括号内容
        start = raw_output.find('{')
        end = raw_output.rfind('}')
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(raw_output[start:end+1].strip())
            except json.JSONDecodeError:
                pass
        
        return None
    
    @classmethod
    def validate_action(cls, action_data: Dict[str, Any], observation: Observation, strict: bool = False) -> Tuple[bool, List[str]]:
        """校验Action是否合法"""
        errors = []
        
        # 校验action_type
        action_type = action_data.get('action_type')
        if not action_type:
            errors.append("缺少action_type字段")
        else:
            try:
                if not strict:
                    # 尝试大小写匹配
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
                    # strict: 严格匹配
                    action_type_enum = ActionType(action_type)
                    if action_type_enum not in observation.available_actions:
                        errors.append(f"action_type '{action_type}' 不在当前可用行动列表中")
                
            except ValueError:
                errors.append(f"无效的action_type: {action_type}")
        
        # 校验target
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
        
        # 校验必填字段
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
                                action_data['target'] = random.choice(observation.legal_targets)
                        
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
    def generate_fallback_action(cls, observation: Observation) -> Action:
        """生成fallback行动，当解析或校验失败时使用"""
        action_type = observation.available_actions[0] if observation.available_actions else ActionType.PASS
        target = None
        
        # 选择默认target
        if action_type in [ActionType.KILL, ActionType.CHECK, ActionType.HEAL, ActionType.POISON, ActionType.GUARD, ActionType.SHOOT, ActionType.VOTE]:
            if observation.legal_targets:
                target = random.choice(observation.legal_targets)
        
        # 生成默认发言
        public_message = None
        if action_type == ActionType.SPEAK:
            public_message = "我目前还在分析局势，暂时没有太多信息，先听听其他人的发言。"
        
        return Action(
            player_id=observation.player_id,
            action_type=action_type,
            target=target,
            public_message=public_message,
            reason_summary="解析失败，使用默认行动",
            confidence=0.5,
            raw_output="",
            is_fallback=True,
            parsed_success=False,
            validation_errors=["LLM输出解析或校验失败，使用fallback行动"]
        )
    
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
        
        while retry_count <= max_retries:
            action_data = cls.extract_json(current_output)
            if not action_data:
                if retry_count < max_retries and retry_on_failure:
                    retry_count += 1
                    time.sleep(0.5)
                    system_prompt = "你之前的输出格式不正确，请严格按照要求的JSON格式返回结果，不要添加任何额外内容。"
                    user_prompt = f"请重新输出正确的JSON格式结果，可用行动：{[a.value for a in observation.available_actions]}，合法目标：{observation.legal_targets}"
                    current_output = llm_client.chat([{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}])
                    continue
                else:
                    action = cls.generate_fallback_action(observation)
                    action.raw_output = current_output
                    return action, retry_count, True
            
            is_valid, errors = cls.validate_action(action_data, observation, strict)
            if not is_valid:
                if retry_count < max_retries and retry_on_failure:
                    retry_count +=1
                    time.sleep(0.5)
                    system_prompt = f"你之前的输出有错误：{errors}。请严格按照要求修正，返回正确的JSON格式结果。"
                    user_prompt = f"请重新输出正确的结果，可用行动：{[a.value for a in observation.available_actions]}，合法目标：{observation.legal_targets}"
                    current_output = llm_client.chat([{"role":"system","content":system_prompt},{"role":"user","content":user_prompt}])
                    continue
                else:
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
                                        targ = random.choice(observation.legal_targets)
                                
                                return Action(
                                    player_id=observation.player_id,
                                    action_type=at_enum,
                                    target=targ,
                                    public_message=action_data.get('public_message'),
                                    reason_summary=action_data.get('reason_summary','auto fixed fallback'),
                                    confidence=0.5,
                                    raw_output=current_output,
                                    is_fallback=False,
                                    parsed_success=True,
                                    validation_errors=errors
                                ), retry_count, False
                        except Exception:
                            pass
                    action = cls.generate_fallback_action(observation)
                    action.raw_output = current_output
                    action.validation_errors = errors
                    return action, retry_count, True
            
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
                    parsed_success=True, validation_errors=[]
                )
                return action, retry_count, False
            except Exception as e:
                if retry_count < max_retries and retry_on_failure:
                    retry_count +=1
                    continue
                else:
                    action = cls.generate_fallback_action(observation)
                    action.raw_output = current_output
                    action.validation_errors = [f"构造Action失败: {str(e)}"]
                    return action, retry_count, True
