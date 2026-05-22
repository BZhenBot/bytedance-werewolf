# 狼人杀多智能体系统 - Agent技术文档

## 一、Agent系统概述

### 1.1 设计目标

本系统的Agent模块旨在实现一个能够自主完成信息不对称博弈的狼人杀AI系统。每个Agent根据其扮演角色拥有独立的目标、策略与行动空间，在严格信息隔离的约束下进行推理、发言与决策。

### 1.2 核心特性

- **角色独立性**：每个角色Agent有独特的决策逻辑
- **信息感知**：基于可见信息做出决策
- **策略多样性**：支持多种策略模式
- **可扩展性**：易于添加新角色或策略
- **可观测性**：完整记录决策过程和推理摘要

## 二、架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                        Agent层                              │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │  Werewolf   │  │    Seer    │  │   Witch     │        │
│  │   Agent     │  │   Agent    │  │   Agent     │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │   Hunter    │  │    Guard    │  │  Villager   │        │
│  │   Agent     │  │   Agent     │  │   Agent     │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
├─────────────────────────────────────────────────────────────┤
│                     BaseAgent (基类)                       │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────┐   │
│  │                 LLM Integration                      │   │
│  │   - 决策生成  - 发言生成  - 投票决策  - 推理摘要     │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 类层次结构

```
BaseAgent (抽象基类)
├── WerewolfAgent (狼人)
├── SeerAgent (预言家)
├── WitchAgent (女巫)
├── HunterAgent (猎人)
├── GuardAgent (守卫)
└── VillagerAgent (平民)
```

## 三、基础Agent类

### 3.1 类定义

```python
class BaseAgent:
    """所有角色Agent的抽象基类"""
    
    def __init__(self, agent_id: str, role: Role, logger=None):
        """
        初始化Agent
        
        Args:
            agent_id: 玩家唯一标识
            role: 角色枚举
            logger: 日志记录器
        """
        self.agent_id = agent_id
        self.role = role
        self.logger = logger
        self.confidence = 0.5  # 决策置信度
        self.reasoning_summary = ""  # 推理摘要
        self.last_action = None  # 上次行动
        self.timestamp = None  # 最后更新时间
    
    def observe(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        观察游戏状态
        
        Args:
            game_state: 当前游戏状态
        
        Returns:
            处理后的观察信息
        """
        return {
            'agent_id': self.agent_id,
            'role': self.role.value,
            'alive_players': game_state.get('alive_players', []),
            'eliminated_players': game_state.get('eliminated_players', []),
            'phase': game_state.get('phase'),
            'day_count': game_state.get('day_count', 1)
        }
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        """
        做出决策（由子类实现）
        
        Args:
            observations: 观察信息
        
        Returns:
            决策结果，包含action, target, confidence, reasoning
        """
        raise NotImplementedError
    
    def speak(self) -> str:
        """
        公开发言（由子类实现）
        
        Returns:
            发言内容
        """
        raise NotImplementedError
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        """
        投票决策（由子类实现）
        
        Args:
            candidates: 可投票目标列表
        
        Returns:
            投票目标ID
        """
        raise NotImplementedError
    
    def update_confidence(self, success: bool) -> None:
        """根据执行结果更新置信度"""
        delta = 0.05 if success else -0.05
        self.confidence = max(0.0, min(1.0, self.confidence + delta))
```

### 3.2 核心属性

| 属性 | 类型 | 说明 |
|------|------|------|
| `agent_id` | str | Agent唯一标识 |
| `role` | Role | 角色枚举 |
| `confidence` | float | 决策置信度 (0-1) |
| `reasoning_summary` | str | 推理摘要 |
| `last_action` | Dict | 上次行动记录 |
| `timestamp` | float | 最后更新时间 |

### 3.3 核心方法

| 方法 | 返回值 | 说明 |
|------|--------|------|
| `observe()` | Dict | 观察游戏状态 |
| `decide()` | Dict | 做出决策 |
| `speak()` | str | 发言 |
| `vote()` | str | 投票 |
| `to_dict()` | Dict | 序列化为字典 |

## 四、角色Agent详解

### 4.1 狼人Agent (WerewolfAgent)

#### 职责描述
狼人是狼人阵营的核心，需要在夜晚刀杀好人，同时在白天伪装成好人欺骗其他玩家。

