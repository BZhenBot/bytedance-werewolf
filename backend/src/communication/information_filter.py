from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import re

from ..game.models import Observation, ActionType, GameState
from ..game.role_manager import Role, Team, Player
from ..game.phase_manager import GamePhase
from .information_control import InformationControl


def _extract_self_claims(speaker: str, content: str) -> List[Dict[str, Any]]:
    """从发言内容中提取自跳身份声明，返回self_claim列表"""
    claims = []
    if not content or not speaker:
        return claims

    content_clean = content.strip()

    # 规则1：明确说自己是某身份的 self_claim 模式
    # 优先级从具体到一般
    patterns = [
        # 预言家自跳（含查验信息）
        (r'我(?:是|就是|才是|才是真正的|是真)?\s*(\d+)?\s*号?\s*预言家', 'seer'),
        (r'我(?:跳|悍跳|对跳|起跳)\s*预言家', 'seer'),
        (r'我(?:昨晚|昨天|昨夜|第一[夜天]|第[一二三四五]天)\s*验(?:了|过|的)?\s*(?:(\d+)\s*号?\s*)?(?:\w+)?\s*(?:是|为)?\s*(?:好人|狼人|狼|查杀|金水)', 'seer'),
        (r'(?:昨晚|昨夜)\s*(?:我)?\s*查验(?:了|过)?\s*(\d+)', 'seer'),

        # 女巫自跳
        (r'我(?:是|就是|才是|跳)\s*(\d+)?\s*号?\s*女巫', 'witch'),
        (r'我(?:毒|救|用药)(?:了|过)\s*(\d+)', 'witch'),
        (r'(?:昨晚|昨夜)\s*我\s*(?:毒|救)(?:了|过)\s*(\d+)', 'witch'),

        # 猎人自跳
        (r'我(?:是|就是|才是|跳)\s*(\d+)?\s*号?\s*猎人', 'hunter'),

        # 守卫自跳
        (r'我(?:是|就是|才是|跳)\s*(\d+)?\s*号?\s*守卫', 'guard'),
        (r'我(?:昨晚|昨夜|昨天)\s*守(?:了|过|的)?\s*(\d+)', 'guard'),

        # 平民自跳（注意：必须明确说"我是平民"）
        (r'我(?:是|就是|才是|只是一介|只是一个)\s*(\d+)?\s*号?\s*(?:平民|村民|普通村民|普通平民|好人)', 'villager'),
        (r'我(?:是个|就是个|只是一个)\s*平民', 'villager'),
        (r'我(?:是个|就是个|只是一个)\s*村民', 'villager'),
    ]

    for pattern, role in patterns:
        match = re.search(pattern, content_clean, re.IGNORECASE)
        if match:
            claim = {
                'speaker': speaker,
                'claim_type': 'self_claim',
                'claimed_role': role,
                'self_claim': True,
                'raw_text': content_clean[:200]
            }

            # 提取查验详情
            if role == 'seer':
                check_matches = re.findall(
                    r'(?:验|查验|查)(?:了|过|的)?\s*(\d+)\s*号?\s*(?:玩家)?\s*(?:是|为|身份是)?\s*(好人|狼人|狼|查杀|金水|坏人)',
                    content_clean
                )
                if check_matches:
                    claim['claim_details'] = {
                        'checks': [
                            {'target': f'player_{t[0]}', 'result': t[1]}
                            for t in check_matches
                        ]
                    }

            claims.append(claim)
            break  # 一个玩家一次发言只能自跳一个身份

    return claims


