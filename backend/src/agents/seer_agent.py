from typing import Dict, Optional, Any, List
from ..game.role_manager import Role
from .base_agent import Agent
from .llm_integration import generate_seer_decision, generate_speech, generate_vote
import random


class SeerAgent(Agent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.SEER, logger)
        self.checked_players: List[str] = []
        self.checked_results: Dict[str, str] = {}
        self.revealed = False
        self.game_history: List[Dict] = []
    
    def add_check_result(self, player_id: str, role: str) -> None:
        self.checked_players.append(player_id)
        self.checked_results[player_id] = role
    
    def reveal_identity(self) -> None:
        self.revealed = True
    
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
            context = {
                'player_id': self.agent_id,
                'alive_players': alive_players,
                'seer_results': self.checked_results,
                'game_history': self.game_history,
                'day_count': day_count,
                'game_id': observations.get('game_id')
            }
            
            decision = generate_seer_decision(context)
            
            if decision.get('action') == 'check' and decision.get('target'):
                target = decision['target']
                reasoning = decision.get('reasoning', f'查验{target}以获取更多信息')
                
                if self.logger and 'game_id' in observations:
                    self.logger.log_agent_decision(
                        observations['game_id'],
                        self.agent_id,
                        'seer',
                        'check',
                        reasoning
                    )
                
                return {
                    'action': 'check',
                    'target': target,
                    'confidence': decision.get('confidence', 0.7),
                    'reasoning': reasoning,
                    'reasoning_summary': reasoning
                }
        
        return {
            'action': 'pass',
            'target': None,
            'confidence': 0.5,
            'reasoning': '等待白天发言阶段',
            'reasoning_summary': '白天阶段不进行查验'
        }
    
    def speak(self) -> str:
        context = {
            'player_id': self.agent_id,
            'role': 'seer',
            'phase': 'day',
            'checked_results': self.checked_results,
            'revealed': self.revealed,
            'game_history': self.game_history
        }
        
        speech = generate_speech('seer', context)
        
        if self.logger:
            self.logger.log_agent_speech(self.agent_id, 'seer', speech)
        
        return speech
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        if not candidates:
            return None
        
        context = {
            'player_id': self.agent_id,
            'role': 'seer',
            'candidates': candidates,
            'seer_results': self.checked_results,
            'suspicious_players': list(self.checked_results.keys()),
            'game_history': self.game_history
        }
        
        target = generate_vote('seer', candidates, context)
        return target
    
    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base['checked_players'] = self.checked_players
        base['checked_results'] = self.checked_results
        base['revealed'] = self.revealed
        base['game_history'] = self.game_history[-10:]
        return base
