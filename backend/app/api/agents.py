"""Agent 相关 API 端点"""

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException

from .schemas import AgentInfo, AgentProfile, RoleStats

router = APIRouter(prefix="/api/agents", tags=["agents"])

PLAYER_IDS = ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"]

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


def _compute_agent_stats(agent_id: str, games: list[dict]) -> dict:
    """根据全部对局计算 Agent 统计数据"""
    role_games: dict[str, dict] = {}
    total_wins = 0
    games_played = 0

    for g in games:
        players = g.get("players", {})
        if agent_id not in players:
            continue
        games_played += 1
        player = players[agent_id]
        role = player.get("role", "unknown")

        if role not in role_games:
            role_games[role] = {"games": 0, "wins": 0}

        role_games[role]["games"] += 1
        if g.get("winner") == "good" and player.get("alive", True):
            # 注意: 简单统计，实际应参考更准确的计算
            pass
        if g.get("winner") == ("wolf" if role == "werewolf" else "good"):
            role_games[role]["wins"] += 1
            # 但这不是 agent 个人的胜率，需要调整
            pass

    # 重新计算: 按阵容归属
    role_stats = {}
    for g in games:
        players = g.get("players", {})
        if agent_id not in players:
            continue
        player = players[agent_id]
        role = player.get("role", "unknown")
        winner = g.get("winner", "")

        if role not in role_stats:
            role_stats[role] = {"games": 0, "wins": 0}
        role_stats[role]["games"] += 1
        total_wins_for_role = 0
        # 狼人获胜条件: winner == "wolf"
        if role == "werewolf" and winner == "wolf":
            role_stats[role]["wins"] += 1
        # 好人获胜条件: winner == "good"
        elif role != "werewolf" and winner == "good":
            role_stats[role]["wins"] += 1

    # 汇总
    total_games = sum(s["games"] for s in role_stats.values())
    total_wins = sum(s["wins"] for s in role_stats.values())

    return {
        "agent_id": agent_id,
        "total_games": total_games,
        "overall_win_rate": round(total_wins / total_games, 3) if total_games > 0 else 0.0,
        "role_stats": {
            role: RoleStats(
                games=s["games"],
                wins=s["wins"],
                win_rate=round(s["wins"] / s["games"], 3) if s["games"] > 0 else 0.0,
            )
            for role, s in role_stats.items()
        },
        "notable_patterns": [],
        "improvement_curve": [],
    }


@router.get("", response_model=list[AgentInfo])
async def list_agents():
    """返回 6 个 Agent 的基本信息"""
    games = _load_all_games()
    agents = []
    for pid in PLAYER_IDS:
        role_counts: dict[str, int] = {}
        wins = 0
        games_played = 0
        for g in games:
            players = g.get("players", {})
            if pid not in players:
                continue
            games_played += 1
            role = players[pid].get("role", "unknown")
            role_counts[role] = role_counts.get(role, 0) + 1
            winner = g.get("winner", "")
            if (role == "werewolf" and winner == "wolf") or (
                role != "werewolf" and winner == "good"
            ):
                wins += 1

        agents.append(
            AgentInfo(
                agent_id=pid,
                total_games=games_played,
                wins=wins,
                win_rate=round(wins / games_played, 3) if games_played > 0 else 0.0,
                roles_played=role_counts,
            )
        )
    return agents


@router.get("/{agent_id}/profile", response_model=AgentProfile)
async def get_agent_profile(agent_id: str):
    """返回指定 Agent 的完整画像"""
    if agent_id not in PLAYER_IDS:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} 不存在")
    games = _load_all_games()
    stats = _compute_agent_stats(agent_id, games)
    return AgentProfile(**stats)
