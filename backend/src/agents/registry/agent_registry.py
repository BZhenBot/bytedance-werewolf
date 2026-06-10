import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class AgentDefinition:
    agent_id: str
    name: str
    avatar: str = "🤖"
    persona: str = ""
    description: str = ""
    speech_style: str = "analytical"
    strategy_tags: list[str] = field(default_factory=list)
    default_profile: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentDefinition":
        return cls(
            agent_id=data["agent_id"],
            name=data.get("name") or data["agent_id"],
            avatar=data.get("avatar", "🤖"),
            persona=data.get("persona", ""),
            description=data.get("description", ""),
            speech_style=data.get("speech_style", "analytical"),
            strategy_tags=list(data.get("strategy_tags", [])),
            default_profile=dict(data.get("default_profile", {})),
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "avatar": self.avatar,
            "persona": self.persona,
            "description": self.description,
            "speech_style": self.speech_style,
            "strategy_tags": self.strategy_tags,
            "default_profile": self.default_profile,
            "enabled": self.enabled,
        }


class AgentRegistry:
    def __init__(self, registry_path: Optional[str] = None):
        self.registry_path = Path(registry_path) if registry_path else Path(__file__).with_name("default_agents.json")
        self._agents = self._load_agents()

    def _load_agents(self) -> dict[str, AgentDefinition]:
        with self.registry_path.open("r", encoding="utf-8") as file:
            rows = json.load(file)
        return {agent.agent_id: agent for agent in (AgentDefinition.from_dict(row) for row in rows)}

    def list_agents(self, enabled_only: bool = True) -> list[dict[str, Any]]:
        agents = self._agents.values()
        if enabled_only:
            agents = [agent for agent in agents if agent.enabled]
        return [agent.to_dict() for agent in agents]

    def get_agent(self, agent_id: str) -> Optional[dict[str, Any]]:
        agent = self._agents.get(agent_id)
        if not agent or not agent.enabled:
            return None
        return agent.to_dict()

    def validate_selection(
        self,
        agent_ids: Optional[list[str]],
        player_count: int,
        allow_duplicates: bool = False,
    ) -> tuple[list[str], list[str]]:
        enabled_ids = [agent.agent_id for agent in self._agents.values() if agent.enabled]
        selected = list(agent_ids or [])
        warnings: list[str] = []

        if len(selected) > player_count:
            raise ValueError(f"agent_ids 数量({len(selected)})不能超过 player_count({player_count})")
        missing = [agent_id for agent_id in selected if agent_id not in enabled_ids]
        if missing:
            raise ValueError(f"agent_id 不存在或未启用: {', '.join(missing)}")
        if not allow_duplicates and len(selected) != len(set(selected)):
            raise ValueError("agent_ids 默认不允许重复")

        available = [agent_id for agent_id in enabled_ids if allow_duplicates or agent_id not in selected]
        if len(selected) < player_count:
            fill_count = player_count - len(selected)
            if allow_duplicates:
                filler = [available[index % len(available)] for index in range(fill_count)]
            else:
                filler = available[:fill_count]
            selected.extend(filler)
            warnings.append(f"agent_ids 数量不足，已自动补齐 {fill_count} 个 Agent")

        if len(selected) != player_count:
            raise ValueError(f"可用 Agent 数量不足，无法分配 {player_count} 个座位")
        return selected, warnings

    def random_selection(self, player_count: int, allow_duplicates: bool = False) -> list[str]:
        enabled_ids = [agent.agent_id for agent in self._agents.values() if agent.enabled]
        if len(enabled_ids) < player_count and not allow_duplicates:
            raise ValueError(f"可用 Agent 数量不足，至少需要 {player_count} 个，当前仅 {len(enabled_ids)} 个")
        if allow_duplicates:
            return [random.choice(enabled_ids) for _ in range(player_count)]
        return random.sample(enabled_ids, player_count)


_REGISTRY: Optional[AgentRegistry] = None


def get_agent_registry() -> AgentRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = AgentRegistry()
    return _REGISTRY
