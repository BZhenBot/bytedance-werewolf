from typing import Dict, Any, Optional, List, Tuple
from .analyzer import GameAnalyzer
from ..agents.base_agent import Agent
from ..agents.werewolf_agent import WerewolfAgent
from ..agents.seer_agent import SeerAgent
from ..agents.witch_agent import WitchAgent
from ..agents.hunter_agent import HunterAgent
from ..agents.guard_agent import GuardAgent
from ..agents.villager_agent import VillagerAgent
from ..game.role_manager import Role
import json


class StrategyOptimizer:
    def __init__(self, analyzer: GameAnalyzer):
        self.analyzer = analyzer
        self.strategy_templates: Dict[str, Dict] = self._load_default_strategies()
        self.optimization_history: List[Dict] = []
    
    def _load_default_strategies(self) -> Dict[str, Dict]:
        return {
            'werewolf': {
                'kill_priority': ['seer', 'witch', 'hunter', 'guard', 'villager'],
                'speak_style': 'neutral',
                'vote_strategy': 'follow_team'
            },
            'seer': {
                'check_priority': ['suspicious', 'random', 'quiet_players'],
                'claim_strategy': 'early',
                'vote_strategy': 'follow_results'
            },
            'witch': {
                'heal_strategy': 'save_key',
                'poison_strategy': 'aggressive',
                'claim_strategy': 'late'
            },
            'hunter': {
                'shoot_strategy': 'revenge',
                'claim_strategy': 'early',
                'vote_strategy': 'follow_analysis'
            },
            'guard': {
                'protect_priority': ['seer', 'witch', 'self', 'hunter'],
                'claim_strategy': 'late',
                'vote_strategy': 'follow_seer'
            },
            'villager': {
                'vote_strategy': 'follow_seer',
                'speak_strategy': 'informative'
            }
        }
    
    def optimize_agent(self, agent: Agent, game_analysis: Dict[str, Any]) -> None:
        role = agent.role.value
        player_perf = game_analysis.get('player_performance', {}).get(agent.agent_id, {})
        impact_score = player_perf.get('impact_score', 0)
        success_rate = player_perf.get('success_rate', 0)
        winner = game_analysis.get('winner')
        agent_team = 'werewolf' if agent.role == Role.WEREWOLF else 'good'
        
        improvements = self._identify_improvements(role, impact_score, success_rate, winner == agent_team, game_analysis)
        
        if not improvements:
            return
        
        self._apply_improvements(agent, improvements)
        self.optimization_history.append({
            'agent_id': agent.agent_id,
            'role': role,
            'game_id': game_analysis.get('game_id'),
            'improvements': improvements,
            'timestamp': game_analysis.get('duration', 0)
        })
    
    def _identify_improvements(self, role: str, impact_score: float, success_rate: float, won_game: bool, analysis: Dict) -> Dict:
        improvements: Dict[str, Any] = {}
        
        if impact_score < 4.0:
            improvements['major_override'] = True
        
        if success_rate < 0.5:
            improvements['strategy_adjustment'] = 'significant'
        elif 0.5 <= success_rate < 0.7:
            improvements['strategy_adjustment'] = 'moderate'
        else:
            improvements['strategy_adjustment'] = 'minor'
        
        if not won_game:
            learnings = analysis.get('learnings', [])
            for learning in learnings:
                if learning.get('topic') == role:
                    improvements['learning_based'] = learning.get('recommendation', '')
        
        if role == 'werewolf':
            if impact_score < 5.0:
                improvements['kill_priority_adjustment'] = ['witch', 'seer', 'hunter', 'guard', 'villager']
                improvements['speak_style'] = 'more_active'
        
        elif role == 'seer':
            if impact_score < 5.0:
                improvements['claim_strategy'] = 'immediate'
                improvements['check_priority'] = ['aggressive', 'suspicious', 'random']
        
        elif role == 'witch':
            if impact_score < 5.0:
                if success_rate < 0.3:
                    improvements['heal_strategy'] = 'conservative'
                    improvements['poison_strategy'] = 'careful'
                else:
                    improvements['poison_strategy'] = 'aggressive'
        
        elif role == 'guard':
            if impact_score < 5.0:
                improvements['protect_priority'] = ['self', 'seer', 'witch', 'hunter']
        
        return improvements
    
    def _apply_improvements(self, agent: Agent, improvements: Dict) -> None:
        role = agent.role.value
        
        if isinstance(agent, WerewolfAgent):
            if 'kill_priority_adjustment' in improvements:
                agent.target_priority = improvements['kill_priority_adjustment']
            if 'speak_style' in improvements:
                pass
        
        elif isinstance(agent, SeerAgent):
            if 'claim_strategy' in improvements:
                pass
            if 'check_priority' in improvements:
                pass
        
        elif isinstance(agent, WitchAgent):
            if 'heal_strategy' in improvements:
                if improvements['heal_strategy'] == 'conservative':
                    pass
            if 'poison_strategy' in improvements:
                if improvements['poison_strategy'] == 'aggressive':
                    pass
        
        elif isinstance(agent, GuardAgent):
            if 'protect_priority' in improvements:
                pass
        
        agent.update_confidence(improvements.get('strategy_adjustment') != 'significant')
        agent.gain_experience(int(improvements.get('impact_score', 0) * 10))
    
    def optimize_strategy_template(self, role: str, analysis: Dict) -> Dict:
        template = self.strategy_templates.get(role, {})
        player_perf = analysis.get('player_performance', {})
        won = analysis.get('winner') == role
        
        template_players = [p for p, perf in player_perf.items() if perf.get('role') == role]
        if not template_players:
            return template
        
        avg_impact = sum(perf.get('impact_score', 0) for p, perf in player_perf.items() if perf.get('role') == role) / len(template_players)
        
        if avg_impact < 4.0 and not won:
            template['needs_revision'] = True
            if role == 'werewolf':
                template['kill_priority'] = ['witch', 'seer', 'hunter', 'guard', 'villager']
            elif role == 'seer':
                template['claim_strategy'] = 'immediate'
        elif avg_impact > 7.0 and won:
            template['proven_effective'] = True
        
        return template
    
    def get_optimization_suggestions(self, agent: Agent) -> List[str]:
        suggestions = []
        role = agent.role.value
        template = self.strategy_templates.get(role, {})
        
        if isinstance(agent, WerewolfAgent):
            if template.get('kill_priority', []) != agent.target_priority:
                suggestions.append(f"调整击杀优先级: {template.get('kill_priority')}")
        
        elif isinstance(agent, SeerAgent):
            if template.get('claim_strategy') == 'early':
                suggestions.append("建议尽早跳身份")
            if len(agent.identified_wolves) == 0:
                suggestions.append("需要更积极地查验")
        
        elif isinstance(agent, WitchAgent):
            if agent.has_antidote and template.get('heal_strategy') == 'save_key':
                suggestions.append("注意保护关键角色")
            if agent.has_potion and template.get('poison_strategy') == 'aggressive':
                suggestions.append("可以考虑使用毒药")
        
        elif isinstance(agent, GuardAgent):
            if agent.last_guard is None:
                suggestions.append("需要开始守护玩家")
        
        return suggestions
    
    def export_strategies(self, output_path: str) -> None:
        with open(output_path, 'w') as f:
            json.dump({
                'templates': self.strategy_templates,
                'optimization_history': self.optimization_history
            }, f, indent=2)
