"""游戏相关 API 端点"""

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from .schemas import GameSummary, EventItem

router = APIRouter(prefix="/api/games", tags=["games"])

OUTPUTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "outputs" / "games"


def _get_outputs_dir() -> Path:
    env_dir = os.environ.get("OUTPUTS_DIR", "")
    if env_dir:
        return Path(env_dir) / "games"
    return OUTPUTS_DIR


def _list_game_ids() -> list[str]:
    d = _get_outputs_dir()
    if not d.exists():
        return []
    ids = []
    for f in sorted(d.glob("*.json")):
        ids.append(f.stem)
    return ids


def _load_game(game_id: str) -> Optional[dict]:
    path = _get_outputs_dir() / f"{game_id}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("", response_model=list[GameSummary])
async def list_games(limit: int = Query(default=100, ge=1, le=500)):
    """返回所有对局摘要列表"""
    game_ids = _list_game_ids()
    summaries = []
    for gid in game_ids[-limit:]:
        g = _load_game(gid)
        if g is None:
            continue
        max_round = max(
            (e.get("round", 0) for e in g.get("events", [])),
            default=0,
        )
        roles = {
            pid: pinfo.get("role", "unknown")
            for pid, pinfo in g.get("players", {}).items()
        }
        summaries.append(
            GameSummary(
                game_id=g.get("game_id", gid),
                winner=g.get("winner"),
                total_rounds=max_round,
                player_count=len(g.get("players", {})),
                roles=roles,
                created_at="",
            )
        )
    return summaries


@router.get("/{game_id}")
async def get_game(game_id: str):
    """返回指定对局的完整记录"""
    g = _load_game(game_id)
    if g is None:
        raise HTTPException(status_code=404, detail=f"对局 {game_id} 不存在")
    return g


@router.get("/{game_id}/events", response_model=list[EventItem])
async def get_game_events(game_id: str):
    """返回指定对局的事件列表"""
    g = _load_game(game_id)
    if g is None:
        raise HTTPException(status_code=404, detail=f"对局 {game_id} 不存在")
    return [EventItem(**e) for e in g.get("events", [])]
