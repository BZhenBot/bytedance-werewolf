"""指标统计 API 端点"""

import json
import os
from pathlib import Path

from fastapi import APIRouter

from .schemas import MetricsSummary

router = APIRouter(prefix="/api/metrics", tags=["metrics"])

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


@router.get("/summary", response_model=MetricsSummary)
async def get_metrics_summary():
    """返回全局指标摘要"""
    games = _load_all_games()
    total = len(games)

    if total == 0:
        return MetricsSummary()

    good_wins = sum(1 for g in games if g.get("winner") == "good")
    wolf_wins = sum(1 for g in games if g.get("winner") == "wolf")

    total_rounds = sum(
        max((e.get("round", 0) for e in g.get("events", [])), default=0)
        for g in games
    )

    total_eliminations = sum(len(g.get("eliminated_players", [])) for g in games)

    return MetricsSummary(
        total_games=total,
        good_win_rate=round(good_wins / total, 3),
        wolf_win_rate=round(wolf_wins / total, 3),
        avg_rounds_per_game=round(total_rounds / total, 1),
        total_eliminations=total_eliminations,
        games_by_winner={"good": good_wins, "wolf": wolf_wins},
    )
