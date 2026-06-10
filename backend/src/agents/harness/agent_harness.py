"""AgentHarness — 所有Agent行动的统一入口

核心流程：
Observation → Memory → Analysis → Plan → LLM → Parse → Validate → Trace → Return

这是整个Harness系统的编排器，将原来的"Prompt → LLM → Action"一步调用
升级为多阶段可观测管道。

注意：针对DSv4 Flash模型特点优化：
- 更结构化的prompt
- 更鲁棒的JSON解析和重试
- 明确的输出格式约束
"""

import time
import json
import hashlib
import re
from typing import Optional, Any

from .schemas import (
    AgentObservation, MemoryState, Analysis, ActionPlan,
    ValidationResult, DecisionTrace, AgentReview,
)
from .observation_builder import ObservationBuilder
from .memory_state import MemoryStore
from .memory_updater import MemoryUpdater
from .reasoning_pipeline import ReasoningPipeline
from .role_policy import BaseRolePolicy, RolePolicyFactory
from .action_validator import ActionValidator
from .reflection_engine import ReflectionEngine
from .review_engine import ReviewEngine
from .patch_suggester import PatchSuggester
from .agent_identity import AgentIdentityManager, GameSeatAssignment
from .agent_profile import AgentProfileManager
from .persistent_memory import PersistentMemoryStore
from .memory_retriever import MemoryRetriever
from .memory_consolidator import MemoryConsolidator
from .fallback_policy import FallbackPolicy
from ...db.database import session_scope
from ...db.repositories import AgentMemoryRepository, GameEventRepository


