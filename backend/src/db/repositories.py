import json
import logging
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any, Dict, Iterable, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database import session_scope
from .models import (
    AgentDefinitionRecord,
    AgentMemoryRecord,
    AgentMemoryUsageRecord,
    GameAgentAssignmentRecord,
    GameEventRecord,
    GameRecord,
)


logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _json_dumps(value: Any) -> Optional[str]:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _json_loads(value: Optional[str], fallback: Any = None) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


def _parse_dt(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).replace(tzinfo=None)
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                return parsed.astimezone(timezone.utc).replace(tzinfo=None)
            return parsed
        except ValueError:
            return None
    return None


def normalize_game_event_type(event_type: str) -> str:
    mapping = {
        "game_start": "game_created",
        "game_end": "game_over",
        "phase_change": "phase_changed",
        "phase_start": "phase_changed",
        "public_speech": "speech",
        "death_event": "player_eliminated",
        "night_kill_resolution": "werewolf_kill",
        "fallback": "action_fallback",
        "fallback_action": "action_fallback",
        "action_resolution_event": "action_repair",
        "agent_decision_trace": "agent_decision",
        "memory_write": "memory_updated",
        "agent_memory_updated": "memory_updated",
        "hunter_shoot_triggered": "hunter_shoot",
    }
    return mapping.get(event_type, event_type)


def infer_event_visibility(event_type: str, entry: Dict[str, Any]) -> str:
    normalized = normalize_game_event_type(event_type)
    if normalized in {
        "night_action",
        "werewolf_kill",
        "seer_check",
        "witch_save",
        "witch_poison",
        "guard_protect",
        "wolf_vote",
        "wolf_vote_resolution",
        "phase_resolution",
        "agent_decision",
        "action_repair",
        "action_fallback",
        "memory_retrieved",
        "memory_updated",
        "llm_io",
        "role_assignment",
        "action_validation_failed",
        "agent_observation_built",
        "agent_analysis_generated",
        "agent_plan_generated",
        "agent_review_generated",
        "agent_patch_suggestions_generated",
    }:
        return "debug"
    if entry.get("visibility"):
        return entry["visibility"]
    return "public"


def extract_event_fields(entry: Dict[str, Any]) -> Dict[str, Any]:
    payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
    data = entry.get("data") if isinstance(entry.get("data"), dict) else {}
    merged = {**entry, **payload, **data}
    event_type = normalize_game_event_type(entry.get("event_type") or entry.get("type") or "system")
    actor_id = (
        merged.get("actor_id")
        or merged.get("agent_id")
        or merged.get("player_id")
        or merged.get("speaker_id")
        or merged.get("voter_id")
        or merged.get("actor")
        or merged.get("wolf_id")
        or merged.get("shooter_id")
    )
    target_id = merged.get("target_id") or merged.get("target")
    content = merged.get("content") or merged.get("public_message") or merged.get("message") or merged.get("decision")
    phase = merged.get("phase")
    if hasattr(phase, "value"):
        phase = phase.value
    stored_payload = dict(entry)
    if event_type == "game_created":
        stored_payload.pop("role_assignments", None)
    return {
        "event_type": event_type,
        "day": merged.get("day") or merged.get("day_count") or merged.get("round_number"),
        "phase": phase,
        "actor_id": actor_id,
        "target_id": target_id,
        "visibility": infer_event_visibility(event_type, entry),
        "content": content,
        "payload": stored_payload,
        "created_at": entry.get("timestamp") or entry.get("created_at"),
    }


class GameRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_game(
        self,
        game_id: str,
        player_count: int,
        status: str = "running",
        current_day: int = 1,
        current_phase: str = "night",
        config: Optional[Dict[str, Any]] = None,
    ) -> GameRecord:
        existing = self.get_game(game_id)
        if existing:
            return existing
        record = GameRecord(
            game_id=game_id,
            status=status,
            player_count=player_count,
            current_day=current_day,
            current_phase=current_phase,
            started_at=_utcnow(),
            config_json=_json_dumps(config or {}),
        )
        self.db.add(record)
        self.db.flush()
        return record

    def update_game_config(self, game_id: str, config: Dict[str, Any], merge: bool = True) -> Optional[GameRecord]:
        record = self.get_game(game_id)
        if not record:
            return None
        existing = _json_loads(record.config_json, {}) if merge else {}
        existing.update(config or {})
        record.config_json = _json_dumps(existing)
        record.updated_at = _utcnow()
        self.db.flush()
        return record

    def get_game(self, game_id: str) -> Optional[GameRecord]:
        return self.db.execute(select(GameRecord).where(GameRecord.game_id == game_id)).scalar_one_or_none()

    def update_game_status(
        self,
        game_id: str,
        status: Optional[str] = None,
        current_day: Optional[int] = None,
        current_phase: Optional[str] = None,
        winner: Optional[str] = None,
        win_reason: Optional[str] = None,
        summary: Optional[Dict[str, Any]] = None,
        ended_at: Optional[datetime] = None,
    ) -> Optional[GameRecord]:
        record = self.get_game(game_id)
        if not record:
            return None
        if status is not None:
            record.status = status
        if current_day is not None:
            record.current_day = current_day
        if current_phase is not None:
            record.current_phase = current_phase
        if winner is not None:
            record.winner = winner
        if win_reason is not None:
            record.win_reason = win_reason
        if summary is not None:
            record.summary_json = _json_dumps(summary)
        if ended_at is not None:
            record.ended_at = ended_at
        record.updated_at = _utcnow()
        self.db.flush()
        return record

    def list_games(
        self,
        limit: int = 50,
        offset: int = 0,
        status: Optional[str] = None,
        winner: Optional[str] = None,
    ) -> list[Dict[str, Any]]:
        event_count = func.count(GameEventRecord.id).label("event_count")
        stmt = (
            select(GameRecord, event_count)
            .outerjoin(GameEventRecord, GameEventRecord.game_id == GameRecord.game_id)
            .group_by(GameRecord.id)
            .order_by(GameRecord.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if status:
            stmt = stmt.where(GameRecord.status == status)
        if winner:
            stmt = stmt.where(GameRecord.winner == winner)
        rows = self.db.execute(stmt).all()
        return [
            {
                "game_id": game.game_id,
                "status": game.status,
                "player_count": game.player_count,
                "winner": game.winner,
                "win_reason": game.win_reason,
                "current_day": game.current_day,
                "current_phase": game.current_phase,
                "started_at": game.started_at.isoformat() if game.started_at else None,
                "ended_at": game.ended_at.isoformat() if game.ended_at else None,
                "event_count": count,
                "config": _json_loads(game.config_json, {}),
            }
            for game, count in rows
        ]

    def serialize_game(self, record: GameRecord) -> Dict[str, Any]:
        return {
            "game_id": record.game_id,
            "status": record.status,
            "player_count": record.player_count,
            "winner": record.winner,
            "win_reason": record.win_reason,
            "current_day": record.current_day,
            "current_phase": record.current_phase,
            "started_at": record.started_at.isoformat() if record.started_at else None,
            "ended_at": record.ended_at.isoformat() if record.ended_at else None,
            "config": _json_loads(record.config_json, {}),
            "summary": _json_loads(record.summary_json, {}),
        }


class AgentDefinitionRepository:
    def __init__(self, db: Session):
        self.db = db

    def upsert_definition(self, definition: Dict[str, Any]) -> AgentDefinitionRecord:
        record = self.db.execute(
            select(AgentDefinitionRecord).where(AgentDefinitionRecord.agent_id == definition["agent_id"])
        ).scalar_one_or_none()
        if not record:
            record = AgentDefinitionRecord(agent_id=definition["agent_id"], name=definition.get("name") or definition["agent_id"])
            self.db.add(record)
        record.name = definition.get("name") or definition["agent_id"]
        record.avatar = definition.get("avatar")
        record.persona = definition.get("persona")
        record.description = definition.get("description")
        record.speech_style = definition.get("speech_style")
        record.strategy_tags_json = _json_dumps(definition.get("strategy_tags", []))
        record.default_profile_json = _json_dumps(definition.get("default_profile", {}))
        record.enabled = 1 if definition.get("enabled", True) else 0
        record.updated_at = _utcnow()
        self.db.flush()
        return record


class GameAgentAssignmentRepository:
    def __init__(self, db: Session):
        self.db = db

    def upsert_assignments(self, game_id: str, assignments: list[Dict[str, Any]]) -> None:
        for item in assignments:
            record = self.db.execute(
                select(GameAgentAssignmentRecord).where(
                    GameAgentAssignmentRecord.game_id == game_id,
                    GameAgentAssignmentRecord.player_id == item["player_id"],
                )
            ).scalar_one_or_none()
            if not record:
                record = GameAgentAssignmentRecord(
                    game_id=game_id,
                    player_id=item["player_id"],
                    seat=item["seat"],
                    agent_id=item["agent_id"],
                )
                self.db.add(record)
            record.seat = item["seat"]
            record.agent_id = item["agent_id"]
            record.display_name = item.get("display_name")
            record.assigned_role = item.get("assigned_role")
        self.db.flush()

    def list_assignments(self, game_id: str, include_role: bool = True) -> list[Dict[str, Any]]:
        rows = self.db.execute(
            select(GameAgentAssignmentRecord)
            .where(GameAgentAssignmentRecord.game_id == game_id)
            .order_by(GameAgentAssignmentRecord.seat.asc())
        ).scalars().all()
        result = []
        for row in rows:
            item = {
                "game_id": row.game_id,
                "player_id": row.player_id,
                "seat": row.seat,
                "agent_id": row.agent_id,
                "display_name": row.display_name,
            }
            if include_role:
                item["assigned_role"] = row.assigned_role
            result.append(item)
        return result


class GameEventRepository:
    PUBLIC_VISIBILITIES = {"public"}

    def __init__(self, db: Session):
        self.db = db

    def next_event_index(self, game_id: str) -> int:
        max_index = self.db.execute(
            select(func.max(GameEventRecord.event_index)).where(GameEventRecord.game_id == game_id)
        ).scalar()
        return int(max_index or 0) + 1

    def append_event(
        self,
        game_id: str,
        event_type: str,
        day: Optional[int] = None,
        phase: Optional[str] = None,
        actor_id: Optional[str] = None,
        target_id: Optional[str] = None,
        visibility: str = "public",
        content: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        created_at: Any = None,
    ) -> GameEventRecord:
        record = GameEventRecord(
            game_id=game_id,
            event_index=self.next_event_index(game_id),
            day=day,
            phase=phase,
            event_type=event_type,
            actor_id=actor_id,
            target_id=target_id,
            visibility=visibility or "public",
            content=content,
            payload_json=_json_dumps(payload or {}),
            created_at=_parse_dt(created_at) or _utcnow(),
        )
        self.db.add(record)
        self.db.flush()
        return record

    def list_events(
        self,
        game_id: str,
        visibility: str = "public",
        player_id: Optional[str] = None,
        phase: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Dict[str, Any]]:
        stmt = select(GameEventRecord).where(GameEventRecord.game_id == game_id)
        if visibility == "public":
            stmt = stmt.where(GameEventRecord.visibility == "public")
        elif visibility == "player":
            stmt = stmt.where(
                (GameEventRecord.visibility == "public")
                | ((GameEventRecord.visibility == "player") & (GameEventRecord.actor_id == player_id))
                | ((GameEventRecord.visibility == "private") & (GameEventRecord.actor_id == player_id))
            )
        elif visibility != "debug":
            stmt = stmt.where(GameEventRecord.visibility == "public")
        if phase:
            stmt = stmt.where(GameEventRecord.phase == phase)
        if event_type:
            stmt = stmt.where(GameEventRecord.event_type == event_type)
        stmt = stmt.order_by(GameEventRecord.event_index.asc()).limit(limit).offset(offset)
        return [self.serialize_event(row) for row in self.db.execute(stmt).scalars().all()]

    def list_decisions(
        self,
        game_id: str,
        agent_id: Optional[str] = None,
        phase: Optional[str] = None,
        action_source: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Dict[str, Any]]:
        stmt = select(GameEventRecord).where(
            GameEventRecord.game_id == game_id,
            GameEventRecord.event_type == "agent_decision",
        )
        if agent_id:
            stmt = stmt.where(GameEventRecord.actor_id == agent_id)
        if phase:
            stmt = stmt.where(GameEventRecord.phase == phase)
        rows = self.db.execute(stmt.order_by(GameEventRecord.event_index.asc()).limit(limit).offset(offset)).scalars().all()
        decisions = [self.serialize_event(row) for row in rows]
        if action_source:
            decisions = [
                item for item in decisions
                if item.get("payload", {}).get("action_source") == action_source
            ]
        return decisions

    def serialize_event(self, record: GameEventRecord) -> Dict[str, Any]:
        return {
            "id": record.id,
            "game_id": record.game_id,
            "event_index": record.event_index,
            "day": record.day,
            "phase": record.phase,
            "event_type": record.event_type,
            "actor_id": record.actor_id,
            "target_id": record.target_id,
            "visibility": record.visibility,
            "content": record.content,
            "payload": _json_loads(record.payload_json, {}),
            "created_at": record.created_at.isoformat() if record.created_at else None,
        }


class AgentMemoryRepository:
    SIMILARITY_THRESHOLD = 0.92

    def __init__(self, db: Session):
        self.db = db

    def upsert_memory(
        self,
        agent_id: str,
        memory_type: str,
        content: str,
        source_role: Optional[str] = None,
        confidence: float = 0.5,
        importance: float = 0.5,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[AgentMemoryRecord]:
        cleaned = (content or "").strip()
        if len(cleaned) < 8:
            return None

        exact = self.db.execute(
            select(AgentMemoryRecord).where(
                AgentMemoryRecord.agent_id == agent_id,
                AgentMemoryRecord.memory_type == memory_type,
                AgentMemoryRecord.content == cleaned,
            )
        ).scalar_one_or_none()
        if exact:
            exact.confidence = max(exact.confidence, confidence)
            exact.importance = max(exact.importance, importance)
            exact.usage_count += 1
            exact.updated_at = _utcnow()
            self.db.flush()
            return exact

        similar = self._find_similar(agent_id, memory_type, cleaned)
        if similar:
            similar.confidence = max(similar.confidence, confidence)
            similar.importance = min(1.0, max(similar.importance, importance) + 0.05)
            similar.usage_count += 1
            similar.updated_at = _utcnow()
            self.db.flush()
            return similar

        record = AgentMemoryRecord(
            agent_id=agent_id,
            memory_type=memory_type,
            source_role=source_role,
            content=cleaned,
            confidence=confidence,
            importance=importance,
            metadata_json=_json_dumps(metadata or {}),
        )
        self.db.add(record)
        self.db.flush()
        return record

    def _find_similar(self, agent_id: str, memory_type: str, content: str) -> Optional[AgentMemoryRecord]:
        rows = self.db.execute(
            select(AgentMemoryRecord).where(
                AgentMemoryRecord.agent_id == agent_id,
                AgentMemoryRecord.memory_type == memory_type,
            )
        ).scalars().all()
        for row in rows:
            if SequenceMatcher(None, row.content, content).ratio() >= self.SIMILARITY_THRESHOLD:
                return row
        return None

    def query_memories(
        self,
        agent_id: Optional[str] = None,
        memory_type: Optional[str] = None,
        role: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Dict[str, Any]]:
        stmt = select(AgentMemoryRecord)
        if agent_id:
            stmt = stmt.where(AgentMemoryRecord.agent_id == agent_id)
        if memory_type:
            stmt = stmt.where(AgentMemoryRecord.memory_type == memory_type)
        if role:
            stmt = stmt.where(AgentMemoryRecord.source_role == role)
        stmt = stmt.order_by(AgentMemoryRecord.importance.desc(), AgentMemoryRecord.updated_at.desc()).limit(limit).offset(offset)
        return [self.serialize_memory(row) for row in self.db.execute(stmt).scalars().all()]

    def list_agents(self) -> list[Dict[str, Any]]:
        rows = self.db.execute(select(AgentMemoryRecord)).scalars().all()
        grouped: Dict[str, Dict[str, Any]] = {}
        for row in rows:
            item = grouped.setdefault(row.agent_id, {
                "agent_id": row.agent_id,
                "memory_count": 0,
                "last_updated_at": None,
                "self_lesson_count": 0,
                "role_lesson_count": 0,
                "opponent_style_count": 0,
            })
            item["memory_count"] += 1
            if row.memory_type == "self_lesson":
                item["self_lesson_count"] += 1
            elif row.memory_type == "role_lesson":
                item["role_lesson_count"] += 1
            elif row.memory_type == "opponent_style":
                item["opponent_style_count"] += 1
            updated = row.updated_at.isoformat() if row.updated_at else None
            if updated and (not item["last_updated_at"] or updated > item["last_updated_at"]):
                item["last_updated_at"] = updated
        return sorted(grouped.values(), key=lambda item: item.get("last_updated_at") or "", reverse=True)

    def record_usage(
        self,
        game_id: Optional[str],
        agent_id: str,
        memory_id: Optional[int],
        usage_type: str,
        score: Optional[float] = None,
        decision_event_id: Optional[int] = None,
    ) -> AgentMemoryUsageRecord:
        usage = AgentMemoryUsageRecord(
            game_id=game_id,
            agent_id=agent_id,
            memory_id=memory_id,
            decision_event_id=decision_event_id,
            usage_type=usage_type,
            score=score,
        )
        self.db.add(usage)
        if memory_id:
            memory = self.db.get(AgentMemoryRecord, memory_id)
            if memory:
                memory.usage_count += 1
                memory.last_used_at = _utcnow()
        self.db.flush()
        return usage

    def list_usage(self, agent_id: str, limit: int = 100, offset: int = 0) -> list[Dict[str, Any]]:
        stmt = (
            select(AgentMemoryUsageRecord)
            .where(AgentMemoryUsageRecord.agent_id == agent_id)
            .order_by(AgentMemoryUsageRecord.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return [self.serialize_usage(row) for row in self.db.execute(stmt).scalars().all()]

    def serialize_memory(self, record: AgentMemoryRecord) -> Dict[str, Any]:
        return {
            "memory_id": record.id,
            "agent_id": record.agent_id,
            "memory_type": record.memory_type,
            "source_role": record.source_role,
            "content": record.content,
            "confidence": record.confidence,
            "importance": record.importance,
            "usage_count": record.usage_count,
            "last_used_at": record.last_used_at.isoformat() if record.last_used_at else None,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "updated_at": record.updated_at.isoformat() if record.updated_at else None,
            "metadata": _json_loads(record.metadata_json, {}),
        }

    def serialize_usage(self, record: AgentMemoryUsageRecord) -> Dict[str, Any]:
        return {
            "id": record.id,
            "game_id": record.game_id,
            "agent_id": record.agent_id,
            "memory_id": record.memory_id,
            "decision_event_id": record.decision_event_id,
            "usage_type": record.usage_type,
            "score": record.score,
            "created_at": record.created_at.isoformat() if record.created_at else None,
        }


def safe_db_write(callback) -> None:
    try:
        with session_scope() as db:
            callback(db)
    except Exception as exc:
        logger.warning("数据库写入失败: %s", exc, exc_info=True)
