"""
游戏引擎模块 - 核心游戏逻辑
"""

from .role_manager import Role, Team, Player, RoleManager
from .phase_manager import PhaseManager, GamePhase, NightPhase
from .models import Observation, Action, ActionType, LLMIOEntry
# GameEngine导入放在需要用的时候直接导入，避免循环导入
# from .game_engine import GameEngine

__all__ = [
    "Role",
    "Team", 
    "Player",
    "RoleManager",
    "PhaseManager",
    "GamePhase",
    "NightPhase",
    # "GameEngine",
    "Observation",
    "Action",
    "ActionType",
    "LLMIOEntry",
]
