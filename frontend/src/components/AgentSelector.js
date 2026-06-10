import { useEffect, useMemo, useState } from 'react';
import { ENDPOINTS, apiFetch } from '../api';

const agentCode = (agentId = '') => {
  const suffix = String(agentId).match(/(\d+)$/)?.[1];
  return suffix ? `A${suffix.padStart(2, '0')}` : 'AI';
};

const AgentSelector = ({ playerCount = 12, onStart, disabled = false }) => {
  const [agents, setAgents] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [seatOneHuman, setSeatOneHuman] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTag, setActiveTag] = useState('all');
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    apiFetch(ENDPOINTS.agentRegistry())
      .then(data => {
        if (cancelled) return;
        const list = data.agents || [];
        setAgents(list);
        setSelectedIds(list.slice(0, playerCount).map(agent => agent.agent_id));
      })
      .catch(err => {
        if (!cancelled) setError(`加载 Agent 库失败：${err.message}`);
      });
    return () => { cancelled = true; };
  }, [playerCount]);

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds]);
  const agentsById = useMemo(
    () => new Map(agents.map(agent => [agent.agent_id, agent])),
    [agents]
  );
  const selectedAgents = useMemo(
    () => selectedIds.map(agentId => agentsById.get(agentId)).filter(Boolean),
    [agentsById, selectedIds]
  );
  const strategyTags = useMemo(() => {
    const tags = new Set();
    agents.forEach(agent => (agent.strategy_tags || []).forEach(tag => tags.add(tag)));
    return Array.from(tags).sort();
  }, [agents]);
  const filteredAgents = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return agents.filter(agent => {
      const matchesTag = activeTag === 'all' || (agent.strategy_tags || []).includes(activeTag);
      const haystack = [
        agent.name,
        agent.agent_id,
        agent.persona,
        agent.description,
        ...(agent.strategy_tags || [])
      ].join(' ').toLowerCase();
      return matchesTag && (!query || haystack.includes(query));
    });
  }, [activeTag, agents, searchQuery]);
  const isReady = selectedIds.length === playerCount;
  const humanPlayerIds = seatOneHuman ? ['player_1'] : [];
  const progress = Math.min(100, Math.round((selectedIds.length / playerCount) * 100));

  const toggleAgent = (agentId) => {
    setSelectedIds(current => {
      if (current.includes(agentId)) return current.filter(id => id !== agentId);
      if (current.length >= playerCount) return current;
      return [...current, agentId];
    });
  };

  const randomFill = () => {
    setSelectedIds(agents.slice(0, playerCount).map(agent => agent.agent_id));
  };

  return (
    <div className="w-full rounded-lg border border-gray-700 bg-gray-900/80 p-4">
      <div className="mb-4 flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wide text-cyan-300">Roster Builder</div>
          <h3 className="mt-1 text-xl font-bold text-white">选择本局参赛 Agent</h3>
          <p className="text-sm text-gray-400">Agent 绑定座位，角色随机分配；长期记忆跟随 agent_id。</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={randomFill} className="px-3 py-2 rounded-md bg-slate-800 text-slate-100 text-sm hover:bg-slate-700">填满阵容</button>
          <button onClick={() => setSelectedIds([])} className="px-3 py-2 rounded-md border border-slate-600 text-slate-200 text-sm hover:bg-slate-800">清空</button>
          <button
            disabled={!isReady || disabled}
            onClick={() => onStart(playerCount, selectedIds, { humanPlayerIds })}
            className="px-5 py-2 rounded-md bg-emerald-600 disabled:bg-gray-700 disabled:text-gray-400 text-white font-bold hover:bg-emerald-500"
          >
            开始游戏
          </button>
        </div>
      </div>

      <div className="grid gap-3">
        <div className="space-y-3">
          <div className="rounded-lg border border-gray-700 bg-gray-950/50 p-3">
            <div className="mb-2 flex items-center justify-between text-sm">
              <span className="font-semibold text-emerald-300">已选择 {selectedIds.length}/{playerCount}</span>
              <span className={isReady ? 'text-emerald-300' : 'text-amber-300'}>
                {isReady ? '阵容就绪' : '等待补齐'}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-gray-800">
              <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${progress}%` }} />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            {Array.from({ length: playerCount }, (_, index) => {
              const agent = selectedAgents[index];
              return (
                <div key={index} className="rounded-lg border border-gray-700 bg-gray-950/45 p-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-gray-400">P{index + 1}</span>
                    {index === 0 && seatOneHuman && (
                      <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-200">
                        Human
                      </span>
                    )}
                  </div>
                  {agent ? (
                    <div className="mt-1">
                      <div className="truncate text-sm font-bold text-white">{agent.name}</div>
                      <div className="truncate font-mono text-[11px] text-gray-500">{agentCode(agent.agent_id)}</div>
                    </div>
                  ) : (
                    <div className="mt-2 text-xs text-gray-600">空席</div>
                  )}
                </div>
              );
            })}
          </div>

          <div className="rounded-lg border border-gray-700 bg-gray-950/50 p-3">
            <div className="flex flex-col gap-2 md:flex-row">
              <input
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder="搜索 Agent、风格或策略标签"
                className="min-w-0 flex-1 rounded-md border border-gray-700 bg-gray-900 px-3 py-2 text-sm text-gray-100 outline-none focus:border-cyan-500"
              />
              <select
                value={activeTag}
                onChange={(event) => setActiveTag(event.target.value)}
                className="rounded-md border border-gray-700 bg-gray-900 px-3 py-2 text-sm text-gray-100 outline-none focus:border-cyan-500"
              >
                <option value="all">全部策略</option>
                {strategyTags.map(tag => (
                  <option key={tag} value={tag}>{tag}</option>
                ))}
              </select>
            </div>
            <div className="mt-2 text-xs text-gray-500">
              候选 {filteredAgents.length}/{agents.length} · 已选 Agent 会保留座位顺序
            </div>
          </div>

          {error && <div className="text-sm text-red-300">{error}</div>}

          <div className="arena-scroll max-h-[520px] space-y-2 overflow-y-auto pr-1">
            {filteredAgents.map(agent => {
              const selected = selectedSet.has(agent.agent_id);
              const selectedOrder = selected ? selectedIds.indexOf(agent.agent_id) + 1 : null;
              const full = !selected && selectedIds.length >= playerCount;
              return (
                <button
                  key={agent.agent_id}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => toggleAgent(agent.agent_id)}
                  disabled={full}
                  className={`w-full rounded-lg border p-3 text-left transition ${
                    selected
                      ? 'border-emerald-400 bg-emerald-500/10'
                      : full
                        ? 'cursor-not-allowed border-gray-800 bg-gray-950/35 opacity-55'
                        : 'border-gray-700 bg-gray-950/45 hover:border-gray-500 hover:bg-gray-900'
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <span className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-lg border border-white/10 bg-gray-800 font-mono text-sm font-bold text-cyan-100">
                      {agentCode(agent.agent_id)}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <div className="truncate font-bold text-white">{agent.name}</div>
                        {selectedOrder && (
                          <div className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-xs text-emerald-200">
                            P{selectedOrder}
                          </div>
                        )}
                      </div>
                      <div className="font-mono text-xs text-gray-400">{agent.agent_id}</div>
                      <div className="mt-1 text-sm text-emerald-200">{agent.persona}</div>
                      <p className="mt-1 text-xs leading-relaxed text-gray-400">{agent.description}</p>
                    </div>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1">
                    {(agent.strategy_tags || []).map(tag => (
                      <span key={tag} className="rounded-full bg-slate-800 px-2 py-0.5 text-xs text-slate-200">
                        {tag}
                      </span>
                    ))}
                  </div>
                </button>
              );
            })}
            {filteredAgents.length === 0 && (
              <div className="rounded-lg border border-gray-700 bg-gray-950/45 p-4 text-sm text-gray-400">
                没有匹配的 Agent。
              </div>
            )}
          </div>
        </div>

        <aside className="space-y-3">
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-3">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="text-sm font-semibold text-amber-200">Human 席位</div>
                <div className="mt-1 text-xs leading-relaxed text-amber-100/70">
                  勾选后将 P1 设为 Human，轮到该席位时需手动提交行动。
                </div>
              </div>
              <label className="inline-flex flex-shrink-0 items-center justify-center gap-2 rounded-md border border-amber-400/30 bg-black/20 px-2.5 py-1.5 text-sm text-amber-100">
                <input
                  type="checkbox"
                  checked={seatOneHuman}
                  onChange={(event) => setSeatOneHuman(event.target.checked)}
                  className="h-4 w-4 rounded border-amber-400 bg-gray-900"
                />
                <span className="whitespace-nowrap">P1</span>
              </label>
            </div>
          </div>

          <div className="rounded-lg border border-gray-700 bg-gray-950/50 p-3">
            <div className="text-sm font-bold text-white">阵容策略覆盖</div>
            <div className="mt-3 space-y-2">
              {strategyTags.slice(0, 8).map(tag => {
                const count = selectedAgents.filter(agent => (agent.strategy_tags || []).includes(tag)).length;
                return (
                  <div key={tag}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="text-gray-400">{tag}</span>
                      <span className={count > 0 ? 'text-emerald-300' : 'text-gray-600'}>{count}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-gray-800">
                      <div
                        className="h-full rounded-full bg-cyan-500"
                        style={{ width: `${Math.min(100, (count / Math.max(1, playerCount)) * 100)}%` }}
                      />
                    </div>
                  </div>
                );
              })}
              {strategyTags.length === 0 && (
                <div className="text-xs text-gray-500">暂无策略标签。</div>
              )}
            </div>
          </div>

          <div className="rounded-lg border border-gray-700 bg-gray-950/50 p-3">
            <div className="text-sm font-bold text-white">开局约束</div>
            <div className="mt-3 space-y-2 text-xs text-gray-400">
              <div className="flex justify-between gap-3">
                <span>角色分配</span>
                <span className="text-gray-200">随机</span>
              </div>
              <div className="flex justify-between gap-3">
                <span>长期记忆</span>
                <span className="text-gray-200">agent_id 绑定</span>
              </div>
              <div className="flex justify-between gap-3">
                <span>重复 Agent</span>
                <span className="text-gray-200">禁止</span>
              </div>
              <div className="flex justify-between gap-3">
                <span>真实 LLM</span>
                <span className="text-emerald-300">按后端配置</span>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};

export default AgentSelector;
