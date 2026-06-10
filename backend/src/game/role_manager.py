from enum import Enum
from typing import List, Dict, Optional
import random


class Role(Enum):
    WEREWOLF = "werewolf"
    SEER = "seer"
    WITCH = "witch"
    HUNTER = "hunter"
    GUARD = "guard"
    VILLAGER = "villager"


class Team(Enum):
    WEREWOLF = "werewolf"
    GOOD = "good"


class Player:
    def __init__(self, player_id: str, role: Role, player_type: str = "ai"):
        self.player_id = player_id
        self.role = role
        self.player_type = player_type
        self.alive = True
        self.voted_out = False
        self.killed_at_night = False
        self.healed = False
        self.poisoned = False
        self.death_cause: Optional[str] = None
        self.agent_id: Optional[str] = None
        self.display_name: Optional[str] = None
        self.persona: Optional[str] = None
    
    def get_team(self) -> Team:
        if self.role == Role.WEREWOLF:
            return Team.WEREWOLF
        return Team.GOOD


class RoleManager:
    @staticmethod
    def get_default_role_distribution(player_count: int = 12) -> List[Role]:
        if player_count == 12:
            return [
                Role.WEREWOLF, Role.WEREWOLF, Role.WEREWOLF, Role.WEREWOLF,
                Role.SEER, Role.WITCH, Role.HUNTER, Role.GUARD,
                Role.VILLAGER, Role.VILLAGER, Role.VILLAGER, Role.VILLAGER
            ]
        elif player_count == 9:
            return [
                Role.WEREWOLF, Role.WEREWOLF, Role.WEREWOLF,
                Role.SEER, Role.WITCH, Role.HUNTER,
                Role.VILLAGER, Role.VILLAGER, Role.VILLAGER
            ]
        else:
            raise ValueError(f"Unsupported player count: {player_count}")
    
    @staticmethod
    def assign_roles(player_ids: List[str]) -> Dict[str, Role]:
        roles = RoleManager.get_default_role_distribution(len(player_ids))
        random.shuffle(roles)
        return dict(zip(player_ids, roles))
    
    @staticmethod
    def get_role_description(role: Role) -> str:
        descriptions = {
            Role.WEREWOLF: "狼人 - 每晚刀杀一名玩家",
            Role.SEER: "预言家 - 每晚查验一名玩家身份",
            Role.WITCH: "女巫 - 拥有解药和毒药各一瓶",
            Role.HUNTER: "猎人 - 被投票出局时可开枪带走一人",
            Role.GUARD: "守卫 - 每晚守护一名玩家",
            Role.VILLAGER: "平民 - 无特殊能力"
        }
        return descriptions.get(role, "未知角色")
    
    @staticmethod
    def get_team_members(players: List[Player], team: Team) -> List[Player]:
        return [p for p in players if p.alive and p.get_team() == team]
