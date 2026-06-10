const formatAgentCode = (agentId) => {
  const match = String(agentId || '').match(/(\d+)$/);
  return match ? `A${match[1].padStart(3, '0')}` : 'Agent';
};

const formatDateTime = (value) => {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
};

const getReadinessMeta = (agent, realGames, target) => {
  if (agent.real_llm_memory_ready) {
    return {
      label: '10 局达标',
      tone: 'border-emerald-400/30 bg-emerald-500/15 text-emerald-100',
      bar: 'bg-emerald-400',
      accent: 'from-emerald-400/25 to-cyan-400/10',
    };
  }
  if (realGames > 0) {
    return {
      label: `差 ${Math.max(0, target - realGames)} 局`,
      tone: 'border-cyan-400/30 bg-cyan-500/15 text-cyan-100',
      bar: 'bg-cyan-400',
      accent: 'from-cyan-400/20 to-amber-400/10',
    };
  }
  return {
    label: `差 ${agent.remaining_real_llm_games ?? target} 局`,
    tone: 'border-amber-400/30 bg-amber-500/15 text-amber-100',
    bar: 'bg-amber-400',
    accent: 'from-amber-400/20 to-slate-400/10',
  };
};

const AgentMemoryList = ({ agents = [], selectedAgentId, onSelect }) => {
  if (!agents.length) {
    return (
      <div className="arena-glass rounded-3xl border-dashed p-6 text-sm text-gray-400">
        <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Memory Roster</div>
        <div className="mt-2 text-lg font-bold text-white">暂无 Agent Memory</div>
        <p className="mt-1">运行对局后这里会展示跨局记忆、真实 LLM 覆盖和经验资产分布。</p>
      </div>
    );
  }

  return (
    <aside className="arena-glass rounded-3xl p-3">
      <div className="mb-3 px-1">
        <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Agent Roster</div>
        <div className="mt-1 text-sm text-gray-400">按真实 LLM 覆盖缺口排序，优先补齐未达标 agent。</div>
      </div>
      <div className="arena-scroll max-h-[760px] space-y-3 overflow-y-auto pr-1">
        {agents.map(agent => {
        const target = Number(agent.target_real_llm_games || 10);
        const realGames = Number(agent.real_llm_game_count || 0);
        const progress = target > 0 ? Math.min(100, Math.round((realGames / target) * 100)) : 0;
        const readiness = getReadinessMeta(agent, realGames, target);
        const lessonTotal = Number(agent.self_lesson_count || 0) + Number(agent.role_lesson_count || 0) + Number(agent.opponent_style_count || 0);
        return (
          <button
            key={agent.agent_id}
            onClick={() => onSelect(agent.agent_id)}
            className={`group relative w-full overflow-hidden rounded-2xl border p-4 text-left transition ${
              selectedAgentId === agent.agent_id
                ? 'border-fuchsia-300/70 bg-fuchsia-500/10 shadow-[0_0_0_1px_rgba(217,70,239,0.25),0_20px_42px_rgba(0,0,0,0.28)]'
                : 'border-white/10 bg-gray-950/55 hover:-translate-y-0.5 hover:border-cyan-300/35 hover:bg-gray-900/80'
            }`}
          >
            <div className={`pointer-events-none absolute inset-0 bg-gradient-to-br ${readiness.accent} opacity-80`} />
            <div className="relative">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="rounded-xl border border-cyan-300/20 bg-cyan-500/10 px-2 py-1 font-mono text-[11px] font-semibold text-cyan-100">
                    {formatAgentCode(agent.agent_id)}
                  </span>
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-white">{agent.name || agent.agent_id}</div>
                    <div className="truncate text-xs text-gray-400">{agent.persona || agent.agent_id}</div>
                  </div>
                </div>
              </div>
              <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${readiness.tone}`}>
                {readiness.label}
              </span>
            </div>
            {(agent.strategy_tags || []).length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {(agent.strategy_tags || []).slice(0, 3).map(tag => (
                  <span key={tag} className="rounded-full border border-white/10 bg-black/25 px-2 py-0.5 text-[11px] text-gray-300">
                    {tag}
                  </span>
                ))}
              </div>
            )}
            <div className="mt-3">
              <div className="mb-1 flex justify-between text-xs text-gray-400">
                <span>真实 LLM memory 覆盖</span>
                <span>{realGames}/{target}</span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-black/35 ring-1 ring-white/10">
                <div className={`h-full rounded-full ${readiness.bar} shadow-[0_0_18px_rgba(34,211,238,0.28)]`} style={{ width: `${progress}%` }} />
              </div>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-gray-300">
              <span className="rounded-xl bg-black/25 px-2 py-1">总数：{agent.memory_count}</span>
              <span className="rounded-xl bg-black/25 px-2 py-1">经验：{lessonTotal}</span>
              <span className="rounded-xl bg-black/25 px-2 py-1">角色：{agent.role_lesson_count}</span>
              <span className="rounded-xl bg-black/25 px-2 py-1">风格：{agent.opponent_style_count}</span>
            </div>
            <div className="mt-3 flex items-center justify-between gap-2 text-xs text-gray-500">
              <span>更新：{formatDateTime(agent.last_updated_at)}</span>
              <span className="text-gray-400 group-hover:text-cyan-200">查看档案</span>
            </div>
            </div>
          </button>
        );
        })}
      </div>
    </aside>
  );
};

export default AgentMemoryList;
