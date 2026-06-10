import { useEffect, useState, useCallback, useMemo, useRef } from 'react';
import { apiFetch, ENDPOINTS } from '../../api';
import AgentMemoryList from './AgentMemoryList';
import AgentMemoryDetail from './AgentMemoryDetail';
import MemoryUsageTimeline from './MemoryUsageTimeline';
import MemoryCoverageMatrix from './MemoryCoverageMatrix';
import WorkspaceEvidenceSummary from '../WorkspaceEvidenceSummary';

const REAL_LLM_MEMORY_COMMAND = 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10';
const CLIPBOARD_TIMEOUT_MS = 1200;

const emptyAgentMemorySummary = (agentId) => ({
  agent_id: agentId,
  memory_count: 0,
  last_updated_at: null,
  self_lesson_count: 0,
  role_lesson_count: 0,
  opponent_style_count: 0,
  real_llm_game_count: 0,
  target_real_llm_games: 10,
  remaining_real_llm_games: 10,
  real_llm_memory_ready: false,
});

const MemoryPage = () => {
  const [agents, setAgents] = useState([]);
  const [selectedAgentId, setSelectedAgentId] = useState(null);
  const [searchValue, setSearchValue] = useState('');
  const [onlyPending, setOnlyPending] = useState(false);
  const [memories, setMemories] = useState([]);
  const [usage, setUsage] = useState([]);
  const [filter, setFilter] = useState('');
  const [showTestData, setShowTestData] = useState(false);
  const [coverageSummary, setCoverageSummary] = useState({
    target: 10,
    ready: 0,
    total: 0,
    pending: 0,
    coverageRatio: 0,
  });
  const [memoryPreflight, setMemoryPreflight] = useState({
    configured: false,
    required_games: 17,
    min_scheduled_agent_games: 10,
    current_min_real_llm_games: 0,
    total_remaining_agent_games: 0,
    model_name: 'unknown',
    command: REAL_LLM_MEMORY_COMMAND,
    agent_statuses: [],
  });
  const [copyStatus, setCopyStatus] = useState('idle');
  const [error, setError] = useState('');
  const copyResetTimerRef = useRef(null);
  const agentsRequestIdRef = useRef(0);
  const agentDetailRequestIdRef = useRef(0);
  const unmountedRef = useRef(false);

  const loadAgents = useCallback(async () => {
    const requestId = agentsRequestIdRef.current + 1;
    agentsRequestIdRef.current = requestId;
    try {
      const params = new URLSearchParams({
        include_test_data: showTestData ? 'true' : 'false',
      }).toString();
      const [data, registryData, preflightData] = await Promise.all([
        apiFetch(`${ENDPOINTS.memoryAgents()}?${params}`),
        apiFetch(ENDPOINTS.agentRegistry()),
        apiFetch(ENDPOINTS.realLlmMemoryPreflight()),
      ]);
      let agentList = data.agents || [];
      const registryAgents = registryData.agents || [];
      const registryMap = new Map(registryAgents.map(agent => [agent.agent_id, agent]));

      if (!showTestData) {
        const enabledIds = registryAgents
          .filter(agent => agent.enabled !== false)
          .map(agent => agent.agent_id);
        const byAgentId = new Map(agentList.map(agent => [agent.agent_id, agent]));
        agentList = enabledIds.map(agentId => byAgentId.get(agentId) || emptyAgentMemorySummary(agentId));
      }
      agentList = agentList.map(agent => ({
        ...agent,
        ...(registryMap.get(agent.agent_id) || {}),
      }));
      if (unmountedRef.current || agentsRequestIdRef.current !== requestId) return;
      setAgents(agentList);
      const readyCount = agentList.filter(agent => agent.real_llm_memory_ready).length;
      const totalCount = agentList.length;
      const pendingCount = Math.max(0, totalCount - readyCount);
      setCoverageSummary({
        target: data.real_llm_memory_target_games || 10,
        ready: readyCount,
        total: totalCount,
        pending: pendingCount,
        coverageRatio: totalCount > 0 ? Math.round((readyCount / totalCount) * 100) : 0,
      });
      setMemoryPreflight({
        configured: !!preflightData.configured,
        required_games: preflightData.required_games || 17,
        min_scheduled_agent_games: preflightData.min_scheduled_agent_games || 0,
        current_min_real_llm_games: preflightData.current_min_real_llm_games || 0,
        total_remaining_agent_games: preflightData.total_remaining_agent_games || 0,
        model_name: preflightData.llm_status?.model_name || 'unknown',
        command: preflightData.command || REAL_LLM_MEMORY_COMMAND,
        agent_statuses: preflightData.agent_statuses || [],
      });
      if (agentList.length) {
        setSelectedAgentId((current) => current || agentList[0].agent_id);
      }
    } catch (err) {
      if (unmountedRef.current || agentsRequestIdRef.current !== requestId) return;
      setError(err.message);
    }
  }, [showTestData]);

  const loadAgent = useCallback(async () => {
    if (!selectedAgentId) return;
    const requestId = agentDetailRequestIdRef.current + 1;
    agentDetailRequestIdRef.current = requestId;
    try {
      const params = filter ? new URLSearchParams({ memory_type: filter }).toString() : '';
      const [memoryData, usageData] = await Promise.all([
        apiFetch(ENDPOINTS.agentMemories(selectedAgentId, params)),
        apiFetch(ENDPOINTS.agentMemoryUsage(selectedAgentId, 'limit=100')),
      ]);
      if (unmountedRef.current || agentDetailRequestIdRef.current !== requestId) return;
      setMemories(memoryData.memories || []);
      setUsage(usageData.usage || []);
    } catch (err) {
      if (unmountedRef.current || agentDetailRequestIdRef.current !== requestId) return;
      setError(err.message);
    }
  }, [selectedAgentId, filter]);

  useEffect(() => { loadAgents(); }, [loadAgents]);
  useEffect(() => { loadAgent(); }, [loadAgent]);
  useEffect(() => {
    unmountedRef.current = false;
    return () => {
      unmountedRef.current = true;
      if (copyResetTimerRef.current) {
        window.clearTimeout(copyResetTimerRef.current);
      }
    };
  }, []);

  const setTemporaryCopyStatus = useCallback((status) => {
    setCopyStatus(status);
    if (copyResetTimerRef.current) {
      window.clearTimeout(copyResetTimerRef.current);
    }
    if (status === 'copied') {
      copyResetTimerRef.current = window.setTimeout(() => setCopyStatus('idle'), 8000);
    }
  }, []);

  const copyMemoryCommand = useCallback(async () => {
    const command = memoryPreflight.command || REAL_LLM_MEMORY_COMMAND;
    if (!command) return;
    setCopyStatus('copying');
    try {
      if (navigator.clipboard?.writeText) {
        await new Promise((resolve, reject) => {
          const timeoutId = window.setTimeout(() => reject(new Error('clipboard timeout')), CLIPBOARD_TIMEOUT_MS);
          navigator.clipboard.writeText(command).then(
            () => {
              window.clearTimeout(timeoutId);
              resolve();
            },
            (err) => {
              window.clearTimeout(timeoutId);
              reject(err);
            }
          );
        });
      } else {
        const textarea = document.createElement('textarea');
        textarea.value = command;
        textarea.setAttribute('readonly', '');
        textarea.style.position = 'fixed';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();
        const copied = document.execCommand?.('copy');
        document.body.removeChild(textarea);
        if (!copied) throw new Error('clipboard unavailable');
      }
      setTemporaryCopyStatus('copied');
    } catch {
      setTemporaryCopyStatus('failed');
    }
  }, [memoryPreflight.command, setTemporaryCopyStatus]);

  const filteredAgents = useMemo(() => {
    const keyword = searchValue.trim().toLowerCase();
    return agents
      .filter(agent => {
        if (onlyPending && agent.real_llm_memory_ready) return false;
        if (!keyword) return true;
        const haystack = [
          agent.agent_id,
          agent.name,
          agent.persona,
          agent.description,
          ...(agent.strategy_tags || []),
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        return haystack.includes(keyword);
      })
      .sort((left, right) => {
        if (Boolean(left.real_llm_memory_ready) !== Boolean(right.real_llm_memory_ready)) {
          return left.real_llm_memory_ready ? 1 : -1;
        }
        const remainingDelta = Number(left.remaining_real_llm_games || 0) - Number(right.remaining_real_llm_games || 0);
        if (remainingDelta !== 0) return remainingDelta;
        return String(left.agent_id).localeCompare(String(right.agent_id));
      });
  }, [agents, onlyPending, searchValue]);

  const selectedAgentSummary = useMemo(
    () => agents.find(agent => agent.agent_id === selectedAgentId) || null,
    [agents, selectedAgentId]
  );

  return (
    <div className="space-y-4">
      <WorkspaceEvidenceSummary
        laneLabel="Audit Desk"
        title="Agent Memory 治理"
        subtitle="跨局长期记忆只按真实 LLM 来源统计，默认展示覆盖缺口与人工确认的补齐 Runbook。"
        statusLabel={memoryPreflight.configured ? '真实 LLM preflight 已就绪' : '真实 LLM 未配置'}
        statusDetail={memoryPreflight.configured ? `preset_20 · 计划 ${memoryPreflight.required_games || 17} 局真实对局` : '当前只能查看离线记忆，不可作为正式覆盖证据'}
        statusTone={memoryPreflight.configured ? 'emerald' : 'amber'}
        stats={[
          { label: '目标', value: `${coverageSummary.target} 局/Agent`, detail: '每个 preset agent 至少 10 局', tone: 'emerald' },
          { label: '达标', value: `${coverageSummary.ready}/${coverageSummary.total}`, detail: 'real_llm_memory_ready', tone: 'blue' },
          { label: '待补齐', value: coverageSummary.pending, detail: '仍需真实 LLM 覆盖', tone: coverageSummary.pending > 0 ? 'amber' : 'gray' },
          { label: '覆盖率', value: `${coverageSummary.coverageRatio}%`, detail: '当前达标比例', tone: coverageSummary.coverageRatio >= 100 ? 'emerald' : 'gray' },
        ]}
      />

      <div className="arena-glass-strong rounded-3xl p-5">
        <div className="mt-4 grid gap-3 lg:grid-cols-[minmax(0,1fr)_auto_auto]">
          <label className="flex items-center gap-2 rounded-lg border border-gray-700 bg-gray-950/60 px-3 py-2 text-sm text-gray-300">
            <span className="text-xs uppercase tracking-wide text-gray-500">Search</span>
            <input
              value={searchValue}
              onChange={(event) => setSearchValue(event.target.value)}
              placeholder="按 Agent、人格或策略标签筛选"
              className="w-full bg-transparent text-sm text-white outline-none placeholder:text-gray-500"
            />
          </label>
          <label className="inline-flex items-center gap-2 rounded-lg border border-gray-700 bg-gray-950/60 px-3 py-2 text-sm text-gray-300">
            <input
              type="checkbox"
              checked={onlyPending}
              onChange={(event) => setOnlyPending(event.target.checked)}
              className="h-4 w-4 rounded border-gray-600 bg-gray-900"
            />
            只看未达标 Agent
          </label>
          <label className="inline-flex items-center gap-2 rounded-lg border border-gray-700 bg-gray-950/60 px-3 py-2 text-sm text-gray-300">
            <input
              type="checkbox"
              checked={showTestData}
              onChange={(event) => {
                setShowTestData(event.target.checked);
                setSelectedAgentId(null);
              }}
              className="h-4 w-4 rounded border-gray-600 bg-gray-900"
            />
            显示测试 Agent
          </label>
        </div>
        <div className="mt-4 rounded-2xl border border-white/10 bg-gray-950/60 p-4">
          <div className="flex flex-col gap-2 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <div className="text-sm font-semibold text-white">真实 LLM memory preflight</div>
              <div className="mt-1 text-xs text-gray-400">
                目标为每个 preset Agent 至少 10 局；执行前必须人工确认外部 API 调用、费用和数据外传风险。
              </div>
            </div>
            <div className={`rounded-full border px-3 py-1 text-xs font-semibold ${
              memoryPreflight.configured
                ? 'border-emerald-400/30 bg-emerald-500/10 text-emerald-200'
                : 'border-amber-400/30 bg-amber-500/10 text-amber-200'
            }`}>
              {memoryPreflight.configured ? `Real LLM · ${memoryPreflight.model_name}` : '真实 LLM 未配置'}
            </div>
          </div>
          <div className="mt-3 grid gap-2 text-sm md:grid-cols-4">
            <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
              <div className="text-xs text-gray-500">预计真实对局</div>
              <div className="mt-1 font-bold text-cyan-200">{memoryPreflight.required_games} 局</div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
              <div className="text-xs text-gray-500">计划最小覆盖</div>
              <div className="mt-1 font-bold text-emerald-200">{memoryPreflight.min_scheduled_agent_games}/10</div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
              <div className="text-xs text-gray-500">当前最小真实覆盖</div>
              <div className="mt-1 font-bold text-amber-200">{memoryPreflight.current_min_real_llm_games}/10</div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
              <div className="text-xs text-gray-500">剩余 Agent-局</div>
              <div className="mt-1 font-bold text-fuchsia-200">{memoryPreflight.total_remaining_agent_games}</div>
            </div>
          </div>
          <div className="mt-3 rounded-2xl border border-white/10 bg-black/25">
            <div className="flex flex-col gap-2 border-b border-white/10 px-3 py-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="text-xs font-semibold uppercase tracking-wide text-gray-400">Runbook Command</div>
                <div className="mt-0.5 text-xs text-gray-500">复制后需在终端人工执行；按钮不会触发真实 LLM。</div>
              </div>
              <button
                type="button"
                onClick={copyMemoryCommand}
                disabled={copyStatus === 'copying'}
                className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors ${
                  copyStatus === 'copied'
                    ? 'border-emerald-400/35 bg-emerald-500/15 text-emerald-100'
                  : copyStatus === 'failed'
                      ? 'border-red-400/35 bg-red-500/15 text-red-100'
                      : copyStatus === 'copying'
                        ? 'border-amber-400/35 bg-amber-500/15 text-amber-100'
                      : 'border-cyan-400/30 bg-cyan-500/10 text-cyan-100 hover:bg-cyan-500/20'
                }`}
              >
                {copyStatus === 'copied' ? '已复制' : copyStatus === 'failed' ? '复制失败' : copyStatus === 'copying' ? '正在复制' : '复制命令'}
              </button>
            </div>
            <div className="overflow-x-auto p-3 font-mono text-xs text-gray-200">
              {memoryPreflight.command}
            </div>
          </div>
          {copyStatus === 'copied' && (
            <div role="status" className="mt-2 text-xs text-emerald-200">
              命令已复制。该操作只复制文本，不会执行真实 LLM API 调用。
            </div>
          )}
          {copyStatus === 'failed' && (
            <div role="alert" className="mt-2 text-xs text-red-200">
              复制失败或被浏览器拦截，请手动选择命令；页面仍不会执行真实 LLM API 调用。
            </div>
          )}
          <div className="mt-2 text-xs text-amber-200">安全状态：不自动执行，真实 LLM API 调用前必须再次确认。</div>
        </div>
        {error && <div className="mt-3 text-sm text-red-300">{error}</div>}
      </div>
      <MemoryCoverageMatrix
        agentStatuses={memoryPreflight.agent_statuses}
        targetGames={coverageSummary.target}
        onSelectAgent={setSelectedAgentId}
      />
      <div className="grid grid-cols-1 xl:grid-cols-[360px_1fr] gap-4">
        <AgentMemoryList agents={filteredAgents} selectedAgentId={selectedAgentId} onSelect={setSelectedAgentId} />
        <div className="space-y-4">
          <AgentMemoryDetail
            agentSummary={selectedAgentSummary}
            memories={memories}
            filter={filter}
            onFilterChange={setFilter}
          />
          <MemoryUsageTimeline usage={usage} />
        </div>
      </div>
    </div>
  );
};

export default MemoryPage;
