const formatAgentCode = (agentId, index) => {
  const match = String(agentId || '').match(/(\d+)$/);
  if (match) return `A${match[1].padStart(3, '0')}`;
  return `A${String(index + 1).padStart(3, '0')}`;
};

const MemoryCoverageMatrix = ({ agentStatuses = [], targetGames = 10, onSelectAgent }) => {
  if (!agentStatuses.length) {
    return null;
  }

  const readyCount = agentStatuses.filter(agent => agent.real_llm_memory_ready).length;
  const total = agentStatuses.length;
  const minCurrent = Math.min(...agentStatuses.map(agent => Number(agent.current_real_llm_games || 0)));
  const minScheduled = Math.min(...agentStatuses.map(agent => Number(agent.scheduled_games || 0)));

  return (
    <section className="arena-glass rounded-3xl p-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Real LLM Memory Coverage</div>
          <h3 className="arena-title mt-1 text-2xl font-black text-white">20 Agent 覆盖矩阵</h3>
          <div className="mt-1 text-sm text-gray-400">
            已达标 {readyCount}/{total} · 当前最小真实覆盖 {minCurrent}/{targetGames} · 计划最小入场 {minScheduled}/{targetGames}
          </div>
        </div>
        <div className="rounded-full border border-amber-400/20 bg-amber-500/10 px-4 py-2 text-sm font-semibold text-amber-100">
          {readyCount === total ? '真实 memory 已覆盖' : '等待真实 LLM batch'}
        </div>
      </div>

      <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-5">
        {agentStatuses.map((agent, index) => {
          const current = Number(agent.current_real_llm_games || 0);
          const target = Number(agent.target_real_llm_games || targetGames || 10);
          const scheduled = Number(agent.scheduled_games || 0);
          const progress = target > 0 ? Math.min(100, Math.round((current / target) * 100)) : 0;
          const ready = Boolean(agent.real_llm_memory_ready);
          const shortCode = formatAgentCode(agent.agent_id, index);

          return (
            <button
              key={agent.agent_id}
              type="button"
              onClick={() => onSelectAgent?.(agent.agent_id)}
              className={`rounded-2xl border p-3 text-left transition ${
                ready
                  ? 'border-emerald-400/30 bg-emerald-500/10 hover:border-emerald-300/60'
                  : 'border-white/10 bg-gray-950/55 hover:border-cyan-400/40 hover:bg-gray-900/80'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="font-mono text-xs font-semibold text-cyan-200">{shortCode}</div>
                  <div className="mt-1 truncate text-sm font-semibold text-white">{agent.name || agent.agent_id}</div>
                  <div className="truncate text-xs text-gray-500">{agent.persona || agent.agent_id}</div>
                </div>
                <span className={`rounded-full px-2 py-0.5 text-[11px] ${
                  ready ? 'bg-emerald-500/15 text-emerald-200' : 'bg-amber-500/15 text-amber-200'
                }`}>
                  {current}/{target}
                </span>
              </div>

              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-gray-700">
                <div className={`h-full rounded-full ${ready ? 'bg-emerald-400' : 'bg-cyan-400'}`} style={{ width: `${progress}%` }} />
              </div>

              <div className="mt-2 flex items-center justify-between text-xs text-gray-400">
                <span>计划 {scheduled} 局</span>
                <span>差 {Math.max(0, target - current)} 局</span>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
};

export default MemoryCoverageMatrix;
