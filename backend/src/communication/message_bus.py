from enum import Enum
from typing import List, Dict, Optional, Callable, Any
import json
from datetime import datetime


class MessageType(Enum):
    PUBLIC_SPEECH = "public_speech"
    PRIVATE_MESSAGE = "private_message"
    SYSTEM_NOTIFICATION = "system_notification"
    GAME_START = "game_start"
    PLAYER_ELIMINATED = "player_eliminated"
    VOTE_RESULT = "vote_result"
    NIGHT_ACTION = "night_action"
    PHASE_CHANGE = "phase_change"


class Message:
    def __init__(
        self,
        message_id: str,
        sender_id: str,
        content: str,
        message_type: MessageType,
        target_ids: Optional[List[str]] = None,
        timestamp: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.message_id = message_id
        self.sender_id = sender_id
        self.content = content
        self.message_type = message_type
        self.target_ids = target_ids if target_ids else []
        self.timestamp = timestamp if timestamp else datetime.now()
        self.metadata = metadata if metadata else {}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'message_id': self.message_id,
            'sender_id': self.sender_id,
            'content': self.content,
            'message_type': self.message_type.value,
            'target_ids': self.target_ids,
            'timestamp': self.timestamp.isoformat(),
            'metadata': self.metadata
        }


class MessageBus:
    def __init__(self):
        self.subscribers: Dict[str, Callable[[Message], None]] = {}
        self.message_history: List[Message] = []
        self.filter_rules: List[Callable[[str, Message], bool]] = []
    
    def subscribe(self, player_id: str, callback: Callable[[Message], None]) -> None:
        self.subscribers[player_id] = callback
    
    def unsubscribe(self, player_id: str) -> None:
        if player_id in self.subscribers:
            del self.subscribers[player_id]
    
    def add_filter_rule(self, rule: Callable[[str, Message], bool]) -> None:
        self.filter_rules.append(rule)
    
    def remove_filter_rule(self, rule: Callable[[str, Message], bool]) -> None:
        self.filter_rules.remove(rule)
    
    def _check_filters(self, player_id: str, message: Message) -> bool:
        for rule in self.filter_rules:
            if not rule(player_id, message):
                return False
        return True
    
    def send_message(self, message: Message) -> None:
        self.message_history.append(message)
        
        if message.target_ids:
            for target_id in message.target_ids:
                if target_id in self.subscribers and self._check_filters(target_id, message):
                    self.subscribers[target_id](message)
        else:
            for player_id, callback in self.subscribers.items():
                if self._check_filters(player_id, message):
                    callback(message)
    
    def broadcast_public_speech(self, game_id: str, speaker_id: str, content: str) -> None:
        message = Message(
            message_id=f"{game_id}_{speaker_id}_{datetime.now().timestamp()}",
            sender_id=speaker_id,
            content=content,
            message_type=MessageType.PUBLIC_SPEECH,
            metadata={'game_id': game_id}
        )
        self.send_message(message)
    
    def broadcast_game_start(self, game_id: str, role_assignments: Dict[str, str]) -> None:
        serializable_assignments = {}
        for k, v in role_assignments.items():
            if hasattr(v, 'value'):
                serializable_assignments[k] = v.value
            else:
                serializable_assignments[k] = v
        content = json.dumps({
            'game_id': game_id,
            'role_assignments': serializable_assignments
        })
        message = Message(
            message_id=f"{game_id}_start_{datetime.now().timestamp()}",
            sender_id="system",
            content=content,
            message_type=MessageType.GAME_START,
            metadata={'game_id': game_id}
        )
        self.send_message(message)
    
    def broadcast_player_eliminated(self, game_id: str, player_id: str, elimination_type: str) -> None:
        content = json.dumps({
            'game_id': game_id,
            'player_id': player_id,
            'elimination_type': elimination_type
        })
        message = Message(
            message_id=f"{game_id}_eliminate_{player_id}_{datetime.now().timestamp()}",
            sender_id="system",
            content=content,
            message_type=MessageType.PLAYER_ELIMINATED,
            metadata={'game_id': game_id, 'player_id': player_id}
        )
        self.send_message(message)
    
    def broadcast_vote_result(self, game_id: str, vote_results: Dict[str, int]) -> None:
        content = json.dumps({
            'game_id': game_id,
            'vote_results': vote_results
        })
        message = Message(
            message_id=f"{game_id}_vote_{datetime.now().timestamp()}",
            sender_id="system",
            content=content,
            message_type=MessageType.VOTE_RESULT,
            metadata={'game_id': game_id}
        )
        self.send_message(message)
    
    def broadcast_phase_change(self, game_id: str, phase: str) -> None:
        content = json.dumps({
            'game_id': game_id,
            'phase': phase
        })
        message = Message(
            message_id=f"{game_id}_phase_{datetime.now().timestamp()}",
            sender_id="system",
            content=content,
            message_type=MessageType.PHASE_CHANGE,
            metadata={'game_id': game_id, 'phase': phase}
        )
        self.send_message(message)
    
    def send_private_message(self, game_id: str, sender_id: str, target_id: str, content: str) -> None:
        message = Message(
            message_id=f"{game_id}_private_{sender_id}_{target_id}_{datetime.now().timestamp()}",
            sender_id=sender_id,
            content=content,
            message_type=MessageType.PRIVATE_MESSAGE,
            target_ids=[target_id],
            metadata={'game_id': game_id}
        )
        self.send_message(message)
    
    def send_system_notification(self, game_id: str, content: str, target_ids: Optional[List[str]] = None) -> None:
        message = Message(
            message_id=f"{game_id}_system_{datetime.now().timestamp()}",
            sender_id="system",
            content=content,
            message_type=MessageType.SYSTEM_NOTIFICATION,
            target_ids=target_ids,
            metadata={'game_id': game_id}
        )
        self.send_message(message)
    
    def get_player_messages(self, player_id: str, limit: int = 50) -> List[Message]:
        relevant = []
        for msg in self.message_history:
            if msg.target_ids:
                if player_id in msg.target_ids:
                    if self._check_filters(player_id, msg):
                        relevant.append(msg)
            else:
                if msg.message_type == MessageType.PUBLIC_SPEECH or msg.message_type == MessageType.SYSTEM_NOTIFICATION:
                    if self._check_filters(player_id, msg):
                        relevant.append(msg)
        return relevant[-limit:]
    
    def get_public_messages(self, limit: int = 50) -> List[Message]:
        public = [
            msg for msg in self.message_history
            if msg.message_type in [MessageType.PUBLIC_SPEECH, MessageType.SYSTEM_NOTIFICATION, 
                                    MessageType.GAME_START, MessageType.PLAYER_ELIMINATED,
                                    MessageType.VOTE_RESULT, MessageType.PHASE_CHANGE]
        ]
        return public[-limit:]
    
    def send_message(self, message: Message) -> bool:
        """
        发送消息，返回是否成功
        :param message: 消息对象
        :return: 是否成功发送给所有目标
        """
        self.message_history.append(message)
        success = True
        
        if message.target_ids:
            for target_id in message.target_ids:
                if target_id in self.subscribers and self._check_filters(target_id, message):
                    try:
                        self.subscribers[target_id](message)
                    except Exception:
                        success = False
        else:
            for player_id, callback in self.subscribers.items():
                if self._check_filters(player_id, message):
                    try:
                        callback(message)
                    except Exception:
                        success = False
        
        return success
    
    def broadcast_message(
        self, 
        message_type: MessageType, 
        sender_id: str, 
        content: str, 
        target_ids: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        通用消息广播方法，支持重试机制和错误处理
        :param message_type: 消息类型
        :param sender_id: 发送者ID
        :param content: 消息内容
        :param target_ids: 目标玩家ID列表，None表示广播给所有订阅者
        :param metadata: 额外元数据
        :return: 是否成功广播
        """
        max_retries = 3
        retry_delay = 0.1
        
        for attempt in range(max_retries):
            try:
                message = Message(
                    message_id=f"{sender_id}_{message_type.value}_{datetime.now().timestamp()}",
                    sender_id=sender_id,
                    content=content,
                    message_type=message_type,
                    target_ids=target_ids,
                    metadata=metadata if metadata else {}
                )
                if self.send_message(message):
                    return True
                raise Exception("Callback execution failed")
            except Exception as e:
                if attempt < max_retries - 1:
                    import time
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                else:
                    print(f"❌ 消息广播失败（已重试{max_retries}次）: {str(e)}")
                    return False
    
    def clear_history(self) -> None:
        self.message_history = []
