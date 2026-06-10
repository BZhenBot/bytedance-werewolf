from typing import Dict, Optional, Any, List
from ..game.role_manager import Role
from .base_agent import Agent
from .llm_integration import generate_speech, generate_vote, generate_hunter_shoot
import random


class HunterAgent(Agent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.HUNTER, logger)
        self.can_shoot = True
        self.shoot_target: Optional[str] = None
        self.revealed = False
        self.game_history: List[Dict] = []
    
    def shoot(self, target: str) -> None:
        if self.can_shoot:
            self.shoot_target = target
            self.can_shoot = False
    
    def reveal(self) -> None:
        self.revealed = True
    
    def add_to_history(self, event: Dict) -> None:
        self.game_history.append(event)
    
    def observe(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        observation = super().observe(game_state)
        if 'history' in game_state:
            self.game_history = game_state['history']
        return observation
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        return {
            'action': 'pass',
            'target': None,
            'confidence': 0.5,
            'reasoning': '猎人白天不采取行动',
            'reasoning_summary': '猎人在白天没有特殊行动'
        }
    
    def decide_shoot(self, alive_players: List[str]) -> Dict[str, Any]:
        context = {
            'player_id': self.agent_id,
            'alive_players': alive_players,
            'game_history': self.game_history
        }
        
        decision = generate_hunter_shoot(context)
        return decision
    
    def speak(self) -> str:
        context = {
            'player_id': self.agent_id,
            'role': 'hunter',
            'phase': 'day',
            'can_shoot': self.can_shoot,
            'revealed': self.revealed,
            'game_history': self.game_history
        }
        
        speech = generate_speech('hunter', context)
        
        if self.logger:
            self.logger.log_agent_speech(self.agent_id, 'hunter', speech)
        
        return speech
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        if not candidates:
            return None
        
        context = {
            'player_id': self.agent_id,
            'role': 'hunter',
            'candidates': candidates,
            'suspicious_players': [],
            'game_history': self.game_history
        }
        
        target = generate_vote('hunter', candidates, context)
        return target
    
    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base['can_shoot'] = self.can_shoot
        base['shoot_target'] = self.shoot_target
        base['revealed'] = self.revealed
        base['game_history'] = self.game_history[-10:]
        return base
