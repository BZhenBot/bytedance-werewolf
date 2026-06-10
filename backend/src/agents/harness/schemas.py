"""Agent Harness 核心数据结构定义

AgentObservation: LLM可见信息的唯一入口，遵守信息隔离
MemoryState: 结构化记忆，区分事实/声明/怀疑/证据
DecisionTrace: 每次行动的完整决策轨迹
Analysis: ReasoningPipeline输出
ActionPlan: RolePolicy输出
ValidationResult: ActionValidator输出
"""

from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum


# ============================================================
# AgentObservation — LLM 可见信息的唯一入口
# ============================================================

@dataclass
class PublicState:
    """公开状态，所有玩家可见"""
    confirmed_facts: list[dict] = field(default_factory=list)
    public_claims: dict[str, dict] = field(default_factory=dict)  # player_id -> {claimed_role, details, raw_text}
    claim_discussions: list[dict] = field(default_factory=list)
    vote_history: list[dict] = field(default_factory=list)
    recent_messages: list[str] = field(default_factory=list)
    phase_summaries: list[str] = field(default_factory=list)


@dataclass
class PrivateState:
    """私有状态，仅当前玩家可见"""
    role_facts: dict = field(default_factory=dict)
    private_memory: list[dict] = field(default_factory=list)
    known_teammates: list[str] = field(default_factory=list)
    seer_results: dict[str, str] = field(default_factory=dict)
    witch_state: dict = field(default_factory=dict)
    guard_state: dict = field(default_factory=dict)
    hunter_state: dict = field(default_factory=dict)


@dataclass
class AgentObservation:
    """Agent观察到的游戏状态，是进入LLM的唯一入口"""
    game_id: str = ""
    day: int = 0
    phase: str = ""
    player_id: str = ""
    agent_id: str = ""
    role: str = ""
    team: str = ""
    alive_players: list[str] = field(default_factory=list)
    dead_players: list[str] = field(default_factory=list)
    available_actions: list[str] = field(default_factory=list)
    legal_targets: list[str] = field(default_factory=list)
    public_state: PublicState = field(default_factory=PublicState)
    private_state: PrivateState = field(default_factory=PrivateState)
    identity_state: dict = field(default_factory=dict)  # {agent_id, profile, generation}
    long_term_memory: dict = field(default_factory=dict)  # {self_lessons, role_lessons, opponent_style_notes}
    discussion_type: str = ""
    discussion_summary_speaker: str = ""

    def to_dict(self) -> dict:
        return {
            "game_id": self.game_id,
            "day": self.day,
            "phase": self.phase,
            "player_id": self.player_id,
            "agent_id": self.agent_id,
            "role": self.role,
            "team": self.team,
            "alive_players": self.alive_players,
            "dead_players": self.dead_players,
            "available_actions": self.available_actions,
            "legal_targets": self.legal_targets,
            "public_state": {
                "confirmed_facts": self.public_state.confirmed_facts,
                "public_claims": self.public_state.public_claims,
                "claim_discussions": self.public_state.claim_discussions,
                "vote_history": self.public_state.vote_history,
                "recent_messages": self.public_state.recent_messages,
                "phase_summaries": self.public_state.phase_summaries,
            },
            "private_state": {
                "role_facts": self.private_state.role_facts,
                "private_memory": self.private_state.private_memory,
                "known_teammates": self.private_state.known_teammates,
                "seer_results": self.private_state.seer_results,
                "witch_state": self.private_state.witch_state,
                "guard_state": self.private_state.guard_state,
                "hunter_state": self.private_state.hunter_state,
            },
            "identity_state": self.identity_state,
            "long_term_memory": self.long_term_memory,
            "discussion_type": self.discussion_type,
            "discussion_summary_speaker": self.discussion_summary_speaker,
        }


# ============================================================
# MemoryState — 结构化记忆
# ============================================================

@dataclass
class Evidence:
    """证据条目，每条都有来源"""
    day: int = 0
    phase: str = ""
    actor: str = ""
    raw_text: str = ""
    event_id: str = ""
    confidence: float = 0.5
    evidence_type: str = "suspicion_evidence"
    allowed_usage: list[str] = field(default_factory=lambda: ["speech_style", "strategy_reminder", "vote_target"])

    def to_dict(self) -> dict:
        return {
            "day": self.day,
            "phase": self.phase,
            "actor": self.actor,
            "raw_text": self.raw_text,
            "event_id": self.event_id,
            "confidence": self.confidence,
            "evidence_type": self.evidence_type,
            "allowed_usage": self.allowed_usage,
        }


