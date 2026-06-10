from typing import Dict, Optional, Any, List
from ..game.role_manager import Role
from .base_agent import Agent
from .llm_integration import generate_witch_decision, generate_speech, generate_vote
import random


class WitchAgent(Agent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.WITCH, logger)
        self.has_potion = True
        self.has_antidote = True
        self.used_potions: List[str] = []
        self.used_antidote = False
        self.game_history: List[Dict] = []
    
    def use_potion(self, target: str) -> bool:
        if not self.has_potion:
            return False
        self.has_potion = False
        self.used_potions.append(target)
        return True
    
    def use_antidote(self, target: str) -> bool:
        if not self.has_antidote:
            return False
        self.has_antidote = False
        self.used_antidote = True
        return True
    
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
        night_kill_target = observations.get('night_kill_target')
        day_count = observations.get('day_count', 1)
        
        if phase == 'night':
            context = {
                'player_id': self.agent_id,
                'alive_players': alive_players,
                'night_kill_target': night_kill_target,
                'witch_has_potion': self.has_potion,
                'witch_has_antidote': self.has_antidote,
                'day_count': day_count,
                'game_history': self.game_history,
                'game_id': observations.get('game_id')
            }
            
            decision = generate_witch_decision(context)
            
            action = decision.get('action')
            if action in ['heal', 'poison']:
                target = decision.get('target')
                reasoning = decision.get('reasoning', f'{action} {target}')
                
                if self.logger and 'game_id' in observations:
                    self.logger.log_agent_decision(
                        observations['game_id'],
                        self.agent_id,
                        'witch',
                        action,
                        reasoning
                    )
                
                return {
                    'action': action,
                    'target': target,
                    'confidence': decision.get('confidence', 0.7),
                    'reasoning': reasoning,
                    'reasoning_summary': reasoning
                }
        
        return {
            'action': 'pass',
            'target': None,
            'confidence': 0.5,
            'reasoning': '本轮不采取行动',
            'reasoning_summary': '女巫本轮选择不行动'
        }
    
    def speak(self) -> str:
        context = {
            'player_id': self.agent_id,
            'role': 'witch',
            'phase': 'day',
            'has_potion': self.has_potion,
            'has_antidote': self.has_antidote,
            'used_potions': self.used_potions,
            'game_history': self.game_history
        }
        
        speech = generate_speech('witch', context)
        
        if self.logger:
            self.logger.log_agent_speech(self.agent_id, 'witch', speech)
        
        return speech
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        if not candidates:
            return None
        
        context = {
            'player_id': self.agent_id,
            'role': 'witch',
            'candidates': candidates,
            'used_potions': self.used_potions,
            'suspicious_players': self.used_potions,
            'game_history': self.game_history
        }
        
        target = generate_vote('witch', candidates, context)
        return target
    
    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base['has_potion'] = self.has_potion
        base['has_antidote'] = self.has_antidote
        base['used_potions'] = self.used_potions
        base['game_history'] = self.game_history[-10:]
        return base
