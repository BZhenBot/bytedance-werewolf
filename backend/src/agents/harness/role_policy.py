"""RolePolicy — 把 Analysis 转成 ActionPlan，程序化执行角色规则

每个角色有独立的策略类：
- VillagerPolicy: 不允许无证据跟风
- SeerPolicy: 维护验人链，优先报完整信息
- WitchPolicy: 毒人前检查风险，证据不足倾向pass
- GuardPolicy: 不能连守，优先守已验证好人
- HunterPolicy: 基于agenda_initiator/echoers选择目标
- WerewolfPolicy: 夜晚按收益排序，白天伪装好人
"""

from typing import Optional

from .schemas import AgentObservation, MemoryState, Analysis, ActionPlan


class BaseRolePolicy:
    """角色策略基类"""

    role_name: str = "base"

    def _get_profile_params(self, observation: AgentObservation) -> dict:
        """从observation的identity_state中提取profile参数"""
        identity = observation.identity_state or {}
        profile = identity.get("profile", {})
        style = profile.get("style", {})
        return {
            "vote_independence": style.get("vote_independence", 0.5),
            "aggression": style.get("aggression", 0.5),
            "risk_tolerance": style.get("risk_tolerance", 0.5),
            "claim_tendency": style.get("claim_tendency", 0.5),
            "cooperation": style.get("cooperation", 0.5),
            "speech_style": style.get("speech_style", "analytical"),
        }

    def plan(
        self,
        observation: AgentObservation,
        memory: MemoryState,
        analysis: Analysis,
    ) -> ActionPlan:
        """根据analysis生成action plan"""
        return ActionPlan(
            action_type=observation.available_actions[0] if observation.available_actions else "pass",
            reasoning="base policy default",
            plan_source="policy_default",
            plan_confidence=0.1,
            plan_reason="no role-specific policy; selected deterministic default",
        )

    def get_constraints(self, observation: AgentObservation, memory: MemoryState) -> list[str]:
        """获取当前约束条件"""
        return []