@dataclass
class MemoryState:
    """结构化记忆，不是大段自然语言"""
    confirmed_facts: list[dict] = field(default_factory=list)
    public_claims: dict[str, dict] = field(default_factory=dict)  # player_id -> claim_info
    claim_discussions: list[dict] = field(default_factory=list)
    vote_history: list[dict] = field(default_factory=list)
    suspicion_evidence: dict[str, list[Evidence]] = field(default_factory=dict)  # target -> evidence list
    trust_evidence: dict[str, list[Evidence]] = field(default_factory=dict)
    role_hypotheses: dict[str, dict] = field(default_factory=dict)  # player_id -> {hypothesis, confidence, basis}
    verified_facts: list[dict] = field(default_factory=list)
    contradictions: list[dict] = field(default_factory=list)
    private_facts: list[dict] = field(default_factory=list)
    self_reflections: list[dict] = field(default_factory=list)
    used_for: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "confirmed_facts": self.confirmed_facts,
            "public_claims": self.public_claims,
            "claim_discussions": self.claim_discussions,
            "vote_history": self.vote_history,
            "suspicion_evidence": {k: [e.to_dict() for e in v] for k, v in self.suspicion_evidence.items()},
            "trust_evidence": {k: [e.to_dict() for e in v] for k, v in self.trust_evidence.items()},
            "role_hypotheses": self.role_hypotheses,
            "verified_facts": self.verified_facts,
            "contradictions": self.contradictions,
            "private_facts": self.private_facts,
            "self_reflections": self.self_reflections,
            "used_for": self.used_for,
        }


# ============================================================
# Analysis — ReasoningPipeline 输出
# ============================================================

@dataclass
class Analysis:
    """ReasoningPipeline的结构化分析输出"""
    key_facts: list[dict] = field(default_factory=list)
    current_focus: list[str] = field(default_factory=list)
    agenda_initiators: list[str] = field(default_factory=list)
    echoers: list[str] = field(default_factory=list)
    trusted_players: dict[str, str] = field(default_factory=dict)  # player_id -> reason
    suspicious_players: dict[str, list[str]] = field(default_factory=dict)  # player_id -> [reasons]
    risk_notes: list[str] = field(default_factory=list)
    recommended_action_basis: list[str] = field(default_factory=list)
    possible_manipulation: list[dict] = field(default_factory=list)  # agenda操控检测结果

    def to_dict(self) -> dict:
        return {
            "key_facts": self.key_facts,
            "current_focus": self.current_focus,
            "agenda_initiators": self.agenda_initiators,
            "echoers": self.echoers,
            "trusted_players": self.trusted_players,
            "suspicious_players": self.suspicious_players,
            "risk_notes": self.risk_notes,
            "recommended_action_basis": self.recommended_action_basis,
            "possible_manipulation": self.possible_manipulation,
        }


# ============================================================
# ActionPlan — RolePolicy 输出
# ============================================================

@dataclass
class ActionPlan:
    """RolePolicy的策略输出"""
    action_type: str = ""
    target: Optional[str] = None
    reasoning: str = ""
    risk_assessment: str = ""
    fallback_target: Optional[str] = None
    constraints: list[str] = field(default_factory=list)
    # P0-7: plan source tracking
    plan_source: str = "role_strategy"  # role_strategy/evidence_based/policy_default
    plan_confidence: float = 0.5
    plan_reason: str = ""

    def to_dict(self) -> dict:
        return {
            "action_type": self.action_type,
            "target": self.target,
            "reasoning": self.reasoning,
            "risk_assessment": self.risk_assessment,
            "fallback_target": self.fallback_target,
            "constraints": self.constraints,
            "plan_source": self.plan_source,
            "plan_confidence": self.plan_confidence,
            "plan_reason": self.plan_reason,
        }


# ============================================================
# ValidationResult — ActionValidator 输出
# ============================================================

@dataclass
class ValidationResult:
    """ActionValidator的校验结果"""
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    repair_hint: str = ""
    repair_suggestion: dict = field(default_factory=dict)  # P0-2: 建议的修复方案

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "errors": self.errors,
            "warnings": self.warnings,
            "repair_hint": self.repair_hint,
            "repair_suggestion": self.repair_suggestion,
        }


# ============================================================
# DecisionTrace — 每次行动的完整决策轨迹
# ============================================================