#### 特殊能力
- 夜晚可以刀杀一名存活玩家

#### 决策逻辑

```python
class WerewolfAgent(BaseAgent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.WEREWOLF, logger)
        self.wolf_team: List[str] = []  # 狼队成员
        self.target_priority: List[str] = []  # 目标优先级
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        """夜晚刀杀决策"""
        alive_players = observations.get('alive_players', [])
        threats = self.identify_threats(alive_players)
        priority = self.prioritize_targets(threats, observations)
        
        if priority:
            target = priority[0]
            return {
                'action': 'kill',
                'target': target,
                'confidence': 0.8,
                'reasoning': f'选择{target}作为刀杀目标',
                'reasoning_summary': self.reasoning_summary
            }
        
        return {
            'action': 'pass',
            'target': None,
            'confidence': 0.5,
            'reasoning': '未找到有效目标'
        }
    
    def identify_threats(self, alive_players: List[str]) -> List[str]:
        """识别威胁目标（排除狼队）"""
        return [p for p in alive_players 
                if p != self.agent_id and p not in self.wolf_team]
    
    def prioritize_targets(self, threats: List[str], 
                          observations: Dict[str, Any]) -> List[str]:
        """优先级排序"""
        priority = []
        seer_results = observations.get('seer_results', {})
        
        for player_id in threats:
            role = seer_results.get(player_id)
            if role == Role.SEER.value:
                priority.insert(0, player_id)  # 预言家优先
            elif role == Role.WITCH.value:
                priority.insert(0, player_id)
            else:
                priority.append(player_id)
        
        return priority
```

#### 发言策略
- 伪装成好人发言
- 不暴露狼队信息
- 跟随狼队投票
- 适当甩锅

#### 投票策略
- 优先投预言家查验出的狼人
- 投对自己威胁最大的好人
- 配合狼队集中票数

### 4.2 预言家Agent (SeerAgent)

#### 职责描述
预言家是好人阵营的核心神职，需要通过查验找出狼人并带队投票。

#### 特殊能力
- 夜晚可以查验一名存活玩家的身份

#### 决策逻辑

```python
class SeerAgent(BaseAgent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.SEER, logger)
        self.checked_players: List[str] = []  # 已查验玩家
        self.checked_results: Dict[str, str] = {}  # 查验结果
        self.revealed = False  # 是否已跳身份
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        """夜晚查验决策"""
        alive_players = observations.get('alive_players', [])
        unchecked = [p for p in alive_players 
                     if p != self.agent_id and p not in self.checked_players]
        
        if unchecked:
            target = self.select_check_target(unchecked, observations)
            return {
                'action': 'check',
                'target': target,
                'confidence': 0.7,
                'reasoning': f'查验{target}获取信息',
                'reasoning_summary': f'查验{target}'
            }
        
        return {'action': 'pass', 'target': None, 'confidence': 0.5}
    
    def select_check_target(self, candidates: List[str],
                           observations: Dict[str, Any]) -> str:
        """选择查验目标"""
        suspicious = observations.get('suspicious_players', [])
        
        # 优先查验可疑玩家
        for player in suspicious:
            if player in candidates:
                return player
        
        return random.choice(candidates)
    
    def speak(self) -> str:
        """发言策略"""
        if self.revealed and self.checked_results:
            # 已跳身份，汇报查验结果
            results = ', '.join([f'{k}:{v}' for k, v in self.checked_results.items()])
            return f"我是预言家，查验结果：{results}"
        
        # 伪装发言
        return generate_speech('seer', {'revealed': False})
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        """投票策略"""
        # 优先投已查验的狼人
        for player_id, role in self.checked_results.items():
            if role == Role.WEREWOLF.value and player_id in candidates:
                return player_id
        
        return generate_vote('seer', candidates, {'seer_results': self.checked_results})
```

### 4.3 女巫Agent (WitchAgent)

#### 职责描述
女巫拥有强大的药瓶，需要在关键时刻使用以影响局势。

#### 特殊能力
- 夜晚可以使用解药救人（限一次）
- 夜晚可以使用毒药杀人（限一次）
- 可以看到当晚狼人的刀杀目标

#### 决策逻辑

