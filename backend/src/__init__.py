"""
狼人杀多智能体系统 - 后端模块
"""

__version__ = "1.0.0"
__author__ = "Werewolf Team"

# 暂时注释顶层导入，解决循环导入问题
# # Agent模块
# from .agents.base_agent import Agent
# from .agents.werewolf_agent import WerewolfAgent
# from .agents.seer_agent import SeerAgent
# from .agents.witch_agent import WitchAgent
# from .agents.hunter_agent import HunterAgent
# from .agents.guard_agent import GuardAgent
# from .agents.villager_agent import VillagerAgent

# # 游戏引擎模块
# from .game.game_engine import GameEngine
# from .game.phase_manager import PhaseManager
# from .game.role_manager import Role, RoleManager, Player, Team

# # 通信模块
# from .communication.message_bus import MessageBus
# from .communication.information_control import InformationControl

# # 日志模块
# from .logs.game_logger import GameLogger

# # API模块
# from .api.app import app

__all__ = [
    # 版本信息
    "__version__",
    "__author__",
    
    # # Agent
    # "Agent",
    # "WerewolfAgent",
    # "SeerAgent",
    # "WitchAgent",
    # "HunterAgent",
    # "GuardAgent",
    # "VillagerAgent",
    
    # # 游戏引擎
    # "GameEngine",
    # "PhaseManager",
    # "Role",
    # "RoleManager",
    # "Player",
    # "Team",
    
    # # 通信
    # "MessageBus",
    # "InformationControl",
    
    # # 日志
    # "GameLogger",
    
    # # API
    # "app",
]
