"""API 共享 Pydantic 模型"""

from pydantic import BaseModel, Field
from typing import Optional


class GameSummary(BaseModel):
    game_id: str
    winner: Optional[str] = None
    total_rounds: int = 0
    player_count: int = 6
    roles: dict[str, str] = Field(default_factory=dict)
    created_at: str = ""


class EventItem(BaseModel):
    event_type: str
    round: int
    phase: str
    data: dict = Field(default_factory=dict)


class AgentInfo(BaseModel):
    agent_id: str
    total_games: int = 0
    wins: int = 0
    win_rate: float = 0.0
    roles_played: dict[str, int] = Field(default_factory=dict)


class RoleStats(BaseModel):
    games: int = 0
    wins: int = 0
    win_rate: float = 0.0


class AgentProfile(BaseModel):
    agent_id: str
    total_games: int = 0
    overall_win_rate: float = 0.0
    role_stats: dict[str, RoleStats] = Field(default_factory=dict)
    notable_patterns: list[str] = Field(default_factory=list)
    improvement_curve: list[dict] = Field(default_factory=list)


class MemoryEntry(BaseModel):
    agent_id: str
    game_id: str
    category: str
    content: str
    importance: float = 5.0


class MemoryOverview(BaseModel):
    total_entries: int = 0
    entries_by_agent: dict[str, int] = Field(default_factory=dict)
    entries_by_category: dict[str, int] = Field(default_factory=dict)
    recent_entries: list[MemoryEntry] = Field(default_factory=list)


class MetricsSummary(BaseModel):
    total_games: int = 0
    good_win_rate: float = 0.0
    wolf_win_rate: float = 0.0
    avg_rounds_per_game: float = 0.0
    total_eliminations: int = 0
    games_by_winner: dict[str, int] = Field(default_factory=dict)


class FinalReport(BaseModel):
    total_games: int = 0
    good_wins: int = 0
    wolf_wins: int = 0
    agent_profiles: list[AgentProfile] = Field(default_factory=list)
    overall_metrics: Optional[MetricsSummary] = None
    generated_at: str = ""


class ExperimentRequest(BaseModel):
    seed: Optional[int] = None
    total_games: int = Field(default=1, ge=1, le=50)
    cold_start_games: int = Field(default=10, ge=0)
    agent_type: str = Field(default="heuristic")


class ExperimentStartResponse(BaseModel):
    experiment_id: str
    status: str
    total_games: int


class ExperimentResult(BaseModel):
    game_id: str
    winner: Optional[str] = None
    total_rounds: int = 0
    events_count: int = 0
    eliminated_count: int = 0
