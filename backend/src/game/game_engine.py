from typing import List, Dict, Optional, Any
import asyncio
from .role_manager import Role, Team, Player, RoleManager
from .phase_manager import GamePhase, NightPhase, PhaseManager, phase_to_str
from .models import GameState, Observation, Action, ActionType
from ..communication.message_bus import MessageBus, MessageType
from ..communication.information_filter import InformationFilter
from ..communication.information_control import InformationControl
from ..agents.player_agent import PlayerAgent
from ..logs.game_logger import GameLogger





class GameEngine:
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
    
    def on_phase_change(self, phase: GamePhase, night_subphase: Optional[NightPhase]) -> None:
        self.logger.log_phase_change(self.game_id, phase, night_subphase)
    
    def initialize_game(self, player_ids: List[str], game_id: str) -> None:
        self.game_id = game_id
        self.round_number = 1
        self.state = GameState()
        self.player_agents = {}
        
        role_assignments = RoleManager.assign_roles(player_ids)
        for player_id, role in role_assignments.items():
            self.state.players[player_id] = Player(player_id, role)
            self.logger.log_role_assignment(game_id, player_id, role)
            
            # 初始化PlayerAgent
            if self.use_unified_player_agent:
                self.player_agents[player_id] = PlayerAgent(
                    player_id=player_id,
                    role=role,
                    logger=self.logger,
                    use_legacy_agent=self.use_legacy_agent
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
        alive_wolves = len(self.get_werewolves())
        alive_good = len(self.get_good_players())
        
        if alive_wolves == 0:
            return Team.GOOD
        if alive_wolves >= alive_good:
            return Team.WEREWOLF
        return None
    
    def process_night_actions(self) -> List[str]:
        eliminated = []
        
        if self.state.night_kill_target and self.state.night_kill_target != self.state.night_guard_target:
            if self.state.night_kill_target != self.state.night_heal_target:
                eliminated.append(self.state.night_kill_target)
                self.state.players[self.state.night_kill_target].killed_at_night = True
                self.state.players[self.state.night_kill_target].alive = False
        
        if self.state.night_poison_target:
            eliminated.append(self.state.night_poison_target)
            self.state.players[self.state.night_poison_target].poisoned = True
            self.state.players[self.state.night_poison_target].alive = False
        
        for player_id in eliminated:
            self.state.eliminated_players.append(player_id)
            self.message_bus.broadcast_player_eliminated(self.game_id, player_id, "night")
            self.logger.log_player_eliminated(self.game_id, player_id, "night")
        
        self.state.guard_last_target = self.state.night_guard_target
        self.reset_night_state()
        return eliminated
    
    def reset_night_state(self) -> None:
        self.state.night_kill_target = None
        self.state.night_heal_target = None
        self.state.night_poison_target = None
        self.state.night_guard_target = None
        self.state.night_seer_target = None
    
    def process_vote(self) -> Optional[str]:
        vote_counts: Dict[str, int] = {}
        for voter, target in self.state.votes.items():
            if self.state.players[voter].alive:
                vote_counts[target] = vote_counts.get(target, 0) + 1
        
        if not vote_counts:
            return None
        
        max_votes = max(vote_counts.values())
        top_candidates = [target for target, count in vote_counts.items() if count == max_votes]
        
        if len(top_candidates) > 1:
            self.logger.log_vote_tie(self.game_id, top_candidates)
            self.state.votes = {}
            return None
        
        eliminated = top_candidates[0]
        self.state.players[eliminated].voted_out = True
        self.state.players[eliminated].alive = False
        self.state.eliminated_players.append(eliminated)
        
        self.message_bus.broadcast_player_eliminated(self.game_id, eliminated, "vote")
        self.logger.log_player_eliminated(self.game_id, eliminated, "vote")
        
        return eliminated
    
    def process_hunter_shoot(self, shooter_id: str, target_id: str) -> None:
        if self.state.players[shooter_id].role != Role.HUNTER:
            return
        if not self.state.hunter_has_shoot:
            return
        if not self.state.players.get(target_id):
            return
        
        self.state.players[target_id].alive = False
        self.state.eliminated_players.append(target_id)
        self.state.hunter_has_shoot = False
        
        self.message_bus.broadcast_player_eliminated(self.game_id, target_id, "hunter")
        self.logger.log_hunter_shoot(self.game_id, shooter_id, target_id)
    
    def set_night_kill(self, target_id: str) -> None:
        self.state.night_kill_target = target_id
        self.logger.log_night_action(self.game_id, "kill", target_id)
    
    def set_night_heal(self, target_id: str) -> None:
        if self.state.witch_has_antidote:
            self.state.night_heal_target = target_id
            self.state.witch_has_antidote = False
            self.logger.log_night_action(self.game_id, "heal", target_id)
    
    def set_night_poison(self, target_id: str) -> None:
        if self.state.witch_has_potion:
            self.state.night_poison_target = target_id
            self.state.witch_has_potion = False
            self.logger.log_night_action(self.game_id, "poison", target_id)
    
    def set_night_guard(self, target_id: str) -> None:
        self.state.night_guard_target = target_id
        self.logger.log_night_action(self.game_id, "guard", target_id)
    
    def set_night_seer(self, target_id: str) -> None:
        self.state.night_seer_target = target_id
        result = self.state.players[target_id].role
        self.state.seer_results[target_id] = result
        self.logger.log_night_action(self.game_id, "seer", target_id)
        return result
    
    def cast_vote(self, voter_id: str, target_id: str) -> bool:
        if not self.state.players[voter_id].alive:
            return False
        if target_id not in self.state.players:
            return False
        
        self.state.votes[voter_id] = target_id
        self.logger.log_vote(self.game_id, voter_id, target_id)
        return True
    
    def get_vote_results(self) -> Dict[str, int]:
        results: Dict[str, int] = {}
        for voter, target in self.state.votes.items():
            results[target] = results.get(target, 0) + 1
        return results
    
    def clear_votes(self) -> None:
        self.state.votes = {}
    
    def set_speech_order(self, order: List[str]) -> None:
        self.state.speech_order = order
        self.state.current_speaker = order[0] if order else None
    
    def advance_speech(self) -> Optional[str]:
        if not self.state.speech_order:
            return None
        
        if self.state.current_speaker is None:
            self.state.current_speaker = self.state.speech_order[0]
            return self.state.current_speaker
        
        try:
            current_index = self.state.speech_order.index(self.state.current_speaker)
            if current_index < len(self.state.speech_order) - 1:
                self.state.current_speaker = self.state.speech_order[current_index + 1]
            else:
                self.state.current_speaker = None
        except ValueError:
            self.state.current_speaker = None
        
        return self.state.current_speaker
    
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
            'round_number': self.round_number,
            'phase': phase_to_str(self.phase_manager.current_phase),
            **kwargs
        }
        self.state.history.append(event)
    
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
            'round_number': self.round_number,
            'day_count': self.round_number,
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
                'public_speech', 'vote_result', 'hunter_shoot'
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
            day=self.round_number,
            public_history=self.get_public_history()
        )
        
        # 2. 调用PlayerAgent获取Action
        agent = self.player_agents[player_id]
        action = agent.act(observation)
        
        # 3. 记录行动
        self.logger.log_agent_decision(
            self.game_id,
            player_id,
            observation.role.value,
            action.action_type.value,
            action.reason_summary or ""
        )
        
        return action
    
    def apply_action(self, action: Action) -> bool:
        """
        应用Action到游戏状态，由RuleEngine裁决
        只有经过这里的Action才能修改游戏状态
        """
        player = self.state.players.get(action.player_id)
        if not player or not player.alive:
            return False
        
        try:
            if action.action_type == ActionType.KILL:
                if action.target:
                    self.set_night_kill(action.target)
                    return True
            
            elif action.action_type == ActionType.CHECK:
                if action.target:
                    self.set_night_seer(action.target)
                    return True
            
            elif action.action_type == ActionType.HEAL:
                if action.target:
                    self.set_night_heal(action.target)
                    return True
            
            elif action.action_type == ActionType.POISON:
                if action.target:
                    self.set_night_poison(action.target)
                    return True
            
            elif action.action_type == ActionType.GUARD:
                if action.target:
                    self.set_night_guard(action.target)
                    return True
            
            elif action.action_type == ActionType.SHOOT:
                if action.target:
                    self.process_hunter_shoot(action.player_id, action.target)
                    return True
            
            elif action.action_type == ActionType.VOTE:
                if action.target:
                    self.cast_vote(action.player_id, action.target)
                    return True
            
            elif action.action_type == ActionType.SPEAK:
                if action.public_message:
                    self.add_event(
                        'public_speech',
                        player_id=action.player_id,
                        content=action.public_message
                    )
                    self.message_bus.broadcast_message(
                        MessageType.PUBLIC_SPEECH,
                        sender_id=action.player_id,
                        content=action.public_message
                    )
                    return True
            
            elif action.action_type == ActionType.PASS:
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
            day=self.round_number,
            public_history=self.get_public_history(),
            view_mode=view_mode,
            viewer_id=viewer_id
        )
