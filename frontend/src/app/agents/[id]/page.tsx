"use client";

import { useAgentProfile } from "@/hooks/use-data";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, TrendingUp } from "lucide-react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  Cell,
  Legend,
} from "recharts";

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

export default function AgentDetailPage() {
  const params = useParams();
  const agentId = params.id as string;
  const { data: profile, isLoading } = useAgentProfile(agentId);

  if (isLoading || !profile) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-48 bg-muted rounded animate-pulse" />
        <div className="h-96 bg-muted rounded animate-pulse" />
      </div>
    );
  }

  const roleChartData = (Object.entries(profile.role_stats) as [string, { win_rate: number; games: number }][]).map(([role, stats]) => ({
    role: ROLE_LABELS[role] || role,
    winRate: (stats.win_rate * 100).toFixed(1),
    games: stats.games,
    fill: ROLE_COLORS[role] || "#888",
  }));

  const improvementData = profile.improvement_curve.map((p: { phase: number; win_rate: number }) => ({
    phase: `第${(p.phase - 1) * 10 + 1}-${p.phase * 10}局`,
    winRate: (p.win_rate * 100).toFixed(1),
  }));

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link
          href="/agents"
          className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="w-4 h-4" />
          返回
        </Link>
        <div>
          <h2 className="text-2xl font-bold tracking-tight font-mono">{agentId}</h2>
          <p className="text-muted-foreground">
            {profile.total_games} 局 · 总胜率 {(profile.overall_win_rate * 100).toFixed(1)}%
          </p>
        </div>
      </div>

      {/* 胜率趋势 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm flex items-center gap-2">
            <TrendingUp className="w-4 h-4" />
            胜率趋势
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={improvementData}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
              <XAxis dataKey="phase" tick={{ fontSize: 12 }} />
              <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} />
              <Tooltip formatter={(value) => [`${value}%`, "胜率"]} />
              <Line
                type="monotone"
                dataKey="winRate"
                stroke="#3b82f6"
                strokeWidth={2}
                dot={{ r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {/* 角色统计 */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">各角色表现</CardTitle>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={roleChartData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="role" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} />
                <Tooltip formatter={(value) => [`${value}%`, "胜率"]} />
                <Bar dataKey="winRate" radius={[4, 4, 0, 0]}>
                  {roleChartData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        {/* 角色详细数据 */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">角色详细统计</CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 font-medium">角色</th>
                  <th className="pb-2 font-medium">局数</th>
                  <th className="pb-2 font-medium">胜场</th>
                  <th className="pb-2 font-medium">胜率</th>
                </tr>
              </thead>
              <tbody>
                {(Object.entries(profile.role_stats) as [string, { games: number; wins: number; win_rate: number }][]).map(([role, stats]) => (
                  <tr key={role} className="border-b last:border-0">
                    <td className="py-2">
                      <Badge
                        variant="outline"
                        style={{
                          borderColor: ROLE_COLORS[role],
                          color: ROLE_COLORS[role],
                        }}
                      >
                        {ROLE_LABELS[role]}
                      </Badge>
                    </td>
                    <td className="py-2">{stats.games}</td>
                    <td className="py-2">{stats.wins}</td>
                    <td className="py-2 font-medium">
                      {(stats.win_rate * 100).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>

      {/* 行为模式 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">行为模式分析</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2">
            {profile.notable_patterns.map((pattern: string, idx: number) => (
              <li key={idx} className="flex items-start gap-2 text-sm">
                <span className="text-primary mt-1">•</span>
                <span>{pattern}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      {/* 改进总结 */}
      {profile.improvement_summary && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">改进总结</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground leading-relaxed">
              {profile.improvement_summary}
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

