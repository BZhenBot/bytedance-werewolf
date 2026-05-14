"""WebSocket 连接管理器与事件处理测试"""

import json
import os
import sys
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from ws.manager import ConnectionManager


class TestConnectionManager:
    def test_singleton_exists(self):
        from ws.manager import manager
        assert manager is not None

    def test_connect_adds_websocket(self):
        mgr = ConnectionManager()
        ws = MagicMock()
        ws.accept = AsyncMock()

        import asyncio
        asyncio.run(mgr.connect(ws, "exp_001"))

        assert "exp_001" in mgr._connections
        assert ws in mgr._connections["exp_001"]

    def test_disconnect_removes_websocket(self):
        mgr = ConnectionManager()
        ws = MagicMock()
        ws.accept = AsyncMock()

        import asyncio
        asyncio.run(mgr.connect(ws, "exp_001"))
        mgr.disconnect(ws, "exp_001")

        assert ws not in mgr._connections.get("exp_001", [])

    def test_disconnect_without_experiment_id(self):
        mgr = ConnectionManager()
        ws = MagicMock()
        ws.accept = AsyncMock()

        import asyncio
        asyncio.run(mgr.connect(ws, "exp_001"))
        mgr.disconnect(ws)  # no experiment_id, removes from all

        assert ws not in mgr._connections.get("exp_001", [])

    def test_broadcast_sends_to_all(self):
        mgr = ConnectionManager()
        ws1 = MagicMock()
        ws1.accept = AsyncMock()
        ws1.send_json = AsyncMock()
        ws2 = MagicMock()
        ws2.accept = AsyncMock()
        ws2.send_json = AsyncMock()

        import asyncio

        async def run():
            await mgr.connect(ws1, "exp_001")
            await mgr.connect(ws2, "exp_001")
            await mgr.broadcast("exp_001", {"type": "test", "data": 42})

        asyncio.run(run())

        ws1.send_json.assert_called_once_with({"type": "test", "data": 42})
        ws2.send_json.assert_called_once_with({"type": "test", "data": 42})

    def test_broadcast_handles_dead_connections(self):
        mgr = ConnectionManager()
        ws1 = MagicMock()
        ws1.accept = AsyncMock()
        ws1.send_json = AsyncMock()
        ws2 = MagicMock()
        ws2.accept = AsyncMock()
        ws2.send_json = AsyncMock(side_effect=RuntimeError("connection lost"))

        import asyncio

        async def run():
            await mgr.connect(ws1, "exp_001")
            await mgr.connect(ws2, "exp_001")
            await mgr.broadcast("exp_001", {"type": "test"})

        asyncio.run(run())

        # ws1 should still receive, ws2 should be removed
        ws1.send_json.assert_called_once()
        assert ws2 not in mgr._connections.get("exp_001", [])

    def test_broadcast_to_nonexistent_experiment(self):
        mgr = ConnectionManager()

        import asyncio

        async def run():
            await mgr.broadcast("no_such_exp", {"type": "test"})

        asyncio.run(run())  # 不抛异常

    def test_different_experiments_isolated(self):
        mgr = ConnectionManager()
        ws1 = MagicMock()
        ws1.accept = AsyncMock()
        ws1.send_json = AsyncMock()
        ws2 = MagicMock()
        ws2.accept = AsyncMock()
        ws2.send_json = AsyncMock()

        import asyncio

        async def run():
            await mgr.connect(ws1, "exp_001")
            await mgr.connect(ws2, "exp_002")
            await mgr.broadcast("exp_001", {"type": "only_exp1"})

        asyncio.run(run())

        ws1.send_json.assert_called_once()
        ws2.send_json.assert_not_called()

    def test_active_connections_count(self):
        mgr = ConnectionManager()
        ws1 = MagicMock()
        ws1.accept = AsyncMock()
        ws2 = MagicMock()
        ws2.accept = AsyncMock()

        import asyncio

        async def run():
            await mgr.connect(ws1, "exp_001")
            await mgr.connect(ws2, "exp_002")

        asyncio.run(run())

        assert mgr.active_connections == 2


class TestWebSocketHandler:
    def test_router_exists(self):
        from ws.handlers import router
        assert router is not None

    def test_ws_endpoint_registered(self):
        from ws.handlers import router
        routes = [r.path for r in router.routes]
        assert "/ws/experiments/{experiment_id}" in routes
