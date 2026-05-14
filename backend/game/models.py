"""狼人杀游戏核心数据模型"""

from enum import Enum
from dataclasses import dataclass, field, asdict
from typing import Optional
import random


class Role(str, Enum):
    WEREWOLF = "werewolf"
    SEER = "seer"
    WITCH = "witch"
    VILLAGER = "villager"


class Faction(str, Enum):
    GOOD = "good"
    WOLF = "wolf"


class GamePhase(str, Enum):
    SETUP = "setup"
    NIGHT_WOLF = "night_wolf"
    NIGHT_SEER = "night_seer"
    NIGHT_WITCH = "night_witch"
    DAY_SPEECH = "day_speech"
    DAY_VOTE = "day_vote"
    GAME_OVER = "game_over"


ROLE_FACTION = {
    Role.WEREWOLF: Faction.WOLF,
    Role.SEER: Faction.GOOD,
    Role.WITCH: Faction.GOOD,
    Role.VILLAGER: Faction.GOOD,
}

STANDARD_6P_ROLES = [
    Role.WEREWOLF,
    Role.WEREWOLF,
    Role.SEER,
    Role.WITCH,
    Role.VILLAGER,
    Role.VILLAGER,
]

PLAYER_IDS = ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]


@dataclass
class PlayerState:
    player_id: str
    role: Role
    alive: bool = True
    antidote_available: bool = False
    poison_available: bool = False

    @property
    def faction(self) -> Faction:
        return ROLE_FACTION[self.role]


@dataclass
class GameEvent:
    event_type: str
    round: int
    phase: str
    data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type,
            "round": self.round,
            "phase": self.phase,
            "data": self.data,
        }


@dataclass
class GameState:
    game_id: str
    players: dict[str, PlayerState] = field(default_factory=dict)
    phase: GamePhase = GamePhase.SETUP
    round: int = 0
    events: list[GameEvent] = field(default_factory=list)
    winner: Optional[str] = None
    night_kill_target: Optional[str] = None
    antidote_saved: Optional[str] = None
    poison_target: Optional[str] = None
    seer_check: Optional[dict] = None
    votes: dict[str, str] = field(default_factory=dict)
    speech_order: list[str] = field(default_factory=list)
    current_speaker_index: int = 0
    vote_history: list[dict] = field(default_factory=list)
    eliminated_players: list[dict] = field(default_factory=list)

    def get_alive_players(self) -> list[PlayerState]:
        return [p for p in self.players.values() if p.alive]

    def get_alive_player_ids(self) -> list[str]:
        return [p.player_id for p in self.players.values() if p.alive]

    def get_alive_wolves(self) -> list[PlayerState]:
        return [p for p in self.players.values() if p.alive and p.role == Role.WEREWOLF]

    def get_alive_good(self) -> list[PlayerState]:
        return [p for p in self.players.values() if p.alive and p.faction == Faction.GOOD]

    def add_event(self, event_type: str, data: dict = None) -> GameEvent:
        event = GameEvent(
            event_type=event_type,
            round=self.round,
            phase=self.phase.value if isinstance(self.phase, GamePhase) else self.phase,
            data=data or {},
        )
        self.events.append(event)
        return event

    def to_dict(self) -> dict:
        return {
            "game_id": self.game_id,
            "phase": self.phase.value if isinstance(self.phase, GamePhase) else self.phase,
            "round": self.round,
            "players": {
                pid: {
                    "player_id": p.player_id,
                    "role": p.role.value,
                    "alive": p.alive,
                    "antidote_available": p.antidote_available,
                    "poison_available": p.poison_available,
                }
                for pid, p in self.players.items()
            },
            "events": [e.to_dict() for e in self.events],
            "winner": self.winner,
            "vote_history": self.vote_history,
            "eliminated_players": self.eliminated_players,
        }


def assign_roles(player_ids: list[str] = None, seed: int = None) -> dict[str, Role]:
    """随机分配角色，返回 {player_id: Role} 映射"""
    if player_ids is None:
        player_ids = list(PLAYER_IDS)
    if seed is not None:
        rng = random.Random(seed)
    else:
        rng = random.Random()
    roles = list(STANDARD_6P_ROLES)
    rng.shuffle(roles)
    return dict(zip(player_ids, roles))
