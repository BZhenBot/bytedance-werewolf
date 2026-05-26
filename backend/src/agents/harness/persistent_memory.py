"""PersistentMemory — 跨局记忆存储

为每个 agent_id 保存跨局记忆，包括：
- self_lessons: 个人经验教训
- role_lessons: 按角色分类的经验
- opponent_style_memory: 对其他agent的风格印象
- recent_game_summaries: 最近游戏摘要
- metrics_history: 指标历史

重要规则：
1. 只保存可泛化经验，不保存"某玩家上一局是狼人"作为当前局身份依据
2. 不允许跨局记忆泄露本局不可见身份
3. 长期记忆进入prompt前必须经过MemoryRetriever限制数量
"""

import json
import os
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime
from ...db.database import session_scope
from ...db.repositories import AgentMemoryRepository


@dataclass
class Lesson:
    """一条可泛化的经验教训"""
    lesson_id: str = ""
    content: str = ""
    source_games: list[str] = field(default_factory=list)
    confidence: float = 0.5
    created_at: str = ""
    last_used_at: Optional[str] = None
    times_used: int = 0

    def to_dict(self) -> dict:
        return {
            "lesson_id": self.lesson_id,
            "content": self.content,
            "source_games": self.source_games,
            "confidence": self.confidence,
            "created_at": self.created_at,
            "last_used_at": self.last_used_at,
            "times_used": self.times_used,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Lesson":
        return cls(
            lesson_id=data.get("lesson_id", ""),
            content=data.get("content", ""),
            source_games=data.get("source_games", []),
            confidence=data.get("confidence", 0.5),
            created_at=data.get("created_at", ""),
            last_used_at=data.get("last_used_at"),
            times_used=data.get("times_used", 0),
        )


@dataclass
class RoleLesson:
    """特定角色的经验"""
    role: str = ""
    content: str = ""
    source_games: list[str] = field(default_factory=list)
    priority: str = "medium"  # high/medium/low

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "content": self.content,
            "source_games": self.source_games,
            "priority": self.priority,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RoleLesson":
        return cls(
            role=data.get("role", ""),
            content=data.get("content", ""),
            source_games=data.get("source_games", []),
            priority=data.get("priority", "medium"),
        )


@dataclass
class OpponentStyleEntry:
    """对其他agent的风格印象（非身份信息）"""
    agent_id: str = ""
    observed_style: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    games_observed: int = 0
    do_not_use_as_identity_evidence: bool = True

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "observed_style": self.observed_style,
            "notes": self.notes,
            "evidence": self.evidence,
            "games_observed": self.games_observed,
            "do_not_use_as_identity_evidence": self.do_not_use_as_identity_evidence,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "OpponentStyleEntry":
        return cls(
            agent_id=data.get("agent_id", ""),
            observed_style=data.get("observed_style", {}),
            notes=data.get("notes", []),
            evidence=data.get("evidence", []),
            games_observed=data.get("games_observed", 0),
            do_not_use_as_identity_evidence=data.get("do_not_use_as_identity_evidence", True),
        )


@dataclass
class PersistentMemory:
    """跨局记忆主结构"""
    agent_id: str = ""
    self_lessons: list[Lesson] = field(default_factory=list)
    role_lessons: dict[str, list[RoleLesson]] = field(default_factory=lambda: {
        "villager": [], "seer": [], "witch": [],
        "guard": [], "hunter": [], "werewolf": [],
    })
    opponent_style_memory: dict[str, OpponentStyleEntry] = field(default_factory=dict)
    recent_game_summaries: list[dict] = field(default_factory=list)
    metrics_history: list[dict] = field(default_factory=list)
    games_played: int = 0

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "self_lessons": [l.to_dict() for l in self.self_lessons],
            "role_lessons": {k: [rl.to_dict() for rl in v] for k, v in self.role_lessons.items()},
            "opponent_style_memory": {k: v.to_dict() for k, v in self.opponent_style_memory.items()},
            "recent_game_summaries": self.recent_game_summaries[-10:],
            "metrics_history": self.metrics_history[-20:],
            "games_played": self.games_played,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PersistentMemory":
        mem = cls(agent_id=data.get("agent_id", ""))
        mem.self_lessons = [Lesson.from_dict(l) for l in data.get("self_lessons", [])]
        mem.role_lessons = {
            k: [RoleLesson.from_dict(rl) for rl in v]
            for k, v in data.get("role_lessons", {}).items()
        }
        # Ensure all role keys exist
        for role in ["villager", "seer", "witch", "guard", "hunter", "werewolf"]:
            if role not in mem.role_lessons:
                mem.role_lessons[role] = []
        mem.opponent_style_memory = {
            k: OpponentStyleEntry.from_dict(v)
            for k, v in data.get("opponent_style_memory", {}).items()
        }
        mem.recent_game_summaries = data.get("recent_game_summaries", [])[-10:]
        mem.metrics_history = data.get("metrics_history", [])[-20:]
        mem.games_played = data.get("games_played", 0)
        return mem


class PersistentMemoryStore:
    """持久化跨局记忆存储"""

    def __init__(self, memory_dir: str = "data/memory", use_database: bool = None):
        self.memory_dir = memory_dir
        self.use_database = (memory_dir == "data/memory") if use_database is None else use_database
        self.memories: dict[str, PersistentMemory] = {}
        os.makedirs(memory_dir, exist_ok=True)

    def get_or_create(self, agent_id: str) -> PersistentMemory:
        if agent_id not in self.memories:
            loaded = self._load_from_db(agent_id) if self.use_database else None
            if not loaded:
                loaded = self._load(agent_id)
                if loaded and self.use_database:
                    self.import_memory_to_db(loaded)
            if loaded:
                self.memories[agent_id] = loaded
            else:
                self.memories[agent_id] = PersistentMemory(agent_id=agent_id)
        return self.memories[agent_id]

    def save(self, agent_id: str):
        if agent_id in self.memories:
            if self.use_database:
                self.import_memory_to_db(self.memories[agent_id])
            self._save_to_file(self.memories[agent_id])

    def add_self_lesson(self, agent_id: str, lesson: Lesson):
        mem = self.get_or_create(agent_id)
        lesson.created_at = lesson.created_at or datetime.now().isoformat()
        mem.self_lessons.append(lesson)
        # 保持最多20条
        if len(mem.self_lessons) > 20:
            mem.self_lessons = mem.self_lessons[-20:]
        self.save(agent_id)

    def add_role_lesson(self, agent_id: str, lesson: RoleLesson):
        mem = self.get_or_create(agent_id)
        role = lesson.role
        if role not in mem.role_lessons:
            mem.role_lessons[role] = []
        # 合并相似lesson
        merged = False
        for existing in mem.role_lessons[role]:
            if self._is_similar(lesson.content, existing.content):
                existing.source_games.extend(lesson.source_games)
                existing.source_games = list(set(existing.source_games))
                if lesson.priority == "high":
                    existing.priority = "high"
                merged = True
                break
        if not merged:
            mem.role_lessons[role].append(lesson)
        self.save(agent_id)

    def update_opponent_style(self, agent_id: str, opponent_agent_id: str,
                               style_updates: dict, notes: list[str] = None,
                               evidence: list[dict] = None):
        mem = self.get_or_create(agent_id)
        if opponent_agent_id not in mem.opponent_style_memory:
            mem.opponent_style_memory[opponent_agent_id] = OpponentStyleEntry(
                agent_id=opponent_agent_id,
            )
        entry = mem.opponent_style_memory[opponent_agent_id]
        entry.observed_style.update(style_updates)
        entry.games_observed += 1
        if notes:
            entry.notes.extend(notes)
            entry.notes = entry.notes[-5:]
        if evidence:
            entry.evidence.extend(evidence)
            entry.evidence = entry.evidence[-20:]  # 保留最近20条证据
        self.save(agent_id)

    def add_game_summary(self, agent_id: str, summary: dict):
        mem = self.get_or_create(agent_id)
        mem.recent_game_summaries.append(summary)
        mem.games_played += 1
        if len(mem.recent_game_summaries) > 10:
            mem.recent_game_summaries = mem.recent_game_summaries[-10:]
        self.save(agent_id)

    def add_metrics(self, agent_id: str, metrics: dict):
        mem = self.get_or_create(agent_id)
        metrics["timestamp"] = datetime.now().isoformat()
        mem.metrics_history.append(metrics)
        if len(mem.metrics_history) > 20:
            mem.metrics_history = mem.metrics_history[-20:]
        self.save(agent_id)

    def get_memory(self, agent_id: str) -> Optional[PersistentMemory]:
        return self.memories.get(agent_id)

    def _is_similar(self, content_a: str, content_b: str, threshold: float = 0.5) -> bool:
        """简单的Jaccard相似度判断两条lesson是否重复"""
        words_a = set(content_a)
        words_b = set(content_b)
        if not words_a or not words_b:
            return False
        intersection = words_a & words_b
        union = words_a | words_b
        return len(intersection) / len(union) > threshold

    def _memory_path(self, agent_id: str) -> str:
        return os.path.join(self.memory_dir, f"{agent_id}_memory.json")

    def _save_to_file(self, memory: PersistentMemory):
        path = self._memory_path(memory.agent_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(memory.to_dict(), f, indent=2, ensure_ascii=False)

    def _load(self, agent_id: str) -> Optional[PersistentMemory]:
        path = self._memory_path(agent_id)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return PersistentMemory.from_dict(json.load(f))
            except (json.JSONDecodeError, KeyError):
                pass
        return None

    def _load_from_db(self, agent_id: str) -> Optional[PersistentMemory]:
        try:
            with session_scope() as db:
                repo = AgentMemoryRepository(db)
                rows = repo.query_memories(agent_id=agent_id, limit=500)
                if not rows:
                    return None
                mem = PersistentMemory(agent_id=agent_id)
                for row in rows:
                    memory_type = row.get("memory_type")
                    content = row.get("content", "")
                    metadata = row.get("metadata") or {}
                    if memory_type == "self_lesson":
                        mem.self_lessons.append(Lesson(
                            lesson_id=str(row.get("memory_id")),
                            content=content,
                            source_games=[metadata.get("game_id")] if metadata.get("game_id") else [],
                            confidence=row.get("confidence", 0.5),
                            created_at=row.get("created_at") or "",
                            last_used_at=row.get("last_used_at"),
                            times_used=row.get("usage_count", 0),
                        ))
                    elif memory_type == "role_lesson":
                        role = row.get("source_role") or metadata.get("role") or "villager"
                        mem.role_lessons.setdefault(role, []).append(RoleLesson(
                            role=role,
                            content=content,
                            source_games=[metadata.get("game_id")] if metadata.get("game_id") else [],
                            priority="high" if row.get("importance", 0.5) >= 0.75 else "medium",
                        ))
                    elif memory_type == "opponent_style":
                        related = metadata.get("related_player_id") or row.get("source_role") or "unknown"
                        mem.opponent_style_memory[related] = OpponentStyleEntry(
                            agent_id=related,
                            notes=[content],
                            games_observed=max(1, row.get("usage_count", 0)),
                            do_not_use_as_identity_evidence=True,
                        )
                    elif memory_type == "game_summary":
                        mem.recent_game_summaries.append({"summary": content, **metadata})
                return mem
        except Exception:
            return None

    def import_memory_to_db(self, memory: PersistentMemory) -> None:
        try:
            with session_scope() as db:
                repo = AgentMemoryRepository(db)
                for lesson in memory.self_lessons:
                    repo.upsert_memory(
                        agent_id=memory.agent_id,
                        memory_type="self_lesson",
                        content=lesson.content,
                        confidence=lesson.confidence,
                        importance=0.7,
                        metadata={
                            "game_id": lesson.source_games[-1] if lesson.source_games else None,
                            "do_not_use_as_identity_evidence": True,
                        },
                    )
                for role, lessons in memory.role_lessons.items():
                    for lesson in lessons:
                        repo.upsert_memory(
                            agent_id=memory.agent_id,
                            memory_type="role_lesson",
                            source_role=role,
                            content=lesson.content,
                            confidence=0.75,
                            importance=0.85 if lesson.priority == "high" else 0.6,
                            metadata={
                                "game_id": lesson.source_games[-1] if lesson.source_games else None,
                                "role": role,
                                "do_not_use_as_identity_evidence": True,
                            },
                        )
                for opponent_id, entry in memory.opponent_style_memory.items():
                    for note in entry.notes[-3:]:
                        repo.upsert_memory(
                            agent_id=memory.agent_id,
                            memory_type="opponent_style",
                            source_role=opponent_id,
                            content=note,
                            confidence=0.6,
                            importance=0.5,
                            metadata={
                                "related_player_id": opponent_id,
                                "do_not_use_as_identity_evidence": True,
                            },
                        )
                for summary in memory.recent_game_summaries[-10:]:
                    content = summary.get("summary") or summary.get("content") or json.dumps(summary, ensure_ascii=False)
                    repo.upsert_memory(
                        agent_id=memory.agent_id,
                        memory_type="game_summary",
                        content=content,
                        confidence=0.5,
                        importance=0.4,
                        metadata={**summary, "do_not_use_as_identity_evidence": True},
                    )
        except Exception:
            pass
