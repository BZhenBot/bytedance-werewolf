from typing import Dict, Optional, Any, List
from ..game.role_manager import Role
from .base_agent import Agent
from .llm_integration import generate_speech, generate_vote
import random


class VillagerAgent(Agent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.VILLAGER, logger)
        self.suspicious_players: List[str] = []
        self.trusted_players: List[str] = []
        self.analysis_notes: List[str] = []
        self.game_history: List[Dict] = []
    
    def add_suspicion(self, player_id: str, reason: str = '') -> None:
        if player_id not in self.suspicious_players:
            self.suspicious_players.append(player_id)
            if reason:
                self.analysis_notes.append(f'怀疑{player_id}: {reason}')
    
    def add_trust(self, player_id: str, reason: str = '') -> None:
        if player_id not in self.trusted_players:
            self.trusted_players.append(player_id)
            if reason:
                self.analysis_notes.append(f'信任{player_id}: {reason}')
    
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
            'reasoning': '平民白天不采取行动',
            'reasoning_summary': '平民没有特殊夜晚能力'
        }
    
    def speak(self) -> str:
        context = {
            'player_id': self.agent_id,
            'role': 'villager',
            'phase': 'day',
            'suspicious_players': self.suspicious_players,
            'trusted_players': self.trusted_players,
            'analysis_notes': self.analysis_notes,
            'game_history': self.game_history
        }
        
        speech = generate_speech('villager', context)
        
        if self.logger:
            self.logger.log_agent_speech(self.agent_id, 'villager', speech)
        
        return speech
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        if not candidates:
            return None
        
        context = {
            'player_id': self.agent_id,
            'role': 'villager',
            'candidates': candidates,
            'suspicious_players': self.suspicious_players,
            'trusted_players': self.trusted_players,
            'game_history': self.game_history
        }
        
        target = generate_vote('villager', candidates, context)
        return target
    
    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base['suspicious_players'] = self.suspicious_players
        base['trusted_players'] = self.trusted_players
        base['analysis_notes'] = self.analysis_notes
        base['game_history'] = self.game_history[-10:]
        return base
