"""MemoryUpdater — 从公开事件中提取结构化记忆

功能：
1. claim extraction: 区分 self_claim 和 comment_on_claim
2. vote extraction: 记录每票的 voter/target/reason
3. verified fact update: 玩家死亡翻牌后更新验证状态
4. suspicion evidence: 每个怀疑必须绑定 evidence

关键原则：
- self_claim 只记录第一人称身份声明
- 不确定时不标为 self_claim
- 每条 evidence 保留 raw_text 来源
"""

import re
import hashlib
from typing import Optional

from .schemas import MemoryState, Evidence, AgentObservation


class MemoryUpdater:
    """结构化记忆更新器"""

    def update(self, memory: MemoryState, observation: AgentObservation, public_history: list[dict]) -> MemoryState:
        """根据最新Observation和公开历史更新记忆"""
        # 1. 提取身份声明
        self._extract_claims(memory, public_history)

        # 2. 提取投票历史
        self._extract_votes(memory, public_history, observation.day)

        # 3. 提取怀疑证据
        self._extract_suspicion(memory, public_history, observation.day)

        # 3.5 提取自由讨论
        self._extract_discussions(memory, public_history, observation.day)

        # 4. 更新已验证事实
        self._update_verified_facts(memory, observation)

        # 5. 记录私有事实
        self._record_private_facts(memory, observation)

        return memory

    def apply_action_result(self, memory: MemoryState, trace) -> MemoryState:
        """将行动结果应用到记忆"""
        if hasattr(trace, 'to_dict'):
            trace_dict = trace.to_dict()
        else:
            trace_dict = trace

        memory.self_reflections.append({
            "day": trace_dict.get("day", 0),
            "phase": trace_dict.get("phase", ""),
            "action": trace_dict.get("final_action", {}),
            "reason_summary": trace_dict.get("reason_summary", ""),
        })
        memory.used_for.setdefault("private_decision", [])
        memory.used_for["private_decision"].append(trace_dict.get("phase", ""))

        # 限制reflections数量
        if len(memory.self_reflections) > 50:
            memory.self_reflections = memory.self_reflections[-50:]

        return memory

    def mark_memory_usage(self, memory: MemoryState, used_for: str, memory_ids: list[str] | None = None) -> MemoryState:
        memory.used_for.setdefault(used_for, [])
        for memory_id in memory_ids or []:
            if memory_id not in memory.used_for[used_for]:
                memory.used_for[used_for].append(memory_id)
        return memory

    # ================================================================
    # Claim Extraction
    # ================================================================

    def _extract_claims(self, memory: MemoryState, public_history: list[dict]):
        """从历史中提取身份声明，区分 self_claim 和 comment_on_claim"""
        for event in public_history[-10:]:
            event_type = event.get("type")
            if event_type not in ("public_speech", "speech"):
                continue

            content = event.get("content", "")
            speaker = event.get("speaker_id", event.get("player_id", "unknown"))
            if not content or not speaker:
                continue

            # 先尝试提取 self_claim
            self_claims = self._detect_self_claims(speaker, content)
            if self_claims:
                for claim in self_claims:
                    memory.public_claims[speaker] = claim
                continue  # 发言者已自跳，不再提取讨论

            # 未自跳时提取 comment_on_claim
            discussions = self._detect_claim_discussions(speaker, content)
            for d in discussions:
                if d not in memory.claim_discussions:
                    memory.claim_discussions.append(d)

    def _detect_self_claims(self, speaker: str, content: str) -> list[dict]:
        """检测自跳身份声明

        规则：
        - 必须包含第一人称 + 身份声明或查验动作
        - "建议预言家报验人" → NOT self_claim
        - "我跳预言家" → self_claim
        - "我查验了player_6是好人" → self_claim (seer)
        """
        claims = []
        content_clean = content.strip()

        patterns = [
            # 预言家自跳
            (r"我(?:是|就是|才是|才是真正的|是真)?\s*\d*\s*号?\s*预言家", "seer"),
            (r"我(?:跳|悍跳|对跳|起跳)\s*预言家", "seer"),
            (r"我(?:昨晚|昨天|昨夜|第一[夜天]|第[一二三四五]天)\s*验(?:了|过|的)?\s*\d*\s*号?\s*\S*\s*(?:是|为)?\s*(?:好人|狼人|狼|查杀|金水)", "seer"),
            # 女巫自跳
            (r"我(?:是|就是|才是|跳)\s*\d*\s*号?\s*女巫", "witch"),
            (r"我(?:毒|救|用药)(?:了|过)\s*\d+", "witch"),
            # 猎人自跳
            (r"我(?:是|就是|才是|跳)\s*\d*\s*号?\s*猎人", "hunter"),
            # 守卫自跳
            (r"我(?:是|就是|才是|跳)\s*\d*\s*号?\s*守卫", "guard"),
            (r"我(?:昨晚|昨夜|昨天)\s*守(?:了|过|的)?\s*\d+", "guard"),
            # 平民自跳
            (r"我(?:是|就是|才是|只是一介|只是一个)\s*\d*\s*号?\s*(?:平民|村民|普通村民|普通平民|好人)", "villager"),
            (r"我(?:是个|就是个|只是一个)\s*平民", "villager"),
            (r"我(?:是个|就是个|只是一个)\s*村民", "villager"),
        ]

        for pattern, role_name in patterns:
            match = re.search(pattern, content_clean, re.IGNORECASE)
            if match:
                claim = {
                    "speaker": speaker,
                    "claimed_role": role_name,
                    "self_claim": True,
                    "raw_text": content_clean[:200],
                    "claim_type": "self_claim",
                }
                # 提取查验详情
                if role_name == "seer":
                    check_matches = re.findall(
                        r"(?:验|查验|查)(?:了|过|的)?\s*(\d+)\s*号?\s*(?:玩家)?\s*(?:是|为|身份是)?\s*(好人|狼人|狼|查杀|金水|坏人)",
                        content_clean,
                    )
                    if check_matches:
                        claim["check_details"] = [
                            {"target": f"player_{m[0]}", "result": m[1]}
                            for m in check_matches
                        ]
                claims.append(claim)
                break

        return claims

    def _detect_claim_discussions(self, speaker: str, content: str) -> list[dict]:
        """检测对他人身份的讨论（明确 NOT self_claim）

        关键区分：
        - "建议预言家报验人" → comment_on_claim (suggest_claim)
        - "player_8跳预言家" → comment_on_claim (discuss_other_claim)
        - "我信player_8" → comment_on_claim (opinion_on_claim)
        """
        discussions = []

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
                    "claim_type": "comment_on_claim",
                    "self_claim": False,
                    "raw_text": content[:200],
                })
                break

        return discussions

    # ================================================================
    # Vote Extraction
    # ================================================================

    def _extract_votes(self, memory: MemoryState, public_history: list[dict], current_day: int):
        """提取投票记录"""
        for event in public_history:
            if event.get("type") != "vote":
                continue

            voter = event.get("voter_id", event.get("voter", "unknown"))
            target = event.get("target_id", event.get("target", "unknown"))
            day = event.get("day", event.get("round_number", current_day))

            vote_entry = {
                "voter": voter,
                "target": target,
                "day": day,
                "phase": event.get("phase", "vote"),
                "reason": event.get("reason", ""),
            }

            # 去重
            already_recorded = any(
                v.get("voter") == voter and v.get("day") == day
                for v in memory.vote_history
            )
            if not already_recorded:
                memory.vote_history.append(vote_entry)

        # 限制数量
        if len(memory.vote_history) > 200:
            memory.vote_history = memory.vote_history[-200:]

    # ================================================================
    # Suspicion Evidence
    # ================================================================

    def _extract_suspicion(self, memory: MemoryState, public_history: list[dict], current_day: int):
        """提取怀疑证据，每个怀疑必须绑定evidence"""
        for event in public_history[-10:]:
            event_type = event.get("type")
            if event_type not in ("public_speech", "speech"):
                continue

            content = event.get("content", "")
            speaker = event.get("speaker_id", event.get("player_id", "unknown"))
            day = event.get("day", event.get("round_number", current_day))
            phase = event.get("phase", "speech")

            # 检测怀疑表达 - 扩展覆盖更多中文口语怀疑模式
            suspicion_patterns = [
                # 显性怀疑
                (r"(?:我\s*)?怀疑\s*(\d+)\s*号?", "explicit_suspect"),
                (r"(\d+)\s*号?\s*(?:很|非常|特别|太)?\s*可疑", "suspicious"),
                (r"(\d+)\s*号?\s*狼面大", "wolf_likely"),
                (r"(\d+)\s*号?\s*像狼", "looks_wolf"),
                # 行为模式怀疑
                (r"(\d+)\s*号?\s*在带节奏", "agenda_driving"),
                (r"(\d+)\s*号?\s*在搅(?:局|混水)", "disrupting"),
                (r"(\d+)\s*号?\s*发言(?:矛盾|前后不一致)", "contradiction"),
                (r"(\d+)\s*号?\s*没报验人", "no_check_report"),
                (r"(\d+)\s*号?\s*逻辑不(?:对|通|合理)", "bad_logic"),
                (r"(\d+)\s*号?\s*(?:盲目|无脑)?\s*跟(?:风|票)", "echo_vote"),
                (r"(\d+)\s*号?\s*划水", "lurking"),
                (r"(\d+)\s*号?\s*站边太快", "quick_side"),
                # 关系型怀疑
                (r"(\d+)\s*号?\s*(?:在|可能)?\s*(?:保护|掩护|包庇)\s*(\d+)\s*号?", "protecting"),
                (r"(\d+)\s*号?\s*攻击\s*(\d+)\s*号?\s*没证据", "groundless_attack"),
                # 身份型怀疑
                (r"(\d+)\s*号?\s*可能(?:是|在)?\s*悍跳", "likely_bluff"),
                (r"(\d+)\s*号?\s*像在抗推(?:好人)?", "likely_framing"),
                # 传统的怀疑+标狼模式
                (r"(?:怀疑|可疑|像狼|是狼|狼人|铁狼|标狼)\s*(\d+)\s*号?", "classic_suspect"),
                (r"(?:出局|票|投)\s*(\d+)\s*号?", "eliminate"),
            ]

            for pattern, evidence_type in suspicion_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match_tuple in matches:
                    # 处理单目标和双目标模式
                    if isinstance(match_tuple, tuple):
                        # 多目标匹配（如 "X 保护 Y"）
                        targets = [f"player_{m}" for m in match_tuple if m]
                    else:
                        targets = [f"player_{match_tuple}"]

                    for target in targets:
                        if target == speaker:
                            continue

                        evidence = Evidence(
                            day=day,
                            phase=phase,
                            actor=speaker,
                            raw_text=content[:200],
                            event_id=event.get("event_id", hashlib.md5(content.encode()).hexdigest()[:8]),
                            confidence=0.5,
                        )

                        if target not in memory.suspicion_evidence:
                            memory.suspicion_evidence[target] = []
                        existing_texts = [e.raw_text for e in memory.suspicion_evidence[target]]
                        if content[:200] not in existing_texts:
                            memory.suspicion_evidence[target].append(evidence)
                            memory.used_for.setdefault("identity_inference", [])
                            memory.used_for["identity_inference"].append(target)

    def _extract_discussions(self, memory: MemoryState, public_history: list[dict], current_day: int):
        for event in public_history[-20:]:
            if event.get("type") not in ("discussion", "public_speech", "speech"):
                continue
            if event.get("type") not in ("discussion",):
                continue
            content = event.get("content", "")
            speaker = event.get("speaker_id", event.get("player_id", "unknown"))
            if not content or not speaker:
                continue
            target = event.get("target_id") or event.get("target")
            discussion_type = event.get("discussion_type") or "summarize"
            memory.claim_discussions.append({
                "speaker": speaker,
                "target": target,
                "discussion_type": discussion_type,
                "claim_type": "discussion",
                "self_claim": False,
                "raw_text": content[:200],
                "day": current_day,
            })
            memory.used_for.setdefault("speech_style", [])
            memory.used_for["speech_style"].append(speaker)
            memory.used_for.setdefault("strategy_reminder", [])
            memory.used_for["strategy_reminder"].append(discussion_type)

    # ================================================================
    # Verified Facts
    # ================================================================

    def _update_verified_facts(self, memory: MemoryState, observation: AgentObservation):
        """当玩家死亡翻牌后更新验证状态"""
        confirmed = observation.public_state.confirmed_facts
        for fact in confirmed:
            fact_key = f"{fact.get('claimer')}_{fact.get('target')}_{fact.get('type')}"
            already_recorded = any(
                f"{f.get('claimer')}_{f.get('target')}_{f.get('type')}" == fact_key
                for f in memory.verified_facts
            )
            if not already_recorded:
                memory.verified_facts.append(fact)

                # 检测矛盾
                claimer = fact.get("claimer")
                target = fact.get("target")
                claimed = fact.get("claimed_result")
                revealed = fact.get("revealed_role")

                if fact.get("verification") == "mismatched":
                    memory.contradictions.append({
                        "type": "claim_mismatch",
                        "claimer": claimer,
                        "target": target,
                        "claimed": claimed,
                        "revealed": revealed,
                        "day": observation.day,
                    })

        # 限制数量
        if len(memory.verified_facts) > 50:
            memory.verified_facts = memory.verified_facts[-50:]

    # ================================================================
    # Private Facts
    # ================================================================

    def _record_private_facts(self, memory: MemoryState, observation: AgentObservation):
        """记录私有事实（不对外暴露）"""
        ps = observation.private_state

        # 预言家查验结果
        if ps.seer_results:
            for target, result in ps.seer_results.items():
                fact = {
                    "type": "seer_check",
                    "target": target,
                    "result": result,
                    "day": observation.day,
                }
                if fact not in memory.private_facts:
                    memory.private_facts.append(fact)

        # 狼人队友
        if ps.known_teammates:
            fact = {
                "type": "wolf_team",
                "teammates": ps.known_teammates,
                "day": observation.day,
            }
            if fact not in memory.private_facts:
                memory.private_facts.append(fact)

        if len(memory.private_facts) > 50:
            memory.private_facts = memory.private_facts[-50:]
