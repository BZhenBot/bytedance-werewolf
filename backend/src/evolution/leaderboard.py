from typing import Dict, List, Any, Optional
from .experience_store import ExperienceStore
import json
import os


class LeaderboardEntry:
    def __init__(self, player_id: str, role: str, total_experience: int, win_count: int, total_games: int):
        self.player_id = player_id
        self.role = role
        self.total_experience = total_experience
        self.win_count = win_count
        self.total_games = total_games
        self.win_rate = win_count / max(total_games, 1)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'player_id': self.player_id,
            'role': self.role,
            'total_experience': self.total_experience,
            'win_count': self.win_count,
            'total_games': self.total_games,
            'win_rate': round(self.win_rate, 2)
        }


class RoleLeaderboard:
    def __init__(self, role: str):
        self.role = role
        self.entries: List[LeaderboardEntry] = []
    
    def add_entry(self, entry: LeaderboardEntry) -> None:
        if entry.role == self.role:
            self.entries.append(entry)
            self.entries.sort(key=lambda x: (-x.total_experience, -x.win_rate))
    
    def get_top_entries(self, limit: int = 10) -> List[LeaderboardEntry]:
        return self.entries[:limit]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'role': self.role,
            'entries': [entry.to_dict() for entry in self.get_top_entries()]
        }


class Leaderboard:
    def __init__(self, experience_store: ExperienceStore):
        self.experience_store = experience_store
        self.role_leaderboards: Dict[str, RoleLeaderboard] = {
            'werewolf': RoleLeaderboard('werewolf'),
            'seer': RoleLeaderboard('seer'),
            'witch': RoleLeaderboard('witch'),
            'hunter': RoleLeaderboard('hunter'),
            'guard': RoleLeaderboard('guard'),
            'villager': RoleLeaderboard('villager')
        }
        self.global_leaderboard: List[LeaderboardEntry] = []
        self.update_frequency = 300
        self.last_updated = 0
    
    def update(self) -> None:
        all_players = self.experience_store.experience_db
        
        self.global_leaderboard = []
        
        for role in self.role_leaderboards:
            self.role_leaderboards[role].entries = []
        
        for player_id, stats in all_players.items():
            role_experience = stats.get('role_experience', {})
            
            for role, exp in role_experience.items():
                if role in self.role_leaderboards:
                    entry = LeaderboardEntry(
                        player_id=player_id,
                        role=role,
                        total_experience=exp,
                        win_count=stats.get('win_count', 0),
                        total_games=stats.get('total_games', 0)
                    )
                    self.role_leaderboards[role].add_entry(entry)
                    self.global_leaderboard.append(entry)
        
        self.global_leaderboard.sort(key=lambda x: (-x.total_experience, -x.win_rate))
        self.last_updated = self._get_timestamp()
    
    def _get_timestamp(self) -> int:
        import time
        return int(time.time())
    
    def get_global_leaderboard(self, limit: int = 10) -> List[Dict[str, Any]]:
        return [entry.to_dict() for entry in self.global_leaderboard[:limit]]
    
    def get_role_leaderboard(self, role: str, limit: int = 10) -> Optional[Dict[str, Any]]:
        if role in self.role_leaderboards:
            self.role_leaderboards[role].entries.sort(key=lambda x: (-x.total_experience, -x.win_rate))
            return {
                'role': role,
                'entries': [entry.to_dict() for entry in self.role_leaderboards[role].entries[:limit]]
            }
        return None
    
    def get_all_role_leaderboards(self, limit: int = 5) -> Dict[str, Dict[str, Any]]:
        result = {}
        for role, lb in self.role_leaderboards.items():
            lb.entries.sort(key=lambda x: (-x.total_experience, -x.win_rate))
            result[role] = {
                'role': role,
                'entries': [entry.to_dict() for entry in lb.entries[:limit]]
            }
        return result
    
    def get_player_rank(self, player_id: str) -> Optional[int]:
        for i, entry in enumerate(self.global_leaderboard):
            if entry.player_id == player_id:
                return i + 1
        return None
    
    def get_player_stats(self, player_id: str) -> Optional[Dict[str, Any]]:
        if player_id in self.experience_store.experience_db:
            stats = self.experience_store.experience_db[player_id]
            return {
                'player_id': player_id,
                'total_experience': stats.get('total_experience', 0),
                'win_count': stats.get('win_count', 0),
                'total_games': stats.get('total_games', 0),
                'win_rate': stats.get('win_count', 0) / max(stats.get('total_games', 1), 1),
                'role_experience': stats.get('role_experience', {}),
                'rank': self.get_player_rank(player_id)
            }
        return None
    
    def get_tournament_summary(self) -> Dict[str, Any]:
        global_stats = self.experience_store.get_global_stats()
        return {
            'total_players': len(self.global_leaderboard),
            'total_games': global_stats.get('total_games', 0),
            'wolf_win_rate': global_stats.get('wolf_win_rate', 0),
            'good_win_rate': global_stats.get('good_win_rate', 0),
            'top_player': self.global_leaderboard[0].to_dict() if self.global_leaderboard else None,
            'active_roles': [role for role, lb in self.role_leaderboards.items() if lb.entries]
        }
    
    def export_leaderboard(self, output_path: str = 'leaderboard.json') -> None:
        data = {
            'global': self.get_global_leaderboard(),
            'roles': self.get_all_role_leaderboards(),
            'summary': self.get_tournament_summary(),
            'last_updated': self.last_updated
        }
        
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def reset(self) -> None:
        for role in self.role_leaderboards:
            self.role_leaderboards[role].entries = []
        self.global_leaderboard = []
        self.last_updated = 0