def _extract_claim_discussions(speaker: str, content: str, self_claims: List[Dict]) -> List[Dict[str, Any]]:
    """提取对他人身份的讨论（非自跳），返回comment_on_claim列表"""
    discussions = []

    # 如果该发言者已经自跳身份，就不再提取他的讨论
    if self_claims:
        return discussions

    # 匹配"X号说自己是Y"、"X跳Y"等转述模式
    discuss_patterns = [
        (r'(\d+)\s*号?\s*(?:说|声称|自称|表示|跳|起跳)\s*(?:自己\s*)?(?:是|为)?\s*(?:预言家|女巫|猎人|守卫|平民)', 'discuss_other_claim'),
        (r'(?:如果|假如|假设|要是|若)\s*(?:有|存在)?\s*(?:预言家|女巫|猎人|守卫)', 'suggest_claim'),
        (r'(?:建议|希望|请)(?:预言家|女巫|猎人|守卫|神职)\s*(?:起跳|跳|报|出来)', 'suggest_claim'),
        (r'我\s*(?:信|相信|不信|不相信|怀疑)\s*(\d+)\s*号?\s*(?:是|为)?\s*(?:预言家|女巫|猎人|守卫)', 'opinion_on_claim'),
        (r'(?:场上|现在|目前)\s*(?:好像|似乎|可能)?\s*(?:有|出现了?)\s*(?:多个?|两个|三个)?\s*(?:预言家|女巫)', 'observation'),
        (r'(\d+)\s*号?\s*(?:跟|和)?\s*(?:预言家|女巫|猎人|守卫)\s*(?:有关|有关系|是一伙)', 'association'),
    ]

    for pattern, d_type in discuss_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            discussions.append({
                'speaker': speaker,
                'claim_type': 'comment_on_claim',
                'discussion_type': d_type,
                'self_claim': False,
                'raw_text': content[:200]
            })
            break

    return discussions


def _extract_suspected_players(speaker: str, content: str) -> Dict[str, List[str]]:
    """从发言中提取怀疑对象及证据"""
    suspected = {}
    suspect_matches = re.findall(
        r'(?:怀疑|可疑|像狼|是狼|狼人|铁狼|标狼|出局|票|投)\s*(\d+)\s*号?',
        content, re.IGNORECASE
    )
    for m in suspect_matches:
        pid = f'player_{m}'
        if pid != speaker:
            if pid not in suspected:
                suspected[pid] = []
            suspected[pid].append(content[:100])
    return suspected


