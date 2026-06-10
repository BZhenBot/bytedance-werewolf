from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimestampMixin:
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class GameRecord(Base, TimestampMixin):
    __tablename__ = "games"

    id = Column(Integer, primary_key=True, index=True)
    game_id = Column(String(64), unique=True, nullable=False, index=True)
    status = Column(String(32), default="created", nullable=False, index=True)
    player_count = Column(Integer, default=0, nullable=False)
    winner = Column(String(32), nullable=True, index=True)
    win_reason = Column(Text, nullable=True)
    current_day = Column(Integer, default=1, nullable=False)
    current_phase = Column(String(64), default="night", nullable=False)
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    config_json = Column(Text, nullable=True)
    summary_json = Column(Text, nullable=True)

    events = relationship("GameEventRecord", back_populates="game", cascade="all, delete-orphan")


class GameEventRecord(Base):
    __tablename__ = "game_events"
    __table_args__ = (
        UniqueConstraint("game_id", "event_index", name="uq_game_event_index"),
    )

    id = Column(Integer, primary_key=True, index=True)
    game_id = Column(String(64), ForeignKey("games.game_id"), nullable=False, index=True)
    event_index = Column(Integer, nullable=False)
    day = Column(Integer, nullable=True, index=True)
    phase = Column(String(64), nullable=True, index=True)
    event_type = Column(String(64), nullable=False, index=True)
    actor_id = Column(String(64), nullable=True, index=True)
    target_id = Column(String(64), nullable=True, index=True)
    visibility = Column(String(32), default="public", nullable=False, index=True)
    content = Column(Text, nullable=True)
    payload_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    game = relationship("GameRecord", back_populates="events")


class AgentDefinitionRecord(Base, TimestampMixin):
    __tablename__ = "agent_definitions"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(String(128), unique=True, nullable=False, index=True)
    name = Column(String(128), nullable=False)
    avatar = Column(String(64), nullable=True)
    persona = Column(String(256), nullable=True)
    description = Column(Text, nullable=True)
    speech_style = Column(String(64), nullable=True)
    strategy_tags_json = Column(Text, nullable=True)
    default_profile_json = Column(Text, nullable=True)
    enabled = Column(Integer, default=1, nullable=False)


class GameAgentAssignmentRecord(Base):
    __tablename__ = "game_agent_assignments"
    __table_args__ = (
        UniqueConstraint("game_id", "player_id", name="uq_game_player_agent_assignment"),
        UniqueConstraint("game_id", "seat", name="uq_game_seat_agent_assignment"),
    )

    id = Column(Integer, primary_key=True, index=True)
    game_id = Column(String(64), nullable=False, index=True)
    player_id = Column(String(64), nullable=False, index=True)
    seat = Column(Integer, nullable=False)
    agent_id = Column(String(128), nullable=False, index=True)
    display_name = Column(String(128), nullable=True)
    assigned_role = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)


class AgentMemoryRecord(Base, TimestampMixin):
    __tablename__ = "agent_memories"
    __table_args__ = (
        UniqueConstraint("agent_id", "memory_type", "content", name="uq_agent_memory_content"),
    )

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(String(128), nullable=False, index=True)
    memory_type = Column(String(64), nullable=False, index=True)
    source_role = Column(String(64), nullable=True, index=True)
    content = Column(Text, nullable=False)
    confidence = Column(Float, default=0.5, nullable=False)
    importance = Column(Float, default=0.5, nullable=False)
    usage_count = Column(Integer, default=0, nullable=False)
    last_used_at = Column(DateTime, nullable=True)
    metadata_json = Column(Text, nullable=True)

    usages = relationship("AgentMemoryUsageRecord", back_populates="memory")


class AgentMemoryUsageRecord(Base):
    __tablename__ = "agent_memory_usage"

    id = Column(Integer, primary_key=True, index=True)
    game_id = Column(String(64), nullable=True, index=True)
    agent_id = Column(String(128), nullable=False, index=True)
    memory_id = Column(Integer, ForeignKey("agent_memories.id"), nullable=True, index=True)
    decision_event_id = Column(Integer, ForeignKey("game_events.id"), nullable=True, index=True)
    usage_type = Column(String(64), nullable=False, index=True)
    score = Column(Float, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    memory = relationship("AgentMemoryRecord", back_populates="usages")