```python
class WitchAgent(BaseAgent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.WITCH, logger)
        self.has_potion = True   # 毒药
        self.has_antidote = True  # 解药
        self.used_potions: List[str] = []  # 已毒玩家
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        """夜晚用药决策"""
        night_kill = observations.get('night_kill_target')  # 狼人刀杀目标
        
        # 解药决策
        if night_kill and self.has_antidote:
            return {
                'action': 'heal',
                'target': night_kill,
                'confidence': 0.8,
                'reasoning': f'救人：{night_kill}被刀'
            }
        
        # 毒药决策
        if self.has_potion:
            target = self.select_poison_target(observations)
            if target:
                return {
                    'action': 'poison',
                    'target': target,
                    'confidence': 0.6,
                    'reasoning': f'毒杀：{target}'
                }
        
        return {'action': 'pass', 'target': None, 'confidence': 0.5}
    
    def select_poison_target(self, observations: Dict[str, Any]) -> Optional[str]:
        """选择毒杀目标"""
        alive = observations.get('alive_players', [])
        candidates = [p for p in alive if p != self.agent_id and p not in self.used_potions]
        
        # 优先毒狼人
        seer_results = observations.get('seer_results', {})
        for player_id, role in seer_results.items():
            if role == Role.WEREWOLF.value and player_id in candidates:
                return player_id
        
        # 次选可疑玩家
        suspicious = observations.get('suspicious_players', [])
        for player in suspicious:
            if player in candidates:
                return player
        
        return random.choice(candidates) if candidates else None
```

### 4.4 猎人Agent (HunterAgent)

#### 职责描述
猎人是被投票出局时可以开枪带人的神职。

#### 特殊能力
- 被投票出局时可以带走一名玩家
- 通常死亡时自动开枪（特殊情况可不开枪）

#### 决策逻辑

```python
class HunterAgent(BaseAgent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.HUNTER, logger)
        self.can_shoot = True  # 能否开枪
        self.shoot_target: Optional[str] = None  # 预选目标
        self.revealed = False  # 是否已跳身份
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        """白天不行动，等待被投票"""
        return {
            'action': 'pass',
            'target': None,
            'confidence': 0.5,
            'reasoning': '猎人白天不采取行动'
        }
    
    def decide_shoot(self, alive_players: List[str]) -> Optional[str]:
        """决定开枪带走谁"""
        if not self.can_shoot:
            return None
        
        # 优先带走狼人
        for player_id in alive_players:
            if player_id in self.known_wolves:
                return player_id
        
        # 带可疑玩家
        if self.suspicious_target:
            return self.suspicious_target
        
        # 随机带走
        candidates = [p for p in alive_players if p != self.agent_id]
        return random.choice(candidates) if candidates else None
```

### 4.5 守卫Agent (GuardAgent)

#### 职责描述
守卫每晚可以守护一名玩家，不能连续守护同一人。

#### 特殊能力
- 夜晚可以守护一名玩家
- 不能连续两晚守护同一人
- 可自守

#### 决策逻辑

```python
class GuardAgent(BaseAgent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.GUARD, logger)
        self.last_guard_target: Optional[str] = None  # 上晚守护目标
        self.guard_history: List[str] = []  # 守护历史
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        """夜晚守护决策"""
        alive_players = observations.get('alive_players', [])
        seer = observations.get('seer')  # 预言家
        
        # 优先守护预言家
        if seer and seer in alive_players and seer != self.last_guard_target:
            self.guard(seer)
            return {
                'action': 'guard',
                'target': seer,
                'confidence': 0.85,
                'reasoning': '守护预言家'
            }
        
        # 自守
        if self.last_guard_target != self.agent_id:
            self.guard(self.agent_id)
            return {
                'action': 'guard',
                'target': self.agent_id,
                'confidence': 0.7,
                'reasoning': '自守'
            }
        
        # 随机守护
        candidates = [p for p in alive_players if p != self.last_guard_target]
        if candidates:
            target = random.choice(candidates)
            self.guard(target)
            return {
                'action': 'guard',
                'target': target,
                'confidence': 0.6,
                'reasoning': f'随机守护{target}'
            }
        
        return {'action': 'pass', 'target': None, 'confidence': 0.5}
    
    def guard(self, target: str) -> None:
        """执行守护"""
        self.last_guard_target = target
        self.guard_history.append(target)
```

