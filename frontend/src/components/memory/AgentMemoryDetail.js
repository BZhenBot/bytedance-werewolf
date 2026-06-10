const FILTER_OPTIONS = [
  ['', '全部类型'],
  ['self_lesson', 'self_lesson'],
  ['role_lesson', 'role_lesson'],
  ['opponent_style', 'opponent_style'],
  ['game_summary', 'game_summary'],
];

const TYPE_LABELS = {
  self_lesson: '自我复盘',
  role_lesson: '角色经验',
  opponent_style: '对手风格',
  game_summary: '对局摘要',
};

const typeTone = (memoryType) => {
  switch (memoryType) {
    case 'self_lesson':
      return 'border-emerald-400/25 bg-emerald-500/15 text-emerald-200';
    case 'role_lesson':
      return 'border-blue-400/25 bg-blue-500/15 text-blue-200';
    case 'opponent_style':
      return 'border-amber-400/25 bg-amber-500/15 text-amber-200';
    case 'game_summary':
      return 'border-fuchsia-400/25 bg-fuchsia-500/15 text-fuchsia-200';
    default:
      return 'border-gray-600 bg-gray-700/70 text-gray-200';
  }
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

const formatScore = (value) => Number(value || 0).toFixed(2);

const ScoreBar = ({ label, value, color }) => (
  <div>
    <div className="mb-1 flex items-center justify-between text-xs text-gray-400">
      <span>{label}</span>
      <span>{formatScore(value)}</span>
    </div>
    <div className="h-2 overflow-hidden rounded-full bg-black/35 ring-1 ring-white/10">
      <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.min(100, Number(value || 0) * 100)}%` }} />
    </div>
  </div>
);

const AgentMemoryDetail = ({ agentSummary, memories = [], filter, onFilterChange }) => {
  const memoryTypeCounts = memories.reduce((accumulator, memory) => {
    const key = memory.memory_type || 'unknown';
    accumulator[key] = (accumulator[key] || 0) + 1;
    return accumulator;
  }, {});
  const targetGames = Number(agentSummary?.target_real_llm_games || 10);
  const realGames = Number(agentSummary?.real_llm_game_count || 0);
  const coverageProgress = targetGames > 0 ? Math.min(100, Math.round((realGames / targetGames) * 100)) : 0;
  const remainingGames = Math.max(0, targetGames - realGames);
  const ready = Boolean(agentSummary?.real_llm_memory_ready);

  return (
    <div className="arena-glass-strong overflow-hidden rounded-3xl">
      <div className="border-b border-white/10 bg-black/20 p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Memory Dossier</div>
            <h3 className="arena-title mt-1 text-2xl font-black text-white">{agentSummary?.name || agentSummary?.agent_id || 'Agent Memory'}</h3>
            <p className="mt-1 max-w-2xl text-sm leading-relaxed text-gray-400">
              {agentSummary?.persona || '查看该 Agent 在跨局对局中沉淀的长期经验、对手风格和角色 lessons。'}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {(agentSummary?.strategy_tags || []).slice(0, 4).map(tag => (
                <span key={tag} className="rounded-full border border-white/10 bg-white/[0.06] px-2 py-1 text-xs text-gray-300">
                  {tag}
                </span>
              ))}
            </div>
          </div>
          <div className="min-w-[240px] rounded-2xl border border-white/10 bg-gray-950/60 p-3">
            <div className={`mb-3 inline-flex rounded-full border px-3 py-1 text-xs font-semibold ${
              ready
                ? 'border-emerald-400/30 bg-emerald-500/15 text-emerald-100'
                : 'border-amber-400/30 bg-amber-500/15 text-amber-100'
            }`}>
              {ready ? '真实 memory 已达标' : `仍需 ${remainingGames} 局真实 LLM`}
            </div>
            <div className="mb-1 flex justify-between text-xs text-gray-400">
              <span>真实 LLM 覆盖</span>
              <span>{realGames}/{targetGames}</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-black/40 ring-1 ring-white/10">
              <div className={`h-full rounded-full ${ready ? 'bg-emerald-400' : 'bg-amber-400'}`} style={{ width: `${coverageProgress}%` }} />
            </div>
          </div>
        </div>
      </div>

      <div className="p-5">
        <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="arena-sheen rounded-2xl border border-white/10 bg-gray-950/55 p-3">
            <div className="text-xs text-gray-500">Memory 总数</div>
            <div className="mt-1 text-xl font-black text-white">{agentSummary?.memory_count || memories.length || 0}</div>
          </div>
          <div className="arena-sheen rounded-2xl border border-white/10 bg-gray-950/55 p-3">
            <div className="text-xs text-gray-500">真实 LLM 覆盖</div>
            <div className="mt-1 text-xl font-black text-cyan-200">{realGames}/{targetGames}</div>
          </div>
          <div className="arena-sheen rounded-2xl border border-white/10 bg-gray-950/55 p-3">
            <div className="text-xs text-gray-500">最近更新时间</div>
            <div className="mt-1 text-sm font-semibold text-white">{formatDateTime(agentSummary?.last_updated_at)}</div>
          </div>
          <div className="arena-sheen rounded-2xl border border-white/10 bg-gray-950/55 p-3">
            <div className="text-xs text-gray-500">当前筛选结果</div>
            <div className="mt-1 text-xl font-black text-amber-200">{memories.length}</div>
          </div>
        </div>

        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {Object.keys(memoryTypeCounts).length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {Object.entries(memoryTypeCounts).map(([memoryType, count]) => (
                <span key={memoryType} className={`rounded-full border px-3 py-1 text-xs font-semibold ${typeTone(memoryType)}`}>
                  {TYPE_LABELS[memoryType] || memoryType} · {count}
                </span>
              ))}
            </div>
          ) : (
            <div className="text-sm text-gray-500">暂无可统计的 memory 类型。</div>
          )}
          <select
            value={filter}
            onChange={event => onFilterChange(event.target.value)}
            className="rounded-xl border border-white/10 bg-gray-950/80 px-3 py-2 text-sm text-gray-100 outline-none"
          >
            {FILTER_OPTIONS.map(([value, label]) => (
              <option key={value || 'all'} value={value}>{label}</option>
            ))}
          </select>
        </div>

        <div className="arena-scroll max-h-[560px] space-y-3 overflow-auto pr-2">
          {memories.map(memory => (
            <div key={memory.memory_id} className="rounded-2xl border border-white/10 bg-gray-950/55 p-4 shadow-lg transition hover:-translate-y-0.5 hover:border-cyan-300/25 hover:bg-gray-900/75">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-mono text-gray-400">#{memory.memory_id}</span>
                <span className={`rounded-full border px-2 py-0.5 ${typeTone(memory.memory_type)}`}>{TYPE_LABELS[memory.memory_type] || memory.memory_type}</span>
                <span className="rounded-full border border-white/10 bg-black/25 px-2 py-0.5 text-gray-400">role {memory.source_role || '-'}</span>
              </div>
              <div className="mt-3 rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-sm leading-relaxed text-gray-100">{memory.content}</div>
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                <ScoreBar label="confidence" value={memory.confidence} color="bg-emerald-400" />
                <ScoreBar label="importance" value={memory.importance} color="bg-cyan-400" />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-gray-400 md:grid-cols-4">
                <span className="rounded-xl bg-black/20 px-2 py-1">usage：{memory.usage_count}</span>
                <span className="rounded-xl bg-black/20 px-2 py-1">created：{formatDateTime(memory.created_at)}</span>
                <span className="rounded-xl bg-black/20 px-2 py-1 md:col-span-2">last_used：{formatDateTime(memory.last_used_at)}</span>
              </div>
            </div>
          ))}
          {memories.length === 0 && (
            <div className="rounded-xl border border-dashed border-gray-700 bg-gray-900/40 p-6 text-sm text-gray-400">
              当前筛选条件下暂无 memory 记录。
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default AgentMemoryDetail;