class AgentHarness:
    """Agent运行时系统，统一所有Agent行动的入口"""

    def __init__(
        self,
        log_dir: str = "logs",
        witch_can_see_kill_target: bool = True,
        llm_client=None,
        logger=None,
    ):
        # 核心组件
        self.observation_builder = ObservationBuilder(witch_can_see_kill_target)
        self.memory_store = MemoryStore()
        self.memory_updater = MemoryUpdater()
        self.reasoning_pipeline = ReasoningPipeline()
        self.action_validator = ActionValidator()
        self.reflection_engine = ReflectionEngine()
        self.review_engine = ReviewEngine()
        self.patch_suggester = PatchSuggester(log_dir=log_dir)

        # 外部依赖
        self.llm_client = llm_client
        self.logger = logger
        self.log_dir = log_dir
        self.witch_can_see_kill_target = witch_can_see_kill_target

        # Agent Identity & Long-term Memory
        self.identity_manager = AgentIdentityManager()
        self.profile_manager = AgentProfileManager()
        self.persistent_memory = PersistentMemoryStore()
        self.memory_retriever = MemoryRetriever(self.persistent_memory)
        self.memory_consolidator = MemoryConsolidator(self.persistent_memory)
        self.current_assignment: Optional[GameSeatAssignment] = None
        self.agent_metadata: dict[str, dict[str, Any]] = {}

        # 统一 FallbackPolicy (P0-6)
        self.fallback_policy = FallbackPolicy(
            allow_wolf_kill_teammate=True,
            allow_guard_self=True,
            allow_guard_consecutive=False,
        )

    def set_seat_assignment(self, assignment: GameSeatAssignment):
        """设置当前局的座位分配"""
        self.current_assignment = assignment

    def set_agent_metadata(self, metadata: dict[str, dict[str, Any]]):
        """设置 agent 元信息（name/persona/speech_style/default_profile）"""
        self.agent_metadata = dict(metadata or {})

    def get_agent_id(self, player_id: str) -> str:
        """获取 player_id 对应的 agent_id"""
        if self.current_assignment:
            agent_id = self.current_assignment.get_agent_id(player_id)
            if agent_id:
                return agent_id
        return f"unknown_{player_id}"

    def run_turn(
        self,
        game_id: str,
        true_state: Any,  # GameState
        player_id: str,
        phase: str,
        day: int,
        public_history: list[dict],
        available_actions: list[str],
        legal_targets: list[str],
        prompt_builder=None,  # 现有的PromptBuilder
        action_parser=None,   # 现有的ActionParser
    ) -> dict:
        """
        统一Agent行动入口。

        Args:
            game_id: 游戏ID
            true_state: 真实GameState
            player_id: 当前玩家ID
            phase: 当前阶段
            day: 当前天数
            public_history: 公开历史事件列表
            available_actions: 可用行动列表
            legal_targets: 合法目标列表
            prompt_builder: 现有PromptBuilder类
            action_parser: 现有ActionParser类

        Returns:
            dict包含: action (Action对象), trace (DecisionTrace)
        """
        start_time = time.time()

        # ================================================================
        # Stage 1: Observation Construction
        # ================================================================
        agent_id = self.get_agent_id(player_id)

        # Extract role early for retriever context
        player = true_state.players.get(player_id)
        role_value = player.role.value if player and hasattr(player, 'role') else "unknown"

        identity_state = self._build_identity_state(agent_id)
        long_term_memory = self.memory_retriever.retrieve(
            agent_id=agent_id,
            role=role_value,
            phase=phase,
            game_id=game_id,
        )

        observation = self.observation_builder.build(
            game_id=game_id,
            true_state=true_state,
            player_id=player_id,
            phase=phase,
            day=day,
            public_history=public_history,
            available_actions=available_actions,
            legal_targets=legal_targets,
            agent_id=agent_id,
            identity_state=identity_state,
            long_term_memory=long_term_memory,
        )
        obs_hash = self.observation_builder.compute_observation_hash(observation)

        if self.logger:
            self._log_event("agent_observation_built", game_id, day, phase, player_id,
                            observation.role, f"hash={obs_hash}")

        # ================================================================
        # Stage 2: Memory Update
        # ================================================================
        memory = self.memory_store.get(agent_id)
        memory = self.memory_updater.update(memory, observation, public_history)

        if self.logger:
            self._log_event("agent_memory_updated", game_id, day, phase, player_id,
                            observation.role, f"claims={len(memory.public_claims)}, "
                            f"votes={len(memory.vote_history)}, "
                            f"suspicions={len(memory.suspicion_evidence)}")

        # ================================================================
        # Stage 3: Reasoning Pipeline
        # ================================================================
        analysis = self.reasoning_pipeline.analyze(observation, memory, self.llm_client)

        if self.logger:
            self._log_event("agent_analysis_generated", game_id, day, phase, player_id,
                            observation.role, f"focus={analysis.current_focus}, "
                            f"initiators={analysis.agenda_initiators}")

        # ================================================================
        # Stage 4: Role Policy Planning
        # ================================================================
        policy = RolePolicyFactory.create(observation.role)
        plan = policy.plan(observation, memory, analysis)
        constraints = policy.get_constraints(observation, memory)

        if self.logger:
            self._log_event("agent_plan_generated", game_id, day, phase, player_id,
                            observation.role, f"planned={plan.action_type}, target={plan.target}")

        # ================================================================
        # Stage 5: LLM Call (保留现有流程，注入分析结果)
        # ================================================================
        raw_output, llm_tokens, llm_latency = self._call_llm(
            observation, memory, analysis, plan, constraints,
            prompt_builder, game_id, day, phase,
        )

        # ================================================================
        # Stage 6: Parse + Validate + Retry
        # ================================================================
        action, retry_count, fallback_used = self._parse_and_validate(
            raw_output, observation, memory, action_parser,
            true_state, phase,
        )
        action = self._enforce_public_message_safety(action, observation, memory)

        # ================================================================
        # Stage 7: Build Decision Trace
        # ================================================================
        validation_result = ValidationResult(
            ok=not fallback_used,
            errors=[] if not fallback_used else ["fallback used"],
        )

        # 从 Action 提取 action_source 元数据 (P0-1)
        action_source = self._normalize_action_source(
            getattr(action, 'action_source', 'llm_raw') if hasattr(action, 'action_source') else 'llm_raw'
        )
        repair_applied = getattr(action, 'repair_applied', False) if hasattr(action, 'repair_applied') else False
        modified_fields = getattr(action, 'modified_fields', []) if hasattr(action, 'modified_fields') else []
        repair_reason = getattr(action, 'repair_reason', None) if hasattr(action, 'repair_reason') else None
        original_action_dict = getattr(action, 'original_action', None) if hasattr(action, 'original_action') else None
        action_warnings = getattr(action, 'warnings', []) if hasattr(action, 'warnings') else []

        action_dict = {
            "action_type": action.action_type.value if hasattr(action, 'action_type') else action.get("action_type", ""),
            "target": action.target if hasattr(action, 'target') else action.get("target"),
            "public_message": action.public_message if hasattr(action, 'public_message') else action.get("public_message"),
            "discussion_type": getattr(action, "discussion_type", None) if hasattr(action, "discussion_type") else action.get("discussion_type"),
            "intent": getattr(action, "intent", None) if hasattr(action, "intent") else action.get("intent"),
            "topic": getattr(action, "topic", None) if hasattr(action, "topic") else action.get("topic"),
            "discussion_turn_id": getattr(action, "discussion_turn_id", None) if hasattr(action, "discussion_turn_id") else action.get("discussion_turn_id"),
            "reason_summary": action.reason_summary if hasattr(action, 'reason_summary') else action.get("reason_summary", ""),
            "is_fallback": fallback_used,
            "action_source": action_source,
        }

        total_latency = int((time.time() - start_time) * 1000)

        trace = self.reflection_engine.build_trace(
            observation=observation,
            memory=memory,
            analysis=analysis,
            plan=plan,
            final_action=action_dict,
            validation=validation_result,
            retry_count=retry_count,
            fallback_used=fallback_used,
            latency_ms=total_latency,
            tokens=llm_tokens,
            action_source=action_source,
            repair_applied=repair_applied,
            modified_fields=modified_fields,
            repair_reason=repair_reason,
            original_action=original_action_dict,
            warnings=action_warnings,
        )

        if self.logger:
            self._log_event("agent_decision_trace", game_id, day, phase, player_id,
                            observation.role, f"action={action_dict['action_type']}, "
                            f"source={action_source}, "
                            f"fallback={fallback_used}, retries={retry_count}, "
                            f"latency={total_latency}ms")

            # P0-9: 非 llm_raw 路径记录 action_resolution_event
            if action_source != "llm_raw":
                self._log_action_resolution_event(
                    game_id=game_id, day=day, phase=phase,
                    player_id=player_id, agent_id=agent_id,
                    action_source=action_source,
                    original_action=original_action_dict,
                    final_action=action_dict,
                    modified_fields=modified_fields,
                    validation_errors=[] if not fallback_used else ["fallback used"],
                    warnings=action_warnings,
                    repair_reason=repair_reason,
                )

            self._log_agent_decision_event(
                game_id=game_id,
                day=day,
                phase=phase,
                player_id=player_id,
                agent_id=agent_id,
                role=observation.role,
                observation_hash=obs_hash,
                plan=plan,
                raw_output=raw_output,
                action_dict=action_dict,
                action_source=action_source,
                repair_reason=repair_reason,
                fallback_used=fallback_used,
                confidence=getattr(action, "confidence", 0.5),
                reasoning_summary=action_dict.get("reason_summary", ""),
                long_term_memory=long_term_memory,
            )

        # ================================================================
        # Stage 8: Update Memory with Action Result
        # ================================================================
        memory = self.memory_updater.apply_action_result(memory, trace)
        self.memory_store.save(agent_id, memory)

        return {
            "action": action,
            "trace": trace,
            "observation": observation,
            "analysis": analysis,
            "plan": plan,
        }

    def _policy_suggestion_text(self, plan: ActionPlan) -> str:
        return (
            f"建议行动: {plan.action_type}; "
            f"建议目标: {plan.target or '无'}; "
            f"建议理由: {plan.reasoning or plan.plan_reason}; "
            f"置信度: {plan.plan_confidence:.2f}。"
            "这是策略建议，不是最终答案；你可以采纳，也可以选择其他合法行动。"
        )

    def _build_identity_state(self, agent_id: str) -> dict:
        """构建 identity_state for AgentObservation，包含 profile"""
        identity = self.identity_manager.get_identity(agent_id)
        profile = self.profile_manager.get_or_create(agent_id)
        metadata = self.agent_metadata.get(agent_id, {})
        effective_style = self._build_effective_profile_style(profile, metadata)
        profile_dict = profile.to_dict() if profile else {"agent_id": agent_id, "style": {}}
        profile_dict["style"] = effective_style

        result = {
            "agent_id": agent_id,
            "generation": identity.generation if identity else 1,
            "profile_version": identity.profile_version if identity else "1.0",
            "profile": profile_dict,
            "agent_name": metadata.get("name") or metadata.get("display_name") or "",
            "persona": metadata.get("persona") or "",
            "speech_style": metadata.get("speech_style") or effective_style.get("speech_style", "analytical"),
            "strategy_tags": list(metadata.get("strategy_tags", []) or []),
        }
        if identity and identity.display_name:
            result["display_name"] = identity.display_name
        return result

    def _build_effective_profile_style(self, profile, metadata: dict[str, Any]) -> dict[str, Any]:
        """当持久画像仍是默认值时，注入注册表 default_profile / speech_style"""
        base_style = dict(getattr(profile, "style", {}) or {})
        for key in ("aggression", "risk_tolerance", "claim_tendency", "vote_independence", "cooperation"):
            if key not in base_style:
                base_style[key] = 0.5
        if "speech_style" not in base_style:
            base_style["speech_style"] = "analytical"

        is_neutral = (
            base_style.get("speech_style", "analytical") == "analytical"
            and all(abs(float(base_style.get(k, 0.5)) - 0.5) < 1e-6 for k in (
                "aggression", "risk_tolerance", "claim_tendency", "vote_independence", "cooperation"
            ))
        )
        if not is_neutral:
            return base_style

        seeded = dict(base_style)
        default_profile = metadata.get("default_profile", {}) or {}
        for key in ("aggression", "risk_tolerance", "claim_tendency", "vote_independence", "cooperation"):
            value = default_profile.get(key)
            if isinstance(value, (int, float)):
                seeded[key] = max(0.0, min(1.0, float(value)))
        speech_style = metadata.get("speech_style")
        if isinstance(speech_style, str) and speech_style:
            seeded["speech_style"] = speech_style
        return seeded

    def _normalize_action_source(self, source: str) -> str:
        mapping = {
            "parser_normalized": "llm_modified_policy",
            "manual_json_recovery": "parser_repair",
            "fallback": "hard_fallback",
            "policy_default": "policy_fallback",
            "llm_repair": "parser_repair",
        }
        return mapping.get(source or "llm_raw", source or "llm_raw")

    def _call_llm(
        self,
        observation: AgentObservation,
        memory: MemoryState,
        analysis: Analysis,
        plan: ActionPlan,
        constraints: list[str],
        prompt_builder,
        game_id: str,
        day: int,
        phase: str,
    ) -> tuple[Optional[str], dict, int]:
        """调用LLM，注入分析结果和策略指导

        针对DSv4 Flash优化：
        - 更明确的JSON格式要求
        - 在system prompt中强调严格的输出格式
        - 注入analysis和plan作为推理辅助
        """
        if not self.llm_client:
            return None, {}, 0

        # 如果有prompt_builder，使用它构建基础prompt
        if prompt_builder:
            # 需要从AgentObservation构造现有的Observation（Pydantic model）
            # 这里使用简化的方式：直接构建messages
            system_prompt = self._build_enhanced_system_prompt(observation, analysis, plan, constraints)
            user_prompt = self._build_enhanced_user_prompt(observation, memory, analysis, plan)

            start = time.time()
            raw = self.llm_client.chat([
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ], context=self._get_context_from_phase(phase))
            latency = int((time.time() - start) * 1000)

            tokens = {
                "prompt_tokens": 0,  # Will be filled by llm_client internally
                "completion_tokens": 0,
            }

            return raw, tokens, latency

        return None, {}, 0

    def _build_enhanced_system_prompt(
        self,
        obs: AgentObservation,
        analysis: Analysis,
        plan: ActionPlan,
        constraints: list[str],
    ) -> str:
        """构建精简system prompt — 每多一条规则，每条规则都被稀释

        DSv4 Flash模型在短prompt下表现更好。只保留最核心的铁律。
        """
        role = obs.role
        phase = obs.phase
        seat = obs.player_id.replace("player_", "")
        identity = obs.identity_state or {}
        persona = identity.get("persona") or ""
        speech_style = identity.get("speech_style") or identity.get("profile", {}).get("style", {}).get("speech_style", "analytical")
        style_guidance_map = {
            "analytical": "发言结构化：先结论、再证据、后归票。",
            "aggressive": "发言直接有压迫感，主动点名追问，结论要明确。",
            "cautious": "措辞稳健，区分确定与不确定，避免过早绝对化。",
            "diplomatic": "语气温和，先找共识再指出分歧，推动协作。",
            "reserved": "表达精炼，聚焦1-2个重点，不做冗长铺陈。",
            "direct": "短句清晰，直接给出立场与投票倾向。",
        }
        style_guidance = style_guidance_map.get(str(speech_style), style_guidance_map["analytical"])

        # 角色核心铁律 — 最多3条，按重要性排序
        role_rules = {
            "seer": [
                "你每晚只能查验1人！只能报告【你的查验结果】中记录的结果，严禁编造",
                "如果查验链只有1人，你只能说这1人——不能说查验了多人",
            ],
            "werewolf": [
                f"你的狼队友是: {', '.join(t.replace('player_', 'P') for t in obs.private_state.known_teammates)}。严禁暴露他们",
                "发言必须完全以好人视角。禁止谎称自己有查验能力",
            ],
            "witch": [
                f"解药: {'有' if obs.private_state.witch_state.get('has_antidote') else '无'}, 毒药: {'有' if obs.private_state.witch_state.get('has_poison') else '无'}",
                f"昨夜刀口: {str(obs.private_state.witch_state.get('night_kill_target', '无')).replace('player_', 'P')}",
            ],
            "villager": [
                "你是平民，没有任何特殊能力或信息，只能基于公开信息推理",
                "严禁声称自己有查验结果——不能说'我验了'/'我守了'/'我救了'",
            ],
            "guard": [
                f"上次守护: {str(obs.private_state.guard_state.get('last_guard_target', '无')).replace('player_', 'P')}（不能连守同一人）",
            ],
            "hunter": [
                f"开枪能力: {'有' if obs.private_state.hunter_state.get('has_shoot_ability') else '已使用'}",
                "被投票淘汰时可开枪，无证据时不要乱开枪",
            ],
        }

        rules = role_rules.get(role, [])

        # 通用铁律 — 只保留最关键的2条
        rules.extend([
            "不要在发言中提及'警上/警下/警徽'——本游戏没有警长",
            "不要说'平安夜'，不要说'空刀'——这些术语容易混淆",
        ])

        parts = [
            f"你是{obs.role}({obs.team}阵营)，当前{phase}阶段。输出JSON。",
            f"你的本局固定座位是 P{seat}（player_id={obs.player_id}）。绝不能自称其他座位（例如 P12）。",
            "",
        ]
        if persona:
            parts.append(f"- 你的长期人格标签：{persona}")
        parts.append(f"- 你的发言风格要求：{style_guidance}")
        for r in rules:
            parts.append(f"- {r}")

        # 硬性约束（来自 role_policy）— 只保留前3条
        if constraints:
            for c in constraints[:3]:
                parts.append(f"- {c}")

        opponent_style_notes = (obs.long_term_memory or {}).get("opponent_style_notes", [])
        if opponent_style_notes:
            parts.append("- 历史对手风格记忆仅作发言习惯参考，属于非本局身份信息，不能作为身份判断依据")

        parts.append("- RolePolicy 只提供建议；若你有更合法、更合理的选择，可以不同于建议，但必须输出合法JSON")

        # 输出格式 — 根据阶段给出明确示例
        parts.append("")
        if phase == "speech":
            parts.append("输出格式（发言阶段，field名严格为action_type，不是actions/action）:")
            parts.append('{"action_type":"speak","public_message":"具体发言内容（50-200字中文）","reason_summary":"内部推理（不公开）"}')
            parts.append("public_message必须包含你的实际发言，不能为空")
        elif phase == "discussion":
            parts.append("输出格式（自由讨论阶段，短发言且必须围绕topic）:")
            parts.append('{"action_type":"discuss","target":"对话对象player_id","intent":"challenge/defense/rebuttal/question","topic":"当前topic","discussion_turn_id":"当前回合ID","public_message":"简短回应内容（20-60字）","reason_summary":"内部推理（不公开）"}')
            parts.append("如模型不支持discuss，可退化为action_type=speak，但仍需填写target/intent/topic/discussion_turn_id")
            parts.append("discussion发言必须先回应当前topic/被点名点，再给结论；避免重复长段复述。")
        elif phase == "vote":
            parts.append("输出格式（投票阶段）:")
            parts.append('{"action_type":"vote","target":"目标player_id","reason_summary":"投票理由"}')
        elif phase == "night":
            parts.append("输出格式（夜晚阶段）:")
            parts.append('{"action_type":"行动类型","target":"目标player_id","reason_summary":"理由"}')
        else:
            parts.append('输出: {"action_type":"...","target":"...","public_message":"...","reason_summary":"..."}')
        parts.append("只输出JSON，不要markdown包裹，不要额外解释。field名必须完全一致。")

        return "\n".join(parts)

    def _build_memory_context(
        self,
        obs: AgentObservation,
        memory: MemoryState,
    ) -> str:
        """将结构化MemoryState转换为LLM可理解的上下文段落

        这是记忆到Prompt的桥接层——将结构化数据（public_claims、
        suspicion_evidence、verified_facts等）转换为自然语言摘要，
        让LLM能够理解场上的身份声明、指控关系和已验证事实。
        """
        parts = []
        parts.append("=== 场上记忆（基于前序发言提取，你必须基于这些信息行动） ===")

        # 1. 身份声明 — 谁跳了什么身份
        if memory.public_claims:
            parts.append("\n【场上已跳身份（未验证公开声明）】")
            role_labels = {
                "seer": "预言家", "witch": "女巫", "hunter": "猎人",
                "guard": "守卫", "werewolf": "狼人", "villager": "平民",
            }
            for pid, claim in memory.public_claims.items():
                claimed = claim.get("claimed_role", "?")
                label = role_labels.get(claimed, claimed)
                raw = claim.get("raw_text", "")[:120]
                check_details = claim.get("check_details", [])
                check_str = ""
                if check_details:
                    items = []
                    for c in check_details:
                        t = c.get("target", "?").replace("player_", "")
                        r = c.get("result", "?")
                        r_label = {"good": "好人/金水", "werewolf": "狼人/查杀", "好人": "好人", "狼人": "狼人"}.get(r, r)
                        items.append(f"P{t}={r_label}")
                    check_str = f" [查验链: {', '.join(items)}]"
                parts.append(f"  - {pid.replace('player_', 'P')} 跳【{label}】{check_str}")
                if raw and len(raw) < 100:
                    parts.append(f"    原话: \"{raw}\"")
        else:
            parts.append("\n【场上已跳身份（未验证公开声明）】暂无身份声明")

        # 2. 指控关系 — 谁怀疑了谁
        if memory.suspicion_evidence:
            parts.append("\n【当前指控关系（未验证指控，弱证据）】")
            for target, evidence_list in memory.suspicion_evidence.items():
                target_label = target.replace("player_", "P")
                unique_actors = list(dict.fromkeys(e.actor for e in evidence_list))
                actor_labels = [a.replace("player_", "P") for a in unique_actors]
                parts.append(f"  - {target_label} 被 {len(evidence_list)} 条指控（来自 {', '.join(actor_labels)}）")
                for e in evidence_list[-2:]:
                    parts.append(f"    {e.actor.replace('player_', 'P')}: \"{e.raw_text[:80]}\"")
        else:
            parts.append("\n【当前指控关系（未验证指控，弱证据）】暂无明确指控")

        # 3. 已验证事实 — 翻牌确认的信息
        if memory.verified_facts:
            parts.append("\n【已验证事实（翻牌确认）】")
            for vf in memory.verified_facts[-5:]:
                claimer = str(vf.get("claimer", "?")).replace("player_", "P")
                target = str(vf.get("target", "?")).replace("player_", "P")
                claimed = vf.get("claimed_result", "?")
                revealed = vf.get("revealed_role", "?")
                vtype = vf.get("type", "?")
                verification = vf.get("verification", "?")
                if verification == "matched":
                    parts.append(f"  - ✓ {claimer}查验{target}为{claimed}，翻牌确认为{revealed}（验证通过）")
                elif verification == "mismatched":
                    parts.append(f"  - ✗ {claimer}查验{target}为{claimed}，翻牌却为{revealed}（矛盾！{claimer}可能是狼人）")
                else:
                    parts.append(f"  - {vtype}: {vf}")

        # 4. 矛盾检测
        if memory.contradictions:
            parts.append("\n【⚠️ 声明矛盾】")
            for c in memory.contradictions[-3:]:
                claimer = str(c.get("claimer", "?")).replace("player_", "P")
                target = str(c.get("target", "?")).replace("player_", "P")
                claimed = c.get("claimed", "?")
                revealed = c.get("revealed", "?")
                parts.append(f"  - {claimer} 声称 {target} 是 {claimed}，但翻牌显示为 {revealed}（矛盾！）")

        # 5. 身份讨论（非自跳的讨论）
        if memory.claim_discussions:
            parts.append("\n【身份讨论（非自跳）】")
            for d in memory.claim_discussions[-5:]:
                speaker = str(d.get("speaker", "?")).replace("player_", "P")
                raw = d.get("raw_text", "")[:100]
                dtype = d.get("discussion_type", "")
                dtype_label = {
                    "discuss_other_claim": "讨论他人身份",
                    "suggest_claim": "建议跳身份",
                    "opinion_on_claim": "对身份的评价",
                    "observation": "场上观察",
                }.get(dtype, dtype)
                parts.append(f"  - {speaker}[{dtype_label}]: \"{raw}\"")

        # 6. 投票历史摘要
        if memory.vote_history:
            parts.append("\n【投票历史】")
            # 按day分组
            from collections import defaultdict
            votes_by_day = defaultdict(list)
            for v in memory.vote_history[-20:]:
                votes_by_day[v.get("day", 0)].append(v)
            for day_num in sorted(votes_by_day.keys())[-3:]:
                day_votes = votes_by_day[day_num]
                lines = []
                for v in day_votes:
                    voter = str(v.get("voter", "?")).replace("player_", "P")
                    target = str(v.get("target", "?")).replace("player_", "P")
                    lines.append(f"{voter}→{target}")
                parts.append(f"  第{day_num}天: {', '.join(lines)}")

        if obs.phase in ("day", "speech", "discussion", "vote"):
            parts.append("\n【当前发言职责】给出增量信息：回应至少一条现有观点，并补充一条新的证据或反驳。不要把自己描述成开场位/收束位。")

        return "\n".join(parts)

    def _build_enhanced_user_prompt(
        self,
        obs: AgentObservation,
        memory: MemoryState,
        analysis: Analysis,
        plan: ActionPlan,
    ) -> str:
        """构建增强的user prompt，注入结构化记忆上下文"""
        parts = [
            f"游戏ID: {obs.game_id}",
            f"第{obs.day}天, {obs.phase}阶段",
            f"你的ID: {obs.player_id}（P{obs.player_id.replace('player_', '')})",
            f"你的角色: {obs.role}",
            f"存活玩家: {obs.alive_players}",
            f"死亡玩家: {obs.dead_players}",
            f"可用行动: {obs.available_actions}",
            f"合法目标: {obs.legal_targets}",
        ]
        parts.append("【身份锁定】你只能以当前座位发言：你是本局的 P"
                    f"{obs.player_id.replace('player_', '')}，禁止自称其他号码位。")

        # 角色特定私有信息
        if obs.role == "seer" and obs.private_state.seer_results:
            chain = ", ".join(f"{t.replace('player_', 'P')}={r}" for t, r in obs.private_state.seer_results.items())
            parts.append(f"\n【你的查验结果（仅自己知道）】{chain}")
            parts.append("⚠️ 你只能报告你实际查验过的结果，不能编造未查验玩家的身份！")

        elif obs.role == "werewolf" and obs.private_state.known_teammates:
            tms = [t.replace("player_", "P") for t in obs.private_state.known_teammates]
            parts.append(f"\n【你的狼队友】{', '.join(tms)}")
            parts.append("⚠️ 发言时必须完全以好人视角说话，绝不能暴露狼队友！")

        elif obs.role == "witch":
            ws = obs.private_state.witch_state
            parts.append(f"\n【你的药物状态】解药: {'有' if ws.get('has_antidote') else '无'}, 毒药: {'有' if ws.get('has_poison') else '无'}")
            if ws.get("night_kill_target"):
                parts.append(f"  昨夜刀口: {str(ws['night_kill_target']).replace('player_', 'P')}")

        elif obs.role == "guard":
            gs = obs.private_state.guard_state
            if gs.get("last_guard_target"):
                parts.append(f"\n【守卫记录】上次守护: {str(gs['last_guard_target']).replace('player_', 'P')}（不能连守）")

        elif obs.role == "hunter":
            hs = obs.private_state.hunter_state
            parts.append(f"\n【猎人状态】开枪能力: {'有' if hs.get('has_shoot_ability') else '已使用'}")

        # 注入结构化记忆上下文
        memory_context = self._build_memory_context(obs, memory)
        parts.append(f"\n{memory_context}")

        if obs.phase == "discussion":
            parts.append("\n【讨论阶段提示】")
            parts.append("这是自由讨论微回合，不是完整轮次发言；请围绕系统给定topic进行短发言。")
            parts.append("未验证公开声明与未验证指控只能作为弱证据，不能直接当事实。")
            discussion_topic = obs.identity_state.get("discussion_topic")
            discussion_target = obs.identity_state.get("discussion_target")
            discussion_intent = obs.identity_state.get("discussion_intent")
            discussion_turn_id = obs.identity_state.get("discussion_turn_id")
            if discussion_topic:
                parts.append(f"当前topic: {discussion_topic}")
            if discussion_target:
                parts.append(f"当前互动对象: {discussion_target}")
            if discussion_intent:
                parts.append(f"当前意图: {discussion_intent}")
            if discussion_turn_id:
                parts.append(f"当前回合ID: {discussion_turn_id}")
            if discussion_intent == "defense":
                parts.append("你当前是被回应方，第一句话必须先正面解释被质疑点。")
            else:
                parts.append("你当前是提问/追问方，先指出具体矛盾，再给一个可执行结论。")

        long_term_context = self._build_long_term_memory_context(obs)
        if long_term_context:
            parts.append(f"\n{long_term_context}")
            self.memory_retriever.record_prompt_injection(obs.game_id, obs.agent_id, obs.long_term_memory or {})

        # 近5条原始发言（去重于memory context之上）
        if obs.public_state.recent_messages:
            parts.append("\n【最近原始发言】")
            for msg in obs.public_state.recent_messages[-5:]:
                parts.append(f"  {msg}")

        # 策略建议（来自analysis）
        parts.append("\n【RolePolicy建议（仅供参考，可选择不同合法行动）】")
        parts.append(self._policy_suggestion_text(plan))
        if analysis.recommended_action_basis:
            parts.append("\n【策略建议（基于场上分析）】")
            for rec in analysis.recommended_action_basis:
                parts.append(f"  - {rec}")

        if obs.phase == "discussion":
            parts.append("\n【自由讨论规则】")
            parts.append("- 你可以回应质疑、追问他人或给出投票前态度，但必须围绕当前topic。")
            parts.append("- 必须区分已验证事实、未验证声明和未验证指控。")
            parts.append("- 不能把跨局记忆当成本局身份事实。")
            parts.append("- 发言长度控制在20-60字，优先短句：先回应，再补一条证据或反驳。")
            parts.append("- 禁止复读上一轮原话；如果重复观点，必须新增一个具体依据。")

        # 输出格式
        parts.append("\n请输出你的决策（仅JSON，不要任何额外文字）:")

        if plan.action_type == "speak":
            parts.append('{"action_type":"speak","public_message":"我认为P3的发言有矛盾，他声称是预言家但查验链只有一人，可疑。","reason_summary":"根据场上已跳身份分析"}')
            if obs.phase == "discussion":
                parts[-1] = '{"action_type":"discuss","target":"对话对象player_id","intent":"defense","topic":"当前topic原文","discussion_turn_id":"当前回合ID","public_message":"我回应一下这个质疑：...","reason_summary":"基于公开信息回应"}'
            parts.append("\n⚠️ 发言要求:")
            parts.append("  1. 必须回应场上已跳身份和指控——不能自顾自说")
            parts.append("  2. 如果有玩家跳了身份，你必须对此表态（相信/怀疑/不确定）")
            parts.append("  3. 必须提供增量信息：回应一条现有观点，并补充一条新的证据或反驳。")
            parts.append("  4. 你的public_message只能包含好人视角的发言")
            parts.append("  5. field名必须用action_type（不是actions不是action），public_message必须有实际内容")
            if obs.phase == "discussion":
                parts.append("  6. discussion阶段优先使用 action_type=discuss，并填写 target/intent/topic/discussion_turn_id。")
        elif plan.action_type in ("kill", "check", "heal", "poison", "guard", "shoot", "vote"):
            parts.append(f'{{"action_type":"{plan.action_type}","target":"目标ID","reason_summary":"理由"}}')
        elif plan.action_type == "pass":
            parts.append('{"action_type":"pass","reason_summary":"跳过理由"}')

        return "\n".join(parts)

    def _build_long_term_memory_context(self, obs: AgentObservation) -> str:
        memory = obs.long_term_memory or {}
        sections = []
        sections.append("=== 长期记忆（跨局经验，仅供参考，不能作为本局身份事实） ===")
        sections.append("规则：不得把历史身份信息用于推断本局身份；对手风格只代表习惯，不代表阵营。")

        def short(content: str) -> str:
            sanitized = self._sanitize_long_term_memory_text(content or "", obs.player_id)
            return sanitized[:120]

        for title, key in (
            ("自我经验", "self_lessons"),
            ("当前角色经验", "role_lessons"),
            ("对手风格", "opponent_style_notes"),
        ):
            if key == "opponent_style_notes" and obs.phase not in ("speech", "discussion"):
                continue
            items = (memory.get(key) or [])[:3]
            if not items:
                continue
            sections.append(f"【{title}】")
            for item in items:
                memory_id = item.get("memory_id") or item.get("lesson_id") or "N/A"
                content = item.get("content")
                if not content and item.get("notes"):
                    content = "；".join(item.get("notes", [])[:2])
                sections.append(f"- memory_id={memory_id}: {short(content)}")

        return "\n".join(sections) if len(sections) > 2 else ""

    def _sanitize_long_term_memory_text(self, text: str, player_id: str) -> str:
        """清洗跨局记忆中的旧座位自我指代，降低串位风险。"""
        if not text:
            return text
        current_seat = player_id.replace("player_", "")
        # 仅在第一人称场景下替换“我 + 座位号”类表述，保留他人座位引用用于推理。
        pattern = re.compile(r"我(?:是|就是|作为|当时是|担任)?\s*(?:player_|P|p)?\s*(\d{1,2})\s*号?(?:位)?")

        def repl(match: re.Match) -> str:
            seat = match.group(1)
            if seat == current_seat:
                return f"我（当前为P{current_seat}）"
            return "我（历史座位信息已省略）"

        return pattern.sub(repl, text)

    def _get_context_from_phase(self, phase: str) -> str:
        """根据阶段获取LLM context类型"""
        context_map = {
            "night": "kill",
            "speech": "speak",
            "discussion": "speak",
            "vote": "vote",
            "hunter_shoot": "shoot",
        }
        return context_map.get(phase, "default")

    def _parse_and_validate(
        self,
        raw_output: Optional[str],
        observation: AgentObservation,
        memory: MemoryState,
        action_parser,
        true_state: Any,
        phase: str,
    ) -> tuple[Any, int, bool]:
        """解析LLM输出并校验，支持重试和修复"""
        if action_parser is None:
            return self._generate_fallback_action(observation), 0, True

        try:
            from ...game.models import Observation as PydanticObservation, ActionType
            from ...game.role_manager import Role, Team

            pydantic_obs = PydanticObservation(
                game_id=observation.game_id,
                player_id=observation.player_id,
                day=observation.day,
                phase=observation.phase,
                role=Role(observation.role),
                team=Team(observation.team),
                alive_players=observation.alive_players,
                dead_players=observation.dead_players,
                public_history=[],
                private_history=[],
                available_actions=[ActionType(a) for a in observation.available_actions],
                legal_targets=observation.legal_targets,
                task_instruction="",
                output_schema={},
                role_specific_info={},
            )

            action, retry_count, fallback_used = action_parser.parse(
                raw_output or "",
                pydantic_obs,
                retry_on_failure=False,
                max_retries=0,
                allow_wolf_kill_teammate=self.fallback_policy.allow_wolf_kill_teammate,
            )
            return action, retry_count, fallback_used

        except Exception:
            # P0-5: manual_json_recovery — 标记为 repair
            action_data = self._manual_parse_json(raw_output or "")
            if action_data:
                validation = self.action_validator.validate(action_data, observation, memory)
                if validation.ok:
                    action = self._dict_to_action(action_data, observation)
                    action = self._mark_manual_recovery(action, action_data)
                    return action, 0, False

            return self._generate_fallback_action(observation), 0, True

    def _enforce_public_message_safety(self, action: Any, observation: AgentObservation, memory: MemoryState):
        """执行前硬防线：公开发言不得泄露私有身份或队友信息。"""
        if action is None:
            return action

        action_data = self._action_to_dict(action)
        if not action_data.get("public_message"):
            return action

        validation = self.action_validator.validate(action_data, observation, memory)
        leak_errors = [
            error for error in validation.errors
            if self._is_public_message_leak_error(error)
        ]
        if not leak_errors:
            return action

        safe_message = self._safe_public_message(observation)
        original_action = getattr(action, "original_action", None) or dict(action_data)
        modified_fields = list(getattr(action, "modified_fields", []) or [])
        if "public_message" not in modified_fields:
            modified_fields.append("public_message")
        warnings = list(getattr(action, "warnings", []) or [])
        warnings.extend(leak_errors)

        action.public_message = safe_message
        action.action_source = "deterministic_repair"
        action.repair_applied = True
        action.modified_fields = modified_fields
        action.repair_reason = "public_message_private_info_leak"
        action.original_action = original_action
        action.warnings = warnings
        action.validation_errors = list(getattr(action, "validation_errors", []) or []) + leak_errors
        action.final_action = {
            **action_data,
            "public_message": safe_message,
        }
        return action

    @staticmethod
    def _is_public_message_leak_error(error: str) -> bool:
        leak_markers = (
            "public_message泄露",
            "不可见信息",
            "私有信息",
            "未公开信息",
            "查验信息",
            "未公开行动信息",
        )
        return any(marker in error for marker in leak_markers)

    @staticmethod
    def _action_to_dict(action: Any) -> dict:
        action_type = getattr(action, "action_type", None)
        if hasattr(action_type, "value"):
            action_type = action_type.value
        return {
            "action_type": action_type or (action.get("action_type") if isinstance(action, dict) else ""),
            "target": getattr(action, "target", None) if not isinstance(action, dict) else action.get("target"),
            "public_message": getattr(action, "public_message", None) if not isinstance(action, dict) else action.get("public_message"),
            "discussion_type": getattr(action, "discussion_type", None) if not isinstance(action, dict) else action.get("discussion_type"),
            "intent": getattr(action, "intent", None) if not isinstance(action, dict) else action.get("intent"),
            "topic": getattr(action, "topic", None) if not isinstance(action, dict) else action.get("topic"),
            "discussion_turn_id": getattr(action, "discussion_turn_id", None) if not isinstance(action, dict) else action.get("discussion_turn_id"),
            "reason_summary": getattr(action, "reason_summary", "") if not isinstance(action, dict) else action.get("reason_summary", ""),
        }

    @staticmethod
    def _safe_public_message(observation: AgentObservation) -> str:
        if observation.phase == "discussion":
            return "我只基于公开发言和票型继续讨论，先不暴露任何未公开信息。"
        return "我先基于公开发言和票型继续观察，不暴露任何未公开信息。"

    def _mark_manual_recovery(self, action, action_data: dict):
        """P0-5: 标记 manual_json_recovery"""
        action.action_source = "parser_repair"
        action.repair_applied = True
        action.repair_reason = "json_parse_error"
        action.modified_fields = []
        action.original_action = action_data
        action.final_action = {
            "action_type": action.action_type.value if hasattr(action.action_type, 'value') else str(action.action_type),
            "target": action.target,
            "public_message": action.public_message,
            "discussion_type": getattr(action, "discussion_type", None),
            "intent": getattr(action, "intent", None),
            "topic": getattr(action, "topic", None),
            "discussion_turn_id": getattr(action, "discussion_turn_id", None),
            "reason_summary": action.reason_summary,
        }
        action.warnings = action.warnings or []
        return action

    def _manual_parse_json(self, raw_output: str) -> Optional[dict]:
        """手工JSON解析，针对DSv4 Flash常见问题优化"""
        import re

        if not raw_output or not raw_output.strip():
            return None

        text = raw_output.strip()

        # 尝试1: 直接解析
        try:
            parsed = json.loads(text)
            return self._normalize_manual_action_data(parsed)
        except json.JSONDecodeError:
            pass

        # 尝试2: 提取markdown代码块
        match = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(1).strip())
                return self._normalize_manual_action_data(parsed)
            except json.JSONDecodeError:
                pass

        # 尝试3: 提取第一个{...}块
        brace_match = re.search(r'\{.*\}', text, re.DOTALL)
        if brace_match:
            try:
                parsed = json.loads(brace_match.group())
                return self._normalize_manual_action_data(parsed)
            except json.JSONDecodeError:
                pass

        # 尝试4: 修复常见问题
        cleaned = text
        cleaned = re.sub(r',\s*([}\]])', r'\1', cleaned)  # 移除尾部逗号
        cleaned = re.sub(r'(?<!\\)"([^"]*?)(?<!\\)"', r'"\1"', cleaned)  # 修复引号
        try:
            parsed = json.loads(cleaned)
            return self._normalize_manual_action_data(parsed)
        except json.JSONDecodeError:
            pass

        return None

    @staticmethod
    def _normalize_manual_action_data(action_data: dict) -> dict:
        if not isinstance(action_data, dict):
            return action_data
        if not action_data.get("action_type"):
            for key in ("type", "action", "actions"):
                if action_data.get(key):
                    action_data["action_type"] = action_data.get(key)
                    break
        if not action_data.get("public_message"):
            for key in ("content", "message", "speech", "text"):
                if isinstance(action_data.get(key), str) and action_data.get(key).strip():
                    action_data["public_message"] = action_data.get(key)
                    break
        return action_data

    def _dict_to_action(self, action_data: dict, observation: AgentObservation):
        """将dict转为Action对象（简化版，含 ActionResolution 元数据）"""
        from ...game.models import Action, ActionType

        at_value = action_data.get("action_type", "pass")
        try:
            at = ActionType(at_value)
        except ValueError:
            at = ActionType.PASS

        final_action_dict = {
            "action_type": at.value,
            "target": action_data.get("target"),
            "public_message": action_data.get("public_message"),
            "discussion_type": action_data.get("discussion_type"),
            "intent": action_data.get("intent"),
            "topic": action_data.get("topic"),
            "discussion_turn_id": action_data.get("discussion_turn_id"),
            "reason_summary": action_data.get("reason_summary", ""),
        }

        return Action(
            player_id=observation.player_id,
            action_type=at,
            target=action_data.get("target"),
            public_message=action_data.get("public_message"),
            discussion_type=action_data.get("discussion_type"),
            intent=action_data.get("intent"),
            topic=action_data.get("topic"),
            discussion_turn_id=action_data.get("discussion_turn_id"),
            reason_summary=action_data.get("reason_summary", ""),
            confidence=0.7,
            raw_output=json.dumps(action_data, ensure_ascii=False),
            is_fallback=False,
            parsed_success=True,
            validation_errors=[],
            action_source="llm_raw",
            repair_applied=False,
            modified_fields=[],
            repair_reason=None,
            original_action=None,
            final_action=final_action_dict,
            warnings=[],
        )

    def _generate_fallback_action(self, observation: AgentObservation):
        """生成fallback行动，使用统一FallbackPolicy (P0-6)"""
        from ...game.models import Action, ActionType

        wolf_teammates = observation.private_state.known_teammates if hasattr(observation, 'private_state') else []

        fb = self.fallback_policy.generate(
            player_id=observation.player_id,
            available_actions=observation.available_actions,
            legal_targets=observation.legal_targets,
            role=observation.role,
            reason="AgentHarness fallback",
            wolf_teammates=wolf_teammates,
        )

        try:
            at = ActionType(fb['action_type'])
        except (ValueError, KeyError):
            at = ActionType.PASS

        return Action(
            player_id=observation.player_id,
            action_type=at,
            target=fb.get('target'),
            public_message=fb.get('public_message'),
            reason_summary=fb.get('reason_summary', 'AgentHarness fallback'),
            confidence=0.3,
            raw_output="",
            is_fallback=True,
            parsed_success=False,
            validation_errors=["AgentHarness fallback action"],
            action_source="hard_fallback",
            repair_applied=False,
            modified_fields=[],
            repair_reason="unknown_error",
            original_action=None,
            final_action={
                "action_type": at.value,
                "target": fb.get('target'),
                "public_message": fb.get('public_message'),
                "reason_summary": fb.get('reason_summary', ''),
            },
            warnings=[],
        )

    # ================================================================
    # Post-Game: Review & Patches
    # ================================================================

    def generate_review(self, game_id: str, winner: str) -> AgentReview:
        """生成赛后复盘报告"""
        traces = self.reflection_engine.get_traces(game_id)
        memories = {pid: self.memory_store.get(pid) for pid in self.memory_store._stores}

        review = self.review_engine.review(game_id, winner, traces, memories)
        return review

    def generate_patches(self, review: AgentReview) -> list:
        """生成改进建议"""
        return self.patch_suggester.generate(review)

    def save_review_and_patches(self, game_id: str, winner: str,
                                summary: dict = None) -> tuple[str, str]:
        """保存复盘报告、patch建议，并提炼长期记忆"""
        import os
        os.makedirs(self.log_dir, exist_ok=True)

        review = self.generate_review(game_id, winner)

        review_path = os.path.join(self.log_dir, f"{game_id}_agent_review.json")
        with open(review_path, "w", encoding="utf-8") as f:
            json.dump(review.to_dict(), f, indent=2, ensure_ascii=False)

        suggestions = self.generate_patches(review)
        patch_path = self.patch_suggester.save(suggestions, game_id)

        # 局后将review提炼为跨局长期记忆
        traces = self.reflection_engine.get_traces(game_id)
        mem_result = self.consolidate_memories(
            game_id, winner, review, summary=summary,
            decision_traces=[t.to_dict() if hasattr(t, 'to_dict') else t for t in traces],
        )
        if mem_result:
            total_lessons = sum(
                len(v.get("new_self_lessons", [])) + len(v.get("new_role_lessons", []))
                for v in mem_result.values()
            )
            print(f"[Memory] 从本局提炼 {total_lessons} 条长期经验，涉及 {len(mem_result)} 个agent")

        if self.logger:
            self._log_event("agent_review_generated", game_id, 0, "", "",
                            "", f"path={review_path}")
            self._log_event("agent_patch_suggestions_generated", game_id, 0, "", "",
                            "", f"path={patch_path}")

        return review_path, patch_path

    def consolidate_memories(self, game_id: str, winner: str,
                             agent_review: AgentReview,
                             summary: dict = None,
                             decision_traces: list = None) -> dict:
        """局后将review提炼为长期记忆"""
        if not self.current_assignment:
            return {}

        return self.memory_consolidator.consolidate(
            game_id=game_id,
            assignment=self.current_assignment,
            agent_review=agent_review.to_dict() if hasattr(agent_review, 'to_dict') else agent_review,
            patch_suggestions=[],
            summary=summary or {"game_id": game_id, "winner": winner},
            decision_traces=decision_traces or [],
        )

    def reset(self):
        """重置harness状态（新游戏开始时调用）"""
        self.memory_store.reset_all()
        self.reflection_engine.reset()

    def _log_event(self, event_type: str, game_id: str, day: int, phase: str,
                   player_id: str, role: str, summary: str):
        """记录harness事件到logger"""
        if self.logger and hasattr(self.logger, 'log_event'):
            self.logger.log_event(
                event_type=event_type,
                game_id=game_id,
                player_id=player_id,
                phase=None,
                day=day,
                payload={
                    "phase": phase,
                    "role": role,
                    "summary": summary,
                },
                visibility="debug",
            )

    def _log_agent_decision_event(
        self,
        game_id: str,
        day: int,
        phase: str,
        player_id: str,
        agent_id: str,
        role: str,
        observation_hash: str,
        plan: ActionPlan,
        raw_output: Optional[str],
        action_dict: dict,
        action_source: str,
        repair_reason: Optional[str],
        fallback_used: bool,
        confidence: float,
        reasoning_summary: str,
        long_term_memory: dict,
    ) -> None:
        memory_ids = []
        for key in ("self_lessons", "role_lessons", "opponent_style_notes"):
            for item in (long_term_memory or {}).get(key, []) or []:
                memory_id = item.get("memory_id") or item.get("lesson_id")
                if memory_id:
                    memory_ids.append(memory_id)

        payload = {
            "agent_id": agent_id,
            "player_id": player_id,
            "role": role,
            "phase": phase,
            "observation_hash": observation_hash,
            "policy_suggestion": {
                "suggested_action_type": plan.action_type,
                "suggested_target": plan.target,
                "suggested_reason": plan.reasoning or plan.plan_reason,
                "confidence": plan.plan_confidence,
            },
            "llm_raw_output": raw_output,
            "parsed_action": action_dict,
            "final_action": action_dict,
            "action_source": action_source,
            "repair_reason": repair_reason,
            "fallback_reason": repair_reason if fallback_used else None,
            "fallback_used": fallback_used,
            "confidence": confidence,
            "reasoning_summary": reasoning_summary,
            "memory_ids_used": memory_ids,
        }

        if self.logger and hasattr(self.logger, "log_event"):
            self.logger.log_event(
                event_type="agent_decision",
                game_id=game_id,
                player_id=agent_id,
                phase=phase,
                day=day,
                payload=payload,
                visibility="debug",
            )
            if repair_reason:
                self.logger.log_event(
                    event_type="action_repair",
                    game_id=game_id,
                    player_id=agent_id,
                    phase=phase,
                    day=day,
                    payload={
                        "actor_id": agent_id,
                        "repair_reason": repair_reason,
                        "original_action": raw_output,
                        "action_source": action_source,
                        "final_action": action_dict,
                    },
                    visibility="debug",
                )
            if fallback_used:
                self.logger.log_event(
                    event_type="action_fallback",
                    game_id=game_id,
                    player_id=agent_id,
                    phase=phase,
                    day=day,
                    payload={
                        "actor_id": agent_id,
                        "fallback_reason": repair_reason or "unknown_error",
                        "original_action": raw_output,
                        "repaired_action": action_dict,
                        "action_source": action_source,
                    },
                    visibility="debug",
                )

    def _log_action_resolution_event(
        self,
        game_id: str,
        day: int,
        phase: str,
        player_id: str,
        agent_id: str,
        action_source: str,
        original_action: Optional[dict],
        final_action: dict,
        modified_fields: list,
        validation_errors: list,
        warnings: list,
        repair_reason: Optional[str],
    ):
        """P0-9: 记录 action_resolution_event"""
        import os as _os
        try:
            event = {
                "game_id": game_id,
                "day": day,
                "phase": phase,
                "player_id": player_id,
                "agent_id": agent_id,
                "action_source": action_source,
                "original_action": original_action,
                "final_action": final_action,
                "modified_fields": modified_fields,
                "validation_errors": validation_errors,
                "warnings": warnings,
                "repair_reason": repair_reason,
            }
            log_dir = self.log_dir or "logs"
            _os.makedirs(log_dir, exist_ok=True)
            event_path = f"{log_dir}/{game_id}_action_resolution_events.jsonl"
            with open(event_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        except Exception:
            pass  # 日志失败不应影响游戏
