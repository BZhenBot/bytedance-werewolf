"""ReasoningPipeline — 分步推理，不直接从prompt跳到action

三层架构：
1. deterministic_analysis: 本地规则分析（无LLM）
2. role_specific_analysis: 角色特定关注点（无LLM）
3. llm_reasoning: 需要时调用LLM（结构化输入，结构化输出）

输出 Analysis 而非 Action。
"""

from typing import Optional

from .schemas import AgentObservation, MemoryState, Analysis


class ReasoningPipeline:
    """分步推理管道"""

    def analyze(
        self,
        observation: AgentObservation,
        memory: MemoryState,
        llm_client=None,  # 可选LLM客户端，用于llm_reasoning层
    ) -> Analysis:
        """执行完整推理：deterministic → role_specific → (optional) llm"""
        analysis = Analysis()

        # Layer 1: 确定性分析
        self._deterministic_analysis(observation, memory, analysis)

        # Layer 2: 角色特定分析
        self._role_specific_analysis(observation, memory, analysis)

        # Layer 3: LLM推理（可选，仅在复杂场景下启用）
        # 当前版本优先本地规则，LLM推理通过AgentHarness的llm_agent.call完成

        return analysis

    def _deterministic_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """Layer 1: 确定性本地分析，不调用LLM"""
        # 当前焦点：被最多人怀疑的玩家
        focus_targets = self._identify_focus_targets(memory, obs.day)
        analysis.current_focus = focus_targets

        # 议程发起者：第一个提出怀疑某个玩家的人
        analysis.agenda_initiators = self._identify_agenda_initiators(memory, focus_targets)

        # 复述者：跟风怀疑但没有新证据的人
        analysis.echoers = self._identify_echoers(memory, focus_targets)

        # 已验证的关键事实
        analysis.key_facts = self._summarize_key_facts(obs, memory)

        # 信任/怀疑关系
        analysis.trusted_players = self._identify_trusted_players(obs, memory)
        analysis.suspicious_players = self._identify_suspicious_players(obs, memory)

    def _role_specific_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """Layer 2: 角色特定分析"""
        role = obs.role

        if role == "seer":
            self._seer_analysis(obs, memory, analysis)
        elif role == "witch":
            self._witch_analysis(obs, memory, analysis)
        elif role == "guard":
            self._guard_analysis(obs, memory, analysis)
        elif role == "hunter":
            self._hunter_analysis(obs, memory, analysis)
        elif role == "werewolf":
            self._werewolf_analysis(obs, memory, analysis)
        elif role == "villager":
            self._villager_analysis(obs, memory, analysis)

    # ================================================================
    # Deterministic Analysis Helpers
    # ================================================================

    def _identify_focus_targets(self, memory: MemoryState, current_day: int) -> list[str]:
        """识别当前焦点玩家（被最多人怀疑的）"""
        target_counts = {}
        for target, evidence_list in memory.suspicion_evidence.items():
            current_day_count = sum(
                1 for evidence in evidence_list
                if evidence.day == current_day and getattr(evidence, "evidence_type", "suspicion_evidence") == "suspicion_evidence"
            )
            if current_day_count > 0:
                target_counts[target] = current_day_count

        sorted_targets = sorted(target_counts.items(), key=lambda x: -x[1])
        if sorted_targets:
            return [t for t, c in sorted_targets[:3] if c >= 1]

        historical_counts = {
            target: len(evidence_list)
            for target, evidence_list in memory.suspicion_evidence.items()
        }
        historical_sorted = sorted(historical_counts.items(), key=lambda x: -x[1])
        return [t for t, c in historical_sorted[:1] if c >= 1]

    def _identify_agenda_initiators(self, memory: MemoryState, focus_targets: list[str]) -> list[str]:
        """识别议程发起者：每个焦点目标的第一条怀疑证据的actor"""
        initiators = []
        for target in focus_targets:
            evidence_list = memory.suspicion_evidence.get(target, [])
            if evidence_list:
                first = min(evidence_list, key=lambda e: (e.day, e.phase))
                initiators.append(first.actor)
        return list(set(initiators))

    def _identify_echoers(self, memory: MemoryState, focus_targets: list[str]) -> list[str]:
        """识别复述者：跟风但没有新证据的"""
        echoers = []
        for target in focus_targets:
            evidence_list = memory.suspicion_evidence.get(target, [])
            if len(evidence_list) >= 2:
                for e in evidence_list[1:]:
                    echoers.append(e.actor)
        return list(set(echoers))

    def _summarize_key_facts(self, obs: AgentObservation, memory: MemoryState) -> list[dict]:
        """汇总关键事实"""
        facts = []

        # 已验证事实
        for vf in memory.verified_facts[-3:]:
            facts.append({"type": "verified", **vf})

        # 身份声明
        for pid, claim in memory.public_claims.items():
            facts.append({
                "type": "claim",
                "player": pid,
                "claimed_role": claim.get("claimed_role"),
            })

        return facts

    def _identify_trusted_players(self, obs: AgentObservation, memory: MemoryState) -> dict[str, str]:
        """识别可信玩家"""
        trusted = {}

        # 已验证的预言家
        for vf in memory.verified_facts:
            if vf.get("verification") == "matched" and vf.get("type") == "verified_seer_result":
                claimer = vf.get("claimer")
                if claimer:
                    trusted[claimer] = "verified_seer"

        return trusted

    def _identify_suspicious_players(self, obs: AgentObservation, memory: MemoryState) -> dict[str, list[str]]:
        """识别可疑玩家"""
        suspicious = {}

        for target, evidence_list in memory.suspicion_evidence.items():
            reasons = [e.raw_text[:80] for e in evidence_list[-3:]]
            if reasons:
                suspicious[target] = reasons

        # 声明矛盾的玩家
        for c in memory.contradictions:
            claimer = c.get("claimer")
            if claimer:
                if claimer not in suspicious:
                    suspicious[claimer] = []
                suspicious[claimer].append(f"声明矛盾: claimed {c.get('claimed')} but revealed {c.get('revealed')}")

        return suspicious

    # ================================================================
    # Role-Specific Analysis
    # ================================================================

    def _seer_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """预言家：维护验人链，关注谁在攻击已验证的好人"""
        seer_results = obs.private_state.seer_results
        if seer_results:
            chain_parts = []
            for target, result in seer_results.items():
                chain_parts.append(f"{target}={result}")
            analysis.key_facts.append({
                "type": "seer_chain",
                "chain": chain_parts,
            })

        # 识别攻击已验证好人的玩家
        verified_good = [
            vf.get("target") for vf in memory.verified_facts
            if vf.get("verification") == "matched" and vf.get("revealed_role") != "werewolf"
        ]
        for target in verified_good:
            if target in memory.suspicion_evidence:
                analysis.risk_notes.append(f"{target}已被验证为好人但被怀疑")

        has_wolf_result = any(result == "werewolf" for result in seer_results.values())
        if has_wolf_result:
            analysis.recommended_action_basis.append("有查杀时应考虑起跳，并只报告真实查验结果")
        else:
            analysis.recommended_action_basis.append("无查杀时不必默认完整起跳，可先用好人视角推进焦点")
        analysis.recommended_action_basis.append("多处悍跳或自己被强推时再考虑公开身份")

    def _witch_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """女巫：评估毒药风险，解药决策"""
        witch_state = obs.private_state.witch_state

        if witch_state.get("has_antidote") and witch_state.get("night_kill_target"):
            killed = witch_state["night_kill_target"]
            is_key_role = (
                killed in analysis.trusted_players or
                killed in memory.public_claims
            )
            if is_key_role:
                analysis.recommended_action_basis.append(f"刀口{killed}可能是关键角色，建议使用解药")
            else:
                analysis.recommended_action_basis.append(f"刀口{killed}身份未知，根据配置决定是否救")

        if witch_state.get("has_poison"):
            # 评估毒药目标风险
            if analysis.current_focus:
                top_focus = analysis.current_focus[0]
                evidence_count = len(memory.suspicion_evidence.get(top_focus, []))
                if evidence_count < 2:
                    analysis.risk_notes.append(f"焦点{top_focus}证据不足({evidence_count}条)，毒药风险高")
                else:
                    analysis.recommended_action_basis.append(f"焦点{top_focus}有{evidence_count}条怀疑证据")

    def _guard_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """守卫：确定守护优先级"""
        guard_state = obs.private_state.guard_state
        last_target = guard_state.get("last_guard_target")

        if last_target:
            analysis.risk_notes.append(f"不能连续守护{last_target}")

        # 确定守护优先级
        priority = []
        for pid, reason in analysis.trusted_players.items():
            if pid != last_target and pid in obs.alive_players:
                priority.append(pid)

        if priority:
            analysis.recommended_action_basis.append(f"优先守护: {', '.join(priority)}")
        else:
            analysis.recommended_action_basis.append("无明确守护目标，考虑守护自己")

    def _hunter_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """猎人：评估开枪目标和时机"""
        hunter_state = obs.private_state.hunter_state
        if not hunter_state.get("has_shoot_ability"):
            analysis.risk_notes.append("已无开枪能力")

        # 被强推时评估目标
        if obs.phase == "hunter_shoot":
            if analysis.agenda_initiators:
                analysis.recommended_action_basis.append(
                    f"优先带走议程发起者: {', '.join(analysis.agenda_initiators)}"
                )
            if analysis.echoers:
                analysis.recommended_action_basis.append(
                    f"次要目标(复述者): {', '.join(analysis.echoers)}"
                )

    def _werewolf_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """狼人：评估刀人收益和白天伪装目标"""
        # 狼队战术
        teammates = obs.private_state.known_teammates
        all_wolves = set(teammates + [obs.player_id])

        # 优先目标：已验证的好人神职
        for pid, reason in analysis.trusted_players.items():
            if pid not in all_wolves and pid in obs.alive_players:
                analysis.recommended_action_basis.append(f"优先刀: {pid} ({reason})")

        # 次要目标：公开跳神职的玩家
        for pid, claim in memory.public_claims.items():
            if pid not in all_wolves and pid in obs.alive_players:
                claimed_role = claim.get("claimed_role", "")
                if claimed_role in ("seer", "witch", "guard", "hunter"):
                    if pid not in analysis.recommended_action_basis:
                        analysis.recommended_action_basis.append(f"刀神职: {pid} (跳{claimed_role})")

        # 白天伪装提醒
        analysis.risk_notes.append("public_message禁止出现狼队友、狼人等私有词")

    def _villager_analysis(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis):
        """平民：基于证据的投票决策支持 + agenda manipulation 检测"""
        # 降低echo-only目标优先级
        if analysis.current_focus and analysis.agenda_initiators:
            focus = analysis.current_focus[0]
            evidence_count = len(memory.suspicion_evidence.get(focus, []))

            if evidence_count <= 1:
                analysis.risk_notes.append(
                    f"焦点{focus}仅{evidence_count}条证据（由{analysis.agenda_initiators[0]}发起），需独立判断"
                )

            # 如果多数人是echoer，降低该焦点优先级
            echoer_count = len(analysis.echoers)
            initiator_count = len(analysis.agenda_initiators)
            if echoer_count > initiator_count * 2:
                analysis.risk_notes.append(
                    f"焦点{focus}的复述者({echoer_count}人)远多于发起者({initiator_count}人)，可能有狼人带节奏"
                )

        # ================================================================
        # Agenda Manipulation Detection (P2)
        # ================================================================
        for focus_target in analysis.current_focus:
            evidence_list = memory.suspicion_evidence.get(focus_target, [])
            if not evidence_list:
                continue

            # 找到该焦点的发起者和复述者
            sorted_ev = sorted(evidence_list, key=lambda e: (e.day, e.phase))
            initiator = sorted_ev[0].actor if sorted_ev else None
            echoers_for_focus = [e.actor for e in sorted_ev[1:]]

            # 去重
            unique_echoers = list(set(echoers_for_focus))
            independent_evidence = len([e for e in sorted_ev
                                        if hasattr(e, 'raw_text') and e.raw_text and e.raw_text.strip()])

            # 操控判定：多人复述但独立证据不足
            if len(unique_echoers) >= 2 and independent_evidence <= 1 and initiator:
                manipulation = {
                    "target": focus_target,
                    "initiator": initiator,
                    "echoers": unique_echoers,
                    "independent_evidence_count": independent_evidence,
                    "reason": f"多人({len(unique_echoers)}人)重复同一理由但无新增证据，{focus_target}可能是抗推位",
                    "day": obs.day,
                    "phase": obs.phase,
                }
                analysis.possible_manipulation.append(manipulation)
                analysis.risk_notes.append(
                    f"检测到possible_manipulation: {focus_target}被{initiator}发起，"
                    f"{len(unique_echoers)}人复述但仅{independent_evidence}条独立证据"
                )
                # 对发起者增加可疑度
                if initiator not in analysis.suspicious_players:
                    analysis.suspicious_players[initiator] = []
                analysis.suspicious_players[initiator].append(
                    f"制造possible_manipulation焦点{focus_target}({len(unique_echoers)}复述者，0新证据)"
                )
