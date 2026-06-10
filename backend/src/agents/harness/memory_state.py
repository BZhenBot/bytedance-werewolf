"""MemoryStore — 结构化记忆的存储层

每个玩家维护独立的MemoryState，支持多局游戏。
"""

from typing import Optional

from .schemas import MemoryState


class MemoryStore:
    """简单的内存存储，管理每个玩家的MemoryState"""

    def __init__(self):
        self._stores: dict[str, MemoryState] = {}

    def get(self, player_id: str) -> MemoryState:
        """获取玩家记忆，不存在则创建"""
        if player_id not in self._stores:
            self._stores[player_id] = MemoryState()
        return self._stores[player_id]

    def save(self, player_id: str, memory: MemoryState) -> None:
        """保存玩家记忆"""
        self._stores[player_id] = memory

    def reset(self, player_id: str) -> None:
        """重置玩家记忆"""
        if player_id in self._stores:
            del self._stores[player_id]

    def reset_all(self) -> None:
        """重置所有记忆"""
        self._stores.clear()

    def has(self, player_id: str) -> bool:
        return player_id in self._stores
