from typing import Dict, Optional, Any, List
from ..game.role_manager import Role, Team, Player
from ..communication.message_bus import Message, MessageType
from ..logs.game_logger import GameLogger
import json


class Agent:
    def __init__(self, agent_id: str, role: Role, logger: Optional[GameLogger] = None):
        self.agent_id = agent_id
        self.role = role
        self.team = Team.WEREWOLF if role == Role.WEREWOLF else Team.GOOD
        self.logger = logger
        self.memory: List[Dict] = []
        self.confidence: float = 0.5
        self.experience: int = 0
    
    def receive_message(self, message: Message) -> None:
        self.memory.append({
            'timestamp': message.timestamp,
            'type': message.message_type.value,
            'sender': message.sender_id,
            'content': message.content,
            'targets': message.target_ids
        })
    
    def get_recent_messages(self, limit: int = 10) -> List[Dict]:
        return self.memory[-limit:]
    
    def observe(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        return game_state
    
    def reason(self, observations: Dict[str, Any]) -> str:
        return "Default reasoning"
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        return {
            'action': 'pass',
            'target': None,
            'confidence': self.confidence,
            'reasoning': self.reason(observations)
        }
    
    def speak(self) -> str:
        return "I have nothing to say."
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        if not candidates:
            return None
        return candidates[0]
    
    def log_decision(self, game_id: str, decision: str, reasoning: str) -> None:
        if self.logger:
            self.logger.log_agent_decision(game_id, self.agent_id, self.role.value, decision, reasoning)
    
    def update_confidence(self, success: bool) -> None:
        if success:
            self.confidence = min(1.0, self.confidence + 0.05)
        else:
            self.confidence = max(0.1, self.confidence - 0.05)
    
    def gain_experience(self, points: int) -> None:
        self.experience += points
    
    def get_role_description(self) -> str:
        descriptions = {
            Role.WEREWOLF: "我是狼人，目标是在白天伪装自己，晚上刀杀好人。",
            Role.SEER: "我是预言家，每晚可以查验一个人的身份，需要引导好人获胜。",
            Role.WITCH: "我是女巫，拥有解药和毒药，需要谨慎使用。",
            Role.HUNTER: "我是猎人，被投票出局时可以开枪带走一人。",
            Role.GUARD: "我是守卫，每晚可以守护一个人，但不能连续两晚守护同一人。",
            Role.VILLAGER: "我是平民，虽然没有特殊能力，但可以通过分析帮助好人获胜。"
        }
        return descriptions.get(self.role, "我是一个玩家。")
    
    def get_strategy_guide(self) -> str:
        guides = {
            Role.WEREWOLF: """策略：
1. 白天伪装成平民或神职
2. 晚上优先刀掉威胁最大的玩家（预言家、女巫）
3. 发言时要逻辑清晰，不要暴露狼队友
4. 投票时引导好人出掉怀疑对象""",
            Role.SEER: """策略：
1. 第一晚查验一个人
2. 白天要勇敢跳身份，报查验结果
3. 分析局势，找出狼人
4. 给好人指明方向""",
            Role.WITCH: """策略：
1. 第一晚通常使用解药
2. 毒药要谨慎使用，确保毒到狼人
3. 隐藏好身份，不要过早暴露
4. 必要时可以跳身份带队""",
            Role.HUNTER: """策略：
1. 前期隐藏身份
2. 被怀疑时可以亮身份
3. 被投票出局时带走最怀疑的人
4. 帮助好人分析局势""",
            Role.GUARD: """策略：
1. 第一晚可以守护自己或预言家
2. 不要连续两晚守护同一人
3. 尽量守护关键神职
4. 必要时可以跳身份""",
            Role.VILLAGER: """策略：
1. 仔细听每个人的发言
2. 分析谁的逻辑有漏洞
3. 投票时跟随有逻辑的玩家
4. 不要被狼人带节奏"""
        }
        return guides.get(self.role, "保持中立，理性分析。")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'agent_id': self.agent_id,
            'role': self.role.value,
            'team': self.team.value,
            'confidence': self.confidence,
            'experience': self.experience
        }
