
import os
import json
from typing import Dict, Optional, Any, List
import random
from datetime import datetime


class LLMAPIError(RuntimeError):
    """真实 LLM API 调用失败。已配置 API Key 时不得静默降级为 FakeLLM。"""


def require_real_llm_configured(client: Optional["LLMClient"]) -> Dict[str, Any]:
    """真实LLM运行入口的硬预检：缺少API Key时不得降级为FakeLLM。"""
    if not client or not getattr(client, "api_key", None):
        raise LLMAPIError(
            "use_real_llm=True 需要配置 LLM_API_KEY / OPENAI_API_KEY / DEEPSEEK_API_KEY，"
            "不得静默降级为 FakeLLM"
        )
    return {
        "model_name": getattr(client, "model", None),
        "base_url": getattr(client, "base_url", None),
        "api_key_configured": True,
    }


class LLMClient:
    # 模型价格配置 (元/1K tokens)
    MODEL_PRICES = {
        'deepseek-chat': {'input': 0.0003, 'output': 0.0006},
        'deepseek-v4-flash': {'input': 0.0003, 'output': 0.0006},
        'gpt-4-turbo': {'input': 0.01, 'output': 0.03},
        'gpt-3.5-turbo': {'input': 0.001, 'output': 0.002},
        'default': {'input': 0.0003, 'output': 0.0006}
    }
    
    # 场景化max_tokens配置：使用最大值，不限制LLM输出
    MAX_TOKENS_CONFIG = {
        'speak': 393216,         # 发言场景
        'vote': 393216,          # 投票场景
        'kill': 393216,          # 狼人刀杀
        'check': 393216,         # 预言家查验
        'guard': 393216,         # 守卫守护
        'heal': 393216,          # 女巫救人
        'poison': 393216,        # 女巫毒人
        'pass': 393216,          # 跳过行动
        'shoot': 393216,         # 猎人开枪
        'repair_json': 393216,   # JSON修复重试
        'default': 393216        # 默认场景
    }

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.environ.get('LLM_API_KEY') or os.environ.get('OPENAI_API_KEY') or os.environ.get('DEEPSEEK_API_KEY')
        self.base_url = base_url or os.environ.get('LLM_BASE_URL') or os.environ.get('OPENAI_BASE_URL') or os.environ.get('DEEPSEEK_BASE_URL') or 'https://api.deepseek.com'
        self.model = model or os.environ.get('LLM_MODEL') or os.environ.get('OPENAI_MODEL') or os.environ.get('DEEPSEEK_MODEL') or 'deepseek-chat'
        
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_tokens = 0
        self.latency_list: List[int] = []
        self.llm_call_history: List[Dict[str, Any]] = []
        
        # 输出长度监控
        self.output_length_history: List[int] = []
        self.avg_output_length = 0
        self.max_output_length = 0
        
        # 请求限流
        self.last_request_time = 0
        self.min_request_interval = 0.5  # 最小请求间隔（秒）- 缩短以加快速度
        self.empty_response_count = 0
        self.rate_limit_backoff = 0.5  # 初始退避时间（秒）- 缩短
        self.max_backoff = 30.0  # 最大退避时间（秒）- 缩短到30秒
        self.backoff_multiplier = 1.5  # 退避增长系数
        
        if self.api_key:
            print(f"LLMClient 初始化成功 - 模型: {self.model}, API URL: {self.base_url}")
        else:
            print(f"LLMClient 初始化 - 未配置 API Key，使用 FakeLLM 模式")

    def get_max_tokens_for_context(self, context: str) -> int:
        """
        根据场景获取合适的max_tokens值
        :param context: 场景类型（speak/vote/skill/default）
        :return: max_tokens值
        """
        return self.MAX_TOKENS_CONFIG.get(context.lower(), self.MAX_TOKENS_CONFIG['default'])

    def update_output_length_stats(self, length: int) -> None:
        """
        更新输出长度统计
        :param length: 输出长度
        """
        self.output_length_history.append(length)
        if len(self.output_length_history) > 100:
            self.output_length_history = self.output_length_history[-100:]
        self.avg_output_length = sum(self.output_length_history) / len(self.output_length_history)
        self.max_output_length = max(self.output_length_history) if self.output_length_history else 0

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.7, max_tokens: int = 0, 
             context: str = 'default') -> Optional[str]:
        if not self.api_key:
            return self._mock_response(messages)
        
        # 请求限流：确保两次请求之间的最小间隔
        import time
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        # 如果距离上次请求时间太短，等待一段时间
        wait_time = max(0, self.min_request_interval - time_since_last_request)
        # 如果之前有空响应，增加退避时间
        if self.empty_response_count > 0:
            wait_time = max(wait_time, self.rate_limit_backoff)
        
        if wait_time > 0:
            print(f"⏱️  请求限流，等待 {wait_time:.1f} 秒...")
            time.sleep(wait_time)
        
        # 根据场景获取合适的max_tokens值
        if max_tokens == 0:
            max_tokens = self.get_max_tokens_for_context(context)
        
        print(f"\n{'='*80}")
        print(f"🚀 正在调用 LLM API... (URL: {self.base_url})")
        print(f"🤖 使用模型: {self.model}")
        print(f"🎯 场景: {context}, max_tokens: {max_tokens}")
        
        last_msg = messages[-1] if messages else {}
        if last_msg.get('role') == 'user':
            print(f"\n📝 用户输入 (前200字符):")
            print(f"{last_msg.get('content', '')[:200]}...")
        
        max_retries = 3
        for attempt in range(max_retries + 1):
            try:
                import requests
                headers = {
                    'Authorization': f'Bearer {self.api_key}',
                    'Content-Type': 'application/json'
                }
                payload = {
                    'model': self.model,
                    'messages': messages,
                    'temperature': temperature,
                    'max_tokens': max_tokens
                }
                start_time = datetime.now()
                
                response = requests.post(f'{self.base_url}/v1/chat/completions', headers=headers, json=payload, timeout=60)
                end_time = datetime.now()
                latency_ms = int((end_time - start_time).total_seconds() * 1000)
                
                # 更新上次请求时间
                self.last_request_time = time.time()
                
                if response.status_code == 200:
                    data = response.json()
                    content = data.get('choices', [{}])[0].get('message', {}).get('content', '')
                    usage = data.get('usage', {})
                    
                    prompt_tokens = usage.get('prompt_tokens', 0)
                    completion_tokens = usage.get('completion_tokens', 0)
                    total_tokens = usage.get('total_tokens', 0)
                    
                    self.total_prompt_tokens += prompt_tokens
                    self.total_completion_tokens += completion_tokens
                    self.total_tokens += total_tokens
                    self.latency_list.append(latency_ms)
                    
                    llm_call_entry = {
                        'timestamp': start_time.isoformat(),
                        'model': self.model,
                        'input': messages,
                        'output': content,
                        'prompt_tokens': prompt_tokens,
                        'completion_tokens': completion_tokens,
                        'total_tokens': total_tokens,
                        'latency_ms': latency_ms,
                        'temperature': temperature,
                        'max_tokens': max_tokens,
                        'attempt': attempt + 1
                    }
                    self.llm_call_history.append(llm_call_entry)
                    
                    self.update_output_length_stats(len(content))
                    
                    # 检查空响应并重试
                    if not content or not content.strip():
                        self.empty_response_count += 1
                        if self.empty_response_count >= 2:
                            # 如果连续两次空响应，增加退避时间
                            self.rate_limit_backoff = min(self.rate_limit_backoff * self.backoff_multiplier, self.max_backoff)
                            print(f"\n⚠️  连续空响应，增加退避时间到 {self.rate_limit_backoff:.1f} 秒")
                        
                        if attempt < max_retries:
                            wait_time = self.rate_limit_backoff * (attempt + 1)
                            print(f"\n⚠️  LLM API 返回空响应，等待 {wait_time:.1f} 秒后进行第 {attempt + 2} 次重试...")
                            time.sleep(wait_time)
                            continue
                        message = "LLM API 返回空响应，已达到最大重试次数"
                        print(f"\n⚠️  {message}")
                        raise LLMAPIError(message)
                    else:
                        # 成功响应，重置计数器和退避时间
                        if self.empty_response_count > 0:
                            print(f"\n✅ 成功响应，重置空响应计数器")
                        self.empty_response_count = 0
                        # 更快恢复退避时间
                        base_backoff = 0.5  # 初始退避时间
                        self.rate_limit_backoff = max(base_backoff, self.rate_limit_backoff * 0.5)  # 更快恢复
                    
                    print(f"\n✅ LLM API 调用成功！")
                    print(f"📊 响应长度: {len(content)} 字符")
                    print(f"💰 Token 用量: 输入 {prompt_tokens}, 输出 {completion_tokens}, 总计 {total_tokens}")
                    print(f"📈 累计 Token: {self.total_tokens}")
                    print(f"⏱️  耗时: {latency_ms}ms")
                    print(f"\n💭 LLM 完整响应:")
                    print(f"{'-'*80}")
                    print(content)
                    print(f"{'-'*80}")
                    return content
                else:
                    # HTTP 错误，增加退避时间
                    self.rate_limit_backoff = min(self.rate_limit_backoff * self.backoff_multiplier, self.max_backoff)
                    if attempt < max_retries:
                        wait_time = self.rate_limit_backoff
                        print(f"\n❌ LLM API Error: {response.status_code} - {response.text}，等待 {wait_time:.1f} 秒后进行第 {attempt + 2} 次重试...")
                        time.sleep(wait_time)
                        continue
                    message = f"LLM API Error: {response.status_code} - {response.text}"
                    print(f"\n❌ {message}")
                    raise LLMAPIError(message)
            except Exception as e:
                self.rate_limit_backoff = min(self.rate_limit_backoff * self.backoff_multiplier, self.max_backoff)
                if attempt < max_retries:
                    wait_time = self.rate_limit_backoff
                    print(f"\n❌ LLM调用失败: {e}，等待 {wait_time:.1f} 秒后进行第 {attempt + 2} 次重试...")
                    time.sleep(wait_time)
                    continue
                print(f"\n❌ LLM调用失败: {e}")
                import traceback
                traceback.print_exc()
                raise LLMAPIError(f"LLM调用失败: {e}") from e
    
    def get_statistics(self) -> Dict[str, Any]:
        num_calls = len(self.llm_call_history)
        average_latency_ms = round(sum(self.latency_list) / len(self.latency_list), 2) if self.latency_list else 0
        average_tokens_per_action = round(self.total_tokens / num_calls, 2) if num_calls > 0 else 0
        estimated_cost = self.calculate_cost()
        return {
            'total_prompt_tokens': self.total_prompt_tokens,
            'total_completion_tokens': self.total_completion_tokens,
            'total_tokens': self.total_tokens,
            'estimated_cost': estimated_cost,
            'llm_call_count': num_calls,
            'average_latency_ms': average_latency_ms,
            'average_tokens_per_action': average_tokens_per_action,
            'average_output_length': round(self.avg_output_length, 2),
            'max_output_length': self.max_output_length,
            'output_length_samples': len(self.output_length_history)
        }
    
    def calculate_cost(self) -> float:
        prices = self.MODEL_PRICES.get(self.model, self.MODEL_PRICES['default'])
        input_cost = self.total_prompt_tokens * prices['input'] / 1000
        output_cost = self.total_completion_tokens * prices['output'] / 1000
        return round(input_cost + output_cost, 6)
    
    def reset(self):
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_tokens = 0
        self.latency_list = []
        self.llm_call_history = []
        self.output_length_history = []
        self.avg_output_length = 0
        self.max_output_length = 0
    
    def _mock_response(self, messages: List[Dict[str, str]]) -> str:
        last_message = messages[-1]['content'] if messages else ''
        if '狼人' in last_message or '刀杀' in last_message:
            return json.dumps({'action': 'kill', 'target': 'player_1', 'reasoning': '经过分析，player_1是场上对狼人威胁最大的玩家，选择刀杀。', 'confidence': 0.8}, ensure_ascii=False)
        elif '发言' in last_message or '说' in last_message:
            return "我认为这局狼人的策略很激进，需要谨慎分析每个人的发言逻辑。"
        elif '投票' in last_message or '投' in last_message:
            return json.dumps({'target': 'player_2', 'reasoning': '根据场上局势分析，我决定投票给出局威胁最大的玩家。'}, ensure_ascii=False)
        else:
            return json.dumps({'action': 'pass', 'target': None, 'reasoning': '好的，我会根据当前局势做出最优决策。', 'confidence': 0.5}, ensure_ascii=False)


