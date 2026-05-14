"""记忆系统数据模型"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class RoleStats:
    """单个角色下的行为统计"""
    games: int = 0
    wins: int = 0
    survived_rounds_total: int = 0
    votes_correct: int = 0
    votes_incorrect: int = 0

    @property
    def win_rate(self) -> float:
        if self.games == 0:
            return 0.0
        return round(self.wins / self.games, 4)

    @property
    def avg_survived_rounds(self) -> float:
        if self.games == 0:
            return 0.0
        return round(self.survived_rounds_total / self.games, 2)

    @property
    def vote_accuracy(self) -> float:
        total = self.votes_correct + self.votes_incorrect
        if total == 0:
            return 0.0
        return round(self.votes_correct / total, 4)

    def to_dict(self) -> dict:
        return {
            "games": self.games,
            "wins": self.wins,
            "win_rate": self.win_rate,
            "survived_rounds_total": self.survived_rounds_total,
            "avg_survived_rounds": self.avg_survived_rounds,
            "votes_correct": self.votes_correct,
            "votes_incorrect": self.votes_incorrect,
            "vote_accuracy": self.vote_accuracy,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "RoleStats":
        s = cls()
        s.games = d.get("games", 0)
        s.wins = d.get("wins", 0)
        s.survived_rounds_total = d.get("survived_rounds_total", 0)
        s.votes_correct = d.get("votes_correct", 0)
        s.votes_incorrect = d.get("votes_incorrect", 0)
        return s


@dataclass
class GameSummary:
    """单局摘要，附属于 PlayerProfile"""
    game_id: str
    role: str
    won: bool
    survived_rounds: int
    eliminated_by: str  # "survived" | "vote" | "kill" | "poison"

    def to_dict(self) -> dict:
        return {
            "game_id": self.game_id,
            "role": self.role,
            "won": self.won,
            "survived_rounds": self.survived_rounds,
            "eliminated_by": self.eliminated_by,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "GameSummary":
        return cls(
            game_id=d["game_id"],
            role=d["role"],
            won=d["won"],
            survived_rounds=d["survived_rounds"],
            eliminated_by=d["eliminated_by"],
        )


@dataclass
class PlayerProfile:
    """玩家长周期画像"""
    agent_id: str
    total_games: int = 0
    games_won: int = 0
    as_werewolf: RoleStats = field(default_factory=RoleStats)
    as_seer: RoleStats = field(default_factory=RoleStats)
    as_witch: RoleStats = field(default_factory=RoleStats)
    as_villager: RoleStats = field(default_factory=RoleStats)
    as_good: RoleStats = field(default_factory=RoleStats)
    recent_games: list[GameSummary] = field(default_factory=list)
    behavioral_patterns: list[str] = field(default_factory=list)

    @property
    def overall_win_rate(self) -> float:
        if self.total_games == 0:
            return 0.0
        return round(self.games_won / self.total_games, 4)

    def get_role_stats(self, role: str) -> RoleStats:
        role_map = {
            "werewolf": self.as_werewolf,
            "seer": self.as_seer,
            "witch": self.as_witch,
            "villager": self.as_villager,
        }
        return role_map.get(role, RoleStats())

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "total_games": self.total_games,
            "games_won": self.games_won,
            "overall_win_rate": self.overall_win_rate,
            "as_werewolf": self.as_werewolf.to_dict(),
            "as_seer": self.as_seer.to_dict(),
            "as_witch": self.as_witch.to_dict(),
            "as_villager": self.as_villager.to_dict(),
            "as_good": self.as_good.to_dict(),
            "recent_games": [g.to_dict() for g in self.recent_games],
            "behavioral_patterns": self.behavioral_patterns,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PlayerProfile":
        p = cls(agent_id=d["agent_id"])
        p.total_games = d.get("total_games", 0)
        p.games_won = d.get("games_won", 0)
        p.as_werewolf = RoleStats.from_dict(d.get("as_werewolf", {}))
        p.as_seer = RoleStats.from_dict(d.get("as_seer", {}))
        p.as_witch = RoleStats.from_dict(d.get("as_witch", {}))
        p.as_villager = RoleStats.from_dict(d.get("as_villager", {}))
        p.as_good = RoleStats.from_dict(d.get("as_good", {}))
        p.recent_games = [GameSummary.from_dict(g) for g in d.get("recent_games", [])]
        p.behavioral_patterns = d.get("behavioral_patterns", [])
        return p


@dataclass
class PatternEntry:
    """可复用的行为模式记忆"""
    pattern: str
    category: str  # "voting" | "killing" | "speech" | "strategy"
    evidence_games: list[str] = field(default_factory=list)
    confidence: float = 1.0

    def to_dict(self) -> dict:
        return {
            "pattern": self.pattern,
            "category": self.category,
            "evidence_games": self.evidence_games,
            "confidence": self.confidence,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PatternEntry":
        return cls(
            pattern=d["pattern"],
            category=d["category"],
            evidence_games=d.get("evidence_games", []),
            confidence=d.get("confidence", 1.0),
        )


@dataclass
class SelfReflection:
    """Agent 单局自我反思"""
    agent_id: str
    game_id: str
    role: str
    won: bool
    reflection: str
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "game_id": self.game_id,
            "role": self.role,
            "won": self.won,
            "reflection": self.reflection,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SelfReflection":
        return cls(
            agent_id=d["agent_id"],
            game_id=d["game_id"],
            role=d["role"],
            won=d["won"],
            reflection=d["reflection"],
            timestamp=d.get("timestamp", ""),
        )
