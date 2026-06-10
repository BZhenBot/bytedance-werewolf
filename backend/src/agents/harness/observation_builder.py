"""ObservationBuilder — 从GameState构造AgentObservation，严格执行信息隔离

规则：
- 所有人可见：存活/死亡玩家、公开发言、公开投票、公开死亡
- 狼人额外可见：wolf_team
- 预言家额外可见：seer_results（自己的查验结果）
- 女巫额外可见：has_antidote, has_poison, night_kill_target (if config allows)
- 守卫额外可见：last_guard_target
- 猎人额外可见：has_shoot_ability
"""

import hashlib
import json
from typing import Optional, Any

from .schemas import (
    AgentObservation, PublicState, PrivateState,
)


class ObservationBuilder:
    """从GameState + 玩家视角构造AgentObservation，严格执行信息隔离"""

    def __init__(self, witch_can_see_kill_target: bool = True):
        self.witch_can_see_kill_target = witch_can_see_kill_target

    def build(
        self,
        game_id: str,
        true_state: Any,  # GameState
        player_id: str,
        phase: str,
        day: int,
        public_history: list[dict],
        available_actions: list[str],
        legal_targets: list[str],
        agent_id: str = "",
        identity_state: dict = None,
        long_term_memory: dict = None,
    ) -> AgentObservation:
        """为指定玩家构造AgentObservation"""
        from ...game.role_manager import Role, Team

        player = true_state.players[player_id]
        role = player.role
        team = Team.WEREWOLF if role == Role.WEREWOLF else Team.GOOD

        alive_players = [p.player_id for p in true_state.players.values() if p.alive]
        dead_players = [p.player_id for p in true_state.players.values() if not p.alive]

        public_state = self._build_public_state(public_history, true_state, day)
        private_state = self._build_private_state(role, true_state, player_id, phase)
        current_discussion_turn = getattr(true_state, "current_discussion_turn", None) or {}
        if current_discussion_turn.get("player_id") == player_id:
            discussion_item = current_discussion_turn
        else:
            discussion_item = next(
                (
                    item for item in getattr(true_state, "discussion_order", [])
                    if item.get("player_id") == player_id and item.get("status") != "done"
                ),
                {},
            )
        discussion_summary_speaker = getattr(true_state, "discussion_summary_speaker", None) or ""

        return AgentObservation(
            game_id=game_id,
            day=day,
            phase=phase,
            player_id=player_id,
            agent_id=agent_id,
            role=role.value,
            team=team.value,
            alive_players=alive_players,
            dead_players=dead_players,
            available_actions=available_actions,
            legal_targets=legal_targets,
            public_state=public_state,
            private_state=private_state,
            identity_state={
                **(identity_state or {}),
                "discussion_type": discussion_item.get("discussion_type", ""),
                "discussion_target": discussion_item.get("target"),
                "discussion_intent": discussion_item.get("intent", ""),
                "discussion_topic": discussion_item.get("topic", ""),
                "discussion_turn_id": discussion_item.get("turn_id"),
                "discussion_turn_type": discussion_item.get("discussion_type", ""),
                "discussion_summary_speaker": discussion_summary_speaker,
            },
            long_term_memory=long_term_memory or {},
            discussion_type=discussion_item.get("discussion_type", ""),
            discussion_summary_speaker=discussion_summary_speaker,
        )

    def _build_public_state(self, public_history: list[dict], true_state: Any, day: int) -> PublicState:
        """从公开历史中提取结构化公开状态"""
        from ...game.role_manager import Role

        state = PublicState()
        current_day_history = self._filter_current_day_history(public_history, day)
        state.recent_messages = self._extract_recent_messages(current_day_history)
        state.vote_history = self._extract_vote_history(public_history)
        state.confirmed_facts = self._extract_confirmed_facts(true_state)
        state.phase_summaries = self._extract_phase_summaries(public_history, day)

        # 提取身份声明和讨论
        for event in public_history[-15:]:
            event_type = event.get("type")
            if event_type in ("public_speech", "speech"):
                content = event.get("content", "")
                speaker = event.get("speaker_id", event.get("player_id", "unknown"))

                self_claims = self._extract_self_claims(speaker, content)
                for sc in self_claims:
                    state.public_claims[speaker] = sc

                if not self_claims:
                    discussions = self._extract_claim_discussions(speaker, content)
                    for d in discussions:
                        if d not in state.claim_discussions:
                            state.claim_discussions.append(d)

        return state

    def _filter_current_day_history(self, public_history: list[dict], day: int) -> list[dict]:
        return [
            event for event in public_history
            if event.get("day", event.get("day_count", event.get("round_number"))) == day
        ]

    def _extract_phase_summaries(self, public_history: list[dict], day: int) -> list[str]:
        summaries = []
        for event in public_history:
            event_type = event.get("type", event.get("event_type"))
            event_day = event.get("day", event.get("day_count", event.get("round_number")))
            if event_day != day:
                continue
            if event_type in ("day_opening", "vote_rally"):
                message = event.get("message") or event.get("content")
                if message:
                    summaries.append(message)
        return summaries[-3:]

    def _build_private_state(self, role: Any, true_state: Any, player_id: str, phase: str) -> PrivateState:
        """构造玩家私有状态"""
        from ...game.role_manager import Role

        state = PrivateState()

        if role == Role.WEREWOLF:
            wolf_team = [pid for pid, p in true_state.players.items()
                         if p.role == Role.WEREWOLF and p.alive]
            state.known_teammates = [w for w in wolf_team if w != player_id]
            state.role_facts["wolf_team"] = wolf_team

        elif role == Role.SEER:
            state.seer_results = {k: v.value for k, v in true_state.seer_results.items()}
            state.role_facts["seer_results"] = state.seer_results

        elif role == Role.WITCH:
            state.witch_state = {
                "has_antidote": true_state.witch_has_antidote,
                "has_poison": true_state.witch_has_potion,
                "witch_can_see_kill_target": self.witch_can_see_kill_target,
            }
            if self.witch_can_see_kill_target:
                state.witch_state["night_kill_target"] = true_state.night_kill_target
            state.role_facts.update(state.witch_state)

        elif role == Role.GUARD:
            state.guard_state = {
                "last_guard_target": true_state.guard_last_target,
            }
            state.role_facts.update(state.guard_state)

        elif role == Role.HUNTER:
            state.hunter_state = {
                "has_shoot_ability": true_state.hunter_has_shoot,
            }
            state.role_facts.update(state.hunter_state)

        return state

    # ================================================================
    # 公开信息提取
    # ================================================================

    def _extract_recent_messages(self, public_history: list[dict]) -> list[str]:
        """提取最近消息摘要"""
        messages = []
        for event in reversed(public_history):
            event_type = event.get("type")
            if event_type in ("public_speech", "speech", "discussion"):
                content = event.get("content", "")
                speaker = event.get("speaker_id", event.get("player_id", "unknown"))
                summary = f"{speaker}: {content[:80]}..." if len(content) > 80 else f"{speaker}: {content}"
                messages.append(summary)
            elif event_type == "vote":
                voter = event.get("voter_id", "unknown")
                target = event.get("target_id", event.get("target", "unknown"))
                messages.append(f"{voter}投票给{target}")
            if len(messages) >= 5:
                break
        return list(reversed(messages))

    def _extract_vote_history(self, public_history: list[dict]) -> list[dict]:
        """提取投票历史"""
        votes = []
        for event in public_history:
            if event.get("type") == "vote":
                votes.append({
                    "voter": event.get("voter_id", "unknown"),
                    "target": event.get("target_id", event.get("target", "unknown")),
                    "day": event.get("day", event.get("round_number", 0)),
                    "phase": event.get("phase", "vote"),
                })
        return votes

    def _extract_confirmed_facts(self, true_state: Any) -> list[dict]:
        """提取已验证的事实"""
        facts = []
        if hasattr(true_state, "verified_facts") and true_state.verified_facts:
            for fact in true_state.verified_facts[-5:]:
                facts.append({
                    "type": fact.get("type"),
                    "claimer": fact.get("claimer"),
                    "target": fact.get("target"),
                    "claimed_result": fact.get("claimed_result"),
                    "revealed_role": fact.get("revealed_role"),
                    "verification": fact.get("verification"),
                })
        return facts

    # ================================================================
    # 身份声明提取
    # ================================================================

    def _extract_self_claims(self, speaker: str, content: str) -> list[dict]:
        """从发言中提取自跳身份声明"""
        import re
        claims = []
        if not content or not speaker:
            return claims

        content_clean = content.strip()
        patterns = [
            (r"我(?:是|就是|才是|才是真正的|是真)?\s*\d*\s*号?\s*预言家", "seer"),
            (r"我(?:跳|悍跳|对跳|起跳)\s*预言家", "seer"),
            (r"我(?:昨晚|昨天|昨夜|第一[夜天]|第[一二三四五]天)\s*验(?:了|过|的)?\s*\d*\s*号?\s*\S*\s*(?:是|为)?\s*(?:好人|狼人|狼|查杀|金水)", "seer"),
            (r"我(?:是|就是|才是|跳)\s*\d*\s*号?\s*女巫", "witch"),
            (r"我(?:毒|救|用药)(?:了|过)\s*\d+", "witch"),
            (r"我(?:是|就是|才是|跳)\s*\d*\s*号?\s*猎人", "hunter"),
            (r"我(?:是|就是|才是|跳)\s*\d*\s*号?\s*守卫", "guard"),
            (r"我(?:昨晚|昨夜|昨天)\s*守(?:了|过|的)?\s*\d+", "guard"),
            (r"我(?:是|就是|才是|只是一介|只是一个)\s*\d*\s*号?\s*(?:平民|村民|普通村民|普通平民|好人)", "villager"),
            (r"我(?:是个|就是个|只是一个)\s*平民", "villager"),
            (r"我(?:是个|就是个|只是一个)\s*村民", "villager"),
        ]

        for pattern, role_name in patterns:
            match = re.search(pattern, content_clean, re.IGNORECASE)
            if match:
                claims.append({
                    "speaker": speaker,
                    "claimed_role": role_name,
                    "self_claim": True,
                    "raw_text": content_clean[:200],
                })
                break

        return claims

    def _extract_claim_discussions(self, speaker: str, content: str) -> list[dict]:
        """提取对他人身份的讨论（非自跳）"""
        import re
        discussions = []
        if not content:
            return discussions

        discuss_patterns = [
            (r"\d+\s*号?\s*(?:说|声称|自称|表示|跳|起跳)\s*(?:自己\s*)?(?:是|为)?\s*(?:预言家|女巫|猎人|守卫|平民)", "discuss_other_claim"),
            (r"(?:如果|假如|假设|要是|若)\s*(?:有|存在)?\s*(?:预言家|女巫|猎人|守卫)", "suggest_claim"),
            (r"(?:建议|希望|请)(?:预言家|女巫|猎人|守卫|神职)\s*(?:起跳|跳|报|出来)", "suggest_claim"),
            (r"我\s*(?:信|相信|不信|不相信|怀疑)\s*\d+\s*号?\s*(?:是|为)?\s*(?:预言家|女巫|猎人|守卫)", "opinion_on_claim"),
            (r"(?:场上|现在|目前)\s*(?:好像|似乎|可能)?\s*(?:有|出现了?)\s*(?:多个?|两个|三个)?\s*(?:预言家|女巫)", "observation"),
        ]

        for pattern, d_type in discuss_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                discussions.append({
                    "speaker": speaker,
                    "discussion_type": d_type,
                    "self_claim": False,
                    "raw_text": content[:200],
                })
                break

        return discussions

    def compute_observation_hash(self, obs: AgentObservation) -> str:
        """计算Observation的hash用于trace"""
        data = json.dumps(obs.to_dict(), sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(data.encode()).hexdigest()[:16]