llm_client = LLMClient()


def get_llm_response(prompt: str, system_prompt: Optional[str] = None) -> str:
    messages = []
    if system_prompt:
        messages.append({'role': 'system', 'content': system_prompt})
    messages.append({'role': 'user', 'content': prompt})
    return llm_client.chat(messages, temperature=0.7, max_tokens=1000)


def parse_json_response(response: str) -> Dict[str, Any]:
    try:
        json_str = response.strip()
        if json_str.startswith('```json'):
            json_str = json_str[7:]
        if json_str.endswith('```'):
            json_str = json_str[:-3]
        json_str = json_str.strip()
        return json.loads(json_str)
    except Exception as e:
        print(f"JSON解析失败: {e}, 响应内容: {response}")
        return {}


def generate_werewolf_decision(context: Dict[str, Any]) -> Dict[str, Any]:
    player_id = context.get('player_id')
    alive_players = context.get('alive_players', [])
    wolf_team = context.get('wolf_team', [])
    game_history = context.get('game_history', [])
    day_count = context.get('day_count', 1)
    
    system_prompt = """你是一名专业的狼人杀玩家，现在扮演狼人角色。
你的任务是在夜晚选择要刀杀的目标。
狼人策略：
1. 优先刀杀预言家、女巫等关键神职
2. 其次刀杀分析能力强、容易识破狼人的玩家
3. 保护狼队友，不要刀杀自己人
4. 根据游戏局势调整策略

请以JSON格式返回你的决策，格式如下：
{
    "action": "kill",
    "target": "玩家ID",
    "reasoning": "你的推理过程",
    "confidence": 0.8
}"""
    
    prompt = f"""游戏信息：
- 你的玩家ID：{player_id}
- 存活玩家：{alive_players}
- 狼队友：{wolf_team}
- 当前天数：第{day_count}天

历史记录：{game_history[-5:] if game_history else '暂无'}

请根据以上信息，选择你要刀杀的目标。注意：
- 不能刀杀自己
- 不能刀杀狼队友
- 只返回JSON格式的结果"""
    
    response = get_llm_response(prompt, system_prompt)
    result = parse_json_response(response)
    
    if not result or 'target' not in result:
        targets = [p for p in alive_players if p not in wolf_team and p != player_id]
        target = targets[0] if targets else random.choice(alive_players) if alive_players else None
        return {'action': 'kill', 'target': target, 'reasoning': '默认策略，选择第一个非狼队友目标', 'confidence': 0.6}
    return result


