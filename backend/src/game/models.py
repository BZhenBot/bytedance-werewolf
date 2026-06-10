from typing import List, Dict, Optional, Any, Union
from pydantic import BaseModel, Field
from enum import Enum
from datetime import datetime

from .role_manager import Role, Team, Player


class GameState:
    def __init__(self, win_condition_mode: str = "wolf_parity"):
        self.players: Dict[str, Player] = {}
        self.witch_has_potion: bool = True
        self.witch_has_antidote: bool = True
        self.guard_last_target: Optional[str] = None
        self.hunter_has_shoot: bool = True
        self.night_kill_target: Optional[str] = None
        self.night_heal_target: Optional[str] = None
        self.night_poison_target: Optional[str] = None
        self.night_guard_target: Optional[str] = None
        self.night_seer_target: Optional[str] = None
        self.seer_results: Dict[str, Role] = {}
        self.votes: Dict[str, Optional[str]] = {}
        self.vote_attempts: int = 0  # 平票重试计数器
        self.vote_max_retries_reached: bool = False  # 达到最大重试次数标志
        self.last_vote_result: Dict[str, Any] = {}
        self.pending_hunter_shooter: Optional[str] = None
        self.discussion_order: List[Dict[str, Any]] = []
        self.discussion_topics: List[Dict[str, Any]] = []
        self.discussion_turns: List[Dict[str, Any]] = []
        self.current_discussion_turn: Optional[Dict[str, Any]] = None
        self.discussion_max_messages: int = 8
        self.discussion_summary_speaker: Optional[str] = None
        self.speech_order: List[str] = []
        self.current_speaker: Optional[str] = None
        self.eliminated_players: List[str] = []
        self.history: List[Dict[str, Any]] = []  # 添加游戏历史记录
        # 狼人投票记录
        self.wolf_votes: Dict[str, str] = {}  # wolf_id -> target_id
        self.wolf_leader: Optional[str] = None  # 狼队领袖
        # 胜利条件模式："slaughter_side" 屠边模式，"wolf_parity" 狼人数量相等模式
        self.win_condition_mode: str = win_condition_mode
        # 预言家查验声明和验证
        self.seer_claims: List[Dict[str, Any]] = []  # 预言家查验声明
        # 已验证的事实
        self.verified_facts: List[Dict[str, Any]] = []  # 已验证的事实记录
        self.agent_assignments: Dict[str, str] = {}  # player_id -> agent_id
        self.player_types: Dict[str, str] = {}  # player_id -> ai/human
        self.human_action_marks: Dict[str, bool] = {}  # phase marker -> acted
        self.pending_human_action: Optional[Dict[str, Any]] = None


class ActionType(str, Enum):
    # 夜间行动
    KILL = "kill"  # 狼人杀人
    CHECK = "check"  # 预言家查验
    HEAL = "heal"  # 女巫救人
    POISON = "poison"  # 女巫毒人
    GUARD = "guard"  # 守卫守人
    SHOOT = "shoot"  # 猎人开枪
    
    # 白天行动
    SPEAK = "speak"  # 发言
    DISCUSS = "discuss"  # 自由讨论（兼容 speak，带 topic/intent 结构）
    VOTE = "vote"  # 投票
    PASS = "pass"  # 跳过行动