### 4.6 平民Agent (VillagerAgent)

#### 职责描述
平民没有特殊能力，需要通过分析发言和投票找出狼人。

#### 特殊能力
- 无特殊能力
- 需要依靠分析和逻辑推理

#### 决策逻辑

```python
class VillagerAgent(BaseAgent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.VILLAGER, logger)
        self.suspicious_players: List[str] = []  # 可疑玩家
        self.trusted_players: List[str] = []  # 信任玩家
        self.analysis_notes: List[str] = []  # 分析笔记
    
    def observe(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        """观察并分析"""
        observation = super().observe(game_state)
        
        # 分析发言
        speeches = game_state.get('recent_speeches', [])
        for speech in speeches:
            self.analyze_speech(speech)
        
        return observation
    
    def analyze_speech(self, speech: Dict[str, Any]) -> None:
        """分析发言"""
        player_id = speech.get('player_id')
        content = speech.get('content', '')
        
        # 简单的逻辑分析
        if '矛盾' in content or '可疑' in content:
            self.add_suspicion(player_id, '发言提及可疑')
        
        if self.is_consistent(content):
            self.add_trust(player_id, '发言逻辑一致')
    
    def speak(self) -> str:
        """发言策略"""
        context = {
            'suspicious': self.suspicious_players,
            'trusted': self.trusted_players,
            'notes': self.analysis_notes
        }
        return generate_speech('villager', context)
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        """投票策略"""
        # 优先投可疑玩家
        for player in self.suspicious_players:
            if player in candidates:
                return player
        
        return generate_vote('villager', candidates, 
                           {'suspicious': self.suspicious_players})
```

## 五、LLM集成

### 5.1 LLM客户端

```python
class LLMClient:
    """LLM调用客户端"""
    
    def __init__(self, api_key: Optional[str] = None, 
                 base_url: Optional[str] = None):
        self.api_key = api_key or os.environ.get('OPENAI_API_KEY', '')
        self.base_url = base_url or 'https://api.minimaxi.chat'
        self.model = os.environ.get('LLM_MODEL', 'abab6-chat')
    
    def chat(self, messages: List[Dict[str, str]], 
             temperature: float = 0.7) -> Optional[str]:
        """
        调用LLM生成回复
        
        Args:
            messages: 消息列表
            temperature: 温度参数
        
        Returns:
            LLM生成的回复
        """
        if not self.api_key:
            return self._mock_response(messages)
        
        try:
            response = requests.post(
                f'{self.base_url}/v1/chat/completions',
                headers={'Authorization': f'Bearer {self.api_key}'},
                json={'model': self.model, 'messages': messages, 
                      'temperature': temperature},
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()['choices'][0]['message']['content']
        except Exception as e:
            print(f"LLM调用失败: {e}")
        
        return self._mock_response(messages)
    
    def _mock_response(self, messages: List[Dict]) -> str:
        """无API Key时的模拟回复"""
        return "基于当前局势分析，做出最优决策。"
```

### 5.2 决策生成

```python
def generate_werewolf_decision(context: Dict[str, Any]) -> Dict[str, Any]:
    """生成狼人决策"""
    prompt = f"""
    你是一个狼人杀游戏中的狼人玩家。
    当前情况：
    - 你是{context['player_id']}
    - 存活玩家：{context['alive_players']}
    - 狼队成员：{context['wolf_team']}
    
    请决定今晚要刀杀谁，给出决策和推理。
    """
    
    messages = [
        {'role': 'system', 'content': '你是一个狼人杀高手，擅长分析局势和做出最优决策。'},
        {'role': 'user', 'content': prompt}
    ]
    
    response = llm_client.chat(messages)
    
    return {
        'action': 'kill',
        'target': parse_target(response),
        'reasoning': response,
        'confidence': 0.8
    }
```

### 5.3 发言生成

