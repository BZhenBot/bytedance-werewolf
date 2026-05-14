"""记忆系统 API 端点"""

import json
import os
from pathlib import Path

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from .schemas import MemoryEntry, MemoryOverview

router = APIRouter(prefix="/api/memory", tags=["memory"])

OUTPUTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "outputs"


def _load_memory_data() -> list[dict]:
    """从 outputs/memory/ 目录加载记忆数据，如不存在则返回空"""
    mem_dir = OUTPUTS_DIR / "memory"
    if not mem_dir.exists():
        return []
    entries = []
    for f in sorted(mem_dir.glob("*.json")):
        with open(f, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            if isinstance(data, list):
                entries.extend(data)
            elif isinstance(data, dict):
                entries.append(data)
    return entries


@router.get("", response_model=MemoryOverview)
async def get_memory_overview(
    agent_id: str = Query(default=None, description="按 Agent ID 过滤"),
    category: str = Query(default=None, description="按分类过滤"),
    limit: int = Query(default=20, ge=1, le=200),
    q: str = Query(default=None, description="语义搜索查询词"),
):
    """返回记忆系统概览，支持语义搜索（需启用 Chroma）"""
    # 语义搜索路径
    if q:
        from memory.store import MemoryStore
        store = MemoryStore.load()
        results = store.search(q, category, limit)
        entries = [
            MemoryEntry(
                agent_id=r.get("agent_id", ""),
                game_id=str(r.get("game_id", "")),
                category=r.get("category", "search_result"),
                content=r.get("document", ""),
                importance=round(10.0 - min(r.get("score", 0.0), 9.0), 1),
            )
            for r in results
        ]
        return MemoryOverview(
            total_entries=len(entries),
            entries_by_agent={},
            entries_by_category={},
            recent_entries=entries,
        )

    # 常规 JSON 文件读取路径
    entries = _load_memory_data()

    if agent_id:
        entries = [e for e in entries if e.get("agent_id") == agent_id]
    if category:
        entries = [e for e in entries if e.get("category") == category]

    entries_by_agent: dict[str, int] = {}
    entries_by_category: dict[str, int] = {}
    for e in entries:
        aid = e.get("agent_id", "unknown")
        cat = e.get("category", "unknown")
        entries_by_agent[aid] = entries_by_agent.get(aid, 0) + 1
        entries_by_category[cat] = entries_by_category.get(cat, 0) + 1

    recent = sorted(entries, key=lambda e: e.get("timestamp", ""), reverse=True)[:limit]
    recent_entries = [
        MemoryEntry(
            agent_id=e.get("agent_id", ""),
            game_id=str(e.get("game_id", "")),
            category=e.get("category", "unknown"),
            content=e.get("content", ""),
            importance=e.get("importance", 5.0),
        )
        for e in recent
    ]

    return MemoryOverview(
        total_entries=len(entries),
        entries_by_agent=entries_by_agent,
        entries_by_category=entries_by_category,
        recent_entries=recent_entries,
    )
