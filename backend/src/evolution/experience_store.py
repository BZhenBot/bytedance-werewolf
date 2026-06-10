from typing import Dict, Any, Optional, List, Tuple
import json
import os


class ExperienceStore:
    def __init__(self, storage_dir: str = "experience_data"):
        self.storage_dir = storage_dir
        self.experience_db: Dict[str, Dict] = {}
        self.game_records: Dict[str, Dict] = {}
        self.strategy_stats: Dict[str, Dict] = {}
        
        os.makedirs(storage_dir, exist_ok=True)
        self._load_from_disk()
    
    def _load_from_disk(self) -> None:
        exp_file = os.path.join(self.storage_dir, "experience.json")
        game_file = os.path.join(self.storage_dir, "games.json")
        stats_file = os.path.join(self.storage_dir, "stats.json")
        
        if os.path.exists(exp_file):
            with open(exp_file, 'r') as f:
                self.experience_db = json.load(f)
        
        if os.path.exists(game_file):
            with open(game_file, 'r') as f:
                self.game_records = json.load(f)
        
        if os.path.exists(stats_file):
            with open(stats_file, 'r') as f:
                self.strategy_stats = json.load(f)
    
    def _save_to_disk(self) -> None:
        exp_file = os.path.join(self.storage_dir, "experience.json")
        game_file = os.path.join(self.storage_dir, "games.json")
        stats_file = os.path.join(self.storage_dir, "stats.json")
        
        with open(exp_file, 'w') as f:
            json.dump(self.experience_db, f, indent=2)
        
        with open(game_file, 'w') as f:
            json.dump(self.game_records, f, indent=2)
        
        with open(stats_file, 'w') as f:
            json.dump(self.strategy_stats, f, indent=2)
    
    def record_game(self, game_id: str, winner: str, game_data: Dict[str, Any]) -> None:
        self.game_records[game_id] = {
            'winner': winner,
            'timestamp': game_data.get('timestamp', ''),
            'duration': game_data.get('duration', 0),
            'rounds': game_data.get('rounds', 0),
            'player_performance': game_data.get('player_performance', {}),
            'critical_moments': game_data.get('critical_moments', []),
            'strategy_effectiveness': game_data.get('strategy_effectiveness', {})
        }
        self._update_strategy_stats(game_data)
        self._save_to_disk()
    
    def _update_strategy_stats(self, game_data: Dict) -> None:
        strategy_eff = game_data.get('strategy_effectiveness', {})
        winner = game_data.get('winner')
        
        for role, strategies in strategy_eff.items():
            if role not in self.strategy_stats:
                self.strategy_stats[role] = {
                    'total_games': 0,
                    'wins': 0,
                    'strategy_usage': {},
                    'success_rates': {}
                }
            
            self.strategy_stats[role]['total_games'] += 1
            if (role == 'werewolf' and winner == 'werewolf') or (role != 'werewolf' and winner == 'good'):
                self.strategy_stats[role]['wins'] += 1
            
            for strat in strategies.get('strategies_used', []):
                if strat not in self.strategy_stats[role]['strategy_usage']:
                    self.strategy_stats[role]['strategy_usage'][strat] = 0
                self.strategy_stats[role]['strategy_usage'][strat] += 1
                
                if strat not in self.strategy_stats[role]['success_rates']:
                    self.strategy_stats[role]['success_rates'][strat] = {'success': 0, 'total': 0}
                self.strategy_stats[role]['success_rates'][strat]['total'] += 1
                if winner == ('werewolf' if role == 'werewolf' else 'good'):
                    self.strategy_stats[role]['success_rates'][strat]['success'] += 1
    
    def update_player_experience(self, player_id: str, role: str, points: int, game_result: str) -> None:
        if player_id not in self.experience_db:
            self.experience_db[player_id] = {
                'total_experience': 0,
                'role_experience': {},
                'game_history': [],
                'win_count': 0,
                'total_games': 0
            }
        
        self.experience_db[player_id]['total_experience'] += points
        
        if role not in self.experience_db[player_id]['role_experience']:
            self.experience_db[player_id]['role_experience'][role] = 0
        self.experience_db[player_id]['role_experience'][role] += points
        
        self.experience_db[player_id]['total_games'] += 1
        if (role == 'werewolf' and game_result == 'werewolf') or (role != 'werewolf' and game_result == 'good'):
            self.experience_db[player_id]['win_count'] += 1
        
        self._save_to_disk()
    
    def get_player_stats(self, player_id: str) -> Optional[Dict]:
        return self.experience_db.get(player_id)
    
    def get_top_performers(self, role: Optional[str] = None, limit: int = 10) -> List[Tuple[str, Dict]]:
        players = []
        
        for player_id, stats in self.experience_db.items():
            if role is not None:
                if role not in stats.get('role_experience', {}):
                    continue
            
            win_rate = stats.get('win_count', 0) / stats.get('total_games', 1)
            players.append({
                'player_id': player_id,
                'total_experience': stats.get('total_experience', 0),
                'win_rate': win_rate,
                'total_games': stats.get('total_games', 0)
            })
        
        players.sort(key=lambda x: x['total_experience'], reverse=True)
        return players[:limit]
    
    def get_strategy_stats(self, role: str) -> Optional[Dict]:
        return self.strategy_stats.get(role)
    
    def get_best_strategy(self, role: str) -> Optional[str]:
        stats = self.strategy_stats.get(role)
        if not stats:
            return None
        
        best_strategy = None
        best_rate = 0
        
        for strat, rates in stats.get('success_rates', {}).items():
            rate = rates.get('success', 0) / rates.get('total', 1)
            if rate > best_rate:
                best_rate = rate
                best_strategy = strat
        
        return best_strategy
    
    def get_global_stats(self) -> Dict[str, Any]:
        total_games = len(self.game_records)
        wolf_wins = sum(1 for record in self.game_records.values() if record.get('winner') == 'werewolf')
        good_wins = total_games - wolf_wins
        
        return {
            'total_games': total_games,
            'wolf_wins': wolf_wins,
            'good_wins': good_wins,
            'wolf_win_rate': wolf_wins / total_games if total_games > 0 else 0,
            'avg_duration': sum(r.get('duration', 0) for r in self.game_records.values()) / total_games if total_games > 0 else 0,
            'avg_rounds': sum(r.get('rounds', 0) for r in self.game_records.values()) / total_games if total_games > 0 else 0,
            'total_players': len(self.experience_db)
        }
    
    def reset(self) -> None:
        self.experience_db = {}
        self.game_records = {}
        self.strategy_stats = {}
        self._save_to_disk()
