from typing import Dict, List, Any, Optional
from .experience_store import ExperienceStore
import json
import os
from datetime import datetime, timezone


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


def _batch_win(role: Optional[str], winner: Optional[str]) -> bool:
    if not role or not winner:
        return False
    if winner == "werewolf":
        return role == "werewolf"
    if winner == "good":
        return role != "werewolf"
    return False


def build_batch_leaderboard(
    game_summaries: List[Dict[str, Any]],
    game_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    基于批量对局结果生成 leaderboard 快照，仅统计传入的 game_summaries（可按 game_ids 过滤）。
    """
    allowed_ids = set(game_ids or [])
    filtered = [
        summary for summary in game_summaries
        if summary.get("game_id") and (not allowed_ids or summary.get("game_id") in allowed_ids)
    ]

    agent_stats: Dict[str, Dict[str, Any]] = {}
    batch_game_ids = [summary.get("game_id") for summary in filtered if summary.get("game_id")]

    for summary in filtered:
        winner = summary.get("winner")
        assignments = summary.get("agent_assignments") or {}
        role_assignments = summary.get("role_assignments") or {}

        for player_id, agent_id in assignments.items():
            if not agent_id:
                continue
            role = role_assignments.get(player_id)
            agent_item = agent_stats.setdefault(
                agent_id,
                {
                    "agent_id": agent_id,
                    "games_played": 0,
                    "wins": 0,
                    "win_rate": 0.0,
                    "role_stats": {},
                },
            )
            agent_item["games_played"] += 1
            if _batch_win(role, winner):
                agent_item["wins"] += 1

            if role:
                role_item = agent_item["role_stats"].setdefault(
                    role,
                    {"games_played": 0, "wins": 0, "win_rate": 0.0},
                )
                role_item["games_played"] += 1
                if _batch_win(role, winner):
                    role_item["wins"] += 1

    agents = []
    for item in agent_stats.values():
        games_played = item["games_played"]
        wins = item["wins"]
        item["win_rate"] = round(wins / games_played, 4) if games_played else 0.0
        for role_name, role_item in item["role_stats"].items():
            role_games = role_item["games_played"]
            role_wins = role_item["wins"]
            role_item["win_rate"] = round(role_wins / role_games, 4) if role_games else 0.0
            item["role_stats"][role_name] = role_item
        agents.append(item)

    agents.sort(key=lambda x: (-x["win_rate"], -x["wins"], -x["games_played"], x["agent_id"]))
    timestamp = datetime.now(timezone.utc).isoformat()
    return {
        "generated_at": timestamp,
        "scope": "batch",
        "game_count": len(batch_game_ids),
        "game_ids": batch_game_ids,
        "agents": agents,
        "top_agents": agents[:10],
    }


def export_batch_leaderboard(
    game_summaries: List[Dict[str, Any]],
    output_path: str,
    game_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    data = build_batch_leaderboard(game_summaries=game_summaries, game_ids=game_ids)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return data
