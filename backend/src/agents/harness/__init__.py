"""Agent Harness — 可观测、可自查、可复盘、可迭代的Agent运行时系统

核心组件：
- AgentHarness: 主入口，统一所有Agent行动
- ObservationBuilder: 信息隔离，构造AgentObservation
- MemoryState + MemoryUpdater: 结构化记忆管理
- ReasoningPipeline: 分步推理（Observe→Analyze→Plan→Act）
- RolePolicy: 角色策略
- ActionValidator: 本地硬校验
- ReflectionEngine: 决策轨迹记录
- ReviewEngine: 赛后复盘
- PatchSuggester: 自进化建议
"""

from .schemas import (
    AgentObservation, PublicState, PrivateState,
    MemoryState, Evidence,
    Analysis, ActionPlan, ValidationResult,
    DecisionTrace, QualityMetrics, PlayerReview, AgentReview,
    PatchSuggestion, PatchType,
)
from .observation_builder import ObservationBuilder
from .action_validator import ActionValidator
from .memory_state import MemoryStore
from .memory_updater import MemoryUpdater
from .reasoning_pipeline import ReasoningPipeline
from .role_policy import (
    BaseRolePolicy, WerewolfPolicy, SeerPolicy, WitchPolicy,
    GuardPolicy, HunterPolicy, VillagerPolicy, RolePolicyFactory,
)
from .reflection_engine import ReflectionEngine
from .review_engine import ReviewEngine
from .patch_suggester import PatchSuggester
from .agent_harness import AgentHarness

__all__ = [
    "AgentHarness",
    "ObservationBuilder",
    "MemoryStore", "MemoryState", "MemoryUpdater", "Evidence",
    "ReasoningPipeline",
    "BaseRolePolicy", "WerewolfPolicy", "SeerPolicy", "WitchPolicy",
    "GuardPolicy", "HunterPolicy", "VillagerPolicy", "RolePolicyFactory",
    "ActionValidator",
    "ReflectionEngine",
    "ReviewEngine",
    "PatchSuggester",
    "AgentObservation", "PublicState", "PrivateState",
    "Analysis", "ActionPlan", "ValidationResult",
    "DecisionTrace", "QualityMetrics", "PlayerReview", "AgentReview",
    "PatchSuggestion", "PatchType",
]
