"use client";

import { useQuery } from "@tanstack/react-query";
import * as api from "@/lib/api-client";
import {
  generateMockGames,
  generateMockGameDetail,
  generateMockAgents,
  generateMockAgentProfile,
  generateMockMemories,
  generateMockReport,
} from "@/lib/mock-data";
import type {
  GameSummary,
  GameDetail,
  AgentSummary,
  AgentProfile,
  MemoryEntry,
  ReportData,
} from "@/lib/types";

// 使用环境变量控制是否使用 mock 数据（默认使用真实 API）
const USE_MOCK = process.env.NEXT_PUBLIC_USE_MOCK === "true";

// ─── Dashboard ────────────────────────────────────────────

export function useDashboard(wsConnected = false) {
  return useQuery({
    queryKey: ["dashboard"],
    queryFn: async () => {
      if (USE_MOCK) {
        const games = generateMockGames();
        return {
          total_games: games.length,
          total_agents: 6,
          overall_good_win_rate: games.filter((g) => g.winner === "good").length / games.length,
          schedule_status: { status: "idle", completed: [], total_games: 50, current_game: 0, started_at: null },
          recent_games: games.slice(-5).reverse(),
        };
      }
      return api.fetchDashboardStats();
    },
    refetchInterval: wsConnected ? false : 5000,
  });
}

// ─── Games ────────────────────────────────────────────────

export function useGames() {
  return useQuery({
    queryKey: ["games"],
    queryFn: () => (USE_MOCK ? generateMockGames() : api.fetchGames()),
  });
}

export function useGame(gameId: string) {
  return useQuery({
    queryKey: ["game", gameId],
    queryFn: () => (USE_MOCK ? generateMockGameDetail(gameId) : api.fetchGame(gameId)),
    enabled: !!gameId,
  });
}

// ─── Agents ───────────────────────────────────────────────

export function useAgents() {
  return useQuery({
    queryKey: ["agents"],
    queryFn: () => (USE_MOCK ? generateMockAgents() : api.fetchAgents()),
  });
}

export function useAgentProfile(agentId: string) {
  return useQuery({
    queryKey: ["agent", agentId],
    queryFn: () => (USE_MOCK ? generateMockAgentProfile(agentId) : api.fetchAgentProfile(agentId)),
    enabled: !!agentId,
  });
}

// ─── Memory ───────────────────────────────────────────────

export function useMemories(agentId?: string) {
  return useQuery({
    queryKey: ["memories", agentId],
    queryFn: () => (USE_MOCK ? generateMockMemories(agentId) : api.fetchMemories(agentId)),
  });
}

// ─── Reports ──────────────────────────────────────────────

export function useReport() {
  return useQuery({
    queryKey: ["report"],
    queryFn: () => (USE_MOCK ? generateMockReport() : api.fetchReport()),
  });
}
