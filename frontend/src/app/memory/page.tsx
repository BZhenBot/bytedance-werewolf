"use client";

import { useMemories } from "@/hooks/use-data";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useState } from "react";
import { Brain, Search, Filter } from "lucide-react";

const CATEGORY_LABELS: Record<string, string> = {
  game_result: "对局结果",
  player_impression: "玩家印象",
  strategy_insight: "策略洞察",
  key_event: "关键事件",
  speech_pattern: "发言模式",
};

const CATEGORY_COLORS: Record<string, string> = {
  game_result: "default",
  player_impression: "success",
  strategy_insight: "warning",
  key_event: "destructive",
  speech_pattern: "secondary",
} as const;

const AGENT_IDS = ["player_0", "player_1", "player_2", "player_3", "player_4", "player_5"];

export default function MemoryPage() {
  const [selectedAgent, setSelectedAgent] = useState<string | undefined>(undefined);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<string | null>(null);

  const { data: memories, isLoading } = useMemories(selectedAgent);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-48 bg-muted rounded animate-pulse" />
        <div className="h-96 bg-muted rounded animate-pulse" />
      </div>
    );
  }

  const filtered = (memories || []).filter((m) => {
    if (search && !m.content.toLowerCase().includes(search.toLowerCase())) return false;
    if (categoryFilter && m.category !== categoryFilter) return false;
    return true;
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <Brain className="w-6 h-6" />
          记忆系统
        </h2>
        <p className="text-muted-foreground">Agent 长期记忆存储与检索</p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            className="w-full rounded-md border border-input bg-background px-9 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            placeholder="搜索记忆内容..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <select
          className="rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          value={selectedAgent || ""}
          onChange={(e) => setSelectedAgent(e.target.value || undefined)}
        >
          <option value="">全部 Agent</option>
          {AGENT_IDS.map((id) => (
            <option key={id} value={id}>
              {id}
            </option>
          ))}
        </select>

        <select
          className="rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          value={categoryFilter || ""}
          onChange={(e) => setCategoryFilter(e.target.value || null)}
        >
          <option value="">全部分类</option>
          {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-3">
        {filtered.map((memory) => (
          <Card key={memory.id} className="hover:shadow-sm transition-shadow">
            <CardContent className="p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <p className="text-sm leading-relaxed">{memory.content}</p>
                  <div className="flex flex-wrap items-center gap-2 mt-2">
                    <Badge
                      variant={
                        (CATEGORY_COLORS[memory.category] as "default" | "success" | "warning" | "destructive" | "secondary") || "default"
                      }
                    >
                      {CATEGORY_LABELS[memory.category] || memory.category}
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      Agent: {memory.agent_id}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      第 {memory.game_id} 局
                    </span>
                    <span className="text-xs text-muted-foreground">
                      重要性: {memory.importance}/10
                    </span>
                  </div>
                </div>
                <time className="text-xs text-muted-foreground whitespace-nowrap">
                  {new Date(memory.timestamp).toLocaleDateString("zh-CN")}
                </time>
              </div>
            </CardContent>
          </Card>
        ))}

        {filtered.length === 0 && (
          <Card>
            <CardContent className="p-8 text-center text-muted-foreground">
              无匹配的记忆条目
            </CardContent>
          </Card>
        )}
      </div>

      <div className="text-xs text-muted-foreground">
        共 {filtered.length} 条记忆
        {selectedAgent && ` · Agent: ${selectedAgent}`}
        {categoryFilter && ` · 分类: ${CATEGORY_LABELS[categoryFilter]}`}
      </div>
    </div>
  );
}