@dataclass
class DecisionTrace:
    """每次Agent行动后记录的完整决策轨迹"""
    game_id: str = ""
    day: int = 0
    phase: str = ""
    player_id: str = ""
    agent_id: str = ""
    role: str = ""
    observation_hash: str = ""
    analysis: dict = field(default_factory=dict)
    planned_action: dict = field(default_factory=dict)
    final_action: dict = field(default_factory=dict)
    validation_result: dict = field(default_factory=dict)
    retry_count: int = 0
    fallback_used: bool = False
    evidence_used: list[dict] = field(default_factory=list)
    private_info_used: list[str] = field(default_factory=list)
    public_message: Optional[str] = None
    reason_summary: str = ""
    latency_ms: int = 0
    tokens: dict = field(default_factory=dict)
    # P0-1 ActionResolution metadata
    action_source: str = "llm_raw"
    repair_applied: bool = False
    modified_fields: list[str] = field(default_factory=list)
    repair_reason: Optional[str] = None
    original_action: Optional[dict] = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "game_id": self.game_id,
            "day": self.day,
            "phase": self.phase,
            "player_id": self.player_id,
            "agent_id": self.agent_id,
            "role": self.role,
            "observation_hash": self.observation_hash,
            "analysis": self.analysis,
            "planned_action": self.planned_action,
            "final_action": self.final_action,
            "validation_result": self.validation_result,
            "retry_count": self.retry_count,
            "fallback_used": self.fallback_used,
            "evidence_used": self.evidence_used,
            "private_info_used": self.private_info_used,
            "public_message": self.public_message,
            "reason_summary": self.reason_summary,
            "latency_ms": self.latency_ms,
            "tokens": self.tokens,
            "action_source": self.action_source,
            "repair_applied": self.repair_applied,
            "modified_fields": self.modified_fields,
            "repair_reason": self.repair_reason,
            "original_action": self.original_action,
            "warnings": self.warnings,
        }


# ============================================================
# Review & Patch 数据结构
# ============================================================

@dataclass
class PlayerReview:
    """单个玩家的复盘结果"""
    role: str = ""
    issues: list[dict] = field(default_factory=list)
    good_actions: list[dict] = field(default_factory=list)
    improvement_suggestions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "issues": self.issues,
            "good_actions": self.good_actions,
            "improvement_suggestions": self.improvement_suggestions,
        }


@dataclass
class QualityMetrics:
    """质量指标"""
    claim_misread_count: int = 0
    follow_vote_without_evidence_count: int = 0  # deprecated, use vote_* fields below
    vote_without_evidence_count: int = 0   # 完全无证据投票
    vote_with_insufficient_evidence_count: int = 0  # 证据不足（<2条）投票
    private_info_leak_count: int = 0
    verified_fact_ignored_count: int = 0
    role_skill_misuse_count: int = 0
    wrong_vote_count: int = 0

    def to_dict(self) -> dict:
        return {
            "claim_misread_count": self.claim_misread_count,
            "follow_vote_without_evidence_count": self.follow_vote_without_evidence_count,
            "vote_without_evidence_count": self.vote_without_evidence_count,
            "vote_with_insufficient_evidence_count": self.vote_with_insufficient_evidence_count,
            "private_info_leak_count": self.private_info_leak_count,
            "verified_fact_ignored_count": self.verified_fact_ignored_count,
            "role_skill_misuse_count": self.role_skill_misuse_count,
            "wrong_vote_count": self.wrong_vote_count,
        }


@dataclass
class AgentReview:
    """整局游戏的复盘报告"""
    game_id: str = ""
    winner: str = ""
    quality_metrics: QualityMetrics = field(default_factory=QualityMetrics)
    player_reviews: dict[str, PlayerReview] = field(default_factory=dict)
    global_issues: list[dict] = field(default_factory=list)
    patch_suggestions: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "game_id": self.game_id,
            "winner": self.winner,
            "quality_metrics": self.quality_metrics.to_dict(),
            "player_reviews": {k: v.to_dict() for k, v in self.player_reviews.items()},
            "global_issues": self.global_issues,
            "patch_suggestions": self.patch_suggestions,
        }


class PatchType(str, Enum):
    PROMPT = "prompt_patch"
    ROLE_POLICY = "role_policy_patch"
    MEMORY = "memory_patch"
    VALIDATOR = "validator_patch"
    OBSERVATION = "observation_patch"
    HARNESS = "harness_patch"


@dataclass
class PatchSuggestion:
    """自进化建议"""
    type: str = ""  # PatchType value
    target: str = ""
    problem: str = ""
    evidence: list[str] = field(default_factory=list)
    suggestion: str = ""

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "target": self.target,
            "problem": self.problem,
            "evidence": self.evidence,
            "suggestion": self.suggestion,
        }
