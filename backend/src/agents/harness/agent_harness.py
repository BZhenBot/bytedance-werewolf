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

    def set_seat_assignment(self, assignment: GameSeatAssignment):
        """设置当前局的座位分配"""
        self.current_assignment = assignment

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
        memory = self.memory_store.get(player_id)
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

        # ================================================================
        # Stage 7: Build Decision Trace
        # ================================================================
        validation_result = ValidationResult(
            ok=not fallback_used,
            errors=[] if not fallback_used else ["fallback used"],
        )

        action_dict = {
            "action_type": action.action_type.value if hasattr(action, 'action_type') else action.get("action_type", ""),
            "target": action.target if hasattr(action, 'target') else action.get("target"),
            "public_message": action.public_message if hasattr(action, 'public_message') else action.get("public_message"),
            "reason_summary": action.reason_summary if hasattr(action, 'reason_summary') else action.get("reason_summary", ""),
            "is_fallback": fallback_used,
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
        )

        if self.logger:
            self._log_event("agent_decision_trace", game_id, day, phase, player_id,
                            observation.role, f"action={action_dict['action_type']}, "
                            f"fallback={fallback_used}, retries={retry_count}, "
                            f"latency={total_latency}ms")

        # ================================================================
        # Stage 8: Update Memory with Action Result
        # ================================================================
        memory = self.memory_updater.apply_action_result(memory, trace)
        self.memory_store.save(player_id, memory)

        return {
            "action": action,
            "trace": trace,
            "observation": observation,
            "analysis": analysis,
            "plan": plan,
        }

    def _build_identity_state(self, agent_id: str) -> dict:
        """构建 identity_state for AgentObservation，包含 profile"""
        identity = self.identity_manager.get_identity(agent_id)
        profile = self.profile_manager.get_or_create(agent_id)

        result = {
            "agent_id": agent_id,
            "generation": identity.generation if identity else 1,
            "profile_version": identity.profile_version if identity else "1.0",
            "profile": profile.to_dict() if profile else {},
        }
        if identity and identity.display_name:
            result["display_name"] = identity.display_name
        return result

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
        """构建增强的system prompt，注入分析和策略

        针对DSv4 Flash优化：明确要求JSON格式，提供清晰的输出约束
        """
        parts = [
            "你是一名专业的狼人杀玩家。请严格按照要求输出JSON格式的结果。",
            "",
            f"你的角色：{obs.role}",
            f"你的阵营：{obs.team}",
            f"当前阶段：{obs.phase}",
            "",
        ]

        # 注入关键事实
        if analysis.key_facts:
            parts.append("## 关键事实（已确认）")
            for fact in analysis.key_facts[-5:]:
                parts.append(f"- {fact}")
            parts.append("")

        # 注入当前焦点
        if analysis.current_focus:
            parts.append(f"## 当前焦点玩家: {', '.join(analysis.current_focus)}")
            if analysis.agenda_initiators:
                parts.append(f"- 议程发起者: {', '.join(analysis.agenda_initiators)}")
            if analysis.echoers:
                parts.append(f"- 复述者: {', '.join(analysis.echoers)}")
            parts.append("")

        # 注入可疑/可信玩家
        if analysis.suspicious_players:
            parts.append("## 可疑玩家")
            for pid, reasons in list(analysis.suspicious_players.items())[:5]:
                parts.append(f"- {pid}: {'; '.join(reasons[:2])}")
            parts.append("")

        if analysis.trusted_players:
            parts.append("## 可信玩家")
            for pid, reason in analysis.trusted_players.items():
                parts.append(f"- {pid}: {reason}")
            parts.append("")

        # 注入风险提示
        if analysis.risk_notes:
            parts.append("## 风险提示")
            for note in analysis.risk_notes:
                parts.append(f"- {note}")
            parts.append("")

        # 注入议程操控警告（P2）
        if analysis.possible_manipulation:
            parts.append("## ⚠️ 可能的议程操控（请谨慎对待）")
            for pm in analysis.possible_manipulation:
                parts.append(f"- {pm.get('reason', '')}")
                parts.append(f"  发起者: {pm.get('initiator', '?')}, 复述者: {', '.join(pm.get('echoers', []))}")
                parts.append(f"  独立证据: {pm.get('independent_evidence_count', 0)}条")
            parts.append("如果多人连续攻击同一玩家但没有新证据，该玩家可能是抗推位。")
            parts.append("请优先分析谁最早制造焦点、谁只是复述。")
            parts.append("")

        # 注入策略建议
        if analysis.recommended_action_basis:
            parts.append("## 策略建议")
            for rec in analysis.recommended_action_basis:
                parts.append(f"- {rec}")
            parts.append("")

        # 约束条件
        if constraints:
            parts.append("## 硬性约束（必须遵守）")
            for c in constraints:
                parts.append(f"- {c}")
            parts.append("")

        # 狼人额外约束：public_message必须纯好人视角
        if obs.role == "werewolf":
            parts.append("## 狼人发言硬性约束（极其重要，违反将导致行动被拒绝）")
            parts.append("public_message 必须完全使用好人视角表达，你是\"村民\"身份在发言。")
            parts.append("绝对禁止的表述（包括但不限于）：")
            parts.append('- "作为狼人"')
            parts.append('- "我是狼" / "我是狼人" / "我们狼人" / "我们狼队"')
            parts.append('- "狼队友" / "保护队友" / "保护狼队友"')
            parts.append('- "抗推好人" / "带偏好人"')
            parts.append('- "夜里刀" / "刀掉" / "今晚刀"')
            parts.append('- 任何透露狼人身份或狼队策略的表述')
            parts.append("你的内部策略和狼队利益考量只能记录在 reason_summary 中，绝不能进入 public_message。")
            parts.append("")

        # 长期记忆中的对手风格（非身份证据）
        opponent_notes = obs.long_term_memory.get("opponent_style_notes", []) if obs.long_term_memory else []
        if opponent_notes:
            parts.append("## 历史风格参考（⚠️ 以下仅为历史游戏风格观察，非本局身份信息）")
            parts.append("这些信息仅反映过去游戏中的行为风格，不能作为身份判断依据。")
            parts.append("不要使用这些信息推断任何玩家在本局的身份或角色。")
            for note in opponent_notes:
                agent = note.get("agent_id", "?")
                observed = note.get("observed_style", {})
                text_notes = note.get("notes", [])
                style_desc = ", ".join(f"{k}={v}" for k, v in observed.items())
                parts.append(f"- {agent}: 风格({style_desc})")
                if text_notes:
                    for tn in text_notes[:1]:
                        parts.append(f"  备注: {tn}")
            parts.append("")

        # DSv4 Flash特定：强调JSON格式
        parts.append("## 输出要求（极其重要）")
        parts.append("1. 只输出一个标准JSON对象，以 `{` 开头，以 `}` 结尾")
        parts.append("2. 使用英文双引号 \" 包裹所有键和字符串值，禁止使用中文引号")
        parts.append("3. JSON必须包含所有必需字段：action_type, target, public_message, reason_summary")
        parts.append("4. 禁止将JSON包裹在markdown代码块中（禁止 ```json ... ```）")
        parts.append("5. 禁止在JSON前后添加任何额外解释、备注或说明文字")
        parts.append("6. action_type必须从可用行动中选择")
        parts.append("7. target必须从合法目标列表中选择，若无需目标则设为null")

        return "\n".join(parts)

    def _build_enhanced_user_prompt(
        self,
        obs: AgentObservation,
        memory: MemoryState,
        analysis: Analysis,
        plan: ActionPlan,
    ) -> str:
        """构建增强的user prompt"""
        parts = [
            f"游戏ID: {obs.game_id}",
            f"第{obs.day}天, {obs.phase}阶段",
            f"你的ID: {obs.player_id}",
            f"存活玩家: {obs.alive_players}",
            f"死亡玩家: {obs.dead_players}",
            f"可用行动: {obs.available_actions}",
            f"合法目标: {obs.legal_targets}",
        ]

        # 近5条消息
        if obs.public_state.recent_messages:
            parts.append("\n最近发言:")
            for msg in obs.public_state.recent_messages[-5:]:
                parts.append(f"  {msg}")

        # 投票历史
        if memory.vote_history:
            recent_votes = memory.vote_history[-5:]
            parts.append("\n最近投票:")
            for v in recent_votes:
                parts.append(f"  day{v.get('day', '?')}: {v.get('voter', '?')} → {v.get('target', '?')}")

        # 输出格式
        parts.append("\n请输出你的决策（仅JSON）:")

        if plan.action_type == "speak":
            parts.append('{"action_type":"speak","public_message":"你的发言","reason_summary":"理由"}')
        elif plan.action_type in ("kill", "check", "heal", "poison", "guard", "shoot", "vote"):
            parts.append(f'{{"action_type":"{plan.action_type}","target":"目标ID","reason_summary":"理由"}}')
        elif plan.action_type == "pass":
            parts.append('{"action_type":"pass","reason_summary":"跳过理由"}')

        return "\n".join(parts)

    def _get_context_from_phase(self, phase: str) -> str:
        """根据阶段获取LLM context类型"""
        context_map = {
            "night": "kill",
            "speech": "speak",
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
        """解析LLM输出并校验，支持重试和修复

        针对DSv4 Flash优化：更鲁棒的JSON提取
        """
        if action_parser is None:
            return self._generate_fallback_action(observation), 0, True

        # 使用现有的ActionParser（需要构造Observation Pydantic对象）
        # 如果无法使用，则自己做JSON解析和校验
        try:
            # 尝试用现有ActionParser
            from ...game.models import Observation as PydanticObservation, ActionType
            from ...game.role_manager import Role, Team

            # 构造Pydantic Observation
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
                retry_on_failure=True,
                max_retries=2,
            )
            return action, retry_count, fallback_used

        except Exception:
            # Fallback: 自己做JSON解析
            action_data = self._manual_parse_json(raw_output or "")
            if action_data:
                validation = self.action_validator.validate(action_data, observation, memory)
                if validation.ok:
                    return self._dict_to_action(action_data, observation), 0, False

            return self._generate_fallback_action(observation), 0, True

    def _manual_parse_json(self, raw_output: str) -> Optional[dict]:
        """手工JSON解析，针对DSv4 Flash常见问题优化"""
        import re

        if not raw_output or not raw_output.strip():
            return None

        text = raw_output.strip()

        # 尝试1: 直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 尝试2: 提取markdown代码块
        match = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass

        # 尝试3: 提取第一个{...}块
        brace_match = re.search(r'\{.*\}', text, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group())
            except json.JSONDecodeError:
                pass

        # 尝试4: 修复常见问题
        cleaned = text
        cleaned = re.sub(r',\s*([}\]])', r'\1', cleaned)  # 移除尾部逗号
        cleaned = re.sub(r'(?<!\\)"([^"]*?)(?<!\\)"', r'"\1"', cleaned)  # 修复引号
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass

        return None

    def _dict_to_action(self, action_data: dict, observation: AgentObservation):
        """将dict转为Action对象（简化版）"""
        from ...game.models import Action, ActionType

        at_value = action_data.get("action_type", "pass")
        try:
            at = ActionType(at_value)
        except ValueError:
            at = ActionType.PASS

        return Action(
            player_id=observation.player_id,
            action_type=at,
            target=action_data.get("target"),
            public_message=action_data.get("public_message"),
            reason_summary=action_data.get("reason_summary", ""),
            confidence=0.7,
            raw_output=json.dumps(action_data, ensure_ascii=False),
            is_fallback=False,
            parsed_success=True,
            validation_errors=[],
        )

    def _generate_fallback_action(self, observation: AgentObservation):
        """生成fallback行动"""
        from ...game.models import Action, ActionType

        at = ActionType.PASS
        if observation.available_actions:
            try:
                at = ActionType(observation.available_actions[0])
            except ValueError:
                at = ActionType.PASS

        target = None
        if at in (ActionType.KILL, ActionType.CHECK, ActionType.HEAL, ActionType.POISON,
                   ActionType.GUARD, ActionType.SHOOT, ActionType.VOTE):
            if observation.legal_targets:
                target = observation.legal_targets[0]

        public_message = None
        if at == ActionType.SPEAK:
            public_message = "我是好人，目前信息不多，继续观察局势。"

        return Action(
            player_id=observation.player_id,
            action_type=at,
            target=target,
            public_message=public_message,
            reason_summary="AgentHarness fallback",
            confidence=0.3,
            raw_output="",
            is_fallback=True,
            parsed_success=False,
            validation_errors=["AgentHarness fallback action"],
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
            self.logger.log_event(game_id, event_type, {
                "day": day,
                "phase": phase,
                "player_id": player_id,
                "role": role,
                "summary": summary,
            })
