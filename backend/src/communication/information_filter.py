from typing import Dict, List, Any, Optional
from datetime import datetime

from ..game.models import Observation, ActionType, GameState
from ..game.role_manager import Role, Team, Player
from ..game.phase_manager import GamePhase
from .information_control import InformationControl


class InformationFilter:
    """统一信息过滤器，负责根据玩家角色和当前阶段生成对应的Observation"""
    
    def __init__(self, information_control: InformationControl):
        self.information_control = information_control
    
    def _generate_public_summary(self, public_history: List[Dict[str, Any]], true_state: GameState) -> str:
        """生成公开历史摘要，避免prompt膨胀"""
        if not public_history:
            return "暂无公开信息"
        
        focus_targets = set()
        suspected_players = set()
        role_claims = {}  # 只包含自跳身份的记录
        claim_discussions = []  # 记录对他人身份的讨论
        vote_summary = {}
        
        for event in public_history[-10:]:
            event_type = event.get('type')
            
            if event_type == 'public_speech' or event_type == 'speech':
                content = event.get('content', '')
                speaker = event.get('speaker_id', event.get('player_id', 'unknown'))
                
                if '怀疑' in content or '可疑' in content or '狼' in content:
                    for pid in [f'player_{i}' for i in range(1, 13)]:
                        if pid in content and pid != speaker:
                            suspected_players.add(pid)
                
                # 检查身份声明和讨论
                role_keywords = {'预言家', '女巫', '猎人', '守卫', '平民'}
                for role_kw in role_keywords:
                    if role_kw in content:
                        # 检查是否是自跳身份：需要包含"我是"、"我跳"、"我查验"等自指表达
                        self_claim_patterns = ['我是', '我跳', '我查验', '我是预言家', '我是女巫', '我是猎人', '我是守卫', '我是平民']
                        is_self_claim = any(pattern in content for pattern in self_claim_patterns)
                        
                        if is_self_claim:
                            # 只有自跳身份才记录到role_claims
                            role_claims[speaker] = role_kw
                        elif '跳' in content:
                            # 只是讨论他人跳身份，记录到claim_discussions
                            # 查找是否提到了具体的玩家
                            mentioned_player = None
                            for pid in [f'player_{i}' for i in range(1, 13)]:
                                if pid in content:
                                    mentioned_player = pid
                                    break
                            if mentioned_player:
                                claim_discussions.append(f"{speaker}讨论{mentioned_player}跳{role_kw}")
            
            elif event_type == 'vote':
                voter = event.get('voter_id', 'unknown')
                target = event.get('target_id', event.get('target', 'unknown'))
                if target != 'unknown':
                    vote_summary[target] = vote_summary.get(target, 0) + 1
        
        summary_parts = []
        
        # 添加已验证的事实
        if hasattr(true_state, 'verified_facts') and true_state.verified_facts:
            verified_strs = []
            for fact in true_state.verified_facts:
                if fact.get('type') == 'verified_seer_result':
                    claimer = fact.get('claimer')
                    target = fact.get('target')
                    claimed_result = fact.get('claimed_result')
                    revealed_role = fact.get('revealed_role')
                    credibility = fact.get('credibility_delta')
                    verified_strs.append(f"已验证：{claimer}查杀{target}为{claimed_result}，实际身份{revealed_role}，可信度{credibility}")
            if verified_strs:
                summary_parts.append("已验证事实：" + "; ".join(verified_strs))
        
        if suspected_players:
            summary_parts.append(f"被怀疑玩家: {', '.join(suspected_players)}")
        if role_claims:
            claims_str = ', '.join([f"{p}跳{r}" for p, r in role_claims.items()])
            summary_parts.append(f"跳身份: {claims_str}")
        if claim_discussions:
            # 只保留不重复的讨论记录，最多显示2条
            unique_discussions = list(set(claim_discussions))[:2]
            summary_parts.append(f"身份讨论: {'; '.join(unique_discussions)}")
        if vote_summary:
            vote_str = ', '.join([f"{t}:{v}票" for t, v in vote_summary.items()])
            summary_parts.append(f"票型: {vote_str}")
        
        if summary_parts:
            return "; ".join(summary_parts)
        return "暂无关键信息"
    
    def _generate_recent_messages(self, public_history: List[Dict[str, Any]]) -> List[str]:
        """生成最近2条消息的简短摘要"""
        recent_messages = []
        
        for event in reversed(public_history):
            event_type = event.get('type')
            
            if event_type == 'public_speech' or event_type == 'speech':
                content = event.get('content', '')
                speaker = event.get('speaker_id', event.get('player_id', 'unknown'))
                summary = f"{speaker}: {content[:50]}..." if len(content) > 50 else f"{speaker}: {content}"
                recent_messages.append(summary)
            
            elif event_type == 'vote':
                voter = event.get('voter_id', 'unknown')
                target = event.get('target_id', event.get('target', 'unknown'))
                recent_messages.append(f"{voter}投票给{target}")
            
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
        task_instruction = self._get_task_instruction(phase, role)
        
        # 输出Schema（根据第一个可用行动）
        output_schema = self._get_output_schema(available_actions)
        
        # 角色专属信息
        role_specific_info = self._get_role_specific_info(role, true_state, player)
        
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
        
        # 预言家的查验历史
        if role == Role.SEER:
            for target, result in true_state.seer_results.items():
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'seer_check',
                    'content': f"你查验了 {target}，身份是 {result.value}"
                })
        
        # 女巫的用药历史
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
            if true_state.night_kill_target:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'night_kill_info',
                    'content': f"今晚被杀的玩家是 {true_state.night_kill_target}"
                })
        
        # 守卫的守护历史
        if role == Role.GUARD:
            if true_state.guard_last_target:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'guard_last_target',
                    'content': f"你上一晚守护的是 {true_state.guard_last_target}"
                })
        
        # 猎人的开枪状态
        if role == Role.HUNTER:
            if true_state.hunter_has_shoot:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'hunter_shoot_available',
                    'content': "你还有开枪能力"
                })
            else:
                private_history.append({
                    'timestamp': datetime.now().isoformat(),
                    'type': 'hunter_shoot_used',
                    'content': "你已经使用了开枪能力"
                })
        
        # 狼人的队友信息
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
        if not player.alive:
            return [ActionType.PASS]
        
        if phase == "night":
            if role == Role.WEREWOLF:
                return [ActionType.KILL]
            elif role == Role.SEER:
                return [ActionType.CHECK]
            elif role == Role.WITCH:
                actions = []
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
        
        elif phase == "vote":
            return [ActionType.VOTE]
        
        elif phase == "hunter_shoot":
            return [ActionType.SHOOT, ActionType.PASS]
        
        else:
            return [ActionType.PASS]
    
    def _get_legal_targets(self, phase: str, role: Role, true_state: GameState, player: Player) -> List[str]:
        """获取当前行动的合法目标列表"""
        if not player.alive:
            return []
        
        alive_players = [p.player_id for p in true_state.players.values() if p.alive and p.player_id != player.player_id]
        
        if phase == "night":
            if role == Role.WEREWOLF:
                # 狼人不能杀自己和队友
                return [p for p in alive_players if true_state.players[p].role != Role.WEREWOLF]
            elif role == Role.SEER:
                # 预言家可以查验任何存活玩家（除了自己）
                return alive_players
            elif role == Role.WITCH:
                targets = []
                # 解药目标只能是今晚被杀的人
                if true_state.witch_has_antidote and true_state.night_kill_target:
                    targets.append(true_state.night_kill_target)
                # 毒药目标可以是任何存活玩家（除了自己）
                if true_state.witch_has_potion:
                    targets.extend([p for p in alive_players if p != true_state.night_kill_target])
                return list(set(targets))
            elif role == Role.GUARD:
                # 守卫不能连续两晚守同一个人
                return [p for p in alive_players + [player.player_id] if p != true_state.guard_last_target]
            else:
                return []
        
        elif phase == "vote":
            # 投票可以投任何存活玩家（除了自己？不，狼人杀允许投自己）
            return [p.player_id for p in true_state.players.values() if p.alive]
        
        elif phase == "hunter_shoot":
            # 猎人可以带任何存活玩家
            return alive_players
        
        else:
            return []
    
    def _get_task_instruction(self, phase: str, role: Role) -> str:
        """获取当前阶段的任务说明"""
        instructions = {
            "night": {
                Role.WEREWOLF: "请选择你要刀杀的目标，优先杀死神职玩家，不要杀自己和狼队友。",
                Role.SEER: "请选择你要查验的目标，优先查验发言可疑的玩家。",
                Role.WITCH: "请决定是否使用解药或毒药，解药可以救活今晚被杀的玩家，毒药可以毒死一名玩家。",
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
            "vote": {
                Role.WEREWOLF: "请投票，优先投出局好人，不要投狼队友。",
                Role.SEER: """请投票，投给你最怀疑的狼人。投票前请分析：1.谁最早提出当前焦点？2.谁只是复述？3.是否存在多人连续攻击同一目标但无新证据？4.被攻击者是否可能是抗推位？5.不能只因为"多人怀疑"就投票。请在reason_summary中给出具体证据。""",
                Role.WITCH: """请投票，投给你最怀疑的狼人。投票前请分析：1.谁最早提出当前焦点？2.谁只是复述？3.是否存在多人连续攻击同一目标但无新证据？4.被攻击者是否可能是抗推位？5.不能只因为"多人怀疑"就投票。请在reason_summary中给出具体证据。""",
                Role.GUARD: """请投票，投给你最怀疑的狼人。投票前请分析：1.谁最早提出当前焦点？2.谁只是复述？3.是否存在多人连续攻击同一目标但无新证据？4.被攻击者是否可能是抗推位？5.不能只因为"多人怀疑"就投票。请在reason_summary中给出具体证据。""",
                Role.HUNTER: """请投票，投给你最怀疑的狼人。投票前请分析：1.谁最早提出当前焦点？2.谁只是复述？3.是否存在多人连续攻击同一目标但无新证据？4.被攻击者是否可能是抗推位？5.不能只因为"多人怀疑"就投票。请在reason_summary中给出具体证据。""",
                Role.VILLAGER: """请投票，投给你最怀疑的狼人。投票前请分析：1.谁最早提出当前焦点？2.谁只是复述？3.是否存在多人连续攻击同一目标但无新证据？4.被攻击者是否可能是抗推位？5.不能只因为"多人怀疑"就投票。请在reason_summary中给出具体证据。"""
            },
            "hunter_shoot": {
                Role.HUNTER: "你被投票出局了，请选择你要开枪带走的目标，优先带走狼人。"
            }
        }
        
        return instructions.get(phase, {}).get(role, "请根据当前局势做出合理决策。")
    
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
            ActionType.VOTE: {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["vote"]},
                    "target": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type", "target"]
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
        
        # 如果有多个可用行动，合并schema
        if len(available_actions) > 1:
            action_enum = [a.value for a in available_actions]
            return {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": action_enum},
                    "target": {"type": "string"},
                    "public_message": {"type": "string"},
                    "reason_summary": {"type": "string"}
                },
                "required": ["action_type"]
            }
        
        return schema_templates.get(available_actions[0], {})
    
    def _get_role_specific_info(self, role: Role, true_state: GameState, player: Player) -> Dict[str, Any]:
        """获取角色专属信息"""
        info = {}
        
        if role == Role.WEREWOLF:
            info['wolf_team'] = [pid for pid, p in true_state.players.items() if p.role == Role.WEREWOLF and p.alive]
        
        elif role == Role.SEER:
            info['seer_results'] = {k: v.value for k, v in true_state.seer_results.items()}
        
        elif role == Role.WITCH:
            info['has_antidote'] = true_state.witch_has_antidote
            info['has_potion'] = true_state.witch_has_potion
            info['night_kill_target'] = true_state.night_kill_target
        
        elif role == Role.GUARD:
            info['last_guard_target'] = true_state.guard_last_target
        
        elif role == Role.HUNTER:
            info['has_shoot_ability'] = true_state.hunter_has_shoot
        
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
            'public_history': public_history[-20:]  # 只返回最近20条公开记录
        }
        
        if view_mode == "debug":
            # debug模式返回完整状态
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
            # 玩家视角返回自己的信息
            viewer = true_state.players[viewer_id]
            base_state['viewer'] = {
                'player_id': viewer_id,
                'role': viewer.role.value,
                'team': viewer.get_team().value
            }
            
            # 添加角色专属信息
            if viewer.role == Role.WEREWOLF:
                base_state['wolf_team'] = [pid for pid, p in true_state.players.items() if p.role == Role.WEREWOLF and p.alive]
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
            # public视角不返回任何私有信息
            return base_state