def generate_seer_decision(context: Dict[str, Any]) -> Dict[str, Any]:
    player_id = context.get('player_id')
    alive_players = context.get('alive_players', [])
    seer_results = context.get('seer_results', {})
    game_history = context.get('game_history', [])
    day_count = context.get('day_count', 1)
    
    system_prompt = """你是一名专业的狼人杀玩家，现在扮演预言家角色。
你的任务是在夜晚选择要查验的目标。
预言家策略：
1. 第一晚可以随机查验或查验发言可疑的人
2. 后续优先查验发言逻辑有问题的玩家
3. 不要重复查验已经查验过的玩家
4. 查验结果会在白天公布，帮助好人获胜

请以JSON格式返回你的决策，格式如下：
{
    "action": "check",
    "target": "玩家ID",
    "reasoning": "你的推理过程",
    "confidence": 0.7
}"""
    
    checked = set(seer_results.keys())
    unchecked = [p for p in alive_players if p not in checked and p != player_id]
    
    prompt = f"""游戏信息：
- 你的玩家ID：{player_id}
- 存活玩家：{alive_players}
- 已查验过的玩家：{list(checked)}
- 未查验的玩家：{unchecked}
- 查验结果：{seer_results}
- 当前天数：第{day_count}天

历史记录：{game_history[-5:] if game_history else '暂无'}

请根据以上信息，选择你要查验的目标。注意：
- 不能查验自己
- 不要重复查验已经查验过的玩家
- 只返回JSON格式的结果"""
    
    response = get_llm_response(prompt, system_prompt)
    result = parse_json_response(response)
    
    if not result or 'target' not in result:
        target = unchecked[0] if unchecked else None
        return {'action': 'check', 'target': target, 'reasoning': '默认策略，选择第一个未查验的目标', 'confidence': 0.6}
    return result


