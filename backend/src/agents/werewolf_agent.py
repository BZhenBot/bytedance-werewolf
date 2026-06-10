from typing import Dict, Optional, Any, List
from ..game.role_manager import Role, Team
from .base_agent import Agent
from .llm_integration import generate_werewolf_decision, generate_speech, generate_vote
import random


class WerewolfAgent(Agent):
    def __init__(self, agent_id: str, logger=None):
        super().__init__(agent_id, Role.WEREWOLF, logger)
        self.wolf_team: List[str] = []
        self.target_priority: List[str] = []
        self.suspicious_players: List[str] = []
        self.game_history: List[Dict] = []
    
    def set_wolf_team(self, wolf_ids: List[str]) -> None:
        self.wolf_team = wolf_ids
    
    def get_wolf_team(self) -> List[str]:
        return self.wolf_team
    
    def add_suspicious_player(self, player_id: str) -> None:
        if player_id not in self.suspicious_players:
            self.suspicious_players.append(player_id)
    
    def add_to_history(self, event: Dict) -> None:
        self.game_history.append(event)
    
    def observe(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        observation = super().observe(game_state)
        if 'werewolf_team' in game_state:
            self.wolf_team = game_state['werewolf_team']
        if 'history' in game_state:
            self.game_history = game_state['history']
        return observation
    
    def identify_threats(self, alive_players: List[str]) -> List[str]:
        threats = []
        for player_id in alive_players:
            if player_id == self.agent_id:
                continue
            if player_id in self.wolf_team:
                continue
            threats.append(player_id)
        return threats
    
    def prioritize_targets(self, alive_players: List[str], game_state: Dict[str, Any]) -> List[str]:
        threats = self.identify_threats(alive_players)
        
        seer_results = game_state.get('seer_results', {})
        
        priority = []
        for player_id in threats:
            role = seer_results.get(player_id)
            if role == Role.SEER.value:
                priority.insert(0, player_id)
            elif role == Role.WITCH.value:
                priority.insert(0 if priority else len(priority), player_id)
            elif role == Role.HUNTER.value:
                priority.append(player_id)
            elif role == Role.GUARD.value:
                priority.append(player_id)
            else:
                priority.append(player_id)
        
        self.target_priority = priority
        return priority
    
    def decide(self, observations: Dict[str, Any]) -> Dict[str, Any]:
        alive_players = observations.get('alive_players', [])
        phase = observations.get('phase', 'day')
        day_count = observations.get('day_count', 1)
        
        if phase == 'night':
            context = {
                'player_id': self.agent_id,
                'alive_players': alive_players,
                'wolf_team': self.wolf_team,
                'game_history': self.game_history,
                'day_count': day_count,
                'game_id': observations.get('game_id')
            }
            
            decision = generate_werewolf_decision(context)
            
            if decision.get('action') == 'kill' and decision.get('target'):
                reasoning = decision.get('reasoning', f'夜晚选择刀杀目标：{decision["target"]}')
                if self.logger and 'game_id' in observations:
                    self.logger.log_agent_decision(
                        observations['game_id'], 
                        self.agent_id, 
                        'werewolf', 
                        'kill', 
                        reasoning
                    )
                return {
                    'action': 'kill',
                    'target': decision['target'],
                    'confidence': decision.get('confidence', 0.8),
                    'reasoning': reasoning,
                    'reasoning_summary': reasoning
                }
        
        return {
            'action': 'pass',
            'target': None,
            'confidence': 0.5,
            'reasoning': '等待白天发言阶段',
            'reasoning_summary': '白天阶段不进行夜晚行动'
        }
    
    def speak(self) -> str:
        context = {
            'player_id': self.agent_id,
            'role': 'werewolf',
            'phase': 'day',
            'day_count': 1,
            'alive_players': [],
            'wolf_team': self.wolf_team,
            'suspicious_players': self.suspicious_players,
            'game_history': self.game_history
        }
        
        speech = generate_speech('werewolf', context)
        
        if self.logger:
            self.logger.log_agent_speech(self.agent_id, 'werewolf', speech)
        
        return speech
    
    def vote(self, candidates: List[str]) -> Optional[str]:
        if not candidates:
            return None
        
        context = {
            'player_id': self.agent_id,
            'role': 'werewolf',
            'candidates': candidates,
            'wolf_team': self.wolf_team,
            'seer_results': {},
            'suspicious_players': self.suspicious_players,
            'game_history': self.game_history
        }
        
        target = generate_vote('werewolf', candidates, context)
        return target
    
    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base['wolf_team'] = self.wolf_team
        base['target_priority'] = self.target_priority
        base['suspicious_players'] = self.suspicious_players
        base['game_history'] = self.game_history[-10:]
        return base
