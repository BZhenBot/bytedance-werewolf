"""Dashboard API 端点"""

import json
import os
from pathlib import Path

from fastapi import APIRouter

from .schemas import GameSummary
from .experiments import _running_experiments

router = APIRouter(prefix="/api", tags=["dashboard"])

OUTPUTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "outputs" / "games"


def _get_outputs_dir() -> Path:
    env_dir = os.environ.get("OUTPUTS_DIR", "")
    if env_dir:
        return Path(env_dir) / "games"
    return OUTPUTS_DIR


def _load_all_games() -> list[dict]:
    d = _get_outputs_dir()
    if not d.exists():
        return []
    games = []
    for f in sorted(d.glob("*.json")):
        with open(f, "r", encoding="utf-8") as fh:
            games.append(json.load(fh))
    return games


@router.get("/dashboard")
async def get_dashboard():
    """返回 Dashboard 所需的聚合数据"""
    games = _load_all_games()
    total = len(games)

    good_wins = sum(1 for g in games if g.get("winner") == "good")
    good_win_rate = round(good_wins / total, 3) if total > 0 else 0.0

    recent_games = []
    for g in games[-5:]:
        roles = {
            pid: pinfo.get("role", "unknown")
            for pid, pinfo in g.get("players", {}).items()
        }
        max_round = max(
            (e.get("round", 0) for e in g.get("events", [])), default=0
        )
        recent_games.append(
            GameSummary(
                game_id=g.get("game_id", ""),
                winner=g.get("winner"),
                total_rounds=max_round,
                player_count=len(g.get("players", {})),
                roles=roles,
                created_at="",
            )
        )

    # 从 _running_experiments 读取真实状态
    running_exp = None
    for eid, info in _running_experiments.items():
        if info.get("status") in ("running", "stopping"):
            running_exp = (eid, info)
            break

    if running_exp:
        eid, info = running_exp
        schedule_status = {
            "status": info["status"],
            "completed": list(range(info["current"])),
            "total_games": info["total"],
            "current_game": info["current"],
            "started_at": None,
            "experiment_id": eid,
        }
    elif any(info.get("status") == "completed" for info in _running_experiments.values()):
        schedule_status = {
            "status": "completed",
            "completed": list(range(total)),
            "total_games": 50,
            "current_game": total,
            "started_at": None,
        }
    else:
        schedule_status = {
            "status": "idle",
            "completed": list(range(total)),
            "total_games": 50,
            "current_game": total,
            "started_at": None,
        }

    return {
        "total_games": total,
        "total_agents": 6,
        "overall_good_win_rate": good_win_rate,
        "good_wins": good_wins,
        "wolf_wins": total - good_wins,
        "recent_games": [g.model_dump() for g in recent_games],
        "schedule_status": {
            "status": "idle",
            "completed": list(range(total)),
            "total_games": 50,
            "current_game": total,
            "started_at": None,
        },
    }