def generate_witch_decision(context: Dict[str, Any]) -> Dict[str, Any]:
    player_id = context.get('player_id')
    alive_players = context.get('alive_players', [])
    night_kill = context.get('night_kill_target')
    witch_has_antidote = context.get('witch_has_antidote', True)
    witch_has_poison = context.get('witch_has_poison', True)
    day_count = context.get('day_count', 1)
    game_history = context.get('game_history', [])
    
    system_prompt = """你是一名专业的狼人杀玩家，现在扮演女巫角色。
你的任务是在夜晚决定是否使用解药或毒药。
女巫策略：
1. 第一晚通常使用解药救人
2. 解药救人优先救预言家或自己
3. 毒药要谨慎使用，确保毒到狼人
4. 不要浪费药品，也不要错过关键时机

可用行动：
- heal: 使用解药救人（需要有解药且有被杀目标）
- poison: 使用毒药毒人（需要有毒药）
- pass: 不使用任何药品

请以JSON格式返回你的决策，格式如下：
{
    "action": "heal/poison/pass",
    "target": "玩家ID或null",
    "reasoning": "你的推理过程",
    "confidence": 0.7
}"""
    
    prompt = f"""游戏信息：
- 你的玩家ID：{player_id}
- 存活玩家：{alive_players}
- 今晚被杀目标：{night_kill}
- 是否有解药：{witch_has_antidote}
- 是否有毒药：{witch_has_poison}
- 当前天数：第{day_count}天

历史记录：{game_history[-5:] if game_history else '暂无'}

请根据以上信息，决定你的行动。注意：
- 只有在有解药且有被杀目标时才能使用heal
- 只有在有毒药时才能使用poison
- 只返回JSON格式的结果"""
    
    response = get_llm_response(prompt, system_prompt)
    result = parse_json_response(response)
    
    if not result or 'action' not in result:
        if night_kill and witch_has_antidote:
            return {'action': 'heal', 'target': night_kill, 'reasoning': '默认策略，使用解药救人', 'confidence': 0.7}
        return {'action': 'pass', 'target': None, 'reasoning': '默认策略，不使用药品', 'confidence': 0.5}
    return result


