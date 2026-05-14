"use client";

import { useEffect, useRef, useCallback } from "react";
import { WsClient, WsEvent, GameEventData, BeliefUpdate, createWsClient } from "@/lib/ws-client";

interface UseWebSocketOptions {
  experimentId: string | null;
  onGameEvent?: (gameId: string, event: GameEventData) => void;
  onGameCompleted?: (event: WsEvent & { type: "game_completed" }) => void;
  onExperimentComplete?: (event: WsEvent & { type: "experiment_complete" }) => void;
  onBeliefUpdate?: (event: BeliefUpdate) => void;
  onError?: (event: WsEvent & { type: "experiment_error" }) => void;
}

export function useWebSocket({
  experimentId,
  onGameEvent,
  onGameCompleted,
  onExperimentComplete,
  onBeliefUpdate,
  onError,
}: UseWebSocketOptions) {
  const clientRef = useRef<WsClient | null>(null);
  const connectedRef = useRef(false);
  const callbacksRef = useRef({ onGameEvent, onGameCompleted, onExperimentComplete, onBeliefUpdate, onError });
  callbacksRef.current = { onGameEvent, onGameCompleted, onExperimentComplete, onBeliefUpdate, onError };

  useEffect(() => {
    if (!experimentId) return;

    // 避免严格模式下重复创建
    if (clientRef.current) {
      clientRef.current.close();
      clientRef.current = null;
    }

    const client = createWsClient(experimentId);
    clientRef.current = client;

    client.onEvent((event) => {
      const cb = callbacksRef.current;
      if (event.type === "game_event") {
        connectedRef.current = true;
        cb.onGameEvent?.(event.game_id, {
          event_type: event.event_type,
          round: event.round,
          phase: event.phase,
          data: event.data,
          visibility: event.visibility,
        });
      } else if (event.type === "game_completed") {
        connectedRef.current = true;
        cb.onGameCompleted?.(event as WsEvent & { type: "game_completed" });
      } else if (event.type === "experiment_complete") {
        cb.onExperimentComplete?.(event as WsEvent & { type: "experiment_complete" });
      } else if (event.type === "experiment_error") {
        cb.onError?.(event as WsEvent & { type: "experiment_error" });
      } else if (event.type === "belief_update") {
        cb.onBeliefUpdate?.(event as BeliefUpdate);
      }
    });

    client.connect();

    return () => {
      if (clientRef.current === client) {
        client.close();
        clientRef.current = null;
        connectedRef.current = false;
      }
    };
  }, [experimentId]);

  const disconnect = useCallback(() => {
    clientRef.current?.close();
    clientRef.current = null;
    connectedRef.current = false;
  }, []);

  return { connected: connectedRef.current, disconnect };
}
