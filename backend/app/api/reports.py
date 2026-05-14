"""最终报告 API 端点"""

from datetime import datetime, timezone
from pathlib import Path
import json
import os

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse
from starlette.responses import Response

from .schemas import FinalReport, MetricsSummary, AgentProfile, RoleStats

router = APIRouter(prefix="/api/reports", tags=["reports"])

OUTPUTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "outputs" / "games"
REPORTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "outputs" / "reports"
PLAYER_IDS = ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]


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


@router.get("/final", response_model=FinalReport)
async def get_final_report():
    """返回 50 局实验的最终报告"""
    games = _load_all_games()
    total = len(games)

    good_wins = sum(1 for g in games if g.get("winner") == "good")
    wolf_wins = sum(1 for g in games if g.get("winner") == "wolf")

    total_rounds = sum(
        max((e.get("round", 0) for e in g.get("events", [])), default=0)
        for g in games
    )
    total_eliminations = sum(len(g.get("eliminated_players", [])) for g in games)

    metrics = MetricsSummary(
        total_games=total,
        good_win_rate=round(good_wins / total, 3) if total > 0 else 0.0,
        wolf_win_rate=round(wolf_wins / total, 3) if total > 0 else 0.0,
        avg_rounds_per_game=round(total_rounds / total, 1) if total > 0 else 0.0,
        total_eliminations=total_eliminations,
        games_by_winner={"good": good_wins, "wolf": wolf_wins},
    )

    profiles = []
    for pid in PLAYER_IDS:
        role_stats: dict[str, dict] = {}
        for g in games:
            players = g.get("players", {})
            if pid not in players:
                continue
            role = players[pid].get("role", "unknown")
            winner = g.get("winner", "")
            if role not in role_stats:
                role_stats[role] = {"games": 0, "wins": 0}
            role_stats[role]["games"] += 1
            if (role == "werewolf" and winner == "wolf") or (
                role != "werewolf" and winner == "good"
            ):
                role_stats[role]["wins"] += 1

        total_agent_games = sum(s["games"] for s in role_stats.values())
        total_agent_wins = sum(s["wins"] for s in role_stats.values())

        profiles.append(
            AgentProfile(
                agent_id=pid,
                total_games=total_agent_games,
                overall_win_rate=round(total_agent_wins / total_agent_games, 3)
                if total_agent_games > 0
                else 0.0,
                role_stats={
                    role: RoleStats(
                        games=s["games"],
                        wins=s["wins"],
                        win_rate=round(s["wins"] / s["games"], 3) if s["games"] > 0 else 0.0,
                    )
                    for role, s in role_stats.items()
                },
            )
        )

    return FinalReport(
        total_games=total,
        good_wins=good_wins,
        wolf_wins=wolf_wins,
        agent_profiles=profiles,
        overall_metrics=metrics,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


def _read_report_md(filename: str) -> str:
    """读取 outputs/reports/ 下的 Markdown 文件"""
    path = REPORTS_DIR / filename
    if not path.exists():
        return f"# {filename}\n\n报告尚未生成。请先运行实验。\n"
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


@router.get("/final-report", response_class=PlainTextResponse)
async def get_final_report_md():
    """返回 final_report.md 的 Markdown 原文"""
    content = _read_report_md("final_report.md")
    return PlainTextResponse(content=content, media_type="text/markdown; charset=utf-8")


@router.get("/memory-summary", response_class=PlainTextResponse)
async def get_memory_summary_md():
    """返回 memory_summary.md 的 Markdown 原文"""
    content = _read_report_md("memory_summary.md")
    return PlainTextResponse(content=content, media_type="text/markdown; charset=utf-8")
