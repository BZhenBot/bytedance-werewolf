"use client";

import { useState, useRef, useEffect } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  FlaskConical, Play, Square, Radio, ChevronDown, ChevronRight,
  MessageCircle, Target, Skull, Eye, FlaskConical as Potion, RefreshCw, Lock,
} from "lucide-react";
import { useExperiment } from "@/contexts/experiment-context";
import type { GameEventData, BeliefUpdate } from "@/lib/ws-client";

const ROLE_NAMES: Record<string, string> = {
  werewolf: "狼人", seer: "预言家", witch: "女巫", villager: "村民",
};
const PHASE_NAMES: Record<string, string> = {
  night_wolf: "狼人夜", night_seer: "预言家夜", night_witch: "女巫夜",
  day_speech: "白天发言", day_vote: "投票放逐",
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export default function ExperimentsPage() {
  const [config, setConfig] = useState({ total_games: 10, agent_type: "llm", cold_start_games: 0 });
  const scrollRef = useRef<HTMLDivElement>(null);
  const [expandedGame, setExpandedGame] = useState<string | null>(null);
  const [gameDetail, setGameDetail] = useState<Record<string, unknown> | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const {
    experimentId, status, currentGame, totalGames,
    completedGames, events, beliefs, errorMsg,
    startExperiment, stopExperiment,
  } = useExperiment();

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [events]);

  const handleStart = async () => {
    try {
      await startExperiment(config);
    } catch (e: unknown) {
      // error is set in context
    }
  };

  // 查看回放
  const handleViewGame = async (gameId: string) => {
    if (expandedGame === gameId) { setExpandedGame(null); return; }
    setExpandedGame(gameId);
    setLoadingDetail(true);
    try {
      const res = await fetch(`${API_BASE}/api/games/${gameId}`);
      const data = await res.json();
      setGameDetail(data);
    } catch { setGameDetail(null); }
    setLoadingDetail(false);
  };

  const progressPct = totalGames > 0 ? (completedGames.length / totalGames) * 100 : 0;
  const goodWins = completedGames.filter((g) => g.winner === "good").length;
  const wolfWins = completedGames.filter((g) => g.winner === "wolf").length;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <FlaskConical className="w-6 h-6" /> 实验运行
        </h2>
        <p className="text-muted-foreground">配置参数，启动实验，实时观察对局</p>
      </div>

      {/* 参数配置 + 启动 */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex flex-wrap items-end gap-4">
            <div>
              <label className="text-sm font-medium">Agent 类型</label>
              <select
                className="w-36 mt-1 rounded-md border px-3 py-2 text-sm"
                value={config.agent_type}
                onChange={(e) => setConfig({ ...config, agent_type: e.target.value })}
                disabled={status === "running"}
              >
                <option value="heuristic">Heuristic</option>
                <option value="llm_mock">LLM Mock</option>
                <option value="llm">LLM 真实</option>
              </select>
            </div>
            <div>
              <label className="text-sm font-medium">总局数</label>
              <input
                type="number" min={1} max={100}
                className="w-24 mt-1 rounded-md border px-3 py-2 text-sm"
                value={config.total_games}
                onChange={(e) => setConfig({ ...config, total_games: parseInt(e.target.value) || 10 })}
                disabled={status === "running"}
              />
            </div>
            <div>
              <label className="text-sm font-medium">Cold Start</label>
              <input
                type="number" min={0} max={50}
                className="w-24 mt-1 rounded-md border px-3 py-2 text-sm"
                value={config.cold_start_games}
                onChange={(e) => setConfig({ ...config, cold_start_games: parseInt(e.target.value) || 0 })}
                disabled={status === "running"}
              />
            </div>
            {status === "running" ? (
              <Button variant="destructive" size="sm" onClick={stopExperiment}>
                <Square className="w-4 h-4 mr-1" /> 停止
              </Button>
            ) : (
              <Button size="sm" onClick={handleStart}>
                <Play className="w-4 h-4 mr-1" /> 启动实验
              </Button>
            )}
            {experimentId && (
              <span className="text-xs text-muted-foreground font-mono">{experimentId}</span>
            )}
          </div>
        </CardContent>
      </Card>

      {/* 进度条 + 统计 */}
      {status !== "idle" && (
        <Card>
          <CardContent className="pt-6">
            <div className="space-y-3">
              <div className="flex justify-between items-center">
                <div className="flex gap-6 text-sm">
                  <span>进度: <strong>{completedGames.length}/{totalGames}</strong></span>
                  <span className="text-green-600">好人胜: {goodWins}</span>
                  <span className="text-red-600">狼人胜: {wolfWins}</span>
                  <span className="text-muted-foreground">平局: {completedGames.length - goodWins - wolfWins}</span>
                </div>
                <Badge variant={status === "running" ? "success" : status === "completed" || status === "stopped" ? "secondary" : "destructive"}>
                  {status === "running" ? "运行中" : status === "completed" ? "已完成" : status === "stopped" ? "已停止" : "错误"}
                </Badge>
              </div>
              <div className="w-full bg-secondary rounded-full h-3">
                <div className="bg-primary h-3 rounded-full transition-all" style={{ width: `${progressPct}%` }} />
              </div>
              {errorMsg && <p className="text-sm text-red-500">{errorMsg}</p>}
            </div>
          </CardContent>
        </Card>
      )}

      {/* 双栏：直播 + 对局列表 */}
      {status !== "idle" && (
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
          {/* 左侧：实时直播 */}
          <Card className="lg:col-span-3">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <Radio className="w-4 h-4 text-blue-500 animate-pulse" />
                实时直播 {currentGame && `— ${currentGame}`}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <BeliefPanel beliefs={beliefs} />
              <div ref={scrollRef} className="h-[500px] overflow-y-auto space-y-1.5 pr-1">
                {events.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center pt-20">等待事件...</p>
                ) : (
                  events.map((item) => <EventCard key={item.id} ev={item.event} />)
                )}
              </div>
            </CardContent>
          </Card>

          {/* 右侧：已完成对局 */}
          <Card className="lg:col-span-2">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">已完成对局 ({completedGames.length})</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-[500px] overflow-y-auto space-y-1">
                {completedGames.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center pt-20">等待第一局完成...</p>
                ) : (
                  [...completedGames].reverse().map((g) => (
                    <div key={g.gameId} className="border rounded">
                      <button
                        className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-muted/50 text-left"
                        onClick={() => handleViewGame(g.gameId)}
                      >
                        {expandedGame === g.gameId
                          ? <ChevronDown className="w-3.5 h-3.5" />
                          : <ChevronRight className="w-3.5 h-3.5" />}
                        <span className="font-mono text-xs text-muted-foreground">#{g.index}</span>
                        <Badge variant={g.winner === "good" ? "default" : "destructive"} className="text-xs">
                          {g.winner === "good" ? "好人胜" : g.winner === "wolf" ? "狼人胜" : "?"}
                        </Badge>
                        <span className="text-xs text-muted-foreground ml-auto">{g.rounds}轮</span>
                      </button>
                      {expandedGame === g.gameId && (
                        <div className="border-t p-3">
                          {loadingDetail ? (
                            <div className="flex items-center gap-2 text-sm text-muted-foreground">
                              <RefreshCw className="w-3 h-3 animate-spin" /> 加载中...
                            </div>
                          ) : gameDetail ? (
                            <GameReplay detail={gameDetail as Record<string, unknown>} />
                          ) : (
                            <p className="text-sm text-muted-foreground">加载失败</p>
                          )}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

// ─── 子组件：信念面板 ──────────────────────────────

function BeliefPanel({ beliefs }: { beliefs: Map<string, BeliefUpdate> }) {
  if (beliefs.size === 0) return null;
  const entries = Array.from(beliefs.values());

  return (
    <div className="border rounded p-3 mb-2 bg-muted/30">
      <h4 className="text-xs font-semibold text-muted-foreground mb-2">Agent 信念状态</h4>
      <div className="space-y-2">
        {entries.map((b) => {
          const ki = b.known_info;
          const suspects = Object.entries(b.role_predictions || {})
            .filter(([, pred]) => pred === "werewolf" || pred === "suspicious")
            .sort(([, a], [, b]) => (a === "werewolf" ? -1 : 1) - (b === "werewolf" ? -1 : 1));
          const trusted = Object.entries(b.role_predictions || {})
            .filter(([, pred]) => pred === "good");
          const claims = Object.entries(b.public_claims || {});

          return (
            <div key={b.agent_id} className="border-t pt-1.5 first:border-t-0 first:pt-0">
              <div className="flex items-center gap-1.5 mb-1">
                <Badge variant="outline" className="text-[10px] px-1 py-0 h-4 font-normal">
                  {ROLE_NAMES[b.role] || b.role}
                </Badge>
                <span className="font-mono font-semibold text-xs">{b.agent_id}</span>
              </div>

              <div className="text-[10px] text-muted-foreground ml-1">
                已知：
                {ki?.wolf_teammates?.length > 0 && (
                  <span>队友 {ki.wolf_teammates.join(", ")}</span>
                )}
                {Object.keys(b.checked_players || {}).length > 0 && (
                  <span>{ki?.wolf_teammates?.length ? " | " : ""}查验 {Object.entries(b.checked_players).map(([pid, fac]) =>
                    `${pid}=${fac === "wolf" ? "狼人" : "好人"}`
                  ).join(", ")}</span>
                )}
                {(!ki?.wolf_teammates?.length && !Object.keys(b.checked_players || {}).length) && (
                  <span>无特殊信息</span>
                )}
              </div>

              {suspects.length > 0 && (
                <div className="text-[10px] ml-1 mt-0.5">
                  <span className="text-red-600 font-medium">认为狼人：</span>
                  {suspects.map(([pid, pred]) => (
                    <Badge key={pid} variant={pred === "werewolf" ? "destructive" : "outline"}
                      className="text-[10px] px-1 py-0 h-4 ml-0.5">
                      {pid}({((b.suspicion?.[pid] ?? 0) * 100).toFixed(0)}%)
                      {b.checked_players?.[pid] && " ✓确认"}
                    </Badge>
                  ))}
                </div>
              )}
              {trusted.length > 0 && (
                <div className="text-[10px] ml-1 mt-0.5">
                  <span className="text-green-600 font-medium">信任好人：</span>
                  {trusted.map(([pid]) => (
                    <Badge key={pid} variant="outline"
                      className="text-[10px] px-1 py-0 h-4 ml-0.5 text-green-600 border-green-300">
                      {pid}({((b.trust?.[pid] ?? 0) * 100).toFixed(0)}%)
                      {b.checked_players?.[pid] && " ✓确认"}
                    </Badge>
                  ))}
                </div>
              )}

              {claims.length > 0 && (
                <div className="text-[10px] ml-1 mt-0.5 text-muted-foreground">
                  听到声称：{claims.map(([pid, role]) =>
                    `${pid}自称${ROLE_NAMES[role] || role}`
                  ).join(" | ")}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ─── 子组件：事件卡片 ──────────────────────────────

function EventCard({ ev }: { ev: GameEventData }) {
  const d = ev.data as Record<string, unknown>;
  const isSpeech = ev.event_type === "speech";
  const isPrivate = ev.visibility === "private";
  const roleName: string | null = d.role ? (ROLE_NAMES[d.role as string] || (d.role as string)) : null;

  return (
    <div className={`flex items-start gap-2 px-2 py-1.5 rounded text-xs ${
      isSpeech ? "bg-blue-50 dark:bg-blue-950 border border-blue-200 dark:border-blue-800" : ""
    } ${
      isPrivate ? "bg-slate-100 dark:bg-slate-900/50 border border-dashed border-slate-300 dark:border-slate-700" : ""
    }`}>
      {/* 阶段标签 */}
      <span className="font-mono text-muted-foreground shrink-0 w-12 text-right">
        R{ev.round}
      </span>

      {/* 图标 */}
      {isPrivate && <Lock className="w-3 h-3 mt-0.5 text-slate-400 shrink-0" />}
      {ev.event_type === "speech" && <MessageCircle className="w-3 h-3 mt-0.5 text-blue-500 shrink-0" />}
      {ev.event_type === "vote" && <Target className="w-3 h-3 mt-0.5 text-amber-500 shrink-0" />}
      {ev.event_type === "player_eliminated" && <Skull className="w-3 h-3 mt-0.5 text-red-500 shrink-0" />}
      {ev.event_type === "wolf_kill" && <Skull className="w-3 h-3 mt-0.5 text-purple-500 shrink-0" />}
      {ev.event_type === "seer_check" && <Eye className="w-3 h-3 mt-0.5 text-cyan-500 shrink-0" />}
      {ev.event_type === "witch_act" && <Potion className="w-3 h-3 mt-0.5 text-green-500 shrink-0" />}

      {/* 内容 */}
      {isSpeech ? (
        <div className="flex-1">
          <div className="flex items-center gap-1.5">
            {roleName && (
              <Badge variant="outline" className="text-[10px] px-1 py-0 h-4 font-normal">
                {roleName}
              </Badge>
            )}
            <span className="font-semibold text-blue-700 dark:text-blue-300">{d.player_id as string}</span>
            <span className="text-muted-foreground">发言:</span>
          </div>
          <p className="mt-0.5 text-blue-900 dark:text-blue-100 leading-relaxed">{d.content as string}</p>
        </div>
      ) : (
        <span>{describeEvent(ev)}</span>
      )}
    </div>
  );
}

function describeEvent(ev: GameEventData): string {
  const d = ev.data as Record<string, unknown>;
  const roleLabel = d.role ? (ROLE_NAMES[d.role as string] || d.role) : "";
  switch (ev.event_type) {
    case "speech": return `[${roleLabel || "?"}] ${d.player_id}: "${String(d.content || "").slice(0, 50)}..."`;
    case "vote": return `[${roleLabel || "?"}] ${d.voter_id} 投票 → ${d.target}`;
    case "vote_tally": return `投票统计: ${JSON.stringify(d.tally)}`;
    case "player_eliminated": return `${d.player_id}（${ROLE_NAMES[d.role as string || ""] || d.role}）被${d.reason === "voted_out" ? "放逐" : d.reason === "killed" ? "击杀" : d.reason === "poisoned" ? "毒杀" : "淘汰"}`;
    case "wolf_kill": return `🐺[${roleLabel || "?"}] ${d.wolf_id} 击杀 → ${d.target}`;
    case "seer_check": return `🔮预言家 查验 ${d.target} → ${d.faction === "wolf" ? "狼人" : "好人"}`;
    case "witch_act": return `🧪女巫: 解药${d.antidote === true || d.antidote === "true" ? `✓ ${d.saved || ""}` : "✗"} 毒药${d.poison_target && d.poison_target !== "none" && d.poison_target !== "None" ? "→ " + d.poison_target : "✗"}`;
    case "phase_change": return `进入阶段: ${PHASE_NAMES[d.phase as string] || d.phase}`;
    case "game_over": return `游戏结束 — 胜者: ${d.winner === "good" ? "好人阵营" : d.winner === "wolf" ? "狼人阵营" : d.winner}`;
    default: return `${ev.event_type}: ${JSON.stringify(d)}`;
  }
}

// ─── 子组件：对局回放 ──────────────────────────────

function GameReplay({ detail }: { detail: Record<string, unknown> }) {
  const events = (detail.events || []) as Array<{ event_type: string; round: number; phase: string; data: Record<string, unknown> }>;
  const players = (detail.players || {}) as Record<string, { role: string; alive: boolean }>;
  const winner = detail.winner as string;
  const grouped = new Map<number, typeof events>();

  for (const e of events) {
    const r = e.round || 0;
    if (!grouped.has(r)) grouped.set(r, []);
    grouped.get(r)!.push(e);
  }

  return (
    <div className="space-y-2 text-xs">
      <div className="flex flex-wrap gap-1 mb-2">
        {Object.entries(players).map(([id, p]) => (
          <Badge key={id} variant="outline" className="text-xs">
            {id} ({ROLE_NAMES[p.role] || p.role})
          </Badge>
        ))}
      </div>
      <p className="text-muted-foreground mb-1">胜者: {winner === "good" ? "好人阵营" : winner === "wolf" ? "狼人阵营" : winner || "?"}</p>
      {Array.from(grouped.entries()).map(([round, evts]) => (
        <div key={round}>
          <div className="font-semibold text-muted-foreground border-b pb-0.5 mb-1">第 {round} 轮</div>
          {evts.slice(0, 15).map((e, i) => {
            if (e.event_type === "speech") {
              const c = (e.data as Record<string, string>).content || "";
              return (
                <div key={i} className="pl-3 py-0.5 text-blue-800 dark:text-blue-200">
                  <span className="font-medium">{(e.data as Record<string, string>).player_id}:</span> {c.slice(0, 60)}{c.length > 60 ? "..." : ""}
                </div>
              );
            }
            return <div key={i} className="pl-3 py-0.5 text-muted-foreground">{describeEventSimple(e)}</div>;
          })}
          {evts.length > 15 && <div className="pl-3 text-muted-foreground">...还有 {evts.length - 15} 条事件</div>}
        </div>
      ))}
    </div>
  );
}

function describeEventSimple(e: { event_type: string; data: Record<string, unknown> }): string {
  const d = e.data as Record<string, string>;
  switch (e.event_type) {
    case "vote": return `${d.voter_id} → ${d.target}`;
    case "player_eliminated": return `${d.player_id} 淘汰 (${d.reason})`;
    case "wolf_kill": return `狼人击杀 ${d.target}`;
    case "seer_check": return `查验 ${d.target}`;
    case "witch_act": return `女巫 解药${d.antidote} 毒药${d.poison_target}`;
    default: return e.event_type;
  }
}
