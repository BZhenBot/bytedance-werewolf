"use client";

import { useReport } from "@/hooks/use-data";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts";
import {
  BarChart3,
  Trophy,
  Swords,
  TrendingUp,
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

const PIE_COLORS = ["#3b82f6", "#ef4444"];

export default function ReportsPage() {
  const { data: report, isLoading } = useReport();

  if (isLoading || !report) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-48 bg-muted rounded animate-pulse" />
        <div className="h-96 bg-muted rounded animate-pulse" />
      </div>
    );
  }

  const winDistData = [
    { name: "好人胜", value: report.good_win_rate * report.total_games },
    { name: "狼人胜", value: report.wolf_win_rate * report.total_games },
  ];

  const phaseData = report.phase_durations.map((p) => ({
    phase: `第${(p.phase - 1) * 10 + 1}-${p.phase * 10}局`,
    goodWinRate: (p.good_win_rate * 100).toFixed(1),
    wolfWinRate: (p.wolf_win_rate * 100).toFixed(1),
    avgRounds: p.avg_rounds.toFixed(1),
  }));

  const roleDistData = Object.entries(report.role_distribution).map(([role, count]) => ({
    name: ROLE_LABELS[role] || role,
    value: count,
    color: ROLE_COLORS[role] || "#888",
  }));

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <BarChart3 className="w-6 h-6" />
          分析报告
        </h2>
        <p className="text-muted-foreground">50 局数据综合分析</p>
      </div>

      {/* 概览卡片 */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              总对局数
            </CardTitle>
            <Swords className="w-4 h-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{report.total_games}</div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              总轮次数
            </CardTitle>
            <BarChart3 className="w-4 h-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{report.total_rounds}</div>
            <p className="text-xs text-muted-foreground mt-1">
              平均 {report.avg_rounds_per_game.toFixed(1)} 轮/局
            </p>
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
            <div className="text-2xl font-bold text-green-600">
              {(report.good_win_rate * 100).toFixed(1)}%
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              狼人胜率
            </CardTitle>
            <TrendingUp className="w-4 h-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-red-600">
              {(report.wolf_win_rate * 100).toFixed(1)}%
            </div>
          </CardContent>
        </Card>
      </div>

      {/* 图表区域 */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">胜负分布</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie
                  data={winDistData}
                  cx="50%"
                  cy="50%"
                  innerRadius={50}
                  outerRadius={90}
                  paddingAngle={5}
                  dataKey="value"
                >
                  {winDistData.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx]} />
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
            <CardTitle className="text-sm">阶段胜率变化</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={250}>
              <LineChart data={phaseData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="phase" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="goodWinRate"
                  name="好人胜率"
                  stroke="#22c55e"
                  strokeWidth={2}
                  dot={{ r: 4 }}
                />
                <Line
                  type="monotone"
                  dataKey="wolfWinRate"
                  name="狼人胜率"
                  stroke="#ef4444"
                  strokeWidth={2}
                  dot={{ r: 4 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {/* Agent 排名 */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Agent 胜率排名</CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 font-medium">排名</th>
                  <th className="pb-2 font-medium">Agent</th>
                  <th className="pb-2 font-medium">胜率</th>
                  <th className="pb-2 font-medium">局数</th>
                </tr>
              </thead>
              <tbody>
                {report.agent_rankings.map((a, idx) => (
                  <tr key={a.agent_id} className="border-b last:border-0">
                    <td className="py-2">
                      <Badge variant={idx === 0 ? "default" : "secondary"}>
                        #{idx + 1}
                      </Badge>
                    </td>
                    <td className="py-2 font-mono text-xs">{a.agent_id}</td>
                    <td className="py-2 font-medium">
                      {(a.win_rate * 100).toFixed(1)}%
                    </td>
                    <td className="py-2 text-muted-foreground">{a.games_played}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>

        {/* 角色分布 */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">角色分布</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie
                  data={roleDistData}
                  cx="50%"
                  cy="50%"
                  outerRadius={80}
                  paddingAngle={3}
                  dataKey="value"
                  label={({ name, value }) => `${name}: ${value}`}
                >
                  {roleDistData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* 每阶段详情 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">各阶段详情</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-muted-foreground">
                <th className="p-3 font-medium">阶段</th>
                <th className="p-3 font-medium">平均轮次</th>
                <th className="p-3 font-medium">好人胜率</th>
                <th className="p-3 font-medium">狼人胜率</th>
              </tr>
            </thead>
            <tbody>
              {report.phase_durations.map((p) => (
                <tr key={p.phase} className="border-b last:border-0 hover:bg-muted/30">
                  <td className="p-3">第 {(p.phase - 1) * 10 + 1} - {p.phase * 10} 局</td>
                  <td className="p-3">{p.avg_rounds.toFixed(1)} 轮</td>
                  <td className="p-3 text-green-600 font-medium">
                    {(p.good_win_rate * 100).toFixed(1)}%
                  </td>
                  <td className="p-3 text-red-600 font-medium">
                    {(p.wolf_win_rate * 100).toFixed(1)}%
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
