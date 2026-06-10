from typing import List, Dict, Optional, Any, Tuple
import asyncio
import re
from collections import defaultdict
from .role_manager import Role, Team, Player, RoleManager
from .phase_manager import GamePhase, NightPhase, PhaseManager, phase_to_str
from .models import GameState, Observation, Action, ActionType
from ..communication.message_bus import MessageBus, MessageType
from ..communication.information_filter import InformationFilter
from ..communication.information_control import InformationControl
from ..agents.player_agent import PlayerAgent
from ..agents.harness.agent_harness import AgentHarness
from ..agents.llm_integration import llm_client
from ..logs.game_logger import GameLogger





class GameEngine:
    ABSTAIN_TARGET = "abstain"

    def __init__(
        self, 
        logger: GameLogger, 
        message_bus: MessageBus,
        use_unified_player_agent: bool = True,
        use_legacy_agent: bool = True
    ):
        self.state = GameState()
        self.phase_manager = PhaseManager()
        self.logger = logger
        self.message_bus = message_bus
        self.phase_manager.add_listener(self.on_phase_change)
        self.game_id: Optional[str] = None
        self.round_number: int = 0
        
        # Harness配置
        self.use_unified_player_agent = use_unified_player_agent
        self.use_legacy_agent = use_legacy_agent
        
        # 初始化信息过滤器
        self.information_control = InformationControl()
        self.information_filter = InformationFilter(self.information_control)
        
        # 玩家Agent字典
        self.player_agents: Dict[str, PlayerAgent] = {}
        self.last_night_actions_summary: Dict[str, Any] = {}

    @classmethod
    def is_abstain_target(cls, target_id: Optional[str]) -> bool:
        if target_id is None:
            return True
        return str(target_id).strip().lower() in {"", cls.ABSTAIN_TARGET, "pass", "弃票"}
    
    def on_phase_change(self, phase: GamePhase, night_subphase: Optional[NightPhase]) -> None:
        self.round_number = self.phase_manager.day_count
        self.logger.log_phase_change(self.game_id, phase, night_subphase)
        self.logger.log_phase_start(self.game_id, phase, night_subphase)
    
    def initialize_game(
        self,
        player_ids: List[str],
        game_id: str,
        win_condition_mode: str = "wolf_parity",
        agent_assignments: Optional[Dict[str, str]] = None,
        agent_profiles: Optional[Dict[str, Dict[str, Any]]] = None,
        player_types: Optional[Dict[str, str]] = None,
    ) -> None:
        self.game_id = game_id
        self.round_number = self.phase_manager.day_count
        self.state = GameState(win_condition_mode=win_condition_mode)
        self.player_agents = {}
        
        role_assignments = RoleManager.assign_roles(player_ids)
        self.state.agent_assignments = dict(agent_assignments or {})
        self.state.player_types = dict(player_types or {})

        # 创建AgentHarness实例（所有PlayerAgent共享）
        harness = AgentHarness(llm_client=llm_client) if self.use_unified_player_agent else None
        if harness and agent_assignments:
            from ..agents.harness.agent_identity import GameSeatAssignment
            harness.set_seat_assignment(GameSeatAssignment(game_id=game_id, seat_map=agent_assignments))
            harness.set_agent_metadata(agent_profiles or {})

        for player_id, role in role_assignments.items():
            player_type = self.state.player_types.get(player_id, "ai")
            self.state.players[player_id] = Player(player_id, role, player_type=player_type)
            agent_id = self.state.agent_assignments.get(player_id)
            if agent_id:
                profile = (agent_profiles or {}).get(agent_id, {})
                self.state.players[player_id].agent_id = agent_id
                self.state.players[player_id].display_name = profile.get("name") or profile.get("display_name") or agent_id
                self.state.players[player_id].persona = profile.get("persona")
            self.logger.log_role_assignment(game_id, player_id, role)

            # 初始化PlayerAgent（使用Harness管道）
            if self.use_unified_player_agent:
                self.player_agents[player_id] = PlayerAgent(
                    player_id=player_id,
                    role=role,
                    logger=self.logger,
                    use_legacy_agent=False,  # Harness模式不需要Legacy fallback
                    harness=harness,
                )
        
        self.message_bus.broadcast_game_start(self.game_id, role_assignments)
        self.logger.log_game_start(game_id, player_ids, role_assignments)
    
    def get_alive_players(self) -> List[Player]:
        return [p for p in self.state.players.values() if p.alive]
    
    def get_alive_player_ids(self) -> List[str]:
        return [p.player_id for p in self.get_alive_players()]
    
    def get_werewolves(self) -> List[Player]:
        return [p for p in self.get_alive_players() if p.role == Role.WEREWOLF]
    
    def get_good_players(self) -> List[Player]:
        return [p for p in self.get_alive_players() if p.get_team() == Team.GOOD]
    
    def check_game_end(self) -> Optional[Team]:
        """
        检查游戏是否结束，返回获胜方（简化版，保持向后兼容）
        """
        result = self.check_game_end_detailed()
        return result.get('winner')
    
    def check_game_end_detailed(self) -> Dict[str, Any]:
        """
        检查游戏是否结束，返回详细的胜负信息
        :return: 包含winner、win_reason、win_condition_mode、alive_roles、dead_roles的字典
        """
        alive_wolves = len(self.get_werewolves())
        alive_good = len(self.get_good_players())
        total_alive = alive_wolves + alive_good
        
        # 统计存活和死亡的角色
        alive_roles: Dict[str, int] = {}
        dead_roles: Dict[str, int] = {}
        
        for pid, player in self.state.players.items():
            role_str = player.role.value
            if player.alive:
                alive_roles[role_str] = alive_roles.get(role_str, 0) + 1
            else:
                dead_roles[role_str] = dead_roles.get(role_str, 0) + 1
        
        winner = None
        win_reason = None
        win_condition_mode = self.state.win_condition_mode
        
        if alive_wolves == 0:
            winner = Team.GOOD
            win_reason = '所有狼人已被消灭'
            win_condition_mode = 'slaughter_side'
        elif win_condition_mode == "slaughter_side":
            # 屠边模式：检查是否所有神职或所有平民都死亡
            alive_good_players = self.get_good_players()
            alive_villagers = [p for p in alive_good_players if p.role == Role.VILLAGER]
            alive_gods = [p for p in alive_good_players if p.role in [Role.SEER, Role.WITCH, Role.HUNTER, Role.GUARD]]
            
            if not alive_villagers:
                winner = Team.WEREWOLF
                win_reason = '所有平民已被消灭（屠边模式）'
            elif not alive_gods:
                winner = Team.WEREWOLF
                win_reason = '所有神职已被消灭（屠边模式）'
        elif win_condition_mode == "wolf_parity":
            # 狼人数量相等模式
            if alive_wolves >= alive_good and total_alive > 0:
                winner = Team.WEREWOLF
                win_reason = f'狼人数量({alive_wolves})大于等于好人数量({alive_good})'
        
        return {
            'winner': winner,
            'win_reason': win_reason,
            'win_condition_mode': win_condition_mode,
            'alive_wolves': alive_wolves,
            'alive_good': alive_good,
            'alive_roles': alive_roles,
            'dead_roles': dead_roles
        }
    
    def process_night_actions(self) -> List[str]:
        eliminated = []
        night_actions_summary = {}
        
        # 先进行狼人投票结算
        if self.state.wolf_votes:
            self.resolve_wolf_votes()
        
        if self.state.night_kill_target and self.state.night_kill_target != self.state.night_guard_target:
            if self.state.night_kill_target != self.state.night_heal_target:
                eliminated.append(self.state.night_kill_target)
                self.state.players[self.state.night_kill_target].killed_at_night = True
                self.state.players[self.state.night_kill_target].death_cause = "night_kill"
                self.state.players[self.state.night_kill_target].alive = False
            else:
                night_actions_summary['healed_target'] = self.state.night_kill_target
        
        if self.state.night_poison_target and self.state.night_poison_target not in eliminated:
            eliminated.append(self.state.night_poison_target)
            self.state.players[self.state.night_poison_target].poisoned = True
            self.state.players[self.state.night_poison_target].death_cause = "witch_poison"
            self.state.players[self.state.night_poison_target].alive = False
        
        # 对每个被淘汰的玩家验证预言家的查验
        for player_id in eliminated:
            self._verify_seer_claims_for_eliminated(player_id)
        
        # 记录夜晚动作汇总
        night_actions_summary.update({
            'kill_target': self.state.night_kill_target,
            'heal_target': self.state.night_heal_target,
            'poison_target': self.state.night_poison_target,
            'guard_target': self.state.night_guard_target,
            'seer_target': self.state.night_seer_target,
            'wolf_votes': self.state.wolf_votes
        })
        
        for player_id in eliminated:
            self.state.eliminated_players.append(player_id)
            cause = self.state.players[player_id].death_cause or "night_kill"
            self.message_bus.broadcast_player_eliminated(self.game_id, player_id, cause)
            self.logger.log_player_eliminated(self.game_id, player_id, cause)
        
        # 记录夜晚阶段结算
        self.logger.log_phase_resolution(
            self.game_id, 
            GamePhase.NIGHT, 
            eliminated=eliminated,
            night_actions=night_actions_summary
        )
        
        self.last_night_actions_summary = night_actions_summary.copy()
        self.state.guard_last_target = self.state.night_guard_target
        self.reset_night_state()
        return eliminated

    def build_day_opening_summary(self, eliminated: List[str]) -> str:
        day = self.phase_manager.day_count
        if eliminated:
            deaths = "、".join(pid.replace("player_", "P") for pid in eliminated)
            return f"第{day}天开始，昨夜死亡：{deaths}。今天先围绕刀口、守救可能和昨日发言矛盾展开。"
        return f"第{day}天开始，昨夜平安夜。今天需要重点讨论平安夜成因，并从昨日发言和投票倾向里找新增焦点。"

    def build_vote_rally_summary(self) -> str:
        day = self.phase_manager.day_count
        speeches = self._current_day_speech_events(day=day)
        if not speeches:
            return f"第{day}天发言结束，尚无有效公开发言，进入投票前请谨慎处理分歧。"

        speakers: List[str] = []
        seen = set()
        for event in speeches:
            raw_pid = event.get("player_id")
            if not raw_pid:
                continue
            pid = raw_pid.replace("player_", "P")
            if pid in seen:
                continue
            seen.add(pid)
            speakers.append(pid)
        latest = speeches[-1].get("content", "")
        latest_summary = latest[:60] + ("..." if len(latest) > 60 else "")
        return (
            f"第{day}天发言结束，已发言：{'、'.join(speakers)}。"
            f"投票前请围绕最新争议收束，最后一段焦点是：{latest_summary}"
        )

    def _current_day_speech_events(self, day: Optional[int] = None) -> List[Dict[str, Any]]:
        current_day = day if day is not None else self.phase_manager.day_count
        return [
            event for event in self.state.history
            if event.get("type") in ("public_speech", "speech")
            and event.get("day", event.get("day_count", event.get("round_number"))) == current_day
        ]

    def _normalize_player_ref(self, raw_ref: Optional[str], alive_players: set[str]) -> Optional[str]:
        if not raw_ref:
            return None
        text = str(raw_ref).strip()
        if text in alive_players:
            return text
        match = re.search(r"(?:player_|[Pp])(\d+)$", text)
        if not match:
            return None
        number = match.group(1)
        candidates = [f"player_{number}", f"p{number}"]
        for candidate in candidates:
            if candidate in alive_players:
                return candidate
        return None

    def _extract_speech_structured_info(self, speaker: str, content: str, alive_players: set[str]) -> Dict[str, Any]:
        text = str(content or "").strip()
        mentioned_targets: List[str] = []
        for match in re.finditer(r"player_(\d+)|[Pp](\d+)", text):
            target = self._normalize_player_ref(match.group(0), alive_players)
            if not target:
                continue
            if target == speaker or target not in alive_players or target in mentioned_targets:
                continue
            mentioned_targets.append(target)

        claims: List[str] = []
        claim_patterns = [
            (r"我(?:是|跳|起跳).{0,6}预言家", "seer"),
            (r"我(?:是|跳).{0,6}女巫", "witch"),
            (r"我(?:是|跳).{0,6}猎人", "hunter"),
            (r"我(?:是|跳).{0,6}守卫", "guard"),
            (r"我(?:是|就是|只是).{0,8}(?:平民|村民)", "villager"),
        ]
        for pattern, claim in claim_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                claims.append(claim)

        question_items: List[Dict[str, Any]] = []
        for sentence in re.split(r"[。！？!?；;]", text):
            sentence = sentence.strip()
            if not sentence:
                continue
            is_question = ("?" in sentence or "？" in sentence or any(k in sentence for k in ("为什么", "能解释", "请解释", "怎么解释", "依据是什么", "动机是什么")))
            if not is_question:
                continue
            targets = []
            for match in re.finditer(r"player_(\d+)|[Pp](\d+)", sentence):
                target = self._normalize_player_ref(match.group(0), alive_players)
                if not target:
                    continue
                if target in alive_players and target != speaker and target not in targets:
                    targets.append(target)
            question_items.append({
                "content": sentence[:120],
                "targets": targets,
            })

        suspicion_targets: List[str] = []
        suspicion_keywords = ("怀疑", "质疑", "可疑", "像狼", "是狼", "矛盾", "带票", "冲票", "不可信", "问题很大")
        if any(keyword in text for keyword in suspicion_keywords):
            suspicion_targets = [target for target in mentioned_targets if target != speaker]

        vote_intent = None
        vote_patterns = [
            r"(?:投|归票|出掉|放逐|票给)\s*(player_\d+|[Pp]\d+)",
            r"(?:我会投|我倾向投|我建议投)\s*(player_\d+|[Pp]\d+)",
        ]
        for pattern in vote_patterns:
            vote_match = re.search(pattern, text, re.IGNORECASE)
            if not vote_match:
                continue
            vote_intent = self._normalize_player_ref(vote_match.group(1), alive_players)
            if vote_intent and vote_intent != speaker:
                break
        if vote_intent == speaker:
            vote_intent = None

        return {
            "speaker": speaker,
            "claims": claims,
            "questions": question_items,
            "vote_intent": vote_intent,
            "mentioned_targets": mentioned_targets,
            "suspicion_targets": suspicion_targets,
        }

    def _build_discussion_topics_from_speech(self, max_topics: int = 3) -> List[Dict[str, Any]]:
        day = self.phase_manager.day_count
        alive_players = set(self.get_alive_player_ids())
        speeches = self._current_day_speech_events(day=day)
        if not speeches:
            return []

        structured_rows: List[Dict[str, Any]] = []
        target_heat: Dict[str, int] = defaultdict(int)

        for event in speeches:
            speaker = event.get("speaker_id") or event.get("player_id")
            if not speaker or speaker not in alive_players:
                continue
            structured = self._extract_speech_structured_info(
                speaker=speaker,
                content=str(event.get("content", "")),
                alive_players=alive_players,
            )
            event["speech_structured"] = structured
            structured_rows.append(structured)

            for target in structured["suspicion_targets"]:
                target_heat[target] += 3
            for q in structured["questions"]:
                for target in q.get("targets", []):
                    target_heat[target] += 2
            if structured["vote_intent"]:
                target_heat[structured["vote_intent"]] += 1

        topic_candidates: List[Dict[str, Any]] = []
        for row in structured_rows:
            speaker = row["speaker"]
            for target in row["suspicion_targets"]:
                topic_candidates.append({
                    "speaker": speaker,
                    "target": target,
                    "intent": "challenge",
                    "topic": f"{speaker.replace('player_', 'P')}质疑{target.replace('player_', 'P')}的发言与票型逻辑",
                    "priority": 6 + target_heat.get(target, 0),
                })
            for question in row["questions"]:
                for target in question.get("targets", []):
                    topic_candidates.append({
                        "speaker": speaker,
                        "target": target,
                        "intent": "question",
                        "topic": question.get("content") or f"请{target.replace('player_', 'P')}解释刚才的关键表述",
                        "priority": 5 + target_heat.get(target, 0),
                    })
            vote_target = row["vote_intent"]
            if vote_target:
                topic_candidates.append({
                    "speaker": speaker,
                    "target": vote_target,
                    "intent": "push_vote",
                    "topic": f"{speaker.replace('player_', 'P')}要求归票{vote_target.replace('player_', 'P')}，请被点名者回应",
                    "priority": 4 + target_heat.get(vote_target, 0),
                })

        deduped: List[Dict[str, Any]] = []
        seen_keys = set()
        for candidate in sorted(topic_candidates, key=lambda item: (-item["priority"], item["speaker"], item["target"])):
            if candidate["speaker"] == candidate["target"]:
                continue
            if candidate["speaker"] not in alive_players or candidate["target"] not in alive_players:
                continue
            key = (
                candidate["speaker"],
                candidate["target"],
                candidate["intent"],
                re.sub(r"\s+", " ", candidate["topic"]).strip().lower(),
            )
            if key in seen_keys:
                continue
            seen_keys.add(key)
            deduped.append(candidate)
            if len(deduped) >= max_topics:
                break

        topics: List[Dict[str, Any]] = []
        for idx, item in enumerate(deduped):
            topics.append({
                "topic_id": f"day{day}_topic_{idx + 1}",
                "day": day,
                "speaker": item["speaker"],
                "target": item["target"],
                "intent": item["intent"],
                "topic": item["topic"][:160],
            })
        return topics

    def _build_discussion_turn_plan(self, topics: List[Dict[str, Any]], max_messages: int) -> List[Dict[str, Any]]:
        day = self.phase_manager.day_count
        alive_players = set(self.get_alive_player_ids())
        turns: List[Dict[str, Any]] = []
        max_count = max(1, max_messages)

        def _append_turn(topic_index: int, turn_role: str, player_id: str, target: Optional[str], intent: str, topic_text: str) -> None:
            turn_id = f"day{day}_topic{topic_index + 1}_{turn_role}_{len(turns) + 1}"
            turns.append({
                "turn_id": turn_id,
                "day": day,
                "topic_id": topics[topic_index]["topic_id"],
                "topic_index": topic_index,
                "player_id": player_id,
                "target": target,
                "intent": intent,
                "topic": topic_text[:160],
                "discussion_type": turn_role,
                "status": "pending",
            })

        for topic_index, topic in enumerate(topics):
            if len(turns) >= max_count:
                break

            challenger = topic["speaker"]
            target = topic["target"]
            topic_text = topic["topic"]
            if challenger not in alive_players or target not in alive_players or challenger == target:
                continue

            _append_turn(topic_index, "challenge", challenger, target, topic["intent"], topic_text)
            if len(turns) >= max_count:
                break
            _append_turn(topic_index, "defense", target, challenger, "defense", topic_text)
            if len(turns) >= max_count:
                break
            # rebuttal 为可选回合：在配额允许时才加入
            _append_turn(topic_index, "rebuttal", challenger, target, "rebuttal", topic_text)

        return turns[:max_count]

    def select_discussion_participants(self, max_participants: int = 4) -> List[Dict[str, Any]]:
        """基于白天第一轮发言生成讨论topic和微回合计划。"""
        max_topics = max(1, min(max_participants, 4))
        max_messages = getattr(self.state, "discussion_max_messages", 8) or 8
        topics = self._build_discussion_topics_from_speech(max_topics=max_topics)

        if not topics:
            self.state.discussion_topics = []
            self.state.discussion_turns = []
            self.state.discussion_order = []
            self.state.current_discussion_turn = None
            self.state.discussion_summary_speaker = None
            return []

        turns = self._build_discussion_turn_plan(topics=topics, max_messages=max_messages)
        self.state.discussion_topics = topics
        self.state.discussion_turns = turns
        # discussion_order 保持向后兼容：前端和旧逻辑仍按该字段读取
        self.state.discussion_order = turns
        self.state.current_discussion_turn = None
        self.state.discussion_summary_speaker = None
        return turns

    def get_next_pending_discussion_turn(self) -> Optional[Dict[str, Any]]:
        alive_players = set(self.get_alive_player_ids())
        for turn in getattr(self.state, "discussion_turns", []):
            if turn.get("status") == "done":
                continue
            if turn.get("player_id") not in alive_players:
                continue
            return turn
        return None

    def mark_discussion_turn(self, turn_id: Optional[str], status: str = "done", content: str = "") -> None:
        if not turn_id:
            return
        for turn in getattr(self.state, "discussion_turns", []):
            if turn.get("turn_id") != turn_id:
                continue
            turn["status"] = status
            turn["content"] = content[:240]
            break

    def all_discussion_turns_completed(self) -> bool:
        return self.get_next_pending_discussion_turn() is None
    
    def reset_night_state(self) -> None:
        self.state.night_kill_target = None
        self.state.night_heal_target = None
        self.state.night_poison_target = None
        self.state.night_guard_target = None
        self.state.night_seer_target = None
        self.state.wolf_votes = {}  # 重置狼人投票
    
    def set_wolf_vote(self, wolf_id: str, target_id: str) -> bool:
        """
        记录单个狼人的投票
        :param wolf_id: 狼人ID
        :param target_id: 目标ID
        :return: 是否成功
        """
        if not self.state.players.get(wolf_id) or not self.state.players.get(target_id):
            return False
        if self.state.players[wolf_id].role != Role.WEREWOLF:
            return False
        if not self.state.players[wolf_id].alive:
            return False
        if wolf_id == target_id:
            return False
        
        self.state.wolf_votes[wolf_id] = target_id
        self.state.night_kill_target = self._calculate_wolf_consensus_target()
        self.logger.log_event(self.game_id, 'wolf_vote', {
            'wolf_id': wolf_id,
            'target_id': target_id,
            'provisional_target': self.state.night_kill_target
        })
        # 同时记录 night_action 日志
        actor_role = self.state.players[wolf_id].role.value
        self.logger.log_night_action(self.game_id, "kill", target_id, 
                                     actor=wolf_id, role=actor_role, 
                                     day=self.round_number, phase="night")
        return True

    def _calculate_wolf_consensus_target(self) -> Optional[str]:
        vote_counts: Dict[str, int] = {}
        for target_id in self.state.wolf_votes.values():
            if self.state.players.get(target_id) and self.state.players[target_id].alive:
                vote_counts[target_id] = vote_counts.get(target_id, 0) + 1
        if not vote_counts:
            return None
        max_votes = max(vote_counts.values())
        top_candidates = [target for target, count in vote_counts.items() if count == max_votes]
        if len(top_candidates) == 1:
            return top_candidates[0]
        if self.state.wolf_leader and self.state.wolf_leader in self.state.wolf_votes:
            return self.state.wolf_votes[self.state.wolf_leader]
        return sorted(top_candidates)[0]
    
    def resolve_wolf_votes(self) -> Dict[str, Any]:
        """
        解析狼人投票，使用多数决确定最终目标
        :return: 包含wolf_votes、resolution_rule、final_target的结果字典
        """
        wolf_votes = self.state.wolf_votes
        alive_wolves = self.get_werewolves()
        wolf_count = len(alive_wolves)
        
        if not wolf_votes or wolf_count == 0:
            return {
                'wolf_votes': wolf_votes,
                'resolution_rule': 'no_wolves',
                'final_target': None,
                'details': '没有存活的狼人或没有投票'
            }
        
        # 统计投票
        vote_counts: Dict[str, int] = {}
        for wolf_id, target_id in wolf_votes.items():
            vote_counts[target_id] = vote_counts.get(target_id, 0) + 1
        
        max_votes = max(vote_counts.values())
        top_candidates = [target for target, count in vote_counts.items() if count == max_votes]
        
        final_target = None
        resolution_rule = ''
        
        if len(top_candidates) == 1:
            # 有明确的多数票
            final_target = top_candidates[0]
            resolution_rule = 'majority_vote'
        else:
            # 平票情况
            if self.state.wolf_leader and self.state.wolf_leader in wolf_votes:
                # 使用狼队领袖的选择
                final_target = wolf_votes[self.state.wolf_leader]
                resolution_rule = 'wolf_leader'
            else:
                # 使用确定性的平局打破规则（选择ID最小的目标）
                final_target = sorted(top_candidates)[0]
                resolution_rule = 'tie_breaker_min_id'
        
        # 记录详细日志
        self.logger.log_event(self.game_id, 'wolf_vote_resolution', {
            'wolf_votes': wolf_votes,
            'vote_counts': vote_counts,
            'top_candidates': top_candidates,
            'resolution_rule': resolution_rule,
            'final_target': final_target,
            'wolf_leader': self.state.wolf_leader
        })
        
        # 记录狼人夜刀结算日志
        tie_break = None
        if resolution_rule == 'tie_breaker_min_id':
            tie_break = '选择ID最小的目标'
        elif resolution_rule == 'wolf_leader':
            tie_break = f'狼队领袖 {self.state.wolf_leader} 裁决'

        self.logger.log_night_kill_resolution(
            game_id=self.game_id,
            day=self.round_number,
            wolf_votes=wolf_votes,
            vote_counts=vote_counts,
            resolution_rule=resolution_rule,
            final_target=final_target,
            tie_break=tie_break
        )
        
        # 设置最终目标
        if final_target:
            self.state.night_kill_target = final_target
        
        return {
            'wolf_votes': wolf_votes,
            'vote_counts': vote_counts,
            'top_candidates': top_candidates,
            'resolution_rule': resolution_rule,
            'final_target': final_target
        }
    
    def set_wolf_leader(self, wolf_id: str) -> bool:
        """
        设置狼队领袖
        :param wolf_id: 狼人ID
        :return: 是否成功
        """
        if not self.state.players.get(wolf_id):
            return False
        if self.state.players[wolf_id].role != Role.WEREWOLF:
            return False
        if not self.state.players[wolf_id].alive:
            return False
        
        self.state.wolf_leader = wolf_id
        return True
    
    def process_vote(self) -> Optional[str]:
        vote_counts: Dict[str, int] = {}
        abstain_count = 0
        for voter, target in self.state.votes.items():
            voter_player = self.state.players.get(voter)
            if not voter_player or not voter_player.alive:
                continue
            if self.is_abstain_target(target):
                abstain_count += 1
                continue
            target_player = self.state.players.get(target)
            if not target_player or not target_player.alive:
                continue
            vote_counts[target] = vote_counts.get(target, 0) + 1
        
        if not vote_counts:
            result_type = "all_abstain" if abstain_count else "no_valid_votes"
            self.state.vote_attempts += 1
            self.logger.log_vote_tie(self.game_id, [], vote_counts, abstain_count)
            self.logger.log_vote_result(
                self.game_id,
                vote_counts=vote_counts,
                abstain_count=abstain_count,
                eliminated=None,
                result_type=result_type,
                top_candidates=[],
            )
            self.state.last_vote_result = {
                "vote_counts": vote_counts,
                "abstain_count": abstain_count,
                "eliminated": None,
                "result_type": result_type,
                "top_candidates": [],
            }
            self.state.history.append({
                "type": "vote_result",
                "vote_counts": vote_counts,
                "abstain_count": abstain_count,
                "eliminated": None,
                "result_type": result_type,
                "top_candidates": [],
                "day": self.round_number,
                "phase": "vote",
            })
            self.state.votes = {}
            if self.state.vote_attempts >= 2:
                self.state.vote_attempts = 0
                self.state.vote_max_retries_reached = True
            self.state.votes = {}
            self.state.pending_hunter_shooter = None if not self.state.pending_hunter_shooter else self.state.pending_hunter_shooter
            return None
        
        max_votes = max(vote_counts.values())
        top_candidates = [target for target, count in vote_counts.items() if count == max_votes]
        
        if len(top_candidates) > 1:
            self.state.vote_attempts += 1
            self.logger.log_vote_tie(self.game_id, top_candidates, vote_counts, abstain_count)
            self.logger.log_vote_result(
                self.game_id,
                vote_counts=vote_counts,
                abstain_count=abstain_count,
                eliminated=None,
                result_type="tie",
                top_candidates=top_candidates,
            )
            self.state.last_vote_result = {
                "vote_counts": vote_counts,
                "abstain_count": abstain_count,
                "eliminated": None,
                "result_type": "tie",
                "top_candidates": top_candidates,
            }
            self.state.history.append({
                "type": "vote_result",
                "vote_counts": vote_counts,
                "abstain_count": abstain_count,
                "eliminated": None,
                "result_type": "tie",
                "top_candidates": top_candidates,
                "day": self.round_number,
                "phase": "vote",
            })
            self.state.votes = {}
            if self.state.vote_attempts >= 2:
                self.state.vote_attempts = 0
                self.state.vote_max_retries_reached = True
                self.logger.log_event(self.game_id, "vote_max_retries", {
                    "message": "平票达到最大重试次数，无人被淘汰",
                    "candidates": top_candidates,
                    "day": self.phase_manager.day_count
                })
            self.state.votes = {}
            self.state.pending_hunter_shooter = None if not self.state.pending_hunter_shooter else self.state.pending_hunter_shooter
            return None
        
        eliminated = top_candidates[0]
        self.state.vote_attempts = 0
        self.state.vote_max_retries_reached = False
        self.state.players[eliminated].voted_out = True
        self.state.players[eliminated].death_cause = "vote_elimination"
        self.state.players[eliminated].alive = False
        if eliminated not in self.state.eliminated_players:
            self.state.eliminated_players.append(eliminated)

        self.logger.log_vote_result(
            self.game_id,
            vote_counts=vote_counts,
            abstain_count=abstain_count,
            eliminated=eliminated,
            result_type="eliminated",
            top_candidates=top_candidates,
        )
        self.state.last_vote_result = {
            "vote_counts": vote_counts,
            "abstain_count": abstain_count,
            "eliminated": eliminated,
            "result_type": "eliminated",
            "top_candidates": top_candidates,
        }
        self.state.history.append({
            "type": "vote_result",
            "vote_counts": vote_counts,
            "abstain_count": abstain_count,
            "eliminated": eliminated,
            "result_type": "eliminated",
            "top_candidates": top_candidates,
            "day": self.round_number,
            "phase": "vote",
        })
        
        # 验证预言家对该玩家的查验声明
        self._verify_seer_claims_for_eliminated(eliminated)
        
        self.message_bus.broadcast_player_eliminated(self.game_id, eliminated, "vote_elimination")
        self.logger.log_player_eliminated(self.game_id, eliminated, "vote_elimination")
        self.state.votes = {}
        
        # 检查被投票出局的是否是猎人，如果是且有开枪能力，触发猎人开枪事件
        if self.state.players[eliminated].role == Role.HUNTER and self.state.hunter_has_shoot:
            legal_targets = self.get_hunter_legal_targets(eliminated)
            self.state.pending_hunter_shooter = eliminated
            self.phase_manager.advance_to_hunter_shoot()
            self.logger.log_hunter_shoot_triggered(
                self.game_id, eliminated, 'vote',
                has_shoot_ability=True,
                legal_targets=legal_targets,
                available_actions=['shoot', 'pass']
            )
        
        return eliminated

    def _verify_seer_claims_for_eliminated(self, eliminated_player_id: str) -> None:
        """
        当玩家出局时，验证预言家对该玩家的查验声明
        """
        eliminated_role = self.state.players[eliminated_player_id].role
        
        # 查找针对这个玩家的预言家查验声明
        for claim in self.state.seer_claims:
            if claim.get('target') == eliminated_player_id:
                claimed_result = claim.get('claimed_result')
                verifier = claim.get('claimer')
                
                # 验证结果
                is_match = (
                    (claimed_result == 'werewolf' and eliminated_role == Role.WEREWOLF) or
                    (claimed_result == 'villager' and eliminated_role != Role.WEREWOLF)
                )
                
                # 记录验证事实
                verified_fact = {
                    'type': 'verified_seer_result',
                    'claimer': verifier,
                    'target': eliminated_player_id,
                    'claimed_result': claimed_result,
                    'revealed_role': eliminated_role.value,
                    'verification': 'matched' if is_match else 'mismatched',
                    'credibility_delta': '+high' if is_match else '-high',
                    'day': self.round_number
                }
                self.state.verified_facts.append(verified_fact)
                
                # 记录日志
                self.logger.log_event(self.game_id, 'verified_fact', verified_fact)

    def record_seer_claim(self, claimer_id: str, target_id: str, claimed_result: str, day: int) -> None:
        """
        记录预言家的查验声明
        """
        # 检查目标在声明时是否存活
        target_alive_at_claim = self.state.players.get(target_id, {}).alive if self.state.players.get(target_id) else False
        
        claim = {
            'type': 'seer_claim',
            'claimer': claimer_id,
            'target': target_id,
            'claimed_result': claimed_result,
            'claim_day': day,
            'target_alive_at_claim_time': target_alive_at_claim
        }
        self.state.seer_claims.append(claim)
        self.logger.log_event(self.game_id, 'seer_claim', claim)
    
    def get_hunter_legal_targets(self, hunter_id: str) -> List[str]:
        """
        获取猎人开枪的合法目标列表
        :param hunter_id: 猎人玩家ID
        :return: 合法目标列表（所有存活玩家，排除猎人自己）
        """
        legal_targets = [
            pid for pid in self.get_alive_player_ids()
            if pid != hunter_id
        ]
        return legal_targets
    
    def process_hunter_shoot(self, shooter_id: str, target_id: str) -> bool:
        """
        处理猎人开枪
        :param shooter_id: 开枪的猎人ID
        :param target_id: 被射击的目标ID
        :return: 是否成功开枪
        """
        player = self.state.players.get(shooter_id)
        if not player or player.role != Role.HUNTER:
            return False
        if not self.state.hunter_has_shoot:
            return False
        if self.state.pending_hunter_shooter and self.state.pending_hunter_shooter != shooter_id:
            return False
        if self.is_abstain_target(target_id):
            return self.process_hunter_pass(shooter_id)
        if not self.state.players.get(target_id):
            return False
        if not self.state.players[target_id].alive:
            return False
        if target_id == shooter_id:
            return False
        
        self.state.players[target_id].alive = False
        self.state.players[target_id].death_cause = "hunter_shoot"
        if target_id not in self.state.eliminated_players:
            self.state.eliminated_players.append(target_id)
        self.state.hunter_has_shoot = False
        self.state.pending_hunter_shooter = None
        
        self.message_bus.broadcast_player_eliminated(self.game_id, target_id, "hunter_shoot")
        self.logger.log_hunter_shoot(self.game_id, shooter_id, target_id)
        self.state.history.append({
            "type": "hunter_shoot",
            "shooter_id": shooter_id,
            "target_id": target_id,
            "is_pass": False,
            "day": self.round_number,
            "phase": "hunter_shoot",
        })
        if self.phase_manager.current_phase == GamePhase.HUNTER_SHOOT:
            self.phase_manager.advance_to_judgement()
        
        return True

    def process_hunter_pass(self, shooter_id: str) -> bool:
        player = self.state.players.get(shooter_id)
        if not player or player.role != Role.HUNTER:
            return False
        if not self.state.hunter_has_shoot:
            return False
        if self.state.pending_hunter_shooter and self.state.pending_hunter_shooter != shooter_id:
            return False

        self.state.hunter_has_shoot = False
        self.state.pending_hunter_shooter = None
        self.logger.log_hunter_shoot(self.game_id, shooter_id, None, is_pass=True)
        self.state.history.append({
            "type": "hunter_shoot",
            "shooter_id": shooter_id,
            "target_id": None,
            "is_pass": True,
            "day": self.round_number,
            "phase": "hunter_shoot",
        })
        if self.phase_manager.current_phase == GamePhase.HUNTER_SHOOT:
            self.phase_manager.advance_to_judgement()
        return True
    
    def set_night_kill(self, target_id: str, actor_id: str = None) -> None:
        self.state.night_kill_target = target_id
        actor_role = None
        if actor_id and self.state.players.get(actor_id):
            actor_role = self.state.players[actor_id].role.value
        self.logger.log_night_action(self.game_id, "kill", target_id, 
                                     actor=actor_id, role=actor_role, 
                                     day=self.round_number, phase="night")
    
    def set_night_heal(self, target_id: str, actor_id: str = None) -> None:
        if self.state.witch_has_antidote:
            self.state.night_heal_target = target_id
            self.state.witch_has_antidote = False
            actor_role = None
            if actor_id and self.state.players.get(actor_id):
                actor_role = self.state.players[actor_id].role.value
            self.logger.log_night_action(self.game_id, "heal", target_id, 
                                         actor=actor_id, role=actor_role, 
                                         day=self.round_number, phase="night")
    
    def set_night_poison(self, target_id: str, actor_id: str = None) -> None:
        if self.state.witch_has_potion:
            self.state.night_poison_target = target_id
            self.state.witch_has_potion = False
            actor_role = None
            if actor_id and self.state.players.get(actor_id):
                actor_role = self.state.players[actor_id].role.value
            self.logger.log_night_action(self.game_id, "poison", target_id, 
                                         actor=actor_id, role=actor_role, 
                                         day=self.round_number, phase="night")
    
    def set_night_guard(self, target_id: str, actor_id: str = None) -> None:
        self.state.night_guard_target = target_id
        actor_role = None
        if actor_id and self.state.players.get(actor_id):
            actor_role = self.state.players[actor_id].role.value
        self.logger.log_night_action(self.game_id, "guard", target_id, 
                                     actor=actor_id, role=actor_role, 
                                     day=self.round_number, phase="night")
    
    def set_night_seer(self, target_id: str, actor_id: str = None) -> None:
        self.state.night_seer_target = target_id
        result = self.state.players[target_id].role
        self.state.seer_results[target_id] = result
        actor_role = None
        if actor_id and self.state.players.get(actor_id):
            actor_role = self.state.players[actor_id].role.value
        self.logger.log_night_action(self.game_id, "seer", target_id, 
                                     actor=actor_id, role=actor_role, 
                                     day=self.round_number, phase="night")
        return result
    
    def cast_vote(self, voter_id: str, target_id: Optional[str]) -> bool:
        voter = self.state.players.get(voter_id)
        if not voter or not voter.alive:
            return False
        is_abstain = self.is_abstain_target(target_id)
        normalized_target = self.ABSTAIN_TARGET if is_abstain else target_id
        if not is_abstain:
            target = self.state.players.get(normalized_target)
            if not target or not target.alive:
                return False
            if normalized_target == voter_id:
                return False
        
        self.state.votes[voter_id] = normalized_target
        self.logger.log_vote(self.game_id, voter_id, None if is_abstain else normalized_target, is_abstain=is_abstain)
        self.state.history.append({
            "type": "vote",
            "voter_id": voter_id,
            "target_id": None if is_abstain else normalized_target,
            "is_abstain": is_abstain,
            "day": self.round_number,
            "phase": "vote",
        })
        return True
    
    def get_vote_results(self) -> Dict[str, int]:
        results: Dict[str, int] = {}
        for voter, target in self.state.votes.items():
            voter_player = self.state.players.get(voter)
            if not voter_player or not voter_player.alive:
                continue
            if self.is_abstain_target(target):
                continue
            target_player = self.state.players.get(target)
            if target_player and target_player.alive:
                results[target] = results.get(target, 0) + 1
        return results

    def get_abstain_count(self) -> int:
        return sum(
            1
            for voter, target in self.state.votes.items()
            if self.state.players.get(voter) and self.state.players[voter].alive and self.is_abstain_target(target)
        )

    def get_vote_summary(self) -> Dict[str, Any]:
        return {
            "vote_counts": self.get_vote_results(),
            "abstain_count": self.get_abstain_count(),
            "votes": dict(self.state.votes),
            "last_vote_result": dict(self.state.last_vote_result),
        }

    def clear_votes(self) -> None:
        self.state.votes = {}
    
    def set_speech_order(self, order: List[str]) -> None:
        alive_set = set(self.get_alive_player_ids())
        normalized_order = [pid for pid in order if pid in alive_set]
        self.state.speech_order = normalized_order
        self.state.current_speaker = self.get_next_pending_speech_player()

    def advance_speech(self) -> Optional[str]:
        self.state.current_speaker = self.get_next_pending_speech_player()
        return self.state.current_speaker

    def is_player_speech_done(self, player_id: str, day: Optional[int] = None) -> bool:
        current_day = day if day is not None else self.phase_manager.day_count
        for event in self.state.history:
            if event.get("type") not in ("public_speech", "speech"):
                continue
            event_day = event.get("day", event.get("day_count", event.get("round_number")))
            if event_day != current_day:
                continue
            if event.get("player_id") == player_id or event.get("speaker_id") == player_id:
                return True
        return False

    def get_next_pending_speech_player(self) -> Optional[str]:
        alive_set = set(self.get_alive_player_ids())
        order = self.state.speech_order or self.get_alive_player_ids()
        for player_id in order:
            if player_id not in alive_set:
                continue
            if self.is_player_speech_done(player_id):
                continue
            return player_id
        return None

    def all_speech_turns_completed(self) -> bool:
        return self.get_next_pending_speech_player() is None
    
    def get_player_info(self, player_id: str) -> Dict[str, Any]:
        player = self.state.players.get(player_id)
        if not player:
            return {}
        
        info: Dict[str, Any] = {
            'player_id': player.player_id,
            'role': player.role.value,
            'alive': player.alive,
            'team': player.get_team().value
        }
        
        return info
    
    def add_event(self, event_type: str, **kwargs) -> None:
        event = {
            'type': event_type,
            'round_number': self.phase_manager.day_count,
            'phase': phase_to_str(self.phase_manager.current_phase),
            **kwargs
        }
        self.state.history.append(event)
        if self.game_id and self.logger:
            self.logger.log_event(
                event_type=event_type,
                game_id=self.game_id,
                player_id=kwargs.get("player_id") or kwargs.get("speaker_id") or kwargs.get("voter_id"),
                day=kwargs.get("day", self.phase_manager.day_count),
                payload=event,
                visibility="public",
            )
    
    def get_partial_info(self, player_id: str) -> Dict[str, Any]:
        player = self.state.players.get(player_id)
        if not player:
            return {}
        
        # 过滤历史记录，只包含公开信息！
        public_history = []
        for event in self.state.history:
            # 只保留公开事件
            if event.get('type') in ['player_eliminated', 'game_start', 'phase_change']:
                public_history.append(event)
            # 只有属于该角色的事件才包含
            if event.get('type') == 'speech':
                public_history.append(event)
            if event.get('type') == 'vote':
                public_history.append(event)
        
        info: Dict[str, Any] = {
            'player_id': player_id,
            'own_role': player.role.value,
            'alive_players': self.get_alive_player_ids(),
            'eliminated_players': self.state.eliminated_players.copy(),
            'phase': self.phase_manager.current_phase.value,
            'round_number': self.phase_manager.day_count,
            'day_count': self.phase_manager.day_count,
            'game_history': public_history  # 只包含公开历史信息
        }
        
        if player.role == Role.WEREWOLF:
            werewolves = [p.player_id for p in self.get_werewolves()]
            info['wolf_team'] = werewolves
        
        if player.role == Role.SEER:
            info['seer_results'] = {k: v.value for k, v in self.state.seer_results.items()}
        
        if player.role == Role.WITCH:
            info['witch_has_potion'] = self.state.witch_has_potion
            info['witch_has_antidote'] = self.state.witch_has_antidote
            # 女巫需要知道刀杀目标来决定是否救人，但这只在夜晚阶段提供
            if self.phase_manager.is_night_phase():
                info['night_kill_target'] = self.state.night_kill_target
        
        if player.role == Role.GUARD:
            info['guard_last_target'] = self.state.guard_last_target
        
        if player.role == Role.HUNTER:
            info['hunter_has_shoot'] = self.state.hunter_has_shoot
        
        return info
    
    def get_public_info(self) -> Dict[str, Any]:
        return {
            'alive_players': self.get_alive_player_ids(),
            'eliminated_players': self.state.eliminated_players.copy(),
            'phase': self.phase_manager.current_phase.value,
            'round_number': self.round_number,
            'vote_results': self.get_vote_results()
        }
    
    def get_public_history(self) -> List[Dict[str, Any]]:
        """获取公开历史记录"""
        public_events = []
        for event in self.state.history:
            event_type = event.get('type')
            # 公开事件类型
            if event_type in [
                'game_start', 'phase_change', 'player_eliminated', 
                'public_speech', 'discussion', 'vote', 'vote_result', 'hunter_shoot'
            ]:
                public_events.append(event)
        return public_events
    
    async def request_player_action(self, player_id: str, phase: str) -> Action:
        """
        统一请求玩家行动的接口，实现Harness主流程
        GameEngine → InformationFilter → Observation → PlayerAgent → Action
        """
        if not self.use_unified_player_agent or player_id not in self.player_agents:
            raise ValueError(f"Unified PlayerAgent is not enabled or player {player_id} not found")
        
        # 1. 生成Observation
        observation = self.information_filter.build_observation(
            game_id=self.game_id,
            true_state=self.state,
            player_id=player_id,
            phase=phase,
            day=self.phase_manager.day_count,
            public_history=self.get_public_history()
        )
        
        # 2. 调用PlayerAgent获取Action（传入game_state和public_history以启用Harness）
        agent = self.player_agents[player_id]
        action = agent.act(
            observation,
            game_state=self.state,
            public_history=self.get_public_history(),
        )
        
        # 3. 记录行动
        self.logger.log_agent_decision(
            self.game_id,
            player_id,
            observation.role.value,
            action.action_type.value,
            action.reason_summary or ""
        )
        
        return action
    
    def validate_action_schema(self, action: Action) -> Tuple[bool, List[str]]:
        """
        校验Action的schema合法性
        :param action: 要校验的Action对象
        :return: (是否合法, 错误信息列表)
        """
        errors = []
        
        # 1. 校验action_type是否为系统定义的合法类型
        valid_action_types = [at.value for at in ActionType]
        action_type_str = action.action_type.value if action.action_type else None
        if not action_type_str or action_type_str not in valid_action_types:
            errors.append(f"无效的action_type: {action_type_str}，合法类型为: {valid_action_types}")
        
        # 2. 校验target是否在合法目标列表中（如果需要target的话）
        actions_needing_target = [
            ActionType.KILL, ActionType.CHECK, ActionType.HEAL, 
            ActionType.POISON, ActionType.GUARD, ActionType.SHOOT
        ]
        
        if action.action_type in actions_needing_target:
            # 获取当前角色的合法目标
            legal_targets = self.get_legal_targets(action.player_id, action.action_type)
            
            if action.target is None:
                errors.append(f"{action.action_type.value} 行动需要指定target")
            elif legal_targets and action.target not in legal_targets:
                errors.append(f"target '{action.target}' 不在合法目标列表中: {legal_targets}")
        elif action.action_type == ActionType.VOTE and action.target is not None:
            legal_targets = self.get_legal_targets(action.player_id, action.action_type)
            if action.target not in legal_targets:
                errors.append(f"target '{action.target}' 不在合法目标列表中: {legal_targets}")
        
        # 3. 校验发言/讨论动作必须包含非空public_message
        is_speech_like = action.action_type in (ActionType.SPEAK, ActionType.DISCUSS)
        if is_speech_like:
            if not action.public_message or action.public_message.strip() == "":
                errors.append("speak/discuss行动必须包含非空的public_message字段")

        if action.action_type == ActionType.DISCUSS and self.phase_manager.current_phase != GamePhase.DISCUSSION:
            errors.append("discuss行动仅允许在discussion阶段执行")

        # 4. 校验玩家是否存在且存活
        player = self.state.players.get(action.player_id)
        if not player:
            errors.append(f"玩家 {action.player_id} 不存在")
        elif not player.alive and not (
            self.phase_manager.current_phase == GamePhase.HUNTER_SHOOT
            and player.role == Role.HUNTER
            and action.action_type in (ActionType.SHOOT, ActionType.PASS)
            and self.state.pending_hunter_shooter == action.player_id
        ):
            errors.append(f"玩家 {action.player_id} 已死亡，无法执行行动")

        # 5. 发言阶段：严格一人一次、按顺序发言
        if self.phase_manager.current_phase == GamePhase.SPEECH and action.action_type in (ActionType.SPEAK, ActionType.DISCUSS, ActionType.PASS):
            expected_speaker = self.state.current_speaker or self.get_next_pending_speech_player()
            if expected_speaker and action.player_id != expected_speaker:
                errors.append(f"当前应由 {expected_speaker} 发言，收到 {action.player_id}")
            if self.is_player_speech_done(action.player_id):
                errors.append(f"{action.player_id} 在第{self.phase_manager.day_count}天已完成发言，不允许重复发言")

        # 6. 自由讨论阶段：严格按照预设turn顺序
        if self.phase_manager.current_phase == GamePhase.DISCUSSION and action.action_type in (ActionType.SPEAK, ActionType.DISCUSS, ActionType.PASS):
            next_turn = self.get_next_pending_discussion_turn()
            if not next_turn:
                errors.append("当前无待执行的讨论回合")
            else:
                if action.player_id != next_turn.get("player_id"):
                    errors.append(
                        f"当前讨论回合应由 {next_turn.get('player_id')} 发言，收到 {action.player_id}"
                    )
                action_turn_id = getattr(action, "discussion_turn_id", None)
                if action_turn_id and action_turn_id != next_turn.get("turn_id"):
                    errors.append(
                        f"讨论回合ID不匹配：期望 {next_turn.get('turn_id')}，收到 {action_turn_id}"
                    )
        
        return len(errors) == 0, errors
    
    def get_legal_targets(self, player_id: str, action_type: ActionType) -> List[str]:
        """
        获取指定玩家执行指定行动的合法目标列表
        :param player_id: 玩家ID
        :param action_type: 行动类型
        :return: 合法目标ID列表
        """
        alive_players = self.get_alive_player_ids()
        player = self.state.players.get(player_id)
        
        if action_type == ActionType.KILL:
            return [pid for pid in alive_players if pid != player_id]
        elif action_type == ActionType.CHECK:
            return [pid for pid in alive_players if pid != player_id]
        elif action_type == ActionType.HEAL:
            return alive_players
        elif action_type == ActionType.POISON:
            return alive_players
        elif action_type == ActionType.GUARD:
            return alive_players
        elif action_type == ActionType.SHOOT:
            return [pid for pid in alive_players if pid != player_id]
        elif action_type == ActionType.VOTE:
            return [pid for pid in alive_players if pid != player_id] + [self.ABSTAIN_TARGET]
        else:
            return []
    
    def apply_action(self, action: Action) -> bool:
        """
        应用Action到游戏状态，由RuleEngine裁决
        只有经过这里的Action才能修改游戏状态
        """
        # 首先进行schema校验
        is_valid, validation_errors = self.validate_action_schema(action)
        if not is_valid:
            self.logger.log_event(self.game_id, 'action_validation_failed', {
                'player_id': action.player_id,
                'action_type': action.action_type.value if action.action_type else 'unknown',
                'errors': validation_errors
            })
            return False
        
        player = self.state.players.get(action.player_id)
        hunter_pending_action = (
            player
            and self.phase_manager.current_phase == GamePhase.HUNTER_SHOOT
            and player.role == Role.HUNTER
            and action.action_type in (ActionType.SHOOT, ActionType.PASS)
            and self.state.pending_hunter_shooter == action.player_id
        )
        if not player or (not player.alive and not hunter_pending_action):
            return False
        
        try:
            if action.action_type == ActionType.KILL:
                if action.target:
                    # 狼人先投票，不直接设置night_kill_target
                    self.set_wolf_vote(action.player_id, action.target)
                    return True
            
            elif action.action_type == ActionType.CHECK:
                if action.target:
                    self.set_night_seer(action.target, actor_id=action.player_id)
                    return True
            
            elif action.action_type == ActionType.HEAL:
                if action.target:
                    self.set_night_heal(action.target, actor_id=action.player_id)
                    return True
            
            elif action.action_type == ActionType.POISON:
                if action.target:
                    self.set_night_poison(action.target, actor_id=action.player_id)
                    return True
            
            elif action.action_type == ActionType.GUARD:
                if action.target:
                    self.set_night_guard(action.target, actor_id=action.player_id)
                    return True
            
            elif action.action_type == ActionType.SHOOT:
                if action.target:
                    self.process_hunter_shoot(action.player_id, action.target)
                    return True
            
            elif action.action_type == ActionType.VOTE:
                self.cast_vote(action.player_id, action.target)
                return True
            
            elif action.action_type in (ActionType.SPEAK, ActionType.DISCUSS):
                if action.public_message:
                    is_discussion = self.phase_manager.current_phase == GamePhase.DISCUSSION
                    if is_discussion:
                        next_turn = self.get_next_pending_discussion_turn()
                        discussion_type = getattr(action, "discussion_type", None) or (next_turn or {}).get("discussion_type") or "challenge"
                        intent = getattr(action, "intent", None) or (next_turn or {}).get("intent") or "question"
                        topic = getattr(action, "topic", None) or (next_turn or {}).get("topic") or "围绕当日争议进行讨论"
                        turn_id = getattr(action, "discussion_turn_id", None) or (next_turn or {}).get("turn_id")
                        target_id = action.target or (next_turn or {}).get("target")
                        topic_id = (next_turn or {}).get("topic_id")

                        self.add_event(
                            'discussion',
                            player_id=action.player_id,
                            speaker_id=action.player_id,
                            target_id=target_id,
                            discussion_type=discussion_type,
                            intent=intent,
                            topic=topic,
                            topic_id=topic_id,
                            turn_id=turn_id,
                            content=action.public_message,
                            day=self.phase_manager.day_count
                        )
                        self.mark_discussion_turn(turn_id, status="done", content=action.public_message)
                        if self.game_id and self.logger:
                            self.logger.log_event(
                                event_type="DISCUSSION_TURN",
                                game_id=self.game_id,
                                player_id=action.player_id,
                                day=self.phase_manager.day_count,
                                phase=self.phase_manager.current_phase.value,
                                payload={
                                    "speaker": action.player_id,
                                    "target": target_id,
                                    "intent": intent,
                                    "topic": topic,
                                    "content": action.public_message,
                                    "turn_id": turn_id,
                                    "topic_id": topic_id,
                                },
                                visibility="public",
                            )
                    else:
                        self.add_event(
                            'public_speech',
                            player_id=action.player_id,
                            speaker_id=action.player_id,
                            target_id=action.target,
                            discussion_type=getattr(action, "discussion_type", None),
                            intent=getattr(action, "intent", None),
                            topic=getattr(action, "topic", None),
                            content=action.public_message,
                            day=self.phase_manager.day_count
                        )
                        self.advance_speech()
                    self.message_bus.broadcast_message(
                        MessageType.PUBLIC_SPEECH,
                        sender_id=action.player_id,
                        content=action.public_message
                    )
                    return True

            elif action.action_type == ActionType.PASS and self.phase_manager.current_phase == GamePhase.DISCUSSION:
                next_turn = self.get_next_pending_discussion_turn()
                if not next_turn:
                    return False
                content = action.public_message or "我暂时没有补充"
                turn_id = next_turn.get("turn_id")
                self.add_event(
                    'discussion',
                    player_id=action.player_id,
                    speaker_id=action.player_id,
                    target_id=next_turn.get("target"),
                    discussion_type=next_turn.get("discussion_type", "pass"),
                    intent=next_turn.get("intent", "abstain"),
                    topic=next_turn.get("topic"),
                    topic_id=next_turn.get("topic_id"),
                    turn_id=turn_id,
                    content=content,
                    day=self.phase_manager.day_count
                )
                self.mark_discussion_turn(turn_id, status="done", content=content)
                if self.game_id and self.logger:
                    self.logger.log_event(
                        event_type="DISCUSSION_TURN",
                        game_id=self.game_id,
                        player_id=action.player_id,
                        day=self.phase_manager.day_count,
                        phase=self.phase_manager.current_phase.value,
                        payload={
                            "speaker": action.player_id,
                            "target": next_turn.get("target"),
                            "intent": next_turn.get("intent", "abstain"),
                            "topic": next_turn.get("topic"),
                            "content": content,
                            "turn_id": turn_id,
                            "topic_id": next_turn.get("topic_id"),
                        },
                        visibility="public",
                    )
                return True

            elif action.action_type == ActionType.PASS and self.phase_manager.current_phase == GamePhase.SPEECH:
                content = action.public_message or "我暂时没有补充"
                self.add_event(
                    'public_speech',
                    player_id=action.player_id,
                    speaker_id=action.player_id,
                    content=content,
                    day=self.phase_manager.day_count
                )
                self.advance_speech()
                return True
            
            elif action.action_type == ActionType.PASS:
                if self.phase_manager.current_phase == GamePhase.VOTE:
                    return self.cast_vote(action.player_id, self.ABSTAIN_TARGET)
                if hunter_pending_action:
                    return self.process_hunter_pass(action.player_id)
                return True
            
            return False
        
        except Exception as e:
            self.logger.log_event(self.game_id, 'action_failed', {
                'player_id': action.player_id,
                'action_type': action.action_type.value,
                'error': str(e)
            })
            return False
    
    def get_visible_state(self, view_mode: str = "public", viewer_id: Optional[str] = None) -> Dict[str, Any]:
        """获取对外暴露的游戏状态，支持多视角"""
        return self.information_filter.build_visible_state(
            game_id=self.game_id,
            true_state=self.state,
            phase=self.phase_manager.current_phase.value,
            day=self.phase_manager.day_count,
            public_history=self.get_public_history(),
            view_mode=view_mode,
            viewer_id=viewer_id
        )