```python
def generate_speech(role: str, context: Dict[str, Any]) -> str:
    """生成发言"""
    role_prompts = {
        'werewolf': '你是一个狼人，正在伪装成好人发言。',
        'seer': '你是一个预言家，需要汇报查验结果或分析局势。',
        'witch': '你是一个女巫，需要分析局势或汇报用药情况。',
        'hunter': '你是一个猎人，需要分析谁是狼人。',
        'guard': '你是一个守卫，需要分析局势。',
        'villager': '你是一个平民，需要通过分析找出狼人。'
    }
    
    prompt = f"""
    角色：{role_prompts.get(role, '平民')}
    上下文：{context}
    
    请生成一段符合角色的发言。
    """
    
    messages = [
        {'role': 'system', 'content': '你是一个狼人杀游戏的高手，发言要符合角色特点。'},
        {'role': 'user', 'content': prompt}
    ]
    
    return llm_client.chat(messages)
```

## 六、信息感知

### 6.1 观察接口

```python
def observe_game_state(self, game_state: Dict[str, Any], 
                      information_filter: InformationControl) -> Dict[str, Any]:
    """
    观察游戏状态（带信息过滤）
    
    Args:
        game_state: 完整游戏状态
        information_filter: 信息过滤控制器
    
    Returns:
        过滤后的观察信息
    """
    # 基础观察
    observation = self.observe(game_state)
    
    # 根据角色添加私有信息
    if self.role == Role.SEER:
        observation['seer_results'] = self.checked_results
    
    if self.role == Role.WITCH:
        observation['witch_status'] = {
            'has_potion': self.has_potion,
            'has_antidote': self.has_antidote,
            'used_potions': self.used_potions
        }
    
    if self.role == Role.WEREWOLF:
        observation['wolf_team'] = self.wolf_team
    
    # 应用信息过滤
    filtered = information_filter.filter(self.agent_id, self.role, observation)
    
    return filtered
```

### 6.2 信息过滤规则

```python
class InformationControl:
    """信息隔离控制"""
    
    def filter(self, agent_id: str, role: Role, 
               game_state: Dict[str, Any]) -> Dict[str, Any]:
        """根据角色过滤可见信息"""
        filtered = {}
        
        # 所有人都能看到的信息
        filtered['phase'] = game_state.get('phase')
        filtered['day_count'] = game_state.get('day_count')
        filtered['alive_players'] = game_state.get('alive_players')
        filtered['eliminated_players'] = game_state.get('eliminated_players')
        filtered['votes'] = game_state.get('votes')  # 投票公开
        filtered['speeches'] = game_state.get('speeches')  # 发言公开
        
        # 狼人能看到的信息
        if role == Role.WEREWOLF:
            filtered['wolf_team'] = game_state.get('wolf_team')
            filtered['night_kill_target'] = game_state.get('night_kill_target')
        
        # 预言家能看到的信息
        if role == Role.SEER:
            filtered['seer_results'] = getattr(self, 'seer_results', {})
        
        # 女巫能看到的信息
        if role == Role.WITCH:
            filtered['witch_status'] = getattr(self, 'witch_status', {})
            filtered['night_kill_target'] = game_state.get('night_kill_target')
        
        return filtered
```

## 七、决策流程

### 7.1 决策周期

```
┌─────────────────────────────────────────────────────────────┐
│                     Agent决策周期                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  1. 观察(Observe)                                           │
│     └─> 获取当前游戏状态                                     │
│                                                             │
│  2. 过滤(Filter)                                           │
│     └─> 根据角色权限过滤信息                                 │
│                                                             │
│  3. 推理(Reason)                                            │
│     └─> 分析局势，制定策略                                   │
│                                                             │
│  4. 决策(Decide)                                            │
│     └─> 选择行动和目标                                       │
│                                                             │
│  5. 执行(Execute)                                           │
│     └─> 通过API执行行动                                      │
│                                                             │
│  6. 记录(Record)                                           │
│     └─> 记录推理摘要和置信度                                 │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 7.2 决策树示例（狼人夜晚）

```
                    开始决策
                       │
                       ▼
              ┌────────────────┐
              │ 有刀杀目标吗？  │
              └────────────────┘
                │           │
               Yes          No
                │           │
                ▼           ▼
        ┌─────────────┐  ┌─────────────┐
        │ 优先级排序  │  │ 选择随机目标 │
        └─────────────┘  └─────────────┘
                │
                ▼
        ┌─────────────┐
        │ 返回决策结果 │
        │ + 推理摘要  │
        │ + 置信度   │
        └─────────────┘