def generate_guard_decision(context: Dict[str, Any]) -> Dict[str, Any]:
    player_id = context.get('player_id')
    alive_players = context.get('alive_players', [])
    guard_last_target = context.get('guard_last_target')
    game_history = context.get('game_history', [])
    day_count = context.get('day_count', 1)
    
    system_prompt = """你是一名专业的狼人杀玩家，现在扮演守卫角色。
你的任务是在夜晚选择要守护的目标。
守卫策略：
1. 优先守护预言家、女巫等关键神职
2. 可以守护自己，但不要连续两晚守护同一人
3. 第一晚可以守护自己或预言家
4. 根据局势调整守护目标

请以JSON格式返回你的决策，格式如下：
{
    "action": "guard",
    "target": "玩家ID",
    "reasoning": "你的推理过程",
    "confidence": 0.75
}"""
    
    candidates = [p for p in alive_players if p != guard_last_target]
    
    prompt = f"""游戏信息：
- 你的玩家ID：{player_id}
- 存活玩家：{alive_players}
- 上一晚守护目标：{guard_last_target}
- 可守护的候选人：{candidates}（不能连续守护同一人）
- 当前天数：第{day_count}天

历史记录：{game_history[-5:] if game_history else '暂无'}

请根据以上信息，选择你要守护的目标。注意：
- 不能连续两晚守护同一人
- 只返回JSON格式的结果"""
    
    response = get_llm_response(prompt, system_prompt)
    result = parse_json_response(response)
    
    if not result or 'target' not in result:
        target = candidates[0] if candidates else random.choice(alive_players) if alive_players else None
        return {'action': 'guard', 'target': target, 'reasoning': '默认策略，选择第一个可守护的目标', 'confidence': 0.6}
    return result


