"""WebSocket 连接管理器 — 含事件缓冲，支持新客户端重放"""

from fastapi import WebSocket
from typing import Optional


class ConnectionManager:
    """管理所有 WebSocket 连接，按 experiment_id 分组广播，缓冲事件供新客户端重放"""

    def __init__(self):
        self._connections: dict[str, list[WebSocket]] = {}
        self._buffers: dict[str, list[dict]] = {}  # experiment_id → 事件缓冲

    async def connect(self, ws: WebSocket, experiment_id: str) -> None:
        await ws.accept()
        self._connections.setdefault(experiment_id, []).append(ws)
        # 重放缓冲事件
        for event in self._buffers.get(experiment_id, []):
            try:
                await ws.send_json(event)
            except Exception:
                pass

    def disconnect(self, ws: WebSocket, experiment_id: Optional[str] = None) -> None:
        if experiment_id and experiment_id in self._connections:
            try:
                self._connections[experiment_id].remove(ws)
            except ValueError:
                pass
        else:
            for eid in list(self._connections):
                try:
                    self._connections[eid].remove(ws)
                except ValueError:
                    pass

    async def broadcast(self, experiment_id: str, event: dict) -> None:
        # 缓冲事件（限制每个实验最多 500 条）
        buf = self._buffers.setdefault(experiment_id, [])
        buf.append(event)
        if len(buf) > 500:
            self._buffers[experiment_id] = buf[-500:]

        dead = []
        for ws in self._connections.get(experiment_id, []):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, experiment_id)

    def clear_buffer(self, experiment_id: str) -> None:
        self._buffers.pop(experiment_id, None)

    @property
    def active_connections(self) -> int:
        return sum(len(v) for v in self._connections.values())


manager = ConnectionManager()
