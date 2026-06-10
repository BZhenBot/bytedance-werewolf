from typing import Dict, List, Any, Optional, Tuple
from ..game.role_manager import Role, Team
from ..logs.game_logger import GameLogger
import json


class GameAnalyzer:
    def __init__(self, logger: GameLogger):
        self.logger = logger
        self.analysis_cache: Dict[str, Dict] = {}
    
    def analyze_game(self, game_id: str) -> Dict[str, Any]:
        if game_id in self.analysis_cache:
            return self.analysis_cache[game_id]
        
        logs = self.logger.get_game_logs(game_id)
        if not logs:
            return {'error': 'No logs found for game'}
        
        analysis = {
            'game_id': game_id,
            'winner': None,
            'duration': 0,
            'rounds': 0,
            'player_performance': {},
            'critical_moments': [],
            'strategy_effectiveness': {},
            'learnings': []
        }
        
        analysis['winner'] = self._determine_winner(logs)
        analysis['duration'] = self._calculate_duration(logs)
        analysis['rounds'] = self._count_rounds(logs)
        analysis['player_performance'] = self._analyze_player_performance(logs)
        analysis['critical_moments'] = self._identify_critical_moments(logs)
        analysis['strategy_effectiveness'] = self._evaluate_strategies(logs)
        analysis['learnings'] = self._generate_learnings(analysis)
        
        self.analysis_cache[game_id] = analysis
        return analysis
    
    def _determine_winner(self, logs: List[Dict]) -> Optional[str]:
        for log in reversed(logs):
            if log.get('event_type') == 'game_end':
                return log.get('winner')
        return None
    
    def _calculate_duration(self, logs: List[Dict]) -> float:
        if not logs:
            return 0
        
        from datetime import datetime
        first_time = datetime.fromisoformat(logs[0]['timestamp'])
        last_time = datetime.fromisoformat(logs[-1]['timestamp'])
        return (last_time - first_time).total_seconds()
    
    def _count_rounds(self, logs: List[Dict]) -> int:
        night_count = 0
        for log in logs:
            if log.get('event_type') == 'phase_change':
                if log.get('phase') == 'night':
                    night_count += 1
        return night_count
    
    def _analyze_player_performance(self, logs: List[Dict]) -> Dict[str, Dict]:
        performance: Dict[str, Dict] = {}
        
        for log in logs:
            if log.get('event_type') == 'role_assignment':
                player_id = log.get('player_id')
                role = log.get('role')
                performance[player_id] = {
                    'role': role,
                    'team': 'werewolf' if role == 'werewolf' else 'good',
                    'actions': [],
                    'votes': [],
                    'survival_time': 0,
                    'success_rate': 0.0,
                    'impact_score': 0.0
                }
            
            elif log.get('event_type') == 'agent_decision':
                player_id = log.get('agent_id')
                if player_id in performance:
                    performance[player_id]['actions'].append({
                        'action': log.get('decision'),
                        'reasoning': log.get('reasoning'),
                        'timestamp': log.get('timestamp')
                    })
            
            elif log.get('event_type') == 'vote':
                voter_id = log.get('voter_id')
                target_id = log.get('target_id')
                if voter_id in performance:
                    performance[player_id]['votes'].append({
                        'target': target_id,
                        'timestamp': log.get('timestamp')
                    })
            
            elif log.get('event_type') == 'player_eliminated':
                player_id = log.get('player_id')
                if player_id in performance:
                    performance[player_id]['eliminated'] = True
                    performance[player_id]['elimination_type'] = log.get('elimination_type')
        
        for player_id, stats in performance.items():
            total_actions = len(stats.get('actions', []))
            successful_actions = self._count_successful_actions(player_id, stats, logs)
            stats['success_rate'] = successful_actions / total_actions if total_actions > 0 else 0.0
            stats['impact_score'] = self._calculate_impact_score(player_id, stats, logs)
        
        return performance
    
    def _count_successful_actions(self, player_id: str, stats: Dict, logs: List[Dict]) -> int:
        count = 0
        role = stats.get('role')
        
        for action in stats.get('actions', []):
            action_type = action.get('action')
            if action_type in ['kill', 'heal', 'poison', 'guard', 'shoot']:
                timestamp = action.get('timestamp')
                for log in logs:
                    if log.get('timestamp') == timestamp:
                        if log.get('event_type') == 'night_action' and log.get('target_id'):
                            count += 1
                        elif log.get('event_type') == 'hunter_shoot' and log.get('target_id'):
                            count += 1
        return count
    
    def _calculate_impact_score(self, player_id: str, stats: Dict, logs: List[Dict]) -> float:
        score = 0.0
        role = stats.get('role')
        team = stats.get('team')
        winner = self._determine_winner(logs)
        
        if team == winner:
            score += 2.0
        else:
            score += 0.5
        
        actions = stats.get('actions', [])
        score += len(actions) * 0.5
        
        success_rate = stats.get('success_rate', 0.0)
        score += success_rate * 3.0
        
        if stats.get('eliminated'):
            elimination_type = stats.get('elimination_type')
            if elimination_type == 'vote' and role != 'villager':
                score += 1.0
            elif elimination_type == 'hunter':
                score += 0.5
        
        return min(10.0, score)
    
    def _identify_critical_moments(self, logs: List[Dict]) -> List[Dict]:
        critical = []
        
        for log in logs:
            if log.get('event_type') == 'night_action':
                action = log.get('action_type')
                if action in ['kill', 'poison']:
                    critical.append({
                        'type': 'night_kill',
                        'timestamp': log.get('timestamp'),
                        'actor': 'werewolf' if action == 'kill' else 'witch',
                        'target': log.get('target_id'),
                        'impact': 'high'
                    })
            
            elif log.get('event_type') == 'hunter_shoot':
                critical.append({
                    'type': 'hunter_shoot',
                    'timestamp': log.get('timestamp'),
                    'actor': log.get('shooter_id'),
                    'target': log.get('target_id'),
                    'impact': 'high'
                })
            
            elif log.get('event_type') == 'vote' and log.get('target_id'):
                critical.append({
                    'type': 'vote',
                    'timestamp': log.get('timestamp'),
                    'actor': log.get('voter_id'),
                    'target': log.get('target_id'),
                    'impact': 'medium'
                })
        
        return critical
    
    def _evaluate_strategies(self, logs: List[Dict]) -> Dict[str, Dict]:
        strategies: Dict[str, Dict] = {}
        
        role_strategies = {
            'werewolf': ['kill_seer_first', 'kill_witch_first', 'stealth_mode', 'aggressive_play'],
            'seer': ['check_random', 'check_suspicious', 'claim_early', 'claim_late'],
            'witch': ['save_seer', 'save_self', 'aggressive_poison', 'conservative_poison'],
            'guard': ['protect_seer', 'protect_witch', 'random_protection', 'protect_self']
        }
        
        for role, strat_list in role_strategies.items():
            strategies[role] = {
                'strategies_used': [],
                'effectiveness': {}
            }
        
        for log in logs:
            if log.get('event_type') == 'agent_decision':
                role = log.get('role')
                decision = log.get('decision')
                reasoning = log.get('reasoning', '')
                
                if role == 'werewolf' and decision == 'kill':
                    if 'seer' in reasoning.lower():
                        strategies['werewolf']['strategies_used'].append('kill_seer_first')
                    elif 'witch' in reasoning.lower():
                        strategies['werewolf']['strategies_used'].append('kill_witch_first')
                
                elif role == 'seer' and decision == 'check':
                    if 'random' in reasoning.lower():
                        strategies['seer']['strategies_used'].append('check_random')
                    elif 'suspicious' in reasoning.lower():
                        strategies['seer']['strategies_used'].append('check_suspicious')
                
                elif role == 'witch':
                    if decision == 'heal':
                        if 'seer' in reasoning.lower():
                            strategies['witch']['strategies_used'].append('save_seer')
                        elif 'self' in reasoning.lower():
                            strategies['witch']['strategies_used'].append('save_self')
                    elif decision == 'poison':
                        if 'aggressive' in reasoning.lower():
                            strategies['witch']['strategies_used'].append('aggressive_poison')
                        else:
                            strategies['witch']['strategies_used'].append('conservative_poison')
        
        return strategies
    
    def _generate_learnings(self, analysis: Dict) -> List[Dict]:
        learnings = []
        winner = analysis.get('winner')
        player_perf = analysis.get('player_performance', {})
        critical_moments = analysis.get('critical_moments', [])
        
        if winner == 'werewolf':
            learnings.append({
                'topic': 'wolf_strategy',
                'learning': '狼人策略成功，可能是因为有效的伪装或优先击杀关键角色',
                'recommendation': '好人阵营需要加强对狼人伪装的识别能力'
            })
        else:
            learnings.append({
                'topic': 'good_strategy',
                'learning': '好人阵营获胜，可能是因为预言家及时报查验或女巫正确使用解药',
                'recommendation': '狼人阵营需要改进击杀优先级或伪装策略'
            })
        
        for player_id, perf in player_perf.items():
            if perf.get('impact_score', 0) > 8.0:
                learnings.append({
                    'topic': 'star_player',
                    'learning': f'玩家{player_id}表现出色，角色是{perf.get("role")}',
                    'recommendation': f'分析{player_id}的策略，作为该角色的示范'
                })
            elif perf.get('impact_score', 0) < 2.0:
                learnings.append({
                    'topic': 'weak_performance',
                    'learning': f'玩家{player_id}表现较差，角色是{perf.get("role")}',
                    'recommendation': f'{perf.get("role")}角色的策略需要改进'
                })
        
        if len(critical_moments) > 5:
            learnings.append({
                'topic': 'game_complexity',
                'learning': '本局游戏有多个关键时刻，策略变化多',
                'recommendation': 'Agent需要更好地应对复杂局势'
            })
        
        return learnings
    
    def compare_games(self, game_ids: List[str]) -> Dict[str, Any]:
        analyses = [self.analyze_game(gid) for gid in game_ids]
        
        comparison = {
            'total_games': len(analyses),
            'wolf_wins': sum(1 for a in analyses if a.get('winner') == 'werewolf'),
            'good_wins': sum(1 for a in analyses if a.get('winner') == 'good'),
            'average_duration': sum(a.get('duration', 0) for a in analyses) / len(analyses),
            'average_rounds': sum(a.get('rounds', 0) for a in analyses) / len(analyses),
            'top_performers': [],
            'common_strategies': {},
            'overall_learnings': []
        }
        
        all_performers = []
        for analysis in analyses:
            for player_id, perf in analysis.get('player_performance', {}).items():
                all_performers.append({
                    'player_id': player_id,
                    'role': perf.get('role'),
                    'impact_score': perf.get('impact_score', 0),
                    'game_id': analysis.get('game_id')
                })
        
        all_performers.sort(key=lambda x: x['impact_score'], reverse=True)
        comparison['top_performers'] = all_performers[:5]
        
        return comparison
