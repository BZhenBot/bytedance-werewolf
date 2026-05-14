"use client";

import { useDashboard } from "@/hooks/use-data";
import { useExperiment } from "@/contexts/experiment-context";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts";
import Link from "next/link";
import {
  Swords,
  Users,
  Trophy,
  RotateCcw,
  TrendingUp,
  Square,
} from "lucide-react";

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

const WIN_COLORS = { good: "#22c55e", wolf: "#ef4444" };

export default function DashboardPage() {
  const { data, isLoading } = useDashboard();
  const {
    status: expStatus,
    completedGames,
    totalGames: expTotalGames,
    startExperiment,
    stopExperiment,
  } = useExperiment();

  if (isLoading || !data) {
    return <DashboardSkeleton />;
  }

  const {
    total_games,
    total_agents,
    overall_good_win_rate,
    recent_games,
  } = data;

  const winData = [
    { name: "好人胜", value: data.recent_games.filter((g) => g.winner === "good").length },
    { name: "狼人胜", value: data.recent_games.filter((g) => g.winner === "wolf").length },
  ];

  const isRunning = expStatus === "running" || expStatus === "stopping";
  const progress = expTotalGames > 0
    ? (completedGames.length / expTotalGames) * 100
    : 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Dashboard</h2>
          <p className="text-muted-foreground">狼人杀多智能体记忆系统概览</p>
        </div>
        <div className="flex items-center gap-2">
          <Badge
            variant={
              expStatus === "running"
                ? "success"
                : expStatus === "error"
                ? "destructive"
                : expStatus === "completed" || expStatus === "stopped"
                ? "secondary"
                : "outline"
            }
          >
            {expStatus === "running"
              ? "运行中"
              : expStatus === "completed"
              ? "已完成"
              : expStatus === "stopped" || expStatus === "stopping"
              ? "已停止"
              : expStatus === "error"
              ? "错误"
              : "空闲"}
          </Badge>
          {isRunning ? (
            <Button
              variant="destructive"
              size="sm"
              onClick={stopExperiment}
            >
              <Square className="w-4 h-4 mr-1" />
              停止
            </Button>
          ) : (
            <Button
              size="sm"
              onClick={() => startExperiment({ total_games: 50, agent_type: "heuristic", cold_start_games: 0 })}
            >
              <RotateCcw className="w-4 h-4 mr-1" />
              启动50局
            </Button>
          )}
        </div>
      </div>

      {/* 概览卡片 */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              已完成对局
            </CardTitle>
            <Swords className="w-4 h-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{total_games}</div>
            <p className="text-xs text-muted-foreground mt-1">
              {completedGames.length} / {expTotalGames || 50}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Agent 总数
            </CardTitle>
            <Users className="w-4 h-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{total_agents}</div>
            <p className="text-xs text-muted-foreground mt-1">6 个固定玩家</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              好人胜率
            </CardTitle>
            <Trophy className="w-4 h-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {(overall_good_win_rate * 100).toFixed(1)}%
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              全局统计（PVE）
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              执行进度
            </CardTitle>
            <TrendingUp className="w-4 h-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{progress.toFixed(0)}%</div>
            <div className="w-full bg-secondary rounded-full h-2 mt-2">
              <div
                className="bg-primary h-2 rounded-full transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* 图表 */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">最近对局胜负分布</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie
                  data={winData}
                  cx="50%"
                  cy="50%"
                  innerRadius={50}
                  outerRadius={80}
                  paddingAngle={5}
                  dataKey="value"
                >
                  {winData.map((entry, idx) => (
                    <Cell
                      key={idx}
                      fill={entry.name === "好人胜" ? WIN_COLORS.good : WIN_COLORS.wolf}
                    />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">最近对局轮次</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={recent_games.slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis
                  dataKey="game_id"
                  tick={{ fontSize: 10 }}
                  tickFormatter={(v: string) => v.replace("game_", "")}
                />
                <YAxis allowDecimals={false} />
                <Tooltip
                  formatter={(value: number) => [`${value} 轮`, "回合数"]}
                  labelFormatter={(label: string) => `对局: ${label}`}
                />
                <Bar dataKey="rounds" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* 最近对局 */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-sm">最近对局</CardTitle>
          <Link href="/games" className="text-sm text-primary hover:underline">
            查看全部
          </Link>
        </CardHeader>
        <CardContent>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-muted-foreground">
                <th className="pb-2 font-medium">对局 ID</th>
                <th className="pb-2 font-medium">结果</th>
                <th className="pb-2 font-medium">轮次</th>
                <th className="pb-2 font-medium">角色分配</th>
                <th className="pb-2 font-medium">时间</th>
              </tr>
            </thead>
            <tbody>
              {recent_games.map((game) => (
                <tr key={game.game_id} className="border-b last:border-0 hover:bg-muted/30">
                  <td className="py-2">
                    <Link
                      href={`/games/${game.game_id}`}
                      className="text-primary hover:underline font-mono"
                    >
                      {game.game_id}
                    </Link>
                  </td>
                  <td className="py-2">
                    <Badge variant={game.winner === "good" ? "success" : "destructive"}>
                      {game.winner === "good" ? "好人胜" : "狼人胜"}
                    </Badge>
                  </td>
                  <td className="py-2">{game.rounds} 轮</td>
                  <td className="py-2">
                    <div className="flex gap-1 flex-wrap">
                      {Object.entries(game.roles).map(([pid, role]) => (
                        <span
                          key={pid}
                          className="text-xs px-1.5 py-0.5 rounded"
                          style={{
                            backgroundColor: ROLE_COLORS[role] + "20",
                            color: ROLE_COLORS[role],
                          }}
                          title={`${pid}: ${ROLE_LABELS[role]}`}
                        >
                          {ROLE_LABELS[role]}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="py-2 text-muted-foreground">
                    {new Date(game.created_at).toLocaleDateString("zh-CN")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-6">
      <div className="h-8 w-48 bg-muted rounded animate-pulse" />
      <div className="grid gap-4 md:grid-cols-4">
        {[...Array(4)].map((_, i) => (
          <Card key={i}>
            <CardContent className="p-6">
              <div className="h-16 bg-muted rounded animate-pulse" />
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
