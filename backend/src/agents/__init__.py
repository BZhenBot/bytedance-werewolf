"""
Agent模块 - 包含所有角色Agent实现
"""

from .base_agent import Agent
from .werewolf_agent import WerewolfAgent
from .seer_agent import SeerAgent
from .witch_agent import WitchAgent
from .hunter_agent import HunterAgent
from .guard_agent import GuardAgent
from .villager_agent import VillagerAgent
from .llm_integration import (
    LLMClient,
    get_llm_response,
    generate_werewolf_decision,
    generate_seer_decision,
    generate_witch_decision,
    generate_guard_decision,
    generate_speech,
    generate_vote,
    generate_hunter_shoot,
    parse_json_response,
)
from .player_agent import PlayerAgent
from .prompt_builder import PromptBuilder
from .action_parser import ActionParser

__all__ = [
    "Agent",
    "WerewolfAgent",
    "SeerAgent",
    "WitchAgent",
    "HunterAgent",
    "GuardAgent",
    "VillagerAgent",
    "LLMClient",
    "get_llm_response",
    "generate_werewolf_decision",
    "generate_seer_decision",
    "generate_witch_decision",
    "generate_guard_decision",
    "generate_speech",
    "generate_vote",
    "generate_hunter_shoot",
    "parse_json_response",
    "PlayerAgent",
    "PromptBuilder",
    "ActionParser",
]
