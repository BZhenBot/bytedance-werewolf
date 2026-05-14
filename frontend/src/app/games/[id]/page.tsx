"use client";

import { useGame } from "@/hooks/use-data";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Skull, Moon, Sun, Vote, MessageCircle } from "lucide-react";

const ROLE_COLORS: Record<string, string> = {
  werewolf: "#ef4444",
  seer: "#8b5cf6",
  witch: "#06b6d4",
  villager: "#22c55e",
};

const ROLE_LABELS: Record<string, string> = {
  werewolf: "狼人",
  seer: "预言家",
  witch: "女巫",
  villager: "村民",
};

const EVENT_ICONS: Record<string, React.ReactNode> = {
  night_start: <Moon className="w-4 h-4" />,
  night_deaths: <Skull className="w-4 h-4" />,
  day_start: <Sun className="w-4 h-4" />,
  vote_submitted: <Vote className="w-4 h-4" />,
  vote_tally: <Vote className="w-4 h-4" />,
  speech_done: <MessageCircle className="w-4 h-4" />,
  wolf_kill_choice: <Skull className="w-4 h-4 text-red-500" />,
  player_eliminated: <Skull className="w-4 h-4" />,
  game_over: <Skull className="w-4 h-4" />,
};

function getEventLabel(eventType: string): string {
  const labels: Record<string, string> = {
    night_start: "夜晚开始",
    night_deaths: "夜晚死亡",
    day_start: "白天开始",
    vote_submitted: "投票提交",
    vote_tally: "计票结果",
    speech_done: "发言结束",
    wolf_kill_choice: "狼人选刀",
    seer_check_result: "预言家查验",
    witch_antidote_used: "女巫使用解药",
    witch_poison_used: "女巫使用毒药",
    player_eliminated: "玩家出局",
    game_over: "游戏结束",
    roles_assigned: "角色分配",
    peace_day: "平安日",
  };
  return labels[eventType] || eventType;
}

export default function GameDetailPage() {
  const params = useParams();
  const gameId = params.id as string;
  const { data: game, isLoading } = useGame(gameId);

  if (isLoading || !game) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-48 bg-muted rounded animate-pulse" />
        <div className="h-96 bg-muted rounded animate-pulse" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link
          href="/games"
          className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          返回
        </Link>
        <div>
          <h2 className="text-2xl font-bold tracking-tight font-mono">{game.game_id}</h2>
          <p className="text-muted-foreground">
            {game.round} 轮 ·{" "}
            {game.winner && (
              <Badge variant={game.winner === "good" ? "success" : "destructive"}>
                {game.winner === "good" ? "好人胜利" : "狼人胜利"}
              </Badge>
            )}
          </p>
        </div>
      </div>

      {/* 玩家状态 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">玩家状态</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-6 gap-3">
            {Object.entries(game.players).map(([pid, player]) => (
              <div
                key={pid}
                className={`p-3 rounded-lg border text-center ${
                  player.alive ? "bg-card" : "bg-muted/50 opacity-50"
                }`}
              >
                <div
                  className="w-3 h-3 rounded-full mx-auto mb-1"
                  style={{ backgroundColor: ROLE_COLORS[player.role] }}
                />
                <div className="text-xs font-medium">{pid}</div>
                <div className="text-xs text-muted-foreground">
                  {ROLE_LABELS[player.role]}
                </div>
                <Badge
                  variant={player.alive ? "success" : "secondary"}
                  className="mt-1 text-[10px]"
                >
                  {player.alive ? "存活" : "出局"}
                </Badge>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* 投票历史 */}
      {game.vote_history.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">投票记录</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="p-3 font-medium">轮次</th>
                  <th className="p-3 font-medium">投票分布</th>
                  <th className="p-3 font-medium">结果</th>
                </tr>
              </thead>
              <tbody>
                {game.vote_history.map((vh, idx) => {
                  const topCandidate = Object.entries(vh.tally).sort(
                    (a, b) => b[1] - a[1]
                  )[0];
                  return (
                    <tr key={idx} className="border-b last:border-0 hover:bg-muted/30">
                      <td className="p-3 font-mono">Round {vh.round}</td>
                      <td className="p-3">
                        <div className="flex gap-1 flex-wrap">
                          {Object.entries(vh.tally).map(([pid, count]) => (
                            <span
                              key={pid}
                              className="text-xs px-1.5 py-0.5 rounded bg-muted"
                            >
                              {pid}: {count}票
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="p-3">
                        {vh.tie ? (
                          <Badge variant="warning">平票</Badge>
                        ) : (
                          <span className="text-xs">
                            {topCandidate?.[0]} 出局 ({topCandidate?.[1]}票)
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* 事件时间线 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">事件时间线</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-1 max-h-96 overflow-y-auto">
            {game.events.map((event, idx) => (
              <div
                key={idx}
                className="flex items-start gap-3 p-2 rounded hover:bg-muted/30 text-sm"
              >
                <div className="flex items-center gap-2 text-muted-foreground min-w-[48px]">
                  <span className="font-mono text-xs">R{event.round}</span>
                </div>
                <div className="text-muted-foreground mt-0.5">
                  {EVENT_ICONS[event.event_type] || (
                    <div className="w-4 h-4 rounded-full border" />
                  )}
                </div>
                <div className="flex-1">
                  <span className="font-medium">{getEventLabel(event.event_type)}</span>
                  {event.data && Object.keys(event.data).length > 0 && (
                    <span className="text-muted-foreground ml-2 text-xs">
                      {JSON.stringify(event.data, null, 0).substring(0, 80)}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