class Observation(BaseModel):
    """Agent观察到的游戏状态，是Agent能获取的唯一信息来源"""
    game_id: str = Field(description="游戏ID")
    player_id: str = Field(description="当前玩家ID")
    day: int = Field(description="当前天数，从1开始")
    phase: str = Field(description="当前阶段：night/day/speech/discussion/vote")
    role: Role = Field(description="当前玩家角色")
    team: Team = Field(description="当前玩家阵营")
    alive_players: List[str] = Field(description="存活玩家列表")
    dead_players: List[str] = Field(description="死亡玩家列表")
    public_history: List[Dict[str, Any]] = Field(description="公开历史记录，所有玩家都能看到")
    private_history: List[Dict[str, Any]] = Field(description="私有历史记录，只有当前玩家能看到")
    available_actions: List[ActionType] = Field(description="当前阶段可用的行动类型")
    legal_targets: List[str] = Field(description="当前行动的合法目标列表")
    task_instruction: str = Field(description="当前阶段的任务说明")
    output_schema: Dict[str, Any] = Field(description="期望的输出JSON Schema")
    role_specific_info: Dict[str, Any] = Field(default_factory=dict, description="角色专属信息")
    public_summary: str = Field(default="", description="公开信息摘要，包含焦点、被怀疑玩家、跳身份信息、票型摘要")
    recent_messages: List[str] = Field(default_factory=list, description="最近2条消息的简短摘要")
    
    class Config:
        arbitrary_types_allowed = True


class Action(BaseModel):
    """LLM返回的行动意图，需要经过校验后才能执行"""
    player_id: str = Field(description="执行行动的玩家ID")
    action_type: ActionType = Field(description="行动类型")
    target: Optional[str] = Field(None, description="单个目标ID")
    targets: Optional[List[str]] = Field(None, description="多个目标ID列表")
    public_message: Optional[str] = Field(None, description="公开发言内容")
    private_message: Optional[str] = Field(None, description="私有消息内容")
    discussion_type: Optional[str] = Field(None, description="自由讨论类型")
    intent: Optional[str] = Field(None, description="讨论意图，例如 challenge/defense/rebuttal/question")
    topic: Optional[str] = Field(None, description="当前讨论主题")
    discussion_turn_id: Optional[str] = Field(None, description="自由讨论回合ID")
    reason_summary: Optional[str] = Field(None, description="决策理由摘要")
    confidence: float = Field(0.5, ge=0.0, le=1.0, description="决策置信度")
    raw_output: str = Field(description="LLM原始输出内容")
    is_fallback: bool = Field(False, description="是否是 fallback 行动")
    parsed_success: bool = Field(True, description="是否解析成功")
    validation_errors: List[str] = Field(default_factory=list, description="校验错误信息")
    timestamp: datetime = Field(default_factory=datetime.now, description="行动生成时间")
    # ActionResolution 元数据 (P0-1)
    action_source: str = Field(
        default="llm_raw",
        description="action来源: llm_raw/parser_normalized/manual_json_recovery/deterministic_repair/llm_repair/policy_default/fallback"
    )
    repair_applied: bool = Field(False, description="是否应用了修复")
    modified_fields: List[str] = Field(default_factory=list, description="被系统修改的字段列表")
    repair_reason: Optional[str] = Field(None, description="修复原因")
    original_action: Optional[dict] = Field(None, description="修复前的原始action dict")
    final_action: dict = Field(default_factory=dict, description="最终执行的action dict")
    warnings: List[str] = Field(default_factory=list, description="警告信息")

    class Config:
        arbitrary_types_allowed = True


class LLMIOEntry(BaseModel):
    """LLM调用日志记录"""
    game_id: str = Field(description="游戏ID")
    day: int = Field(description="天数")
    phase: str = Field(description="阶段")
    player_id: str = Field(description="玩家ID")
    role: Role = Field(description="玩家角色")
    observation_summary: str = Field(description="观察信息摘要")
    prompt_version: str = Field(default="v1.0", description="Prompt版本")
    prompt: Optional[str] = Field(None, description="完整Prompt内容（可选，用于调试）")
    raw_output: str = Field(description="LLM原始输出")
    parsed_action: Optional[Action] = Field(None, description="解析后的Action")
    validation_result: str = Field(description="校验结果：success/failed")
    retry_count: int = Field(0, description="重试次数")
    fallback_used: bool = Field(False, description="是否使用了fallback")
    latency_ms: int = Field(0, description="调用耗时（毫秒）")
    timestamp: datetime = Field(default_factory=datetime.now, description="记录时间")
    
    class Config:
        arbitrary_types_allowed = True
