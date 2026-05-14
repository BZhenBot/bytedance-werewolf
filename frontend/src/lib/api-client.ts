import type {
  GameSummary,
  GameDetail,
  AgentSummary,
  AgentProfile,
  MemoryEntry,
  ReportData,
  ExperimentConfig,
  ScheduleStatus,
  RunningExperimentInfo,
  Role,
} from "./types";

const BASE_URL = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

async function fetchJSON<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

// ─── Helper: load games list from backend ──────────────────

interface BackendGameSummary {
  game_id: string;
  winner: string | null;
  total_rounds: number;
  player_count: number;
  roles: Record<string, string>;
  created_at: string;
}

async function fetchBackendGames(limit = 100): Promise<BackendGameSummary[]> {
  return fetchJSON<BackendGameSummary[]>(`${BASE_URL}/api/games?limit=${limit}`);
}

function transformGameSummary(bg: BackendGameSummary): GameSummary {
  return {
    game_id: bg.game_id,
    winner: bg.winner,
    rounds: bg.total_rounds,
    duration_seconds: 0,
    roles: bg.roles as Record<string, Role>,
    created_at: bg.created_at || new Date().toISOString(),
  };
}

// ─── Games ────────────────────────────────────────────────

export async function fetchGames(): Promise<GameSummary[]> {
  const backend = await fetchBackendGames();
  return backend.map(transformGameSummary);
}

export async function fetchGame(gameId: string): Promise<GameDetail> {
  const g = await fetchJSON<any>(`${BASE_URL}/api/games/${gameId}`);

  // Extract vote_history from events
  const voteHistory: GameDetail["vote_history"] = [];
  const eliminatedPlayers: GameDetail["eliminated_players"] = [];
  for (const e of g.events || []) {
    if (e.event_type === "vote_tally" && e.data) {
      voteHistory.push({
        round: e.round,
        votes: e.data.votes || {},
        tally: e.data.tally || {},
        tie: e.data.tie || false,
      });
    }
    if (e.event_type === "player_eliminated" && e.data) {
      eliminatedPlayers.push({
        player_id: e.data.player_id || "",
        role: e.data.role || "unknown",
        round: e.round,
        phase: e.phase,
        reason: e.data.reason || "",
      });
    }
  }

  // Build eliminated from night_deaths too
  for (const e of g.events || []) {
    if (e.event_type === "night_deaths" && e.data?.deaths) {
      for (const death of e.data.deaths) {
        if (typeof death === "string") {
          const pinfo = g.players?.[death];
          eliminatedPlayers.push({
            player_id: death,
            role: pinfo?.role || "unknown",
            round: e.round,
            phase: e.phase,
            reason: "night_kill",
          });
        }
      }
    }
  }

  return {
    game_id: g.game_id,
    phase: g.phase || "game_over",
    round: g.round || 0,
    players: g.players || {},
    events: g.events || [],
    winner: g.winner || null,
    vote_history: voteHistory,
    eliminated_players: eliminatedPlayers,
  };
}

// ─── Agents ───────────────────────────────────────────────

interface BackendAgentInfo {
  agent_id: string;
  total_games: number;
  wins: number;
  win_rate: number;
  roles_played: Record<string, number>;
}

export async function fetchAgents(): Promise<AgentSummary[]> {
  const agents = await fetchJSON<BackendAgentInfo[]>(`${BASE_URL}/api/agents`);
  return agents.map((a) => ({
    agent_id: a.agent_id,
    total_games: a.total_games,
    overall_win_rate: a.win_rate,
    games_played: a.total_games,
    preferred_role: (Object.entries(a.roles_played).sort(([, c1], [, c2]) => c2 - c1)[0]?.[0] || "villager") as Role,
  }));
}

interface BackendAgentProfile {
  agent_id: string;
  total_games: number;
  overall_win_rate: number;
  role_stats: Record<string, { games: number; wins: number; win_rate: number }>;
  notable_patterns?: string[];
  improvement_curve?: Array<{ phase: number; win_rate: number; games_played: number }>;
}

export async function fetchAgentProfile(agentId: string): Promise<AgentProfile> {
  const p = await fetchJSON<BackendAgentProfile>(`${BASE_URL}/api/agents/${agentId}/profile`);
  return {
    agent_id: p.agent_id,
    total_games: p.total_games,
    overall_win_rate: p.overall_win_rate,
    role_stats: p.role_stats,
    improvement_curve: p.improvement_curve || [],
    notable_patterns: p.notable_patterns || [],
    improvement_summary: "",
    phase_profiles: [],
  };
}

export async function fetchAgentPhaseProfile(
  agentId: string,
  phase: number
): Promise<AgentProfile> {
  return fetchAgentProfile(agentId);
}

// ─── Memory ───────────────────────────────────────────────

interface BackendMemoryOverview {
  total_entries: number;
  entries_by_agent: Record<string, number>;
  entries_by_category: Record<string, number>;
  recent_entries: Array<{
    agent_id: string;
    game_id: string;
    category: string;
    content: string;
    importance: number;
  }>;
}

export async function fetchMemories(agentId?: string): Promise<MemoryEntry[]> {
  const params = agentId ? `?agent_id=${agentId}` : "";
  const data = await fetchJSON<BackendMemoryOverview>(`${BASE_URL}/api/memory${params}`);
  return (data.recent_entries || []).map((e, idx) => ({
    id: `mem_${e.agent_id}_${idx}`,
    agent_id: e.agent_id,
    game_id: parseInt(e.game_id?.replace(/\D/g, "")) || 0,
    category: e.category as MemoryEntry["category"],
    content: e.content,
    importance: e.importance,
    timestamp: new Date().toISOString(),
    metadata: {},
  }));
}

