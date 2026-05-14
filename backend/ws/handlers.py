"""WebSocket 端点处理函数"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ws.manager import manager

router = APIRouter()


@router.websocket("/ws/experiments/{experiment_id}")
async def experiment_ws(websocket: WebSocket, experiment_id: str):
    await manager.connect(websocket, experiment_id)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        manager.disconnect(websocket, experiment_id)
