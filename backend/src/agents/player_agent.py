from typing import Dict, Any, Optional
import time
import json

from .base_agent import Agent as LegacyAgent
from .llm_integration import llm_client
from .prompt_builder import PromptBuilder
from .action_parser import ActionParser
from ..game.models import Observation, Action, LLMIOEntry
from ..game.role_manager import Role, Team
from ..logs.game_logger import GameLogger


class PlayerAgent:
    """统一PlayerAgent，所有角色都使用这个类，通过Prompt动态区分角色行为

    支持两种模式：
    1. Harness模式（默认）：AgentHarness.run_turn() 提供可观测、可复盘的运行时
    2. Legacy模式：使用旧角色Agent（硬编码决策逻辑）
    3. 原始模式（harness=None）：直接 PromptBuilder → LLM → ActionParser
    """

    def __init__(
        self,
        player_id: str,
        role: Role,
        logger: Optional[GameLogger] = None,
        use_legacy_agent: bool = False,
        harness: Optional[Any] = None,  # AgentHarness instance
    ):
        self.player_id = player_id
        self.role = role
        self.team = Team.WEREWOLF if role == Role.WEREWOLF else Team.GOOD
        self.logger = logger
        self.use_legacy_agent = use_legacy_agent
        self.harness = harness

        # 兼容旧的Agent实现，作为fallback
        if use_legacy_agent:
            self.legacy_agent = self._create_legacy_agent(role, player_id, logger)
        else:
            self.legacy_agent = None

        # 私有历史记录，只有当前Agent能访问
        self.private_history: list[Dict[str, Any]] = []

    def _create_legacy_agent(self, role: Role, player_id: str, logger: Optional[GameLogger]) -> LegacyAgent:
        """创建旧版角色Agent，用于兼容"""
        if role == Role.WEREWOLF:
            from .werewolf_agent import WerewolfAgent
            return WerewolfAgent(player_id, logger)
        elif role == Role.SEER:
            from .seer_agent import SeerAgent
            return SeerAgent(player_id, logger)
        elif role == Role.WITCH:
            from .witch_agent import WitchAgent
            return WitchAgent(player_id, logger)
        elif role == Role.HUNTER:
            from .hunter_agent import HunterAgent
            return HunterAgent(player_id, logger)
        elif role == Role.GUARD:
            from .guard_agent import GuardAgent
            return GuardAgent(player_id, logger)
        elif role == Role.VILLAGER:
            from .villager_agent import VillagerAgent
            return VillagerAgent(player_id, logger)
        else:
            from .villager_agent import VillagerAgent
            return VillagerAgent(player_id, logger)

    def add_private_history(self, event: Dict[str, Any]) -> None:
        """添加私有历史记录"""
        self.private_history.append(event)
        if self.legacy_agent:
            self.legacy_agent.add_to_history(event)

    def act(
        self,
        observation: Observation,
        game_state: Any = None,
        public_history: list = None,
    ) -> Action:
        """
        根据Observation生成Action。支持三种模式：

        1. Harness模式（harness + game_state提供）：
           AgentHarness.run_turn() → Action + DecisionTrace

        2. Legacy模式（use_legacy_agent=True）：
           旧角色Agent硬编码决策

        3. 原始模式（harness=None）：
           PromptBuilder → LLM → ActionParser（向后兼容）
        """
        # Harness模式
        if self.harness is not None and game_state is not None and not self.use_legacy_agent:
            return self._act_harness(observation, game_state, public_history)

        # Legacy模式
        if self.use_legacy_agent and self.legacy_agent:
            return self._act_legacy(observation)

        # 原始模式（向后兼容）
        return self._act_original(observation)

    def _act_harness(
        self,
        observation: Observation,
        game_state: Any,
        public_history: list = None,
    ) -> Action:
        """通过AgentHarness运行，提供完整的可观测性"""
        start_time = time.time()

        # 准备参数
        available_actions = [a.value for a in observation.available_actions]
        legal_targets = observation.legal_targets
        if public_history is None:
            public_history = observation.public_history

        # 调用AgentHarness主流程
        result = self.harness.run_turn(
            game_id=observation.game_id,
            true_state=game_state,
            player_id=self.player_id,
            phase=observation.phase,
            day=observation.day,
            public_history=public_history,
            available_actions=available_actions,
            legal_targets=legal_targets,
            prompt_builder=PromptBuilder,
            action_parser=ActionParser,
        )

        action = result["action"]

        # 记录LLM IO日志（保持与原始模式一致的日志格式）
        latency_ms = int((time.time() - start_time) * 1000)
        log_full_prompt = getattr(self.logger, 'log_full_prompt', False) if self.logger else False

        llm_io_entry = LLMIOEntry(
            game_id=observation.game_id,
            day=observation.day,
            phase=observation.phase,
            player_id=self.player_id,
            role=self.role,
            observation_summary=f"阶段:{observation.phase}, 可用行动:{available_actions}",
            prompt=None,
            raw_output=action.raw_output if hasattr(action, 'raw_output') else "",
            parsed_action=action,
            validation_result="success" if not getattr(action, 'is_fallback', False) else "failed",
            retry_count=result.get("trace", {}).retry_count if hasattr(result.get("trace", {}), 'retry_count') else 0,
            fallback_used=getattr(action, 'is_fallback', False),
            latency_ms=latency_ms,
            prompt_version=PromptBuilder.get_prompt_version(),
        )

        if self.logger:
            self.logger.log_llm_io(llm_io_entry)

        return action

    def _act_original(self, observation: Observation) -> Action:
        """原始模式：PromptBuilder → LLM → ActionParser（向后兼容）"""
        start_time = time.time()

        # 1. 构建Prompt
        system_prompt, user_prompt = PromptBuilder.build_prompt(observation)

        # 2. 根据action类型确定context用于选择合适的max_tokens
        context = 'default'
        if observation.available_actions:
            action_type = observation.available_actions[0].value
            context = action_type

        # 3. 调用LLM
        raw_output = llm_client.chat([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ], context=context)

        # 4. 解析和校验Action
        action, retry_count, fallback_used = ActionParser.parse(
            raw_output, observation, retry_on_failure=False, max_retries=0
        )

        # 5. 记录LLM IO日志
        latency_ms = int((time.time() - start_time) * 1000)
        log_full_prompt = getattr(self.logger, 'log_full_prompt', False) if self.logger else False

        llm_io_entry = LLMIOEntry(
            game_id=observation.game_id,
            day=observation.day,
            phase=observation.phase,
            player_id=self.player_id,
            role=self.role,
            observation_summary=f"阶段:{observation.phase}, 可用行动:{[a.value for a in observation.available_actions]}",
            prompt=json.dumps({"system": system_prompt, "user": user_prompt}, ensure_ascii=False) if log_full_prompt else None,
            raw_output=raw_output,
            parsed_action=action,
            validation_result="success" if action.parsed_success and not fallback_used else "failed",
            retry_count=retry_count,
            fallback_used=fallback_used,
            latency_ms=latency_ms,
            prompt_version=PromptBuilder.get_prompt_version(),
        )

        if self.logger:
            self.logger.log_llm_io(llm_io_entry)

        return action

    def _act_legacy(self, observation: Observation) -> Action:
        """使用旧版Agent生成Action，用于兼容过渡"""
        from ..game.models import ActionType

        game_state = {
            "alive_players": observation.alive_players,
            "phase": observation.phase,
            "day_count": observation.day,
            "history": observation.public_history + self.private_history,
            **observation.role_specific_info
        }

        if observation.phase == "night" and observation.available_actions:
            legacy_decision = self.legacy_agent.decide(game_state)
            action_type = observation.available_actions[0]

            return Action(
                player_id=self.player_id,
                action_type=action_type,
                target=legacy_decision.get("target"),
                reason_summary=legacy_decision.get("reasoning", ""),
                confidence=legacy_decision.get("confidence", 0.5),
                raw_output=json.dumps(legacy_decision, ensure_ascii=False),
                is_fallback=False,
                parsed_success=True,
                validation_errors=[]
            )
        elif observation.phase in {"speech", "discussion"}:
            speech = self.legacy_agent.speak()
            return Action(
                player_id=self.player_id,
                action_type=ActionType.SPEAK,
                public_message=speech,
                reason_summary="Legacy agent generated speech",
                confidence=0.7,
                raw_output=speech,
                is_fallback=False,
                parsed_success=True,
                validation_errors=[]
            )
        elif observation.phase == "vote":
            target = self.legacy_agent.vote(observation.legal_targets)
            return Action(
                player_id=self.player_id,
                action_type=ActionType.VOTE,
                target=target,
                reason_summary="Legacy agent generated vote",
                confidence=0.7,
                raw_output=target or "",
                is_fallback=False,
                parsed_success=True,
                validation_errors=[]
            )
        else:
            return ActionParser.generate_fallback_action(observation)
