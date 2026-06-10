"""AgentIdentity — 管理跨局稳定的 agent_id 与本局 player_id/role 的映射

核心概念：
- agent_id: 跨局稳定身份，如 agent_alpha_001
- player_id: 本局座位，如 player_6
- role: 本局角色，如 hunter

同一个 agent_id 在不同 game_id 中可坐不同 player_id，拿到不同 role。
"""

import json
import os
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class AgentIdentity:
    """跨局稳定的 Agent 身份"""
    agent_id: str
    display_name: Optional[str] = None
    generation: int = 1
    created_at: str = ""
    profile_version: str = "1.0"
    memory_version: str = "1.0"

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "display_name": self.display_name,
            "generation": self.generation,
            "created_at": self.created_at,
            "profile_version": self.profile_version,
            "memory_version": self.memory_version,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AgentIdentity":
        return cls(
            agent_id=data.get("agent_id", ""),
            display_name=data.get("display_name"),
            generation=data.get("generation", 1),
            created_at=data.get("created_at", ""),
            profile_version=data.get("profile_version", "1.0"),
            memory_version=data.get("memory_version", "1.0"),
        )


@dataclass
class GameSeatAssignment:
    """单局的座位分配：player_id → agent_id"""
    game_id: str
    seat_map: dict[str, str] = field(default_factory=dict)  # player_id → agent_id

    def get_agent_id(self, player_id: str) -> Optional[str]:
        return self.seat_map.get(player_id)

    def to_dict(self) -> dict:
        return {
            "game_id": self.game_id,
            "seat_map": self.seat_map,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GameSeatAssignment":
        return cls(
            game_id=data.get("game_id", ""),
            seat_map=data.get("seat_map", {}),
        )


class AgentIdentityManager:
    """管理 agent_id 的注册、分配和持久化"""

    def __init__(self, registry_path: str = "data/agent_registry.json"):
        self.registry_path = registry_path
        self.agents: dict[str, AgentIdentity] = {}
        self._load_registry()

    def register_agent(self, agent_id: str, display_name: str = None) -> AgentIdentity:
        """注册新 agent 或返回已存在的"""
        if agent_id in self.agents:
            return self.agents[agent_id]

        from datetime import datetime
        identity = AgentIdentity(
            agent_id=agent_id,
            display_name=display_name,
            created_at=datetime.now().isoformat(),
        )
        self.agents[agent_id] = identity
        self._save_registry()
        return identity

    def get_identity(self, agent_id: str) -> Optional[AgentIdentity]:
        return self.agents.get(agent_id)

    def create_seat_assignment(
        self, game_id: str, player_ids: list[str],
        agent_pool: list[str] = None
    ) -> GameSeatAssignment:
        """为一局游戏分配座位

        若未提供 agent_pool，则为每个 player_id 生成 agent_<game_id>_<player_id>
        若提供 agent_pool，则轮转分配
        """
        if agent_pool and len(agent_pool) >= len(player_ids):
            agents = agent_pool[:len(player_ids)]
        else:
            agents = [f"agent_{game_id}_{pid}" for pid in player_ids]
            for a in agents:
                self.register_agent(a)

        seat_map = dict(zip(player_ids, agents))
        return GameSeatAssignment(game_id=game_id, seat_map=seat_map)

    def resolve_agent_id(self, assignment: GameSeatAssignment, player_id: str) -> str:
        """从座位分配中解析 agent_id"""
        return assignment.get_agent_id(player_id) or f"unknown_{player_id}"

    def _load_registry(self):
        if os.path.exists(self.registry_path):
            try:
                with open(self.registry_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for item in data.get("agents", []):
                    identity = AgentIdentity.from_dict(item)
                    self.agents[identity.agent_id] = identity
            except (json.JSONDecodeError, KeyError):
                pass

    def _save_registry(self):
        os.makedirs(os.path.dirname(self.registry_path) or ".", exist_ok=True)
        data = {"agents": [a.to_dict() for a in self.agents.values()]}
        with open(self.registry_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def list_agents(self) -> list[AgentIdentity]:
        return list(self.agents.values())


# 全局默认 agent pool（12 个预定义 agent，供多局复用）
DEFAULT_AGENT_POOL = [
    "agent_alpha_001", "agent_beta_002", "agent_gamma_003",
    "agent_delta_004", "agent_epsilon_005", "agent_zeta_006",
    "agent_eta_007", "agent_theta_008", "agent_iota_009",
    "agent_kappa_010", "agent_lambda_011", "agent_mu_012",
]
