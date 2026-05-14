"use client";

import { useAgents } from "@/hooks/use-data";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import Link from "next/link";
import { Users, TrendingUp, Star } from "lucide-react";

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

const AGENT_NAMES: Record<string, string> = {
  player_0: "Alpha",
  player_1: "Beta",
  player_2: "Gamma",
  player_3: "Delta",
  player_4: "Epsilon",
  player_5: "Zeta",
};

export default function AgentsPage() {
  const { data: agents, isLoading } = useAgents();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-48 bg-muted rounded animate-pulse" />
        <div className="grid gap-4 md:grid-cols-3">
          {[...Array(6)].map((_, i) => (
            <Card key={i}>
              <CardContent className="p-6">
                <div className="h-32 bg-muted rounded animate-pulse" />
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight">Agent 玩家</h2>
        <p className="text-muted-foreground">6 个 AI Agent 的画像与表现数据</p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {(agents || []).map((agent) => (
          <Link key={agent.agent_id} href={`/agents/${agent.agent_id}`}>
            <Card className="hover:shadow-md transition-shadow cursor-pointer h-full">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle className="text-base font-mono">
                      {agent.agent_id}
                    </CardTitle>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      {AGENT_NAMES[agent.agent_id] || agent.agent_id}
                    </p>
                  </div>
                  <Users className="w-5 h-5 text-muted-foreground" />
                </div>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">总胜率</span>
                    <span className="font-bold text-lg">
                      {(agent.overall_win_rate * 100).toFixed(1)}%
                    </span>
                  </div>

                  <div className="w-full bg-secondary rounded-full h-2">
                    <div
                      className="bg-primary h-2 rounded-full transition-all"
                      style={{ width: `${agent.overall_win_rate * 100}%` }}
                    />
                  </div>

                  <div className="flex gap-2 text-xs">
                    <Badge variant="outline" className="flex items-center gap-1">
                      <Star className="w-3 h-3" />
                      {agent.games_played} 局
                    </Badge>
                    <Badge
                      variant="outline"
                      className="flex items-center gap-1"
                      style={{
                        borderColor: ROLE_COLORS[agent.preferred_role],
                        color: ROLE_COLORS[agent.preferred_role],
                      }}
                    >
                      <TrendingUp className="w-3 h-3" />
                      {ROLE_LABELS[agent.preferred_role]}
                    </Badge>
                  </div>
                </div>
              </CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}
