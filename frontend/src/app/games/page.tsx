"use client";

import { useGames } from "@/hooks/use-data";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { useState } from "react";
import Link from "next/link";
import { Search } from "lucide-react";

const ROLE_LABELS: Record<string, string> = {
  werewolf: "狼人",
  seer: "预言家",
  witch: "女巫",
  villager: "村民",
};

export default function GamesPage() {
  const { data: games, isLoading } = useGames();
  const [search, setSearch] = useState("");

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-48 bg-muted rounded animate-pulse" />
        <div className="h-96 bg-muted rounded animate-pulse" />
      </div>
    );
  }

  const filtered = (games || []).filter((g) =>
    g.game_id.toLowerCase().includes(search.toLowerCase())
  );

  const goodWins = (games || []).filter((g) => g.winner === "good").length;
  const wolfWins = (games || []).filter((g) => g.winner === "wolf").length;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight">对局记录</h2>
        <p className="text-muted-foreground">全部 50 局游戏历史</p>
      </div>

      <div className="flex items-center gap-4">
        <div className="relative flex-1 max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            className="w-full rounded-md border border-input bg-background px-9 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            placeholder="搜索对局 ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Badge variant="success">好人胜 {goodWins}</Badge>
          <Badge variant="destructive">狼人胜 {wolfWins}</Badge>
          <span>共 {(games || []).length} 局</span>
        </div>
      </div>

      <Card>
        <CardContent className="p-0">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-muted-foreground">
                <th className="p-4 font-medium w-[140px]">对局 ID</th>
                <th className="p-4 font-medium">结果</th>
                <th className="p-4 font-medium">轮次</th>
                <th className="p-4 font-medium">角色分配</th>
                <th className="p-4 font-medium">时长</th>
                <th className="p-4 font-medium">时间</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((game) => (
                <tr
                  key={game.game_id}
                  className="border-b last:border-0 hover:bg-muted/30 transition-colors"
                >
                  <td className="p-4">
                    <Link
                      href={`/games/${game.game_id}`}
                      className="text-primary hover:underline font-mono text-xs"
                    >
                      {game.game_id}
                    </Link>
                  </td>
                  <td className="p-4">
                    <Badge variant={game.winner === "good" ? "success" : "destructive"}>
                      {game.winner === "good" ? "好人胜利" : "狼人胜利"}
                    </Badge>
                  </td>
                  <td className="p-4">{game.rounds} 轮</td>
                  <td className="p-4">
                    <div className="flex gap-1 flex-wrap">
                      {Object.entries(game.roles).map(([pid, role]) => (
                        <span
                          key={pid}
                          className="text-xs px-1.5 py-0.5 rounded bg-muted"
                          title={`${pid}: ${ROLE_LABELS[role]}`}
                        >
                          {ROLE_LABELS[role]}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="p-4 text-muted-foreground">{game.duration_seconds}s</td>
                  <td className="p-4 text-muted-foreground text-xs">
                    {new Date(game.created_at).toLocaleString("zh-CN")}
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-muted-foreground">
                    未找到匹配的对局
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
