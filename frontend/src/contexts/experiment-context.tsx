"use client";

import {
  createContext,
  useContext,
  useState,
  useCallback,
  useRef,
  useEffect,
  type ReactNode,
} from "react";
import { useWebSocket } from "@/hooks/use-websocket";
import { fetchRunningExperiment } from "@/lib/api-client";
import type { GameEventData, BeliefUpdate } from "@/lib/ws-client";
import type { ExperimentStatus, GameProgress } from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

interface ExperimentContextValue {
  experimentId: string | null;
  status: ExperimentStatus;
  currentGame: string;
  totalGames: number;
  completedGames: GameProgress[];
  events: { id: number; gameId: string; event: GameEventData }[];
  beliefs: Map<string, BeliefUpdate>;
  errorMsg: string;
  wsConnected: boolean;

  startExperiment: (config: { total_games: number; agent_type: string; cold_start_games: number }) => Promise<void>;
  stopExperiment: () => Promise<void>;
}

const ExperimentContext = createContext<ExperimentContextValue | null>(null);

export function ExperimentProvider({ children }: { children: ReactNode }) {
  const [experimentId, setExperimentId] = useState<string | null>(null);
  const [status, setStatus] = useState<ExperimentStatus>("idle");
  const [currentGame, setCurrentGame] = useState("");
  const [totalGames, setTotalGames] = useState(0);
  const [completedGames, setCompletedGames] = useState<GameProgress[]>([]);
  const [events, setEvents] = useState<{ id: number; gameId: string; event: GameEventData }[]>([]);
  const [beliefs, setBeliefs] = useState<Map<string, BeliefUpdate>>(new Map());
  const [errorMsg, setErrorMsg] = useState("");
  const eventIdRef = useRef(0);

  // 恢复运行中的实验
  useEffect(() => {
    fetchRunningExperiment().then((info) => {
      if (info.experiment_id && info.status === "running") {
        setExperimentId(info.experiment_id);
        setStatus("running");
        setTotalGames(info.total);
      }
    }).catch(() => {});
  }, []);

  const handleGameEvent = useCallback((gameId: string, ev: GameEventData) => {
    setCurrentGame(gameId);
    setEvents((prev) => {
      const next = [...prev, { id: ++eventIdRef.current, gameId, event: ev }];
      return next.slice(-300);
    });
  }, []);

  const handleGameCompleted = useCallback((ev: { game_id: string; game_index: number; winner: string | null; rounds: number }) => {
    setCompletedGames((prev) => {
      if (prev.some(g => g.gameId === ev.game_id)) return prev;
      return [...prev, {
        gameId: ev.game_id,
        index: ev.game_index,
        winner: ev.winner,
        rounds: ev.rounds,
        roles: {},
      }];
    });
  }, []);

  const handleBeliefUpdate = useCallback((ev: BeliefUpdate) => {
    setBeliefs((prev) => {
      const next = new Map(prev);
      next.set(ev.agent_id, ev);
      return next;
    });
  }, []);

  const handleExperimentComplete = useCallback(() => {
    setStatus("completed");
  }, []);

  const handleExperimentStopped = useCallback(() => {
    setStatus("stopped");
  }, []);

  const handleExperimentError = useCallback((ev: { error: string }) => {
    setStatus("error");
    setErrorMsg(ev.error);
  }, []);

  const { connected: wsConnected } = useWebSocket({
    experimentId,
    onGameEvent: handleGameEvent,
    onGameCompleted: handleGameCompleted,
    onBeliefUpdate: handleBeliefUpdate,
    onExperimentComplete: handleExperimentComplete,
    onError: handleExperimentError,
  });

  // WebSocket 收到 experiment_stopped 事件
  useEffect(() => {
    if (!experimentId) return;
    const interval = setInterval(() => {
      fetchRunningExperiment().then((info) => {
        if (info.status === "stopped" || info.status === "completed" || info.status === "idle") {
          if (status === "running") {
            setStatus(info.status === "stopped" ? "stopped" : "completed");
          }
        }
      }).catch(() => {});
    }, 3000);
    return () => clearInterval(interval);
  }, [experimentId, status]);

  const startExperiment = useCallback(async (config: { total_games: number; agent_type: string; cold_start_games: number }) => {
    setStatus("running");
    setCompletedGames([]);
    setEvents([]);
    setBeliefs(new Map());
    setCurrentGame("");
    setErrorMsg("");
    setTotalGames(config.total_games);
    eventIdRef.current = 0;

    const res = await fetch(`${API_BASE}/api/experiments/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(config),
    });
    if (!res.ok) throw new Error("Failed to start experiment");
    const data = await res.json();
    setExperimentId(data.experiment_id);
  }, []);

  const stopExperiment = useCallback(async () => {
    await fetch(`${API_BASE}/api/experiments/stop`, { method: "POST" });
    setStatus("stopped");
  }, []);

  const value: ExperimentContextValue = {
    experimentId, status, currentGame, totalGames,
    completedGames, events, beliefs, errorMsg, wsConnected,
    startExperiment, stopExperiment,
  };

  return (
    <ExperimentContext.Provider value={value}>
      {children}
    </ExperimentContext.Provider>
  );
}

export function useExperiment() {
  const ctx = useContext(ExperimentContext);
  if (!ctx) throw new Error("useExperiment must be used within ExperimentProvider");
  return ctx;
}
