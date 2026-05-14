import type {
  GameSummary,
  GameDetail,
  AgentSummary,
  AgentProfile,
  MemoryEntry,
  ReportData,
  ScheduleStatus,
  Role,
} from "./types";

const PLAYER_IDS = ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"];
const ROLES: Role[] = ["werewolf", "seer", "witch", "villager"];
const AGENT_NAMES: Record<string, string> = {
  player_0: "Alpha",
  player_1: "Beta",
  player_2: "Gamma",
  player_3: "Delta",
  player_4: "Epsilon",
  player_5: "Zeta",
};

function rand(min: number, max: number) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function pick<T>(arr: T[]): T {
  return arr[Math.floor(Math.random() * arr.length)];
}

let _mockGames: GameSummary[] | null = null;

export function generateMockGames(count: number = 50): GameSummary[] {
  if (_mockGames) return _mockGames;

  const games: GameSummary[] = [];
  for (let i = 1; i <= count; i++) {
    const gameId = `game_${String(i).padStart(3, "0")}`;
    const shuffled = [...PLAYER_IDS].sort(() => Math.random() - 0.5);
    const roles: Record<string, Role> = {};
    const standardRoles: Role[] = ["werewolf", "werewolf", "seer", "witch", "villager", "villager"];
    shuffled.forEach((pid, idx) => {
      roles[pid] = standardRoles[idx];
    });

    const winner = Math.random() > 0.5 ? "good" : "wolf";

    games.push({
      game_id: gameId,
      winner,
      rounds: rand(3, 12),
      duration_seconds: rand(30, 180),
      roles,
      created_at: new Date(Date.now() - (count - i) * 3600000).toISOString(),
    });
  }
  _mockGames = games;
  return games;
}

export function generateMockGameDetail(gameId: string): GameDetail {
  const games = generateMockGames();
  const summary = games.find((g) => g.game_id === gameId) || games[0];

  const players: GameDetail["players"] = {};
  PLAYER_IDS.forEach((pid) => {
    players[pid] = {
      player_id: pid,
      role: summary.roles[pid],
      alive: true,
      antidote_available: summary.roles[pid] === "witch",
      poison_available: summary.roles[pid] === "witch",
    };
  });

  const events: GameDetail["events"] = [];
  const voteHistory: GameDetail["vote_history"] = [];
  const eliminatedPlayers: GameDetail["eliminated_players"] = [];

  for (let r = 1; r <= summary.rounds; r++) {
    events.push({ event_type: "night_start", round: r, phase: "night_wolf", data: { round: r } });
    events.push({
      event_type: "wolf_kill_choice",
      round: r,
      phase: "night_wolf",
      data: { target: pick(PLAYER_IDS.filter((p) => summary.roles[p] !== "werewolf")) },
    });

    if (r > 1 || Math.random() > 0.3) {
      events.push({ event_type: "night_deaths", round: r, phase: "night", data: { deaths: [pick(PLAYER_IDS)] } });
    } else {
      events.push({ event_type: "night_deaths", round: r, phase: "night", data: { deaths: [] } });
    }

    events.push({
      event_type: "day_start",
      round: r,
      phase: "day_speech",
      data: { speech_order: [...PLAYER_IDS].sort(() => Math.random() - 0.5) },
    });

    PLAYER_IDS.forEach((pid) => {
      events.push({
        event_type: "speech_done",
        round: r,
        phase: "day_speech",
        data: { player_id: pid },
      });
    });

    const votes: Record<string, string> = {};
    const tally: Record<string, number> = {};
    PLAYER_IDS.forEach((pid) => {
      const target = pick(PLAYER_IDS.filter((p) => p !== pid));
      votes[pid] = target;
      tally[target] = (tally[target] || 0) + 1;
    });

    voteHistory.push({ round: r, votes, tally, tie: Object.values(tally).some((v) => v >= 3) });

    events.push({
      event_type: "vote_tally",
      round: r,
      phase: "day_vote",
      data: { tally, top_candidates: [Object.entries(tally).sort((a, b) => b[1] - a[1])[0][0]] },
    });
  }

  return {
    game_id: gameId,
    phase: "game_over",
    round: summary.rounds,
    players,
    events,
    winner: summary.winner,
    vote_history: voteHistory,
    eliminated_players: eliminatedPlayers,
  };
}

export function generateMockAgents(): AgentSummary[] {
  return PLAYER_IDS.map((pid, idx) => ({
    agent_id: pid,
    total_games: 50,
    overall_win_rate: 0.35 + Math.random() * 0.4,
    games_played: 45 + rand(0, 5),
    preferred_role: pick(ROLES),
  }));
}

