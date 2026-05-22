from typing import Callable, Dict, Set, Optional
from .message_bus import Message, MessageType
from ..game.role_manager import Role, Team, Player


class InformationControl:
    def __init__(self):
        self.allowed_roles: Dict[MessageType, Set[Role]] = {
            MessageType.PUBLIC_SPEECH: set(Role),
            MessageType.PRIVATE_MESSAGE: set(),
            MessageType.SYSTEM_NOTIFICATION: set(Role),
            MessageType.GAME_START: set(Role),
            MessageType.PLAYER_ELIMINATED: set(Role),
            MessageType.VOTE_RESULT: set(Role),
            MessageType.PHASE_CHANGE: set(Role),
            MessageType.NIGHT_ACTION: {Role.WEREWOLF, Role.SEER, Role.WITCH, Role.GUARD}
        }
        
        self.role_visibility: Dict[Role, Set[Role]] = {}
        for role in Role:
            if role == Role.WEREWOLF:
                self.role_visibility[role] = {Role.WEREWOLF}
            else:
                self.role_visibility[role] = {Role.WEREWOLF, Role.SEER, Role.WITCH, Role.HUNTER, Role.GUARD, Role.VILLAGER}
    
    def create_filter(self, player_role: Role, player_id: str) -> Callable[[str, Message], bool]:
        def filter_func(target_id: str, message: Message) -> bool:
            if message.message_type == MessageType.PUBLIC_SPEECH:
                return True
            
            if message.message_type == MessageType.SYSTEM_NOTIFICATION:
                return True
            
            if message.message_type == MessageType.GAME_START:
                return True
            
            if message.message_type == MessageType.PLAYER_ELIMINATED:
                return True
            
            if message.message_type == MessageType.VOTE_RESULT:
                return True
            
            if message.message_type == MessageType.PHASE_CHANGE:
                return True
            
            if message.message_type == MessageType.NIGHT_ACTION:
                return player_role in self.allowed_roles.get(message.message_type, set())
            
            if message.message_type == MessageType.PRIVATE_MESSAGE:
                return target_id in (message.target_ids or [])
            
            return True
        
        return filter_func
    
    def can_access_role_info(self, viewer_role: Role, target_role: Role) -> bool:
        return target_role in self.role_visibility.get(viewer_role, set())
    
    def can_werewolf_communicate(self, player1_role: Role, player2_role: Role) -> bool:
        return player1_role == Role.WEREWOLF and player2_role == Role.WEREWOLF
    
    def get_visible_players(self, player: Player, all_players: Dict[str, Player]) -> Dict[str, Dict]:
        visible = {}
        for pid, p in all_players.items():
            info = {
                'player_id': pid,
                'alive': p.alive
            }
            if self.can_access_role_info(player.role, p.role):
                info['role'] = p.role.value
            visible[pid] = info
        return visible
    
    def filter_player_info(self, player: Player, info: Dict) -> Dict:
        filtered = info.copy()
        
        if 'role_assignments' in filtered and player.role != Role.WEREWOLF:
            role_assignments = filtered['role_assignments']
            for pid in role_assignments:
                if pid != player.player_id:
                    role_assignments[pid] = 'unknown'
        
        if 'werewolf_team' in filtered and player.role != Role.WEREWOLF:
            del filtered['werewolf_team']
        
        if 'seer_results' in filtered and player.role != Role.SEER:
            del filtered['seer_results']
        
        if 'witch_has_potion' in filtered and player.role != Role.WITCH:
            del filtered['witch_has_potion']
        
        if 'witch_has_antidote' in filtered and player.role != Role.WITCH:
            del filtered['witch_has_antidote']
        
        if 'guard_last_target' in filtered and player.role != Role.GUARD:
            del filtered['guard_last_target']
        
        if 'hunter_has_shoot' in filtered and player.role != Role.HUNTER:
            del filtered['hunter_has_shoot']
        
        return filtered