def generate_hunter_shoot(context: Dict[str, Any]) -> Dict[str, Any]:
    player_id = context.get('player_id')
    alive_players = context.get('alive_players', [])
    game_history = context.get('game_history', [])
    
    system_prompt = """你是一名专业的狼人杀玩家，现在扮演猎人角色。
你被投票出局了，现在需要选择开枪带走的目标。
猎人策略：
1. 带走你最怀疑的狼人
2. 优先带走跳预言家且被你怀疑的人
3. 带走发言逻辑混乱的玩家

请以JSON格式返回你的决策，格式如下：
{
    "target": "玩家ID",
    "reasoning": "你的推理过程",
    "confidence": 0.8
}"""
    
    candidates = [p for p in alive_players if p != player_id]
    
    prompt = f"""游戏信息：
- 你的玩家ID：{player_id}
- 存活玩家：{alive_players}
- 可开枪的目标：{candidates}

历史记录：{game_history[-5:] if game_history else '暂无'}

你被投票出局了，请选择你要开枪带走的目标。注意：
- 只返回JSON格式的结果"""
    
    response = get_llm_response(prompt, system_prompt)
    result = parse_json_response(response)
    
    if not result or 'target' not in result:
        target = candidates[0] if candidates else None
        return {'target': target, 'reasoning': '默认策略，选择第一个目标', 'confidence': 0.6}
    return result


