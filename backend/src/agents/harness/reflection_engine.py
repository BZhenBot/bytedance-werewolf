"""ReflectionEngine — 每次行动后记录DecisionTrace

记录内容：
- observation_hash
- analysis（ReasoningPipeline输出）
- planned_action（RolePolicy输出）
- final_action（LLM实际输出）
- validation_result
- retry_count, fallback_used
- evidence_used, private_info_used
- latency_ms, tokens
"""

import hashlib
import json
import time
from typing import Optional

from .schemas import (
    AgentObservation, MemoryState, Analysis, ActionPlan,
    ValidationResult, DecisionTrace,
)


class ReflectionEngine:
    """决策轨迹记录器"""

    def __init__(self):
        self.traces: list[DecisionTrace] = []

    def build_trace(
        self,
        observation: AgentObservation,
        memory: MemoryState,
        analysis: Analysis,
        plan: ActionPlan,
        final_action: dict,
        validation: ValidationResult,
        retry_count: int = 0,
        fallback_used: bool = False,
        latency_ms: int = 0,
        tokens: Optional[dict] = None,
        action_source: str = "llm_raw",
        repair_applied: bool = False,
        modified_fields: list = None,
        repair_reason: Optional[str] = None,
        original_action: Optional[dict] = None,
        warnings: list = None,
    ) -> DecisionTrace:
        """构造决策轨迹"""
        obs_hash = self._compute_observation_hash(observation)

        evidence_used = self._extract_evidence_used(final_action, memory)
        private_info_used = self._extract_private_info_used(final_action, observation)

        trace = DecisionTrace(
            game_id=observation.game_id,
            day=observation.day,
            phase=observation.phase,
            player_id=observation.player_id,
            agent_id=observation.agent_id,
            role=observation.role,
            observation_hash=obs_hash,
            analysis=analysis.to_dict(),
            planned_action=plan.to_dict(),
            final_action=final_action,
            validation_result=validation.to_dict(),
            retry_count=retry_count,
            fallback_used=fallback_used,
            evidence_used=evidence_used,
            private_info_used=private_info_used,
            public_message=final_action.get("public_message"),
            reason_summary=final_action.get("reason_summary", ""),
            latency_ms=latency_ms,
            tokens=tokens or {},
            action_source=action_source,
            repair_applied=repair_applied,
            modified_fields=modified_fields or [],
            repair_reason=repair_reason,
            original_action=original_action,
            warnings=warnings or [],
        )

        self.traces.append(trace)
        return trace

    def get_traces(self, game_id: Optional[str] = None) -> list[DecisionTrace]:
        """获取所有或指定游戏的traces"""
        if game_id:
            return [t for t in self.traces if t.game_id == game_id]
        return self.traces

    def get_player_traces(self, game_id: str, player_id: str) -> list[DecisionTrace]:
        """获取指定玩家在指定游戏中的所有traces"""
        return [t for t in self.traces if t.game_id == game_id and t.player_id == player_id]

    def reset(self):
        self.traces = []

    def to_dict_list(self) -> list[dict]:
        return [t.to_dict() for t in self.traces]

    def _compute_observation_hash(self, obs: AgentObservation) -> str:
        data = json.dumps(obs.to_dict(), sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def _extract_evidence_used(self, action: dict, memory: MemoryState) -> list[dict]:
        """从action中提取使用的公开证据"""
        evidence_list = []
        target = action.get("target", "")
        if target and target in memory.suspicion_evidence:
            for e in memory.suspicion_evidence[target][-3:]:
                evidence_list.append(e.to_dict())
        return evidence_list

    def _extract_private_info_used(self, action: dict, observation: AgentObservation) -> list[str]:
        """检测action中是否使用了私有信息"""
        used = []
        reason = action.get("reason_summary", "")
        public_msg = action.get("public_message", "")
        combined = f"{reason} {public_msg}"

        if observation.private_state.seer_results:
            for target in observation.private_state.seer_results:
                if target in combined:
                    used.append(f"seer_result:{target}")

        if observation.private_state.known_teammates:
            for tm in observation.private_state.known_teammates:
                if tm and tm in combined:
                    used.append(f"teammate:{tm}")

        return used
