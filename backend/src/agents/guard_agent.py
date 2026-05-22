from typing import Dict, Optional, Any, List
from ..game.role_manager import Role
from .base_agent import Agent
from .llm_integration import generate_guard_decision, generate_speech, generate_vote
import random


class GuardAgent(Agent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.GUARD, logger)
        self.last_guard_target: Optional[str] = None
        self.guard_history: List[str] = []
        self.protected_players: List[str] = []
        self.game_history: List[Dict] = []
    
    def guard(self, target: str) -> None:
        if self.last_guard_target == target:
            return
        self.last_guard_target = target
        self.guard_history.append(target)
        self.protected_players.append(target)
    
    def add_to_history(self, event: Dict) -> None:
        self.game_history.append(event)
    
    def observe(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        observation = super().observe(game_state)
        if 'history' in game_state:
            self.game_history = game_state['history']
        return observation
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        alive_players = observations.get('alive_players', [])
        phase = observations.get('phase', 'day')
        day_count = observations.get('day_count', 1)
        
        if phase == 'night':
            seer = observations.get('seer')
            context = {
                'player_id': self.agent_id,
                'alive_players': alive_players,
                'guard_last_target': self.last_guard_target,
                'seer': seer,
                'day_count': day_count,
                'game_history': self.game_history,
                'game_id': observations.get('game_id')
            }
            
            decision = generate_guard_decision(context)
            
            if decision.get('action') == 'guard' and decision.get('target'):
                target = decision.get('target')
                reasoning = decision.get('reasoning', f'守护{target}')
                
                self.guard(target)
                
                if self.logger and 'game_id' in observations:
                    self.logger.log_agent_decision(
                        observations['game_id'],
                        self.agent_id,
                        'guard',
                        'guard',
                        reasoning
                    )
                
                return {
                    'action': 'guard',
                    'target': target,
                    'confidence': decision.get('confidence', 0.75),
                    'reasoning': reasoning,
                    'reasoning_summary': reasoning
                }
        
        return {
            'action': 'pass',
            'target': None,
            'confidence': 0.5,
            'reasoning': '本轮不采取行动',
            'reasoning_summary': '守卫本轮选择不行动'
        }
    
    def speak(self) -> str:
        context = {
            'player_id': self.agent_id,
            'role': 'guard',
            'phase': 'day',
            'guard_history': self.guard_history,
            'last_guard_target': self.last_guard_target,
            'game_history': self.game_history
        }
        
        speech = generate_speech('guard', context)
        
        if self.logger:
            self.logger.log_agent_speech(self.agent_id, 'guard', speech)
        
        return speech
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        if not candidates:
            return None
        
        context = {
            'player_id': self.agent_id,
            'role': 'guard',
            'candidates': candidates,
            'guard_history': self.guard_history,
            'suspicious_players': [],
            'game_history': self.game_history
        }
        
        target = generate_vote('guard', candidates, context)
        return target
    
    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base['last_guard_target'] = self.last_guard_target
        base['guard_history'] = self.guard_history
        base['protected_players'] = self.protected_players
        base['game_history'] = self.game_history[-10:]
        return base