def generate_speech(role: str, context: Dict[str, Any]) -> str:
    phase = context.get('phase', 'day')
    day_count = context.get('day_count', 1)
    player_id = context.get('player_id')
    alive_players = context.get('alive_players', [])
    game_history = context.get('game_history', [])
    
    role_prompts = {
        'werewolf': """你是一名专业的狼人杀玩家，现在扮演狼人角色。
你的发言策略：
1. 伪装成平民或神职，不要暴露狼队友
2. 发言要有逻辑，不要前后矛盾
3. 可以适当怀疑好人，但不要引起太多怀疑
4. 引导好人投票给你想出局的目标
5. 发言要自然，像真实玩家一样说话

请直接返回你的发言内容，不要加任何格式。""",
        
        'seer': """你是一名专业的狼人杀玩家，现在扮演预言家角色。
你的发言策略：
1. 可以选择跳身份或隐藏身份
2. 如果跳身份，要诚实地报出查验结果
3. 引导好人相信你的查验
4. 分析局势，指出可疑的玩家
5. 发言要有说服力

请直接返回你的发言内容，不要加任何格式。""",
        
        'witch': """你是一名专业的狼人杀玩家，现在扮演女巫角色。
你的发言策略：
1. 前期可以隐藏身份
2. 如果用过药，可以考虑跳身份带队
3. 发言要谨慎，不要过早暴露
4. 帮助好人分析局势
5. 发言要自然

请直接返回你的发言内容，不要加任何格式。""",
        
        'hunter': """你是一名专业的狼人杀玩家，现在扮演猎人角色。
你的发言策略：
1. 前期可以隐藏身份
2. 被怀疑时可以亮身份威慑
3. 帮助好人分析局势
4. 发言要强硬一些
5. 发言要自然

请直接返回你的发言内容，不要加任何格式。""",
        
        'guard': """你是一名专业的狼人杀玩家，现在扮演守卫角色。
你的发言策略：
1. 通常隐藏身份
2. 发言要像平民一样
3. 帮助好人分析局势
4. 不要暴露守护信息
5. 发言要自然

请直接返回你的发言内容，不要加任何格式。""",
        
        'villager': """你是一名专业的狼人杀玩家，现在扮演平民角色。
你的发言策略：
1. 仔细听每个人的发言，分析逻辑
2. 提出你的怀疑，但要有根据
3. 跟随有逻辑的玩家或预言家
4. 不要被狼人带节奏
5. 发言要自然，像真实玩家一样说话

请直接返回你的发言内容，不要加任何格式。"""
    }
    
    system_prompt = role_prompts.get(role, role_prompts['villager'])
    additional_info = ""
    
    if role == 'seer':
        checked_results = context.get('checked_results', {})
        additional_info = f"\n- 查验结果：{checked_results}"
    elif role == 'witch':
        has_potion = context.get('has_potion', True)
        has_antidote = context.get('has_antidote', True)
        additional_info = f"\n- 是否有解药：{has_antidote}\n- 是否有毒药：{has_potion}"
    
    prompt = f"""游戏信息：
- 你的角色：{role}
- 你的玩家ID：{player_id}
- 存活玩家：{alive_players}
- 当前阶段：{phase}
- 当前天数：第{day_count}天{additional_info}

历史记录：{game_history[-5:] if game_history else '暂无'}

请根据以上信息，发表你的发言。发言要在30-100字之间，自然流畅。"""
    
    response = get_llm_response(prompt, system_prompt)
    return response.strip()


def generate_vote(role: str, candidates: List[str], context: Dict[str, Any]) -> Optional[str]:
    if not candidates:
        return None
    
    player_id = context.get('player_id')
    alive_players = context.get('alive_players', [])
    game_history = context.get('game_history', [])
    wolf_team = context.get('wolf_team', [])
    seer_results = context.get('seer_results', {})
    
    system_prompt = """你是一名专业的狼人杀玩家。
你的任务是选择要投票出局的目标。
投票策略：
- 如果你是狼人：投票给好人，不要投狼队友
- 如果你是好人：投票给你最怀疑的狼人
- 根据发言和局势分析，选择最可疑的目标

请以JSON格式返回你的决策，格式如下：
{
    "target": "玩家ID",
    "reasoning": "你的推理过程"
}"""
    
    additional_info = ""
    if role == 'werewolf':
        additional_info = f"\n- 狼队友：{wolf_team}"
    if seer_results:
        additional_info += f"\n- 查验结果：{seer_results}"
    
    prompt = f"""游戏信息：
- 你的角色：{role}
- 你的玩家ID：{player_id}
- 存活玩家：{alive_players}
- 投票候选人：{candidates}{additional_info}

历史记录：{game_history[-5:] if game_history else '暂无'}

请根据以上信息，选择你要投票出局的目标。注意：
- 只能从候选人中选择
- 只返回JSON格式的结果"""
    
    response = get_llm_response(prompt, system_prompt)
    result = parse_json_response(response)
    
    if not result or 'target' not in result:
        if role == 'werewolf':
            vote_candidates = [c for c in candidates if c not in wolf_team]
            return vote_candidates[0] if vote_candidates else candidates[0]
        elif role == 'seer' and seer_results:
            for target, res in seer_results.items():
                if res == 'werewolf' and target in candidates:
                    return target
        return candidates[0]
    
    target = result.get('target')
    if target in candidates:
        return target
    return candidates[0]