class InformationFilter:
    """统一信息过滤器，负责根据玩家角色和当前阶段生成对应的Observation"""

    def __init__(self, information_control: InformationControl):
        self.information_control = information_control
        # 女巫配置：是否可看到刀口
        self.witch_can_see_kill_target = True

    def _generate_public_summary(self, public_history: List[Dict[str, Any]], true_state: GameState) -> str:
        """生成公开历史摘要，结构化拆分以避免污染"""
        if not public_history:
            return "暂无公开信息"

        claimed_roles = {}       # 只包含 self_claim
        claim_discussions = []   # comment_on_claim，不进入 claimed_roles
        suspected_players = {}   # 被怀疑玩家及其证据
        vote_targets = {}        # 投票目标
        dead_players_set = set()

        for event in public_history[-15:]:
            event_type = event.get('type')

            if event_type in ('public_speech', 'speech'):
                content = event.get('content', '')
                speaker = event.get('speaker_id', event.get('player_id', 'unknown'))

                # 提取自跳身份
                self_claims = _extract_self_claims(speaker, content)
                for sc in self_claims:
                    claimed_roles[speaker] = {
                        'claimed_role': sc['claimed_role'],
                        'self_claim': True,
                        'raw_text': sc['raw_text'][:100]
                    }

                # 提取身份讨论（非自跳）
                discussions = _extract_claim_discussions(speaker, content, self_claims)
                for d in discussions:
                    entry = f"{speaker}: {d['raw_text'][:80]}"
                    if entry not in claim_discussions:
                        claim_discussions.append(entry)

                # 提取怀疑对象
                susp = _extract_suspected_players(speaker, content)
                for pid, evidence_list in susp.items():
                    if pid not in suspected_players:
                        suspected_players[pid] = []
                    suspected_players[pid].extend(evidence_list)

            elif event_type == 'vote':
                voter = event.get('voter_id', 'unknown')
                target = event.get('target_id', event.get('target', 'unknown'))
                is_abstain = event.get('is_abstain') or target in (None, 'abstain', 'pass', '弃票')
                if target != 'unknown' and not is_abstain:
                    vote_targets[target] = vote_targets.get(target, 0) + 1

            elif event_type == 'player_eliminated':
                pid = event.get('player_id', '')
                if pid:
                    dead_players_set.add(pid)

        # 构造结构化摘要
        summary_parts = []

        # 死亡玩家
        if dead_players_set:
            summary_parts.append(f"死亡玩家: {', '.join(sorted(dead_players_set))}")

        # 已验证事实
        if hasattr(true_state, 'verified_facts') and true_state.verified_facts:
            verified_strs = []
            for fact in true_state.verified_facts[-3:]:
                if fact.get('type') == 'verified_seer_result':
                    claimer = fact.get('claimer')
                    target = fact.get('target')
                    claimed_result = fact.get('claimed_result')
                    revealed_role = fact.get('revealed_role')
                    credibility = fact.get('credibility_delta')
                    verified_strs.append(
                        f"已验证: {claimer}查{target}为{claimed_result}，实际{revealed_role}({credibility})"
                    )
            if verified_strs:
                summary_parts.append("已验证事实: " + "; ".join(verified_strs))

        # 身份声明（仅 self_claim）
        if claimed_roles:
            claims_list = []
            for p, info in claimed_roles.items():
                claims_list.append(f"{p}跳{info['claimed_role']}")
            summary_parts.append(f"跳身份: {', '.join(claims_list)}")

        # 身份讨论（非自跳，最多2条）
        if claim_discussions:
            unique = list(dict.fromkeys(claim_discussions))[:2]
            summary_parts.append(f"身份讨论: {'; '.join(unique)}")

        # 怀疑关系（最多3个目标）
        if suspected_players:
            susp_list = []
            for pid in list(suspected_players.keys())[:3]:
                susp_list.append(f"{pid}({len(suspected_players[pid])}条怀疑)")
            summary_parts.append(f"被怀疑: {', '.join(susp_list)}")

        # 票型
        if vote_targets:
            vote_str = ', '.join([f"{t}:{c}票" for t, c in sorted(vote_targets.items(), key=lambda x: -x[1])])
            summary_parts.append(f"票型: {vote_str}")

        if summary_parts:
            return "; ".join(summary_parts)
        return "暂无关键信息"

    def get_structured_summary(self, public_history: List[Dict[str, Any]], true_state: GameState) -> Dict[str, Any]:
        """获取结构化摘要，用于Agent prompt"""
        claimed_roles = {}
        claim_discussions = []
        suspected_players = {}
        vote_targets = {}
        verified_facts = []
        dead_players = []

        for event in public_history[-15:]:
            event_type = event.get('type')

            if event_type in ('public_speech', 'speech'):
                content = event.get('content', '')
                speaker = event.get('speaker_id', event.get('player_id', 'unknown'))

                self_claims = _extract_self_claims(speaker, content)
                for sc in self_claims:
                    claimed_roles[speaker] = {
                        'claimed_role': sc['claimed_role'],
                        'details': sc.get('claim_details', {}),
                        'raw_text': sc['raw_text'][:100]
                    }

                discussions = _extract_claim_discussions(speaker, content, self_claims)
                for d in discussions:
                    claim_discussions.append({
                        'speaker': speaker,
                        'raw_text': d['raw_text'][:100]
                    })

                susp = _extract_suspected_players(speaker, content)
                for pid, evidence in susp.items():
                    if pid not in suspected_players:
                        suspected_players[pid] = []
                    suspected_players[pid].extend(evidence)

            elif event_type == 'vote':
                voter = event.get('voter_id', 'unknown')
                target = event.get('target_id', event.get('target', 'unknown'))
                is_abstain = event.get('is_abstain') or target in (None, 'abstain', 'pass', '弃票')
                if target != 'unknown' and not is_abstain:
                    vote_targets[target] = vote_targets.get(target, 0) + 1

            elif event_type == 'player_eliminated':
                pid = event.get('player_id', '')
                if pid:
                    dead_players.append(pid)

        if hasattr(true_state, 'verified_facts') and true_state.verified_facts:
            for fact in true_state.verified_facts[-5:]:
                verified_facts.append({
                    'type': fact.get('type'),
                    'claimer': fact.get('claimer'),
                    'target': fact.get('target'),
                    'claimed_result': fact.get('claimed_result'),
                    'revealed_role': fact.get('revealed_role'),
                    'credibility': fact.get('credibility_delta')
                })

        return {
            'dead_players': dead_players,
            'claimed_roles': claimed_roles,
            'claim_discussions': claim_discussions,
            'suspected_players': suspected_players,
            'vote_targets': vote_targets,
            'verified_facts': verified_facts
        }

    def _generate_recent_messages(self, public_history: List[Dict[str, Any]]) -> List[str]:
        """生成最近2条消息的简短摘要"""
        recent_messages = []

        for event in reversed(public_history):
            event_type = event.get('type')

            if event_type in ('public_speech', 'speech', 'discussion'):
                content = event.get('content', '')
                speaker = event.get('speaker_id', event.get('player_id', 'unknown'))
                summary = f"{speaker}: {content[:50]}..." if len(content) > 50 else f"{speaker}: {content}"
                recent_messages.append(summary)

            elif event_type == 'vote':
                voter = event.get('voter_id', 'unknown')
                target = event.get('target_id', event.get('target', 'unknown'))
                is_abstain = event.get('is_abstain') or target in (None, 'abstain', 'pass', '弃票')
                recent_messages.append(f"{voter}弃票" if is_abstain else f"{voter}投票给{target}")

            if len(recent_messages) >= 2:
                break

        return list(reversed(recent_messages))

    def build_observation(
        self,
        game_id: str,
        true_state: GameState,
        player_id: str,
        phase: str,
        day: int,
        public_history: List[Dict[str, Any]]
    ) -> Observation:
        """
        为指定玩家生成Observation，严格遵循信息隔离规则
        """
        player = true_state.players[player_id]
        role = player.role
        team = Team.WEREWOLF if role == Role.WEREWOLF else Team.GOOD

        # 基础信息
        alive_players = [p.player_id for p in true_state.players.values() if p.alive]
        dead_players = [p.player_id for p in true_state.players.values() if not p.alive]

        # 私有历史记录
        private_history = self._get_private_history(player_id, role, true_state)

        # 可用行动和合法目标
        available_actions = self._get_available_actions(phase, role, true_state, player)
        legal_targets = self._get_legal_targets(phase, role, true_state, player)

        # 任务说明
        task_instruction = self._get_task_instruction(phase, role, true_state)

        # 输出Schema（根据第一个可用行动）
        output_schema = self._get_output_schema(available_actions)

        # 角色专属信息
        role_specific_info = self._get_role_specific_info(role, true_state, player, phase)

        # 压缩的公开信息
        public_summary = self._generate_public_summary(public_history, true_state)
        recent_messages = self._generate_recent_messages(public_history)

        return Observation(
            game_id=game_id,
            player_id=player_id,
            day=day,
            phase=phase,
            role=role,
            team=team,
            alive_players=alive_players,
            dead_players=dead_players,
            public_history=public_history,
            private_history=private_history,
            available_actions=available_actions,
            legal_targets=legal_targets,
            task_instruction=task_instruction,
            output_schema=output_schema,
            role_specific_info=role_specific_info,
            public_summary=public_summary,
            recent_messages=recent_messages
        )

    def _get_private_history(self, player_id: str, role: Role, true_state: GameState) -> List[Dict[str, Any]]:
        """获取玩家的私有历史记录"""
        private_history = []

        if role == Role.SEER:
            for target, result in true_state.seer_results.items():
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'seer_check',
                    'content': f"你查验了 {target}，身份是 {result.value}"
                })

        if role == Role.WITCH:
            if not true_state.witch_has_antidote:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'witch_heal',
                    'content': "你已经使用了解药"
                })
            if not true_state.witch_has_potion:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'witch_poison',
                    'content': "你已经使用了毒药"
                })
            # 女巫刀口可见性规则
            if self.witch_can_see_kill_target and true_state.night_kill_target:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'night_kill_info',
                    'content': f"今晚被杀的玩家是 {true_state.night_kill_target}，你可以使用解药救活他"
                })
            elif not self.witch_can_see_kill_target:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'witch_info',
                    'content': "你不能直接看到狼人的刀口，但你可以选择使用毒药或跳过"
                })

        if role == Role.GUARD:
            if true_state.guard_last_target:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'guard_last_target',
                    'content': f"你上一晚守护的是 {true_state.guard_last_target}"
                })

        if role == Role.HUNTER:
            status = "你还有开枪能力" if true_state.hunter_has_shoot else "你已经使用了开枪能力"
            private_history.append({
                'timestamp': datetime.now().isoformat(),
                'type': 'hunter_status',
                'content': status
            })

        if role == Role.WEREWOLF:
            wolf_team = [pid for pid, p in true_state.players.items() if p.role == Role.WEREWOLF and p.alive]
            private_history.append({
                'timestamp': datetime.now().isoformat(),
                'type': 'wolf_team',
                'content': f"你的狼队友是：{[w for w in wolf_team if w != player_id]}"
            })

        return private_history

    def _get_available_actions(self, phase: str, role: Role, true_state: GameState, player: Player) -> List[ActionType]:
        """获取当前阶段可用的行动类型"""
        # 猎人开枪阶段特殊处理：即使猎人已死亡，仍可开枪
        if phase == "hunter_shoot" and role == Role.HUNTER:
            if true_state.hunter_has_shoot:
                return [ActionType.SHOOT, ActionType.PASS]
            else:
                return [ActionType.PASS]

        if not player.alive:
            return [ActionType.PASS]

        if phase == "night":
            if role == Role.WEREWOLF:
                return [ActionType.KILL]
            elif role == Role.SEER:
                return [ActionType.CHECK]
            elif role == Role.WITCH:
                actions = []
                if self.witch_can_see_kill_target:
                    # 可见刀口模式：有解药且有刀口目标时才能heal
                    if true_state.witch_has_antidote and true_state.night_kill_target:
                        actions.append(ActionType.HEAL)
                if true_state.witch_has_potion:
                    actions.append(ActionType.POISON)
                actions.append(ActionType.PASS)
                return actions
            elif role == Role.GUARD:
                return [ActionType.GUARD, ActionType.PASS]
            else:
                return [ActionType.PASS]

        elif phase == "speech":
            return [ActionType.SPEAK]
        elif phase == "discussion":
            return [ActionType.SPEAK, ActionType.DISCUSS]

        elif phase == "vote":
            return [ActionType.VOTE, ActionType.PASS]

        elif phase == "hunter_shoot":
            return [ActionType.SHOOT, ActionType.PASS]

        else:
            return [ActionType.PASS]

    def _get_legal_targets(self, phase: str, role: Role, true_state: GameState, player: Player) -> List[str]:
        """获取当前行动的合法目标列表"""
        alive_players = [p.player_id for p in true_state.players.values() if p.alive]

        # 猎人开枪阶段特殊处理：即使猎人已死亡
        if phase == "hunter_shoot" and role == Role.HUNTER:
            return [pid for pid in alive_players if pid != player.player_id]

        if not player.alive:
            return []

        if phase == "night":
            if role == Role.WEREWOLF:
                return [p for p in alive_players
                        if p != player.player_id
                        and true_state.players[p].role != Role.WEREWOLF]
            elif role == Role.SEER:
                return [p for p in alive_players if p != player.player_id]
            elif role == Role.WITCH:
                targets = []
                if self.witch_can_see_kill_target:
                    if true_state.witch_has_antidote and true_state.night_kill_target:
                        targets.append(true_state.night_kill_target)
                if true_state.witch_has_potion:
                    for p in alive_players:
                        if p != player.player_id:
                            targets.append(p)
                return list(dict.fromkeys(targets))  # 去重保序
            elif role == Role.GUARD:
                candidates = [p for p in alive_players]
                if player.player_id not in candidates:
                    candidates.append(player.player_id)
                return [p for p in candidates if p != true_state.guard_last_target]
            else:
                return []

        elif phase == "vote":
            return [p.player_id for p in true_state.players.values() if p.alive and p.player_id != player.player_id] + ["abstain"]

        elif phase == "hunter_shoot":
            return [pid for pid in alive_players if pid != player.player_id]

        else:
            return []

    def _get_task_instruction(self, phase: str, role: Role, true_state: GameState = None) -> str:
        """获取当前阶段的任务说明"""
        instructions = {
            "night": {
                Role.WEREWOLF: "请选择你要刀杀的目标，优先杀死神职玩家，不要杀自己和狼队友。",
                Role.SEER: "请选择你要查验的目标，优先查验发言可疑的玩家。",
                Role.WITCH: self._get_witch_task_instruction(true_state),
                Role.GUARD: "请选择你要守护的目标，不能连续两晚守护同一个人，优先守护神职玩家。",
                Role.VILLAGER: "夜晚你没有特殊技能，请等待白天到来。",
                Role.HUNTER: "夜晚你没有特殊技能，请等待白天到来。"
            },
            "speech": {
                Role.WEREWOLF: "请发言，伪装成好人，不要暴露狼队友，引导好人投票出局好人。",
                Role.SEER: "请发言，可以选择跳身份报查验结果，引导好人找出狼人。",
                Role.WITCH: "请发言，可以隐藏身份或者跳身份带队，帮助好人获胜。",
                Role.GUARD: "请发言，尽量隐藏身份，帮助好人分析局势。",
                Role.HUNTER: "请发言，可以隐藏身份，帮助好人找出狼人。",
                Role.VILLAGER: "请发言，分析局势，找出你怀疑的狼人。"
            },
            "discussion": {
                Role.WEREWOLF: "自由讨论阶段：回应质疑、追问他人或总结局势。必须以好人视角发言，不要暴露狼队友或私有信息。",
                Role.SEER: "自由讨论阶段：回应质疑、追问矛盾点或总结局势。只能基于真实查验结果和公开信息，不得编造身份。",
                Role.WITCH: "自由讨论阶段：回应质疑、追问矛盾点或总结局势。不得泄露未公开药品状态。",
                Role.GUARD: "自由讨论阶段：回应质疑、追问矛盾点或总结局势。不得泄露未公开守护信息。",
                Role.HUNTER: "自由讨论阶段：回应质疑、追问矛盾点或总结局势。被质疑时可防守，但不要无证据威胁开枪。",
                Role.VILLAGER: "自由讨论阶段：回应质疑、追问他人或总结局势。必须区分事实、声明和未验证指控。"
            },
            "vote": {
                Role.WEREWOLF: "请投票，优先投出局好人，不要投狼队友；证据不足时可选择target为abstain弃票。",
                Role.SEER: "请投票，投给你最怀疑的狼人。请在reason_summary中给出具体证据；证据不足时可选择target为abstain弃票。",
                Role.WITCH: "请投票，投给你最怀疑的狼人。请在reason_summary中给出具体证据；证据不足时可选择target为abstain弃票。",
                Role.GUARD: "请投票，投给你最怀疑的狼人。请在reason_summary中给出具体证据；证据不足时可选择target为abstain弃票。",
                Role.HUNTER: "请投票，投给你最怀疑的狼人。请在reason_summary中给出具体证据；证据不足时可选择target为abstain弃票。",
                Role.VILLAGER: "请投票，投给你最怀疑的狼人。请在reason_summary中给出具体证据；证据不足时可选择target为abstain弃票。"
            },
            "hunter_shoot": {
                Role.HUNTER: "你被投票出局了，请选择你要开枪带走的目标，优先带走狼人。不带走请选pass。"
            }
        }
        base_instruction = instructions.get(phase, {}).get(role, "请根据当前局势做出合理决策。")
        if phase == "discussion" and true_state is not None:
            turn = getattr(true_state, "current_discussion_turn", None) or {}
            topic = turn.get("topic")
            target = turn.get("target")
            intent = turn.get("intent")
            if topic:
                base_instruction += (
                    f" 当前讨论主题：{topic}。"
                    f" 你的当前意图：{intent or '澄清'}。"
                    f" 主要互动对象：{target or '全场'}。"
                    " 请围绕该主题简短发言，不要展开成完整轮次长篇发言。"
                )
        return base_instruction

    def _get_witch_task_instruction(self, true_state: GameState = None) -> str:
        """根据女巫配置生成一致的任务说明"""
        if self.witch_can_see_kill_target:
            return ("请决定是否使用解药或毒药。"
                    "你能看到今晚被狼人选中的目标。"
                    "解药可以救活该目标，毒药可以毒死一名玩家。"
                    "解药和毒药在同一晚只能使用其中一瓶。")
        else:
            return ("请决定是否使用毒药。"
                    "你无法直接看到狼人的刀口。"
                    "当有玩家死亡时，你可以选择是否使用解药救人。"
                    "毒药可以毒死一名玩家。")

    def _get_output_schema(self, available_actions: List[ActionType]) -> Dict[str, Any]:
        """获取输出Schema说明"""
        if not available_actions:
            return {}

        schema_templates = {
            ActionType.KILL: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["kill"]},
                    "target": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "target"]
            },
            ActionType.CHECK: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["check"]},
                    "target": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "target"]
            },
            ActionType.HEAL: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["heal"]},
                    "target": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "target"]
            },
            ActionType.POISON: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["poison"]},
                    "target": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "target"]
            },
            ActionType.GUARD: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["guard"]},
                    "target": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "target"]
            },
            ActionType.SHOOT: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["shoot"]},
                    "target": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "target"]
            },
            ActionType.SPEAK: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["speak"]},
                    "public_message": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "public_message"]
            },
            ActionType.DISCUSS: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["discuss", "speak"]},
                    "target": {"type": ["string", "null"]},
                    "intent": {"type": "string", "description": "question/challenge/defense/rebuttal/push_vote 等"},
                    "topic": {"type": "string"},
                    "public_message": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "public_message"]
            },
            ActionType.VOTE: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["vote", "pass"]},
                    "target": {"type": ["string", "null"], "description": "玩家ID，或abstain表示弃票"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type"]
            },
            ActionType.PASS: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["pass"]},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type"]
            }
        }

        if len(available_actions) > 1:
            action_enum = [a.value for a in available_actions]
            return {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": action_enum},
                    "target": {"type": "string"},
                    "intent": {"type": "string"},
                    "topic": {"type": "string"},
                    "discussion_turn_id": {"type": "string"},
                    "public_message": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type"]
            }

        return schema_templates.get(available_actions[0], {})

    def _get_role_specific_info(self, role: Role, true_state: GameState, player: Player, phase: str = None) -> Dict[str, Any]:
        """获取角色专属信息"""
        info = {}

        if role == Role.WEREWOLF:
            info['wolf_team'] = [pid for pid, p in true_state.players.items()
                                 if p.role == Role.WEREWOLF and p.alive]

        elif role == Role.SEER:
            info['seer_results'] = {k: v.value for k, v in true_state.seer_results.items()}

        elif role == Role.WITCH:
            info['has_antidote'] = true_state.witch_has_antidote
            info['has_potion'] = true_state.witch_has_potion
            info['witch_can_see_kill_target'] = self.witch_can_see_kill_target
            if self.witch_can_see_kill_target:
                info['night_kill_target'] = true_state.night_kill_target
            info['witch_rule_note'] = (
                "你能看到狼人选中的目标，可在heal和poison之间选择其中一个使用"
                if self.witch_can_see_kill_target
                else "你看不到刀口。当有玩家死亡时你可以决定是否使用解药"
            )

        elif role == Role.GUARD:
            info['last_guard_target'] = true_state.guard_last_target

        elif role == Role.HUNTER:
            info['has_shoot_ability'] = true_state.hunter_has_shoot

        if phase == "discussion":
            current_turn = getattr(true_state, "current_discussion_turn", None) or {}
            if current_turn:
                info["discussion_topic"] = current_turn.get("topic")
                info["discussion_intent"] = current_turn.get("intent")
                info["discussion_target"] = current_turn.get("target")
                info["discussion_turn_id"] = current_turn.get("turn_id")
                info["discussion_turn_type"] = current_turn.get("discussion_type")

        return info

    def build_visible_state(
        self,
        game_id: str,
        true_state: GameState,
        phase: str,
        day: int,
        public_history: List[Dict[str, Any]],
        view_mode: str = "public",
        viewer_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        构建对外暴露的游戏状态，支持多视角
        view_mode: public / player / debug
        """
        base_state = {
            'game_id': game_id,
            'day': day,
            'phase': phase,
            'alive_players': [p.player_id for p in true_state.players.values() if p.alive],
            'dead_players': [p.player_id for p in true_state.players.values() if not p.alive],
            'eliminated_players': [p.player_id for p in true_state.players.values() if not p.alive],
            'public_history': public_history[-20:]
        }

        if view_mode == "debug":
            return {
                **base_state,
                'true_state': {
                    'players': {pid: {
                        'player_id': pid,
                        'role': p.role.value,
                        'alive': p.alive,
                        'team': p.get_team().value
                    } for pid, p in true_state.players.items()},
                    'witch_has_antidote': true_state.witch_has_antidote,
                    'witch_has_potion': true_state.witch_has_potion,
                    'guard_last_target': true_state.guard_last_target,
                    'hunter_has_shoot': true_state.hunter_has_shoot,
                    'seer_results': {k: v.value for k, v in true_state.seer_results.items()}
                }
            }

        elif view_mode == "player" and viewer_id and viewer_id in true_state.players:
            viewer = true_state.players[viewer_id]
            base_state['viewer'] = {
                'player_id': viewer_id,
                'role': viewer.role.value,
                'team': viewer.get_team().value
            }

            if viewer.role == Role.WEREWOLF:
                base_state['wolf_team'] = [pid for pid, p in true_state.players.items()
                                           if p.role == Role.WEREWOLF and p.alive]
            elif viewer.role == Role.SEER:
                base_state['seer_results'] = {k: v.value for k, v in true_state.seer_results.items()}
            elif viewer.role == Role.WITCH:
                base_state['has_antidote'] = true_state.witch_has_antidote
                base_state['has_potion'] = true_state.witch_has_potion
            elif viewer.role == Role.GUARD:
                base_state['last_guard_target'] = true_state.guard_last_target
            elif viewer.role == Role.HUNTER:
                base_state['has_shoot_ability'] = true_state.hunter_has_shoot

            return base_state

        else:
            return base_state
