export interface GameEventData {
  event_type: "speech" | "vote" | "vote_tally" | "player_eliminated" | "phase_change" |
    "wolf_kill" | "seer_check" | "witch_act" | "game_over";
  round: number;
  phase: string;
  data: Record<string, unknown>;
  visibility?: "public" | "private";
}

export type WsEvent =
  | { type: "game_event"; experiment_id: string; game_id: string; event_type: GameEventData["event_type"]; round: number; phase: string; data: Record<string, unknown>; visibility?: "public" | "private" }
  | BeliefUpdate
  | { type: "game_completed"; experiment_id: string; game_id: string; game_index: number; winner: string | null; rounds: number; cold_start: boolean; memory_enabled: boolean; error?: string }
  | { type: "experiment_complete"; experiment_id: string; completed: number; failed: number; aggregate: Record<string, unknown> }
  | { type: "experiment_error"; experiment_id: string; error: string };

export type BeliefUpdate = {
  type: "belief_update";
  game_id: string;
  agent_id: string;
  role: string;
  known_info: {
    role: string;
    faction: string;
    wolf_teammates: string[];
  };
  suspicion: Record<string, number>;
  trust: Record<string, number>;
  role_predictions: Record<string, string>;
  public_claims: Record<string, string>;
  checked_players: Record<string, string>;
  observed_votes: Array<{ voter: string; target: string; round: number }>;
  night_deaths: string[];
  round: number;
};

type WsCallback = (event: WsEvent) => void;

const RECONNECT_DELAY_MS = 3000;
const MAX_RECONNECT_DELAY_MS = 30000;

export class WsClient {
  private _ws: WebSocket | null = null;
  private _url: string;
  private _callbacks: Set<WsCallback> = new Set();
  private _reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private _reconnectDelay = RECONNECT_DELAY_MS;
  private _closed = false;

  constructor(url: string) {
    this._url = url;
  }

  connect(): void {
    if (this._closed) return;
    if (this._ws) {
      const state = this._ws.readyState;
      if (state === WebSocket.OPEN || state === WebSocket.CONNECTING) return;
    }

    this._ws = new WebSocket(this._url);

    this._ws.onopen = () => {
      this._reconnectDelay = RECONNECT_DELAY_MS;
    };

    this._ws.onmessage = (ev: MessageEvent) => {
      try {
        const data = JSON.parse(ev.data) as WsEvent;
        this._callbacks.forEach((cb) => cb(data));
      } catch {
        // 非 JSON 消息忽略
      }
    };

    this._ws.onclose = () => {
      if (!this._closed) {
        this._scheduleReconnect();
      }
    };

    this._ws.onerror = () => {
      // 浏览器会在握手失败后自动触发 onclose，由 onclose 统一处理重连
    };
  }

  onEvent(cb: WsCallback): () => void {
    this._callbacks.add(cb);
    return () => this._callbacks.delete(cb);
  }

  close(): void {
    this._closed = true;
    if (this._reconnectTimer) {
      clearTimeout(this._reconnectTimer);
      this._reconnectTimer = null;
    }
    if (this._ws) {
      const ws = this._ws;
      this._ws = null;
      // 只在连接已建立时才关闭，避免 CONNECTING 状态下的浏览器警告
      if (ws.readyState === WebSocket.OPEN) {
        ws.onclose = null;  // 防止触发重连
        ws.close();
      }
    }
  }

  private _scheduleReconnect(): void {
    if (this._closed) return;
    this._reconnectTimer = setTimeout(() => {
      this._reconnectDelay = Math.min(this._reconnectDelay * 1.5, MAX_RECONNECT_DELAY_MS);
      this.connect();
    }, this._reconnectDelay);
  }
}

export function createWsClient(experimentId: string): WsClient {
  const wsBase = process.env.NEXT_PUBLIC_WS_BASE || "ws://localhost:8000";
  return new WsClient(`${wsBase}/ws/experiments/${experimentId}`);
}