```

## 八、日志记录

### 8.1 决策日志

```python
def log_decision(self, game_id: str, decision: Dict[str, Any]) -> None:
    """记录决策日志"""
    if self.logger:
        self.logger.log_agent_decision(
            game_id=game_id,
            agent_id=self.agent_id,
            role=self.role.value,
            decision=decision.get('action'),
            reasoning=decision.get('reasoning', ''),
            confidence=decision.get('confidence', 0.5),
            target=decision.get('target'),
            timestamp=time.time()
        )
```

### 8.2 发言日志

```python
def log_speech(self, content: str) -> None:
    """记录发言日志"""
    if self.logger:
        self.logger.log_agent_speech(
            agent_id=self.agent_id,
            role=self.role.value,
            content=content,
            timestamp=time.time()
        )
```

## 九、性能指标

### 9.1 评估维度

| 维度 | 说明 | 指标 |
|------|------|------|
| 胜率 | 阵营获胜比例 | win_rate |
| 存活率 | 平均存活回合 | survival_rate |
| 决策准确率 | 决策正确比例 | decision_accuracy |
| 推理质量 | 推理摘要评分 | reasoning_score |
| 发言质量 | 发言合理性评分 | speech_score |

### 9.2 数据收集

```python
class AgentMetrics:
    """Agent性能指标收集"""
    
    def __init__(self):
        self.games_played = 0
        self.wins = 0
        self.decision_accuracy = []
        self.reasoning_scores = []
    
    def record_game(self, won: bool, metrics: Dict[str, float]) -> None:
        """记录一局游戏结果"""
        self.games_played += 1
        if won:
            self.wins += 1
        
        self.decision_accuracy.append(metrics.get('accuracy', 0))
        self.reasoning_scores.append(metrics.get('reasoning', 0))
    
    @property
    def win_rate(self) -> float:
        return self.wins / self.games_played if self.games_played > 0 else 0
    
    @property
    def avg_decision_accuracy(self) -> float:
        return sum(self.decision_accuracy) / len(self.decision_accuracy) \
            if self.decision_accuracy else 0
```

## 十、扩展指南

### 10.1 添加新角色

1. 创建新Agent类，继承 `BaseAgent`
2. 实现 `decide()`, `speak()`, `vote()` 方法
3. 在 `api/app.py` 中注册
4. 更新 `llm_integration.py` 添加对应生成函数

### 10.2 添加新策略

```python
class AdvancedWerewolfAgent(WerewolfAgent):
    """高级狼人策略"""
    
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, logger)
        self.strategy_mode = 'aggressive'  # 激进/保守
    
    def prioritize_targets(self, threats: List[str], 
                          observations: Dict[str, Any]) -> List[str]:
        """增强的目标优先级策略"""
        if self.strategy_mode == 'aggressive':
            return self.aggressive_priority(threats, observations)
        else:
            return self.conservative_priority(threats, observations)
```

### 10.3 集成新LLM

```python
class CustomLLMClient(LLMClient):
    """自定义LLM客户端"""
    
    def chat(self, messages: List[Dict], temperature: float = 0.7) -> str:
        # 实现自定义LLM调用逻辑
        pass
```

## 附录

### A. 角色能力表

| 角色 | 夜晚行动 | 白天行动 | 特殊能力 |
|------|---------|---------|---------|
| 狼人 | 刀杀 | 发言/投票 | 知道狼队成员 |
| 预言家 | 查验 | 发言/投票 | 知道目标阵营 |
| 女巫 | 用药 | 发言/投票 | 知道刀杀目标 |
| 猎人 | 无 | 发言/投票 | 出局可开枪 |
| 守卫 | 守护 | 发言/投票 | 不能连守同一人 |
| 平民 | 无 | 发言/投票 | 无特殊能力 |

### B. API端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/games/{id}/ai/act` | POST | AI单个行动 |
| `/api/games/{id}/ai/speak` | POST | AI发言 |
| `/api/games/{id}/ai/vote` | POST | AI投票 |
| `/api/games/{id}/ai/auto-night` | POST | AI自动夜晚 |
| `/api/games/{id}/ai/auto-day` | POST | AI自动白天 |

### C. 参考资料

- 狼人杀游戏规则
- Multi-Agent System Design
- LLM Prompt Engineering