export function generateMockAgentProfile(agentId: string): AgentProfile {
  const roleStats = {} as Record<Role, { games: number; wins: number; win_rate: number }>;
  ROLES.forEach((role) => {
    const games = rand(6, 18);
    const wins = rand(2, games);
    roleStats[role] = { games, wins, win_rate: wins / games };
  });

  return {
    agent_id: agentId,
    total_games: 50,
    overall_win_rate: 0.35 + Math.random() * 0.4,
    role_stats: roleStats,
    improvement_curve: [1, 2, 3, 4, 5].map((phase) => ({
      phase,
      win_rate: 0.25 + phase * 0.07 + Math.random() * 0.05,
      games_played: 10,
    })),
    notable_patterns: [
      "擅长在狼人局中伪装村民发言",
      "投票倾向于跟随多数意见",
      "预言家局查验效率高，优先查验沉默玩家",
      "女巫局解药使用时机偏早",
    ],
    improvement_summary: "随着游戏进行，投票准确率逐步提高，从初期的约35%提升到后期的约58%。作为狼人时学会了更好的团队配合。",
    phase_profiles: [],
  };
}

export function generateMockMemories(agentId?: string): MemoryEntry[] {
  const categories: MemoryEntry["category"][] = [
    "game_result",
    "player_impression",
    "strategy_insight",
    "key_event",
    "speech_pattern",
  ];

  const agents = agentId ? [agentId] : PLAYER_IDS;
  const memories: MemoryEntry[] = [];

  agents.forEach((aid) => {
    for (let i = 1; i <= 20; i++) {
      memories.push({
        id: `mem_${aid}_${i}`,
        agent_id: aid,
        game_id: rand(1, 50),
        category: pick(categories),
        content: getMemoryContent(aid, pick(categories)),
        importance: rand(1, 10),
        timestamp: new Date(Date.now() - rand(0, 7 * 86400000)).toISOString(),
        metadata: {},
      });
    }
  });

  return memories.sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());
}

function getMemoryContent(agentId: string, category: MemoryEntry["category"]): string {
  const name = AGENT_NAMES[agentId] || agentId;
  const templates: Record<string, string[]> = {
    game_result: [
      `第{n}局作为{role}获胜，存活到第{r}轮`,
      `第{n}局失败，作为{role}在第{r}轮被投票出局`,
      `第{n}局作为{role}成功带领好人阵营获胜`,
    ],
    player_impression: [
      `{target}在发言中频繁转移话题，怀疑是狼人`,
      `{target}投票始终跟随{name}，可能是队友`,
      `{target}逻辑清晰，倾向于好人阵营`,
    ],
    strategy_insight: [
      "首夜刀预言家策略有效，减少了查验次数",
      "作为狼人时过早暴露身份导致失败",
      "投票阶段观望策略比先手投票更有效",
    ],
    key_event: [
      "第3轮关键投票决定胜负",
      "女巫在第2夜使用毒药扭转局势",
      "预言家连续两夜查验狼人",
    ],
    speech_pattern: [
      "发言风格偏向逻辑分析，引用投票记录作为论据",
      "发言简短，倾向于跟随他人观点",
      "发言中频繁使用反问句质疑他人",
    ],
  };

  const list = templates[category] || templates.game_result;
  return pick(list)
    .replace("{n}", String(rand(1, 50)))
    .replace("{r}", String(rand(1, 10)))
    .replace("{role}", pick(["狼人", "预言家", "女巫", "村民"]))
    .replace("{name}", name)
    .replace("{target}", pick(PLAYER_IDS.filter((p) => p !== agentId)));
}

export function generateMockReport(): ReportData {
  const agentRankings = PLAYER_IDS.map((pid) => ({
    agent_id: pid,
    win_rate: 0.3 + Math.random() * 0.5,
    games_played: 45 + rand(0, 5),
  })).sort((a, b) => b.win_rate - a.win_rate);

  return {
    total_games: 50,
    total_rounds: 342,
    avg_rounds_per_game: 6.84,
    good_win_rate: 0.52,
    wolf_win_rate: 0.48,
    agent_rankings: agentRankings,
    role_distribution: {
      werewolf: 17,
      seer: 8,
      witch: 8,
      villager: 17,
    },
    phase_durations: [1, 2, 3, 4, 5].map((phase) => ({
      phase,
      avg_rounds: 6 + Math.random() * 4,
      good_win_rate: 0.4 + phase * 0.04,
      wolf_win_rate: 0.6 - phase * 0.04,
    })),
  };
}

export function generateMockScheduleStatus(): ScheduleStatus {
  return {
    current_game: 25,
    completed: Array.from({ length: 25 }, (_, i) => i),
    status: "idle",
    started_at: new Date(Date.now() - 3600000).toISOString(),
    total_games: 50,
  };
}
