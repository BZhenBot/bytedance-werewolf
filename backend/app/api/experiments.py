"""实验运行 API 端点 — 支持异步后台执行与 WebSocket 实时推送"""

import json
import os
import sys
import time
import threading
import asyncio
from pathlib import Path
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, BackgroundTasks

from .schemas import ExperimentRequest, ExperimentStartResponse
from ws.manager import manager

router = APIRouter(prefix="/api/experiments", tags=["experiments"])

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

OUTPUTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "outputs" / "games"

_running_experiments: dict[str, dict] = {}
_stop_events: dict[str, threading.Event] = {}


def _get_outputs_dir() -> Path:
    env_dir = os.environ.get("OUTPUTS_DIR", "")
    if env_dir:
        return Path(env_dir) / "games"
    return OUTPUTS_DIR


def _run_experiment_sync(experiment_id: str, req: ExperimentRequest, loop, stop_event: threading.Event) -> None:
    """在单独线程中运行实验，通过 run_coroutine_threadsafe 推送进度"""
    from experiments.runner import run_experiment

    _running_experiments[experiment_id] = {"status": "running", "current": 0, "total": req.total_games}

    def on_progress(game_result: dict) -> None:
        _running_experiments[experiment_id]["current"] = game_result.get("game_index", 0)
        asyncio.run_coroutine_threadsafe(
            manager.broadcast(experiment_id, {
                "type": "game_completed",
                "experiment_id": experiment_id,
                **game_result,
            }),
            loop,
        )
        if stop_event.is_set():
            _running_experiments[experiment_id]["status"] = "stopped"
            asyncio.run_coroutine_threadsafe(
                manager.broadcast(experiment_id, {
                    "type": "experiment_stopped",
                    "experiment_id": experiment_id,
                    "completed": _running_experiments[experiment_id]["current"],
                }),
                loop,
            )

    def on_event(game_id: str, event: dict) -> None:
        asyncio.run_coroutine_threadsafe(
            manager.broadcast(experiment_id, {
                "type": "game_event",
                "experiment_id": experiment_id,
                "game_id": game_id,
                **event,
            }),
            loop,
        )

    try:
        time.sleep(1.0)  # 等待前端 WebSocket 客户端建立连接
        summary = run_experiment(
            num_games=req.total_games,
            seed=req.seed if req.seed is not None else 42,
            cold_start_games=req.cold_start_games,
            agent_type=req.agent_type,
            event_callback=on_event,
            progress_callback=on_progress,
            stop_check=lambda: stop_event.is_set(),
        )
        if stop_event.is_set():
            _running_experiments[experiment_id]["status"] = "stopped"
        else:
            _running_experiments[experiment_id]["status"] = "completed"
        _running_experiments[experiment_id]["summary"] = {
            "completed": summary.completed,
            "failed": summary.failed,
            "aggregate": summary.aggregate,
        }
        asyncio.run_coroutine_threadsafe(
            manager.broadcast(experiment_id, {
                "type": "experiment_complete",
                "experiment_id": experiment_id,
                "completed": summary.completed,
                "failed": summary.failed,
                "aggregate": summary.aggregate,
            }),
            loop,
        )
    except Exception as exc:
        _running_experiments[experiment_id]["status"] = "failed"
        _running_experiments[experiment_id]["error"] = str(exc)
        asyncio.run_coroutine_threadsafe(
            manager.broadcast(experiment_id, {
                "type": "experiment_error",
                "experiment_id": experiment_id,
                "error": str(exc),
            }),
            loop,
        )


@router.post("/run", response_model=ExperimentStartResponse)
async def run_experiment(req: ExperimentRequest, background_tasks: BackgroundTasks):
    """启动异步实验，返回 experiment_id 用于 WebSocket 连接"""
    experiment_id = f"exp_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

    stop_evt = threading.Event()
    _stop_events[experiment_id] = stop_evt

    loop = asyncio.get_running_loop()
    loop.run_in_executor(None, _run_experiment_sync, experiment_id, req, loop, stop_evt)

    return ExperimentStartResponse(
        experiment_id=experiment_id,
        status="started",
        total_games=req.total_games,
    )


@router.get("/running")
async def get_running_experiment():
    """返回当前运行中的实验信息，或 idle"""
    for eid, info in _running_experiments.items():
        if info.get("status") in ("running", "stopping"):
            return {"experiment_id": eid, **info}
    return {"experiment_id": None, "status": "idle"}


@router.post("/stop")
async def stop_experiment():
    """停止所有运行中的实验"""
    stopped = []
    for eid, info in _running_experiments.items():
        if info.get("status") in ("running", "stopping"):
            if eid in _stop_events:
                _stop_events[eid].set()
            info["status"] = "stopping"
            stopped.append(eid)
    return {"stopped": len(stopped) > 0, "experiment_ids": stopped}


@router.get("/status/{experiment_id}")
async def get_experiment_status(experiment_id: str):
    """查询实验运行状态"""
    info = _running_experiments.get(experiment_id)
    if not info:
        raise HTTPException(status_code=404, detail="实验不存在")
    return {"experiment_id": experiment_id, **info}