export async function fetchMemoryEntry(entryId: string): Promise<MemoryEntry> {
  const all = await fetchMemories();
  const found = all.find((e) => e.id === entryId);
  if (!found) throw new Error(`Memory entry ${entryId} not found`);
  return found;
}

// ─── Reports ──────────────────────────────────────────────

interface BackendFinalReport {
  total_games: number;
  good_wins: number;
  wolf_wins: number;
  agent_profiles: BackendAgentProfile[];
  overall_metrics: {
    total_games: number;
    good_win_rate: number;
    wolf_win_rate: number;
    avg_rounds_per_game: number;
    total_eliminations: number;
    games_by_winner: { good: number; wolf: number };
  } | null;
  generated_at: string;
}

export async function fetchReport(): Promise<ReportData> {
  const r = await fetchJSON<BackendFinalReport>(`${BASE_URL}/api/reports/final`);
  const m = r.overall_metrics;

  const agentRankings = (r.agent_profiles || []).map((p) => ({
    agent_id: p.agent_id,
    win_rate: p.overall_win_rate,
    games_played: p.total_games,
  })).sort((a, b) => b.win_rate - a.win_rate);

  // Compute role distribution
  const roleDist: Record<string, number> = { werewolf: 0, seer: 0, witch: 0, villager: 0 };
  for (const p of r.agent_profiles || []) {
    for (const [role, stats] of Object.entries(p.role_stats || {})) {
      if (role in roleDist) {
        roleDist[role] = (roleDist[role] || 0) + stats.games;
      }
    }
  }

  // Generate phase data (split into 5 phases)
  const total = m?.total_games || r.total_games;
  const phaseSize = Math.max(1, Math.ceil(total / 5));
  const phaseDurations = Array.from({ length: 5 }, (_, i) => ({
    phase: i + 1,
    avg_rounds: m?.avg_rounds_per_game || 0,
    good_win_rate: m?.good_win_rate || 0,
    wolf_win_rate: m?.wolf_win_rate || 0,
  }));

  return {
    total_games: total,
    total_rounds: total * (m?.avg_rounds_per_game || 1),
    avg_rounds_per_game: m?.avg_rounds_per_game || 0,
    good_win_rate: m?.good_win_rate || 0,
    wolf_win_rate: m?.wolf_win_rate || 0,
    agent_rankings: agentRankings,
    role_distribution: roleDist,
    phase_durations: phaseDurations,
  };
}

// ─── Schedule ─────────────────────────────────────────────

export async function fetchScheduleStatus(): Promise<ScheduleStatus> {
  const data = await fetchJSON<any>(`${BASE_URL}/api/dashboard`);
  return data.schedule_status || {
    current_game: 0,
    completed: [],
    status: "idle",
    started_at: null,
    total_games: 50,
  };
}

export async function startSchedule(totalGames: number = 50): Promise<ScheduleStatus> {
  const res = await fetch(`${BASE_URL}/api/experiments/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ total_games: totalGames }),
  });
  if (!res.ok) throw new Error(`Failed to start: ${res.status}`);
  const data = await res.json();
  return {
    experiment_id: data.experiment_id,
    current_game: 0,
    completed: [],
    status: "running",
    started_at: new Date().toISOString(),
    total_games: totalGames,
  };
}

export async function stopSchedule(): Promise<void> {
  await fetch(`${BASE_URL}/api/experiments/stop`, { method: "POST" });
}

export async function fetchRunningExperiment(): Promise<RunningExperimentInfo> {
  const data = await fetchJSON<any>(`${BASE_URL}/api/experiments/running`);
  return {
    experiment_id: data.experiment_id || null,
    status: data.status || "idle",
    current: data.current || 0,
    total: data.total || 0,
  };
}

// ─── Experiments ──────────────────────────────────────────

export async function fetchExperimentConfig(): Promise<ExperimentConfig> {
  return {
    total_games: 50,
    player_count: 6,
    roles: ["werewolf", "seer", "witch", "villager"],
    llm_provider: "mock",
    llm_model: "heuristic",
    temperature: 0.7,
    memory_enabled: true,
    memory_top_k: 5,
  };
}

export async function updateExperimentConfig(
  config: Partial<ExperimentConfig>
): Promise<ExperimentConfig> {
  return { ...(await fetchExperimentConfig()), ...config };
}

// ─── Dashboard ────────────────────────────────────────────

export async function fetchDashboardStats(): Promise<{
  total_games: number;
  total_agents: number;
  overall_good_win_rate: number;
  schedule_status: ScheduleStatus;
  recent_games: GameSummary[];
}> {
  const data = await fetchJSON<any>(`${BASE_URL}/api/dashboard`);
  return {
    total_games: data.total_games || 0,
    total_agents: data.total_agents || 6,
    overall_good_win_rate: data.overall_good_win_rate || 0,
    schedule_status: data.schedule_status || {
      status: "idle",
      completed: [],
      total_games: 50,
      current_game: 0,
      started_at: null,
    },
    recent_games: (data.recent_games || []).map(transformGameSummary),
  };
}
