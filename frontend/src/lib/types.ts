// 与后端 game/models.py 对齐的类型定义

export type Role = "werewolf" | "seer" | "witch" | "villager";
export type Faction = "good" | "wolf";
export type GamePhase =
  | "setup"
  | "night_wolf"
  | "night_seer"
  | "night_witch"
  | "day_speech"
  | "day_vote"
  | "game_over";

export interface PlayerState {
  player_id: string;
  role: Role;
  alive: boolean;
  antidote_available: boolean;
  poison_available: boolean;
}

export interface GameEventData {
  event_type: string;
  round: number;
  phase: string;
  data: Record<string, unknown>;
}

export interface VoteRecord {
  round: number;
  votes: Record<string, string>;
  tally: Record<string, number>;
  tie: boolean;
}

export interface EliminationRecord {
  player_id: string;
  role: Role;
  round: number;
  phase: string;
  reason: string;
}

export interface GameSummary {
  game_id: string;
  winner: string | null;
  rounds: number;
  duration_seconds: number;
  roles: Record<string, Role>;
  created_at: string;
}

export interface GameDetail {
  game_id: string;
  phase: GamePhase;
  round: number;
  players: Record<string, PlayerState>;
  events: GameEventData[];
  winner: string | null;
  vote_history: VoteRecord[];
  eliminated_players: EliminationRecord[];
}

export interface AgentSummary {
  agent_id: string;
  total_games: number;
  overall_win_rate: number;
  games_played: number;
  preferred_role: Role;
}

export interface RoleStats {
  games: number;
  wins: number;
  win_rate: number;
}

export interface AgentProfile {
  agent_id: string;
  total_games: number;
  overall_win_rate: number;
  role_stats: Record<Role, RoleStats>;
  improvement_curve: Array<{
    phase: number;
    win_rate: number;
    games_played: number;
  }>;
  notable_patterns: string[];
  improvement_summary: string;
  phase_profiles: PhaseProfile[];
}

export interface PhaseProfile {
  phase: number;
  game_range: [number, number];
  win_rate: number;
  notable_patterns: string[];
  summary: string;
}

export interface MemoryEntry {
  id: string;
  agent_id: string;
  game_id: number;
  category: "game_result" | "player_impression" | "strategy_insight" | "key_event" | "speech_pattern";
  content: string;
  importance: number;
  timestamp: string;
  metadata: Record<string, unknown>;
}

export interface ReportData {
  total_games: number;
  total_rounds: number;
  avg_rounds_per_game: number;
  good_win_rate: number;
  wolf_win_rate: number;
  agent_rankings: Array<{
    agent_id: string;
    win_rate: number;
    games_played: number;
  }>;
  role_distribution: Record<Role, number>;
  phase_durations: Array<{
    phase: number;
    avg_rounds: number;
    good_win_rate: number;
    wolf_win_rate: number;
  }>;
}

export interface ExperimentConfig {
  total_games: number;
  player_count: number;
  roles: Role[];
  llm_provider: string;
  llm_model: string;
  temperature: number;
  memory_enabled: boolean;
  memory_top_k: number;
}

export interface ScheduleStatus {
  current_game: number;
  completed: number[];
  status: "idle" | "running" | "paused" | "completed" | "error" | "stopped" | "stopping";
  started_at: string | null;
  total_games: number;
  error_message?: string;
  experiment_id?: string;
}

export type ExperimentStatus = "idle" | "running" | "completed" | "error" | "stopped" | "stopping";

export interface GameProgress {
  gameId: string;
  index: number;
  winner: string | null;
  rounds: number;
  roles: Record<string, string>;
}

export interface LiveEvent {
  id: number;
  gameId: string;
  event: {
    event_type: string;
    round: number;
    phase: string;
    data: Record<string, unknown>;
    visibility?: "public" | "private";
  };
}

export interface RunningExperimentInfo {
  experiment_id: string | null;
  status: string;
  current: number;
  total: number;
}

export interface ApiResponse<T> {
  data: T;
  error?: string;
}