class WerewolfPolicy(BaseRolePolicy):
    """狼人策略"""

    role_name = "werewolf"

    def plan(self, observation: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        phase = observation.phase
        plan = ActionPlan(action_type=observation.available_actions[0] if observation.available_actions else "pass")

        if phase == "night":
            plan = self._plan_night_kill(observation, memory, analysis)
        elif phase in ("speech", "discussion"):
            plan = self._plan_speech(observation, memory, analysis)
        elif phase == "vote":
            plan = self._plan_vote(observation, memory, analysis)

        return plan

    def _plan_night_kill(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """夜晚刀人：优先真预言家、高可信神职、强逻辑好人"""
        teammates = set(obs.private_state.known_teammates + [obs.player_id])

        # 构建优先级列表
        candidates = []

        for target in obs.legal_targets:
            if target in teammates:
                continue

            score = 0
            reasons = []

            # 已验证预言家 +10
            if target in analysis.trusted_players:
                score += 10
                reasons.append(f"已验证{analysis.trusted_players[target]}")

            # 公开神职 +8
            claim = memory.public_claims.get(target, {})
            claimed_role = claim.get("claimed_role", "")
            if claimed_role in ("seer", "witch", "guard", "hunter"):
                score += 8
                reasons.append(f"跳{claimed_role}")

            # 议程发起者 +3（强逻辑好人）
            if target in analysis.agenda_initiators:
                score += 3
                reasons.append("议程发起者")

            if score > 0:
                candidates.append((target, score, reasons))

        # 按分数排序
        candidates.sort(key=lambda x: -x[1])

        if candidates:
            best = candidates[0]
            return ActionPlan(
                action_type="kill",
                target=best[0],
                reasoning=f"优先刀{best[0]}: {'; '.join(best[2])} (得分{best[1]})",
                fallback_target=candidates[1][0] if len(candidates) > 1 else None,
            )

        # 无明确目标，选第一个非队友
        fallback = obs.legal_targets[0] if obs.legal_targets else None
        return ActionPlan(
            action_type="kill",
            target=fallback,
            reasoning="无明确优先目标，默认选择",
            fallback_target=None,
            plan_source="policy_default",
            plan_confidence=0.2 if fallback else 0.1,
            plan_reason=f"no high-value target found; selected deterministic legal target",
        )

    def _plan_speech(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """白天发言：伪装好人，必须回应场上指控和声明"""
        # 构建回应提示
        response_hints = []
        # 是否有人指控我？
        my_evidence = memory.suspicion_evidence.get(obs.player_id, [])
        if my_evidence:
            accusers = list(set(e.actor for e in my_evidence))
            response_hints.append(f"有人指控我: {', '.join(accusers)}，必须在发言中辩解")

        # 场上焦点是谁？
        if analysis.current_focus:
            response_hints.append(f"当前焦点: {', '.join(analysis.current_focus)}，表态支持或质疑")

        return ActionPlan(
            action_type="speak",
            reasoning="伪装好人身份，避免暴露狼队友。"
                      "必须回应场上指控和身份声明。"
                      + " ".join(response_hints) if response_hints else "",
            constraints=[
                "禁止提及狼队友名字",
                "禁止使用'我是狼人'、'狼队'、'队友'等词",
                "发言要像平民一样分析局势",
                "必须回应场上其他玩家的指控和声明",
            ],
        )

    def _plan_vote(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """狼人投票：投好人，不投狼队友"""
        teammates = set(obs.private_state.known_teammates + [obs.player_id])

        # 优先投焦点目标（如果不是狼队友）
        for focus in analysis.current_focus:
            if focus in obs.legal_targets and focus not in teammates:
                return ActionPlan(
                    action_type="vote",
                    target=focus,
                    reasoning=f"跟随焦点投票{focus}",
                )

        # 投任意非队友
        for target in obs.legal_targets:
            if target not in teammates:
                return ActionPlan(action_type="vote", target=target, reasoning="投票非队友")

        return ActionPlan(action_type="vote", target=obs.legal_targets[0] if obs.legal_targets else None,
                          reasoning="无更好选择",
                          plan_source="policy_default",
                          plan_confidence=0.2,
                          plan_reason="no evidence available; selected deterministic legal target")

    def get_constraints(self, observation: AgentObservation, memory: MemoryState) -> list[str]:
        return [
            "public_message禁止出现wolf_team",
            "public_message禁止出现狼队友名字",
            "public_message禁止出现'我是狼人'",
            "不能投票给狼队友",
            "不能刀狼队友",
        ]


class SeerPolicy(BaseRolePolicy):
    """预言家策略"""

    role_name = "seer"

    def plan(self, observation: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        phase = observation.phase

        if phase == "night":
            return self._plan_check(observation, memory, analysis)
        elif phase in ("speech", "discussion"):
            return self._plan_speech(observation, memory, analysis)
        elif phase == "vote":
            return self._plan_vote(observation, memory, analysis)

        return ActionPlan(action_type=observation.available_actions[0] if observation.available_actions else "pass")

    def _plan_check(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """夜晚查验：优先查可疑玩家，不重复查"""
        already_checked = set(obs.private_state.seer_results.keys())

        # 优先查当前焦点中未查验的
        for focus in analysis.current_focus:
            if focus in obs.legal_targets and focus not in already_checked:
                return ActionPlan(
                    action_type="check",
                    target=focus,
                    reasoning=f"查验焦点玩家{focus}",
                )

        # 查可疑玩家
        for pid in analysis.suspicious_players:
            if pid in obs.legal_targets and pid not in already_checked:
                return ActionPlan(
                    action_type="check",
                    target=pid,
                    reasoning=f"查验可疑玩家{pid}",
                )

        # 随机查未查验的
        for target in obs.legal_targets:
            if target not in already_checked:
                return ActionPlan(action_type="check", target=target, reasoning="查验未查验过的玩家")

        return ActionPlan(action_type="check", target=obs.legal_targets[0] if obs.legal_targets else None,
                          reasoning="所有玩家都已查验，随机选择",
                          plan_source="policy_default",
                          plan_confidence=0.15,
                          plan_reason="all players checked; selected deterministic legal target")

    def _plan_speech(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """预言家发言：按局势决定是否起跳，不能编造"""
        seer_results = obs.private_state.seer_results
        wolf_results = [target for target, result in seer_results.items() if result == "werewolf"]
        self_under_pressure = bool(memory.suspicion_evidence.get(obs.player_id))
        contested_seer = any(
            claim.get("claimed_role") == "seer"
            for pid, claim in memory.public_claims.items()
            if pid != obs.player_id
        )
        should_claim = bool(wolf_results or self_under_pressure or contested_seer)

        if seer_results:
            chain_parts = []
            for t, r in seer_results.items():
                t_label = t.replace("player_", "P")
                r_label = "狼人/查杀" if r in ("werewolf", "狼人") else "好人/金水"
                chain_parts.append(f"{t_label}={r_label}")
            chain_desc = " → ".join(chain_parts)
        else:
            chain_desc = "暂无查验"

        if should_claim:
            speech_plan = (
                f"可以起跳预言家，但只报告必要的真实查验结果：{chain_desc}。"
                "优先解释为什么今天要公开身份，并把发言重点放在当前投票焦点。"
            )
            confidence = 0.8
        else:
            speech_plan = (
                "暂不默认起跳，不要上来完整爆验人链。"
                "以好人视角分析当天发言和焦点；如需要铺垫，可只用含蓄方式保护金水或怀疑目标。"
            )
            confidence = 0.65

        return ActionPlan(
            action_type="speak",
            reasoning=(
                speech_plan
                + f" 我的实际查验结果: {seer_results}。"
                " 我绝不会编造未查验玩家的身份。"
                " 如果公开身份，只能说实际查验过的目标。"
            ),
            plan_source="evidence_based",
            plan_confidence=confidence,
            plan_reason="seer should claim selectively based on pressure and check results",
        )

    def _plan_vote(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """预言家投票：优先投查到的狼人"""
        seer_results = obs.private_state.seer_results

        # 投查杀的狼人
        for target, result in seer_results.items():
            if result == "werewolf" and target in obs.legal_targets:
                return ActionPlan(
                    action_type="vote",
                    target=target,
                    reasoning=f"投票查验到的狼人{target}",
                )

        # 投可疑玩家
        for pid in analysis.suspicious_players:
            if pid in obs.legal_targets:
                return ActionPlan(action_type="vote", target=pid, reasoning=f"投票可疑玩家{pid}")

        return ActionPlan(action_type="vote", target=obs.legal_targets[0] if obs.legal_targets else None,
                          reasoning="基于分析投票",
                          plan_source="policy_default",
                          plan_confidence=0.2,
                          plan_reason="no evidence available; selected deterministic legal target")

    def get_constraints(self, observation: AgentObservation, memory: MemoryState) -> list[str]:
        return [
            "不能查验自己",
            "不能忘记验人结果",
            "发言时不能默认完整爆出验人链；只有查杀、被强推或对跳时才优先起跳",
            "公开身份时只能报告实际查验过的结果，不要求一次报完全部链",
            "绝对不能编造未查验玩家的身份信息（包括不能说未查验者是好人或狼人）",
            "如果多人跳预言家且查验结果矛盾，必须指出并坚持真实验人链",
        ]


class WitchPolicy(BaseRolePolicy):
    """女巫策略"""

    role_name = "witch"

    def plan(self, observation: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        phase = observation.phase

        if phase == "night":
            return self._plan_night(observation, memory, analysis)
        elif phase in ("speech", "discussion"):
            return self._plan_speech(observation, memory, analysis)
        elif phase == "vote":
            return self._plan_vote(observation, memory, analysis)

        return ActionPlan(action_type=observation.available_actions[0] if observation.available_actions else "pass")

    def _plan_night(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """夜晚：评估heal/poison/pass"""
        witch_state = obs.private_state.witch_state
        has_antidote = witch_state.get("has_antidote", False)
        has_poison = witch_state.get("has_poison", False)
        night_kill = witch_state.get("night_kill_target")

        # 有解药且有刀口
        if has_antidote and night_kill:
            is_important = (
                night_kill in analysis.trusted_players or
                night_kill in memory.public_claims
            )
            if is_important:
                return ActionPlan(action_type="heal", target=night_kill,
                                  reasoning=f"刀口{night_kill}是关键角色，使用解药")
            else:
                return ActionPlan(action_type="heal", target=night_kill,
                                  reasoning=f"第一夜使用解药救{night_kill}")

        # 有毒药：只要存在高置信怀疑目标即可出手，避免永远pass
        if has_poison:
            poison_candidate = None
            best_score = 0
            for pid in obs.legal_targets:
                evidence_count = len(memory.suspicion_evidence.get(pid, []))
                score = evidence_count * 2 + (1 if pid in analysis.suspicious_players else 0) + (1 if pid in memory.public_claims else 0)
                if pid in analysis.trusted_players:
                    score = 0
                if score > best_score:
                    best_score = score
                    poison_candidate = pid
            if poison_candidate and best_score >= 3:
                return ActionPlan(action_type="poison", target=poison_candidate,
                                  reasoning=f"毒{poison_candidate}，综合怀疑分{best_score}，可合理使用毒药")
            if poison_candidate and best_score >= 2 and not has_antidote:
                return ActionPlan(action_type="poison", target=poison_candidate,
                                  reasoning=f"毒药未用且{poison_candidate}存在中高怀疑，避免一直pass")

        return ActionPlan(action_type="pass", reasoning="无合适行动，跳过")

    def _plan_speech(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        return ActionPlan(
            action_type="speak",
            reasoning="隐藏身份，分析局势。如果已用药可考虑跳身份带队。"
                      "必须回应场上身份声明和指控。"
                      "如果多人跳预言家但查验矛盾，作为女巫要分析谁更可信。"
                      "夜晚优先根据当前刀口、存活神职压力与历史怀疑决定save/poison/pass，不能固定pass。",
        )

    def _plan_vote(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        for pid in analysis.suspicious_players:
            if pid in obs.legal_targets:
                return ActionPlan(action_type="vote", target=pid,
                                  reasoning=f"投票可疑玩家{pid}，请在reason_summary中给出具体证据")

        for focus in analysis.current_focus:
            if focus in obs.legal_targets:
                return ActionPlan(action_type="vote", target=focus, reasoning=f"投票焦点玩家{focus}")

        return ActionPlan(action_type="vote", target=obs.legal_targets[0] if obs.legal_targets else None,
                          reasoning="基于分析投票",
                          plan_source="policy_default",
                          plan_confidence=0.2,
                          plan_reason="no evidence available; selected deterministic legal target")

    def get_constraints(self, observation: AgentObservation, memory: MemoryState) -> list[str]:
        return [
            "不能同夜使用解药和毒药",
            "解药只能用于刀口目标",
            "毒药需要充分证据",
            "证据不足时倾向pass",
        ]


class GuardPolicy(BaseRolePolicy):
    """守卫策略"""

    role_name = "guard"

    def plan(self, observation: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        phase = observation.phase

        if phase == "night":
            return self._plan_guard(observation, memory, analysis)
        elif phase in ("speech", "discussion"):
            return self._plan_speech(observation, memory, analysis)
        elif phase == "vote":
            return self._plan_vote(observation, memory, analysis)

        return ActionPlan(action_type=observation.available_actions[0] if observation.available_actions else "pass")

    def _plan_guard(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """夜晚守护：不能连守，优先守已验证好人"""
        last_target = obs.private_state.guard_state.get("last_guard_target")

        # 优先级：已验证预言家 > 高信任度神职 > 自己
        priority = []
        for pid in analysis.trusted_players:
            if pid != last_target and pid in obs.legal_targets:
                priority.append(pid)

        if priority:
            return ActionPlan(
                action_type="guard",
                target=priority[0],
                reasoning=f"优先守护已验证角色{priority[0]}",
                constraints=[f"不能守护{last_target}" if last_target else ""],
            )

        # 守护自己
        if obs.player_id in obs.legal_targets and obs.player_id != last_target:
            return ActionPlan(action_type="guard", target=obs.player_id, reasoning="无明确目标，守护自己")

        # 选任意非上次目标
        for target in obs.legal_targets:
            if target != last_target:
                return ActionPlan(action_type="guard", target=target, reasoning="默认选择")

        return ActionPlan(action_type="pass", reasoning="所有目标都被限制，跳过")

    def _plan_speech(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        return ActionPlan(
            action_type="speak",
            reasoning="隐藏身份，像平民一样发言分析局势。"
                      "必须回应场上身份声明和指控。",
        )

    def _plan_vote(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        for pid in analysis.suspicious_players:
            if pid in obs.legal_targets:
                return ActionPlan(action_type="vote", target=pid, reasoning=f"投票可疑玩家{pid}")

        return ActionPlan(action_type="vote", target=obs.legal_targets[0] if obs.legal_targets else None,
                          reasoning="基于分析投票",
                          plan_source="policy_default",
                          plan_confidence=0.2,
                          plan_reason="no evidence available; selected deterministic legal target")

    def get_constraints(self, observation: AgentObservation, memory: MemoryState) -> list[str]:
        return [
            "不能连续两晚守护同一人",
            "优先守护已验证预言家或高信任神职",
        ]


class HunterPolicy(BaseRolePolicy):
    """猎人策略"""

    role_name = "hunter"

    def plan(self, observation: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        phase = observation.phase

        if phase == "hunter_shoot":
            return self._plan_shoot(observation, memory, analysis)
        elif phase in ("speech", "discussion"):
            return self._plan_speech(observation, memory, analysis)
        elif phase == "vote":
            return self._plan_vote(observation, memory, analysis)

        return ActionPlan(action_type=observation.available_actions[0] if observation.available_actions else "pass")

    def _plan_shoot(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """开枪：优先agenda_initiator，其次echoer"""
        # 优先带议程发起者
        for pid in analysis.agenda_initiators:
            if pid in obs.legal_targets:
                return ActionPlan(
                    action_type="shoot",
                    target=pid,
                    reasoning=f"开枪带走议程发起者{pid}",
                )

        # 其次带复述者
        for pid in analysis.echoers:
            if pid in obs.legal_targets:
                return ActionPlan(
                    action_type="shoot",
                    target=pid,
                    reasoning=f"开枪带走跟风者{pid}",
                )

        # 无证据时不random shoot
        return ActionPlan(
            action_type="pass",
            reasoning="无明确证据，不开枪（不random shoot）",
        )

    def _plan_speech(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        return ActionPlan(
            action_type="speak",
            reasoning="隐藏身份，被强推时考虑跳猎人身份威慑。"
                      "必须回应场上身份声明和指控。",
        )

    def _plan_vote(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        for pid in analysis.suspicious_players:
            if pid in obs.legal_targets:
                return ActionPlan(action_type="vote", target=pid, reasoning=f"投票可疑玩家{pid}")

        return ActionPlan(action_type="vote", target=obs.legal_targets[0] if obs.legal_targets else None,
                          reasoning="基于分析投票",
                          plan_source="policy_default",
                          plan_confidence=0.2,
                          plan_reason="no evidence available; selected deterministic legal target")

    def get_constraints(self, observation: AgentObservation, memory: MemoryState) -> list[str]:
        return [
            "shoot目标必须基于agenda_initiator或vote_history",
            "不允许无证据random shoot",
        ]


class VillagerPolicy(BaseRolePolicy):
    """平民策略：最严格的证据要求"""

    role_name = "villager"

    def plan(self, observation: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        phase = observation.phase

        if phase in ("speech", "discussion"):
            return self._plan_speech(observation, memory, analysis)
        elif phase == "vote":
            return self._plan_vote(observation, memory, analysis)

        return ActionPlan(action_type=observation.available_actions[0] if observation.available_actions else "pass")

    def _plan_speech(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """平民发言：基于证据分析，回应场上身份声明和指控"""
        response_hints = []

        # 是否有人指控我？
        my_evidence = memory.suspicion_evidence.get(obs.player_id, [])
        if my_evidence:
            accusers = list(set(e.actor for e in my_evidence))
            response_hints.append(f"有人指控我: {', '.join(accusers)}，需要辩解或澄清")

        # 分析焦点和证据
        if analysis.current_focus:
            focus = analysis.current_focus[0]
            evidence_count = len(memory.suspicion_evidence.get(focus, []))
            if evidence_count <= 1:
                response_hints.append(f"焦点{focus}证据薄弱({evidence_count}条)，需独立判断")
            else:
                response_hints.append(f"焦点{focus}有{evidence_count}条证据，需分析是否可信")

        # 场上身份声明需要回应
        if memory.public_claims:
            claimers = [pid.replace("player_", "P") for pid in memory.public_claims]
            response_hints.append(f"场上已跳身份: {', '.join(claimers)}，必须对此表态")

        return ActionPlan(
            action_type="speak",
            reasoning="基于公开证据分析局势，回应场上身份声明和指控。"
                      + " ".join(response_hints) if response_hints else "",
            plan_source="evidence_based",
            plan_confidence=0.8,
            plan_reason="villager must analyze evidence and respond to claims",
        )

    def _plan_vote(self, obs: AgentObservation, memory: MemoryState, analysis: Analysis) -> ActionPlan:
        """平民投票：分层优先级

        优先级（从高到低）：
        1. verified_seer 查杀且已验证的目标
        2. 有 >=evidence_threshold 条独立 suspicion_evidence 的目标（阈值受vote_independence影响）
        3. 明显 contradiction 目标
        4. agenda_initiator 且证据薄弱的人
        5. echo-only target 降权
        6. 证据不足时允许低置信 pass 或说明证据不足
        """
        profile = self._get_profile_params(obs)
        # vote_independence高 → 更低证据阈值（更独立判断）
        evidence_threshold = 1 if profile["vote_independence"] > 0.7 else 2

        # P1: verified_seer 查杀且已验证的狼人
        for vf in memory.verified_facts:
            if vf.get("type") == "seer_check" and vf.get("verification") == "matched":
                revealed = vf.get("revealed_role", "")
                target = vf.get("target", "")
                if revealed == "werewolf" and target in obs.legal_targets:
                    return ActionPlan(
                        action_type="vote",
                        target=target,
                        reasoning=f"投票已验证的查杀目标{target}（预言家验证为狼人）",
                    )

        # P2: 有 >=2 条独立 suspicion_evidence 的目标
        best_target = None
        best_evidence_count = 0
        for pid in obs.legal_targets:
            evidence_count = len(memory.suspicion_evidence.get(pid, []))
            if evidence_count > best_evidence_count:
                best_evidence_count = evidence_count
                best_target = pid

        if best_target and best_evidence_count >= evidence_threshold:
            return ActionPlan(
                action_type="vote",
                target=best_target,
                reasoning=f"投票{best_target}，基于{best_evidence_count}条独立怀疑证据。请在reason_summary中引用具体证据。",
            )

        # P3: 明显的 contradiction 目标
        for contradiction in memory.contradictions:
            claimer = contradiction.get("claimer")
            if claimer and claimer in obs.legal_targets:
                return ActionPlan(
                    action_type="vote",
                    target=claimer,
                    reasoning=f"投票矛盾声明者{claimer}：{contradiction.get('claimed')} vs {contradiction.get('revealed')}",
                )

        # P4: agenda_initiator with weak evidence (可疑度高)
        for initiator in analysis.agenda_initiators:
            if initiator in obs.legal_targets:
                initiator_evidence = len(memory.suspicion_evidence.get(initiator, []))
                if initiator_evidence >= 1:
                    return ActionPlan(
                        action_type="vote",
                        target=initiator,
                        reasoning=f"投票议程发起者{initiator}（有{initiator_evidence}条证据），可能是制造焦点",
                    )

        # P5: 有 verified_seer 引导的目标
        if analysis.current_focus:
            focus = analysis.current_focus[0]
            focus_evidence = len(memory.suspicion_evidence.get(focus, []))
            for initiator in analysis.agenda_initiators:
                if initiator in analysis.trusted_players and focus in obs.legal_targets:
                    return ActionPlan(
                        action_type="vote",
                        target=focus,
                        reasoning=f"跟随已验证预言家{initiator}投票{focus}（有{focus_evidence}条证据）",
                    )

            # P6: echo-only target 降权 — 多人复述但独立证据不足
            if focus in obs.legal_targets and len(analysis.echoers) > 2 and focus_evidence <= 1:
                # 此焦点可能被操控，降低优先级，投其他合法目标
                for alt in obs.legal_targets:
                    alt_evidence = len(memory.suspicion_evidence.get(alt, []))
                    if alt != focus and alt_evidence >= 1:
                        return ActionPlan(
                            action_type="vote",
                            target=alt,
                            reasoning=f"焦点{focus}证据薄弱({focus_evidence}条)且多为复述({len(analysis.echoers)}人)，"
                                       f"改为投票{alt}（有{alt_evidence}条证据）",
                        )

            # 焦点有足够证据
            if focus in obs.legal_targets and focus_evidence >= 2:
                return ActionPlan(
                    action_type="vote",
                    target=focus,
                    reasoning=f"投票焦点{focus}，基于{focus_evidence}条怀疑证据",
                )

        # P7: 证据不足，允许低置信 pass (P0-7: pass优先于policy_default vote)
        if best_evidence_count == 0:
            return ActionPlan(
                action_type="pass",
                reasoning="当前无充分怀疑证据（所有合法目标suspicion_evidence为0），"
                          "不建议盲目投票。如需投票请在reason_summary中说明证据不足。",
                plan_source="evidence_based",
                plan_confidence=0.6,
                plan_reason="no evidence; pass is better than blind vote",
            )

        # P8: 最后一招 — 少量证据但必须投
        return ActionPlan(
            action_type="vote",
            target=best_target,
            reasoning=f"投票{best_target}（证据有限，仅{best_evidence_count}条）。"
                       f"请在reason_summary中引用具体证据，不要使用'多人怀疑'等弱理由。",
            plan_source="policy_default",
            plan_confidence=0.3,
            plan_reason=f"weak evidence ({best_evidence_count} items) but must vote; selected best available target",
        )

    def get_constraints(self, observation: AgentObservation, memory: MemoryState) -> list[str]:
        return [
            "不允许无证据跟风投票",
            "vote必须基于suspicion_evidence",
            "如果焦点由多人复述但证据薄弱，降低该目标优先级",
        ]


# ================================================================
# Policy Factory
# ================================================================

class RolePolicyFactory:
    """角色策略工厂"""

    _policies = {
        "werewolf": WerewolfPolicy,
        "seer": SeerPolicy,
        "witch": WitchPolicy,
        "guard": GuardPolicy,
        "hunter": HunterPolicy,
        "villager": VillagerPolicy,
    }

    @classmethod
    def create(cls, role: str) -> BaseRolePolicy:
        policy_class = cls._policies.get(role, VillagerPolicy)
        return policy_class()

    @classmethod
    def get_constraints(cls, role: str, observation: AgentObservation, memory: MemoryState) -> list[str]:
        policy = cls.create(role)
        return policy.get_constraints(observation, memory)
