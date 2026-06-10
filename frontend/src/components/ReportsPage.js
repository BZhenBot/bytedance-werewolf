import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiFetch, ENDPOINTS } from '../api';
import { summarizeRealHistoryGames } from '../utils/realLlmEvidence';
import WorkspaceEvidenceSummary from './WorkspaceEvidenceSummary';

const formatNumber = (value) => Number(value || 0).toLocaleString();
const formatPercent = (value) => `${((Number(value || 0)) * 100).toFixed(1)}%`;
const formatCost = (value) => `¥${Number(value || 0).toFixed(4)}`;
const REAL_LLM_DEMO_COMMAND = 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --num-games 3 --max-workers 1 --max-days 10';
const REAL_LLM_MEMORY_COMMAND = 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10';

const summarizeFailedChecks = (report) => (
  (report?.failed_checks || [])
    .slice(0, 2)
    .map(item => `${item.check_id}: ${item.detail}`)
    .join('；')
);

const getReportTimestamp = (report) => {
  const raw = report?.generated_at || report?.generated_at_raw || report?.updated_at || '';
  const time = new Date(raw).getTime();
  return Number.isNaN(time) ? 0 : time;
};

const getReportPriority = (report) => [
  report?.use_real_llm ? 0 : 1,
  report?.demo_standard ? 0 : 1,
  -getReportTimestamp(report),
  report?.report_id || '',
];

const getPreferredBaselineReportId = (reports) => {
  if (!reports || reports.length === 0) return '';

  return [...reports].sort((left, right) => {
    const leftPriority = getReportPriority(left);
    const rightPriority = getReportPriority(right);

    for (let index = 0; index < leftPriority.length; index += 1) {
      if (leftPriority[index] < rightPriority[index]) return -1;
      if (leftPriority[index] > rightPriority[index]) return 1;
    }

    return 0;
  })[0]?.report_id || '';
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

const MetricCard = ({ label, value, tone = 'text-white', detail }) => (
  <div className="arena-sheen rounded-2xl border border-white/10 bg-gray-950/55 p-4 shadow-lg">
    <div className="text-xs uppercase tracking-[0.16em] text-gray-500">{label}</div>
    <div className={`mt-2 text-xl font-black ${tone}`}>{value}</div>
    {detail && <div className="mt-1 text-xs text-gray-500">{detail}</div>}
  </div>
);

const EvidenceStatusBadge = ({ tone = 'amber', label, detail }) => {
  const styles = {
    emerald: 'border-emerald-400/30 bg-emerald-500/15 text-emerald-100',
    blue: 'border-blue-400/30 bg-blue-500/15 text-blue-100',
    amber: 'border-amber-400/30 bg-amber-500/15 text-amber-100',
    gray: 'border-gray-500/30 bg-gray-700/40 text-gray-100',
  };

  return (
    <div className={`rounded-2xl border px-4 py-3 text-sm shadow-lg ${styles[tone] || styles.amber}`}>
      <div className="font-bold">{label}</div>
      {detail && <div className="mt-1 text-xs opacity-85">{detail}</div>}
    </div>
  );
};

const ModeBadge = ({ enabled, modelName }) => (
  <div className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-semibold shadow-lg ${
    enabled
      ? 'border-emerald-400/30 bg-emerald-500/15 text-emerald-200'
      : 'border-amber-400/30 bg-amber-500/15 text-amber-200'
  }`}>
    <span className={`h-2 w-2 rounded-full ${enabled ? 'bg-emerald-400' : 'bg-amber-400'}`} />
    {enabled ? `Real LLM · ${modelName || 'unknown'}` : '真实 LLM 未配置'}
  </div>
);

const GatePill = ({ label, passed, value }) => (
  <div className={`rounded-2xl border px-3 py-2 ${
    passed
      ? 'border-emerald-400/25 bg-emerald-500/10 text-emerald-100'
      : 'border-amber-400/25 bg-amber-500/10 text-amber-100'
  }`}>
    <div className="text-[11px] uppercase tracking-[0.16em] opacity-75">{label}</div>
    <div className="mt-1 text-sm font-bold">{value}</div>
  </div>
);

const CommandBlock = ({ command }) => (
  <div className="rounded-2xl border border-white/10 bg-black/30">
    <div className="flex flex-col gap-1 border-b border-white/10 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <div className="text-xs font-semibold uppercase tracking-[0.18em] text-gray-400">Runbook Command</div>
        <div className="mt-0.5 text-xs text-gray-500">仅展示命令；页面不会自动触发真实 LLM API 调用。</div>
      </div>
      <span className="rounded-full border border-amber-400/25 bg-amber-500/10 px-3 py-1 text-xs font-semibold text-amber-100">
        需要人工确认
      </span>
    </div>
    <div className="overflow-x-auto p-4 font-mono text-xs text-gray-200">{command}</div>
  </div>
);

const InfoLeakEvidencePanel = ({ examples = [] }) => {
  if (!examples.length) return null;

  return (
    <div className="mt-5 overflow-hidden rounded-2xl border border-red-400/20 bg-red-500/10">
      <div className="border-b border-red-400/15 px-4 py-3">
        <div className="text-xs font-semibold uppercase tracking-[0.2em] text-red-200">Private Info Leak Evidence</div>
        <div className="mt-1 text-sm text-red-100/85">基准报告提供的泄露样本，用于定位需要复核的 public_message。</div>
      </div>
      <div className="divide-y divide-red-400/10">
        {examples.slice(0, 5).map((example, index) => (
          <div key={`${example.game_id || 'game'}-${example.player_id || 'player'}-${index}`} className="p-4 text-sm">
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="rounded-full border border-red-300/20 bg-red-500/10 px-2 py-1 font-mono text-red-100">
                {example.game_id || 'unknown_game'}
              </span>
              <span className="rounded-full border border-white/10 bg-black/20 px-2 py-1 text-gray-200">
                {example.player_id || 'unknown_player'} · {example.role || 'unknown_role'}
              </span>
              <span className="rounded-full border border-white/10 bg-black/20 px-2 py-1 text-gray-200">
                Day {example.day || '-'} · {example.phase || '-'}
              </span>
            </div>
            <div className="mt-3 text-red-100">{example.detail || 'private_info_leak'}</div>
            {example.evidence && (
              <div className="mt-2 rounded-xl border border-white/10 bg-black/25 p-3 font-mono text-xs leading-relaxed text-gray-200">
                {example.evidence}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

const RuntimeAttestationPanel = ({ report }) => {
  const runtime = report?.real_llm_runtime || {};
  const expectsRealLlm = report?.use_real_llm === true;
  const ready = runtime.ready_for_real_llm === true;
  const apiKeyConfigured = runtime.api_key_configured === true;
  const failFastEnforced = runtime.fail_fast_enforced === true;
  const modelName = runtime.model_name || report?.model_name || 'unknown';
  const baseUrl = runtime.base_url || '-';
  const statusLabel = !expectsRealLlm
    ? '离线报告'
    : ready && apiKeyConfigured && failFastEnforced
      ? 'Runtime 证明通过'
      : 'Runtime 证明缺失';
  const statusDetail = !expectsRealLlm
    ? 'FakeLLM / Offline 报告不参与正式真实 LLM 验收。'
    : ready && apiKeyConfigured && failFastEnforced
      ? '报告生成时真实 LLM 预检通过，缺 Key 时会 fail-fast。'
      : '旧报告或异常报告缺少真实 LLM runtime 证明，不能作为 acceptance artifact。';

  return (
    <div className="mt-5 overflow-hidden rounded-2xl border border-blue-400/20 bg-blue-500/10">
      <div className="flex flex-col gap-2 border-b border-blue-400/15 px-4 py-3 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.2em] text-blue-200">Real LLM Runtime Attestation</div>
          <div className="mt-1 text-sm text-blue-100/85">{statusDetail}</div>
        </div>
        <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${
          ready && apiKeyConfigured && failFastEnforced
            ? 'border-emerald-400/25 bg-emerald-500/15 text-emerald-100'
            : 'border-amber-400/25 bg-amber-500/10 text-amber-100'
        }`}>
          {statusLabel}
        </span>
      </div>
      <div className="grid gap-3 p-4 text-sm md:grid-cols-4">
        <GatePill
          label="Runtime Ready"
          passed={!expectsRealLlm || ready}
          value={!expectsRealLlm ? '不适用' : ready ? '预检通过' : '缺失'}
        />
        <GatePill
          label="API Key"
          passed={!expectsRealLlm || apiKeyConfigured}
          value={!expectsRealLlm ? '不适用' : apiKeyConfigured ? '可读' : '未证明'}
        />
        <GatePill
          label="Fail-fast"
          passed={!expectsRealLlm || failFastEnforced}
          value={!expectsRealLlm ? '不适用' : failFastEnforced ? '已启用' : '未证明'}
        />
        <div className="rounded-2xl border border-white/10 bg-black/25 px-3 py-2 text-gray-200">
          <div className="text-[11px] uppercase tracking-[0.16em] text-gray-500">Model / Endpoint</div>
          <div className="mt-1 truncate text-sm font-bold text-white">{modelName}</div>
          <div className="mt-1 truncate text-xs text-gray-500">{baseUrl}</div>
        </div>
      </div>
    </div>
  );
};

const MemoryTruthAuditSection = ({ aggregate, memoryAudit }) => (
  <section className="arena-glass-strong overflow-hidden rounded-3xl border border-blue-400/20">
    <div className="border-b border-white/10 bg-black/20 p-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-blue-200">Memory Truth Audit</div>
          <h3 className="arena-title mt-1 text-2xl font-black text-white">真实 LLM Memory 覆盖审计</h3>
          <p className="mt-1 max-w-3xl text-sm leading-relaxed text-gray-400">
            区分“已调度到 10 局”和“memory 引用均可证明来自真实 LLM”。前者可由 batch 报告证明，后者需要逐条关联 game summary / DB run config。
          </p>
        </div>
        <EvidenceStatusBadge tone={memoryAudit.tone} label={memoryAudit.label} detail={memoryAudit.detail} />
      </div>
    </div>

    <div className="grid gap-4 p-5 lg:grid-cols-[1fr_1.2fr]">
      <div className="grid grid-cols-2 gap-3">
        <MetricCard
          label="调度目标"
          value={aggregate.targetAgentGames > 0 ? `${formatNumber(aggregate.minScheduledAgentGames)} / ${formatNumber(aggregate.targetAgentGames)}` : '未设置'}
          tone={memoryAudit.scheduleMet ? 'text-emerald-300' : 'text-amber-300'}
          detail="per agent games"
        />
        <MetricCard
          label="来源证明"
          value={memoryAudit.sourceProof ? '已证明' : '待审计'}
          tone={memoryAudit.sourceProof ? 'text-emerald-300' : 'text-blue-300'}
          detail="memory refs -> real LLM games"
        />
        <MetricCard
          label="Memory Usage"
          value={formatNumber(aggregate.memoryUsageCount)}
          tone="text-cyan-300"
          detail="prompt retrieval / usage"
        />
        <MetricCard
          label="当前最小真实局"
          value={`${formatNumber(aggregate.currentMinRealLlmGames)} / ${formatNumber(aggregate.targetAgentGames || 10)}`}
          tone={aggregate.readyAgentCount >= aggregate.agentRosterSize && aggregate.agentRosterSize > 0 ? 'text-emerald-300' : 'text-amber-300'}
          detail={`${formatNumber(aggregate.readyAgentCount)} ready / ${formatNumber(aggregate.agentRosterSize)} agents`}
        />
      </div>

      <div className="rounded-2xl border border-white/10 bg-black/25 p-4">
        <div className="text-sm font-bold text-white">补齐 Runbook</div>
        <p className="mt-2 text-sm leading-relaxed text-gray-400">
          该命令只作为验收手册展示；页面不会自动触发真实 API。执行前需要确认费用、耗时和本地 memory/DB 写入。
        </p>
        <div className="mt-3">
          <CommandBlock command={aggregate.command || REAL_LLM_MEMORY_COMMAND} />
        </div>
      </div>
    </div>
  </section>
);

const ReportsPage = () => {
  const [reports, setReports] = useState([]);
  const [selectedReportId, setSelectedReportId] = useState('');
  const [summary, setSummary] = useState({
    real_count: 0,
    offline_count: 0,
    llm_status: null,
    excellence_status: null,
    evidence: {
      real_game_count: 0,
      completed_game_count: 0,
      pending_game_count: 0,
      latest_completed_game: null,
      latest_pending_game: null,
    },
  });
  const [memoryPreflight, setMemoryPreflight] = useState(null);
  const [showOffline, setShowOffline] = useState(false);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const loadReports = useCallback(async () => {
    setIsLoading(true);
    setError('');
    try {
      const reportParams = new URLSearchParams({
        real_llm_only: showOffline ? 'false' : 'true',
        demo_standard_only: showOffline ? 'false' : 'true',
        limit: '50',
      }).toString();
      const historyParams = new URLSearchParams({
        limit: '20',
        include_test_data: 'false',
        real_llm_only: 'true',
      }).toString();
      const [data, historyData, preflightData] = await Promise.all([
        apiFetch(ENDPOINTS.reports(reportParams)),
        apiFetch(ENDPOINTS.historyGames(historyParams)),
        apiFetch(ENDPOINTS.realLlmMemoryPreflight()),
      ]);
      const incomingReports = data.reports || [];
      const historySummary = summarizeRealHistoryGames(historyData.games || []);
      setReports(showOffline ? incomingReports : incomingReports.filter(report => report.use_real_llm && report.demo_standard));
      setSummary({
        real_count: data.real_count || 0,
        real_demo_count: data.real_demo_count || 0,
        offline_count: data.offline_count || 0,
        llm_status: data.llm_status || null,
        excellence_status: data.excellence_status || null,
        evidence: {
          real_game_count: historySummary.realGames.length,
          completed_game_count: historySummary.completedEvidenceGames.length,
          pending_game_count: historySummary.pendingGames.length,
          latest_completed_game: historySummary.latestCompletedGame,
          latest_pending_game: historySummary.latestPendingGame,
        },
      });
      setMemoryPreflight(preflightData || null);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  }, [showOffline]);

  useEffect(() => { loadReports(); }, [loadReports]);

  useEffect(() => {
    if (reports.length === 0) {
      setSelectedReportId('');
      return;
    }
    setSelectedReportId(current => (
      reports.some(report => report.report_id === current)
        ? current
        : getPreferredBaselineReportId(reports)
    ));
  }, [reports]);

  const preferredBaselineReportId = useMemo(() => getPreferredBaselineReportId(reports), [reports]);
  const primaryReport = reports.find(report => report.report_id === selectedReportId)
    || reports.find(report => report.report_id === preferredBaselineReportId)
    || reports[0]
    || null;
  const baselineReports = useMemo(() => [...reports].sort((left, right) => {
    const leftPriority = getReportPriority(left);
    const rightPriority = getReportPriority(right);

    for (let index = 0; index < leftPriority.length; index += 1) {
      if (leftPriority[index] < rightPriority[index]) return -1;
      if (leftPriority[index] > rightPriority[index]) return 1;
    }

    return 0;
  }), [reports]);
  const aggregate = useMemo(() => {
    const cost = primaryReport?.cost_metrics || {};
    const governance = primaryReport?.governance_metrics || {};
    return {
      games: primaryReport?.game_count || 0,
      successGames: primaryReport?.success_count || primaryReport?.completed_game_count || 0,
      maxDays: primaryReport?.max_days || 0,
      maxWorkers: primaryReport?.max_workers || 0,
      avgDays: primaryReport?.win_metrics?.avg_days || 0,
      fallbackRate: primaryReport?.agent_quality?.fallback_rate || 0,
      fallbackCount: primaryReport?.fallback_count || 0,
      invalidActionCount: primaryReport?.invalid_action_count || 0,
      memoryUsageCount: primaryReport?.memory_usage_count || primaryReport?.memory_metrics?.memory_usage_count || 0,
      targetAgentGames: primaryReport?.target_agent_games || 0,
      minScheduledAgentGames: primaryReport?.min_scheduled_agent_games || 0,
      agentMemoryTargetMet: primaryReport?.agent_memory_target_met_by_schedule,
      infoLeakCheckPassed: primaryReport?.info_leak_check_passed !== false,
      privateInfoLeakCount: governance.private_info_leak_count || primaryReport?.private_info_leak_count || 0,
      privateInfoLeakExamples: governance.private_info_leak_examples || primaryReport?.private_info_leak_examples || [],
      discussionCount: primaryReport?.event_metrics?.discussion_count || 0,
      llmCallCount: cost.llm_call_count || primaryReport?.llm_call_count || 0,
      totalTokens: cost.total_tokens || primaryReport?.total_tokens || 0,
      estimatedCost: cost.estimated_cost || primaryReport?.estimated_cost || 0,
      avgLlmLatency: cost.avg_llm_latency || primaryReport?.avg_llm_latency || 0,
    };
  }, [primaryReport]);

  const memoryAggregate = useMemo(() => ({
    targetAgentGames: memoryPreflight?.target_agent_games || aggregate.targetAgentGames || 0,
    minScheduledAgentGames: memoryPreflight?.min_scheduled_agent_games || aggregate.minScheduledAgentGames || 0,
    agentMemoryTargetMet: memoryPreflight?.agent_memory_target_met_by_schedule ?? aggregate.agentMemoryTargetMet,
    memoryUsageCount: aggregate.memoryUsageCount,
    currentMinRealLlmGames: memoryPreflight?.current_min_real_llm_games || 0,
    currentMaxRealLlmGames: memoryPreflight?.current_max_real_llm_games || 0,
    readyAgentCount: memoryPreflight?.ready_agent_count || 0,
    pendingAgentCount: memoryPreflight?.pending_agent_count || 0,
    totalRemainingAgentGames: memoryPreflight?.total_remaining_agent_games || 0,
    agentRosterSize: memoryPreflight?.agent_roster_size || 0,
    command: memoryPreflight?.command || REAL_LLM_MEMORY_COMMAND,
    configured: memoryPreflight?.configured,
  }), [aggregate, memoryPreflight]);

  const llmStatus = summary.llm_status || {};
  const excellenceStatus = summary.excellence_status || {};
  const ciVerdict = excellenceStatus.ci || null;
  const acceptanceVerdict = excellenceStatus.acceptance || null;
  const evidence = summary.evidence || {};
  const memoryAudit = useMemo(() => {
    const target = Number(memoryAggregate.targetAgentGames || 0);
    const scheduled = Number(memoryAggregate.minScheduledAgentGames || 0);
    const scheduleMet = target > 0 && memoryAggregate.agentMemoryTargetMet === true && scheduled >= target;
    const readyAll = memoryAggregate.agentRosterSize > 0 && memoryAggregate.readyAgentCount >= memoryAggregate.agentRosterSize;
    const realReportReady = !!(primaryReport?.use_real_llm && primaryReport?.demo_standard);

    if (!memoryPreflight && !target) {
      return {
        tone: 'amber',
        label: 'Memory preflight 未加载',
        detail: '当前只能展示报告派生信息，无法证明每个 agent 已完成 10 局真实 LLM memory。',
        scheduleMet: false,
        sourceProof: false,
      };
    }

    if (readyAll) {
      return {
        tone: 'emerald',
        label: '真实来源覆盖已达标',
        detail: `后端 preflight 显示 ${memoryAggregate.readyAgentCount}/${memoryAggregate.agentRosterSize} 个 agent 达到 ${target} 局真实 LLM。`,
        scheduleMet,
        sourceProof: true,
      };
    }

    if (scheduleMet && realReportReady) {
      return {
        tone: 'blue',
        label: '调度覆盖达标，等待来源审计',
        detail: `计划会让每个 agent 至少入场 ${scheduled} 局；当前仍有 ${memoryAggregate.pendingAgentCount} 个 agent 未达到真实来源覆盖。`,
        scheduleMet: true,
        sourceProof: false,
      };
    }

    if (scheduleMet) {
      return {
        tone: 'blue',
        label: '计划覆盖达标，真实 memory 待补齐',
        detail: `需要确认后执行 ${memoryPreflight?.required_games || 17} 局真实 LLM batch；当前剩余 ${memoryAggregate.totalRemainingAgentGames} 个 agent-game。`,
        scheduleMet: true,
        sourceProof: false,
      };
    }

    return {
      tone: 'amber',
      label: 'Memory 覆盖仍有缺口',
      detail: `当前最小调度 ${scheduled}/${target || 10}；需要确认后运行真实 LLM memory batch。`,
      scheduleMet: false,
      sourceProof: false,
    };
  }, [memoryAggregate, memoryPreflight, primaryReport?.demo_standard, primaryReport?.use_real_llm]);
  const evidenceStatus = useMemo(() => {
    if (acceptanceVerdict && !acceptanceVerdict.passed) {
      return {
        tone: 'amber',
        label: 'Acceptance 未通过',
        detail: summarizeFailedChecks(acceptanceVerdict) || acceptanceVerdict.headline || '真实 artifact 仍有阻塞',
      };
    }

    if (acceptanceVerdict?.passed) {
      return {
        tone: 'emerald',
        label: 'Acceptance 已通过',
        detail: acceptanceVerdict.headline || '真实 artifact、runtime 证明与信息隔离检查均已通过。',
      };
    }

    if (primaryReport?.use_real_llm && primaryReport?.demo_standard) {
      return {
        tone: 'emerald',
        label: '标准 Demo 证据已就绪',
        detail: `${primaryReport.report_id} · ${primaryReport.model_name || 'unknown'} · max_days=${primaryReport.max_days || '-'} · game_count=${primaryReport.game_count || 0}`,
      };
    }
    if (primaryReport) {
      return {
        tone: 'gray',
        label: '正在查看离线/历史报告',
        detail: `${primaryReport.report_id} · ${primaryReport.use_real_llm ? 'Real LLM 非标准报告' : 'FakeLLM / Offline'} · 不计入标准 Demo 验收`,
      };
    }
    if (evidence.latest_pending_game) {
      return {
        tone: 'blue',
        label: '存在真实 LLM 对局，但尚未形成标准报告',
        detail: `${evidence.latest_pending_game.game_id} · ${evidence.latest_pending_game.status || '-'} · Day ${evidence.latest_pending_game.current_day || '-'} / ${evidence.latest_pending_game.current_phase || '-'}`,
      };
    }
    if (llmStatus.configured) {
      return {
        tone: 'amber',
        label: '真实 LLM 已配置，等待标准 Demo 产出',
        detail: '需要运行 3 局 / max_workers=1 / max_days=10 的真实 LLM Demo batch。',
      };
    }
    return {
      tone: 'gray',
      label: '真实 LLM 未配置',
      detail: '当前只能查看离线/FakeLLM 报告，不能产出答辩主证据。',
    };
  }, [acceptanceVerdict, evidence.latest_pending_game, llmStatus.configured, primaryReport]);

  return (
    <div className="space-y-4">
      <WorkspaceEvidenceSummary
        laneLabel="Audit Desk"
        title="Reports / Evaluation 审计"
        subtitle="真实 LLM 报告优先展示；FakeLLM 只作为离线复核样例，不参与正式证据链。基准报告由页面显式选择，不跟随后端排序自动漂移。"
        statusLabel={evidenceStatus.label}
        statusDetail={evidenceStatus.detail}
        statusTone={evidenceStatus.tone}
        stats={[
          { label: '真实报告', value: formatNumber(summary.real_count), detail: 'use_real_llm=true', tone: 'emerald' },
          { label: '标准 Demo', value: formatNumber(summary.real_demo_count || 0), detail: 'max_days=10 · max_workers=1', tone: 'blue' },
          { label: 'Fallback', value: formatNumber(aggregate.fallbackCount), detail: `${formatPercent(aggregate.fallbackRate)} 归因待审计`, tone: aggregate.fallbackCount > 0 ? 'amber' : 'gray' },
          { label: '信息隔离', value: aggregate.infoLeakCheckPassed ? '通过' : '需复核', detail: aggregate.infoLeakCheckPassed ? 'public/player/debug 已区分' : `private_info_leak_count=${formatNumber(aggregate.privateInfoLeakCount)}`, tone: aggregate.infoLeakCheckPassed ? 'emerald' : 'rose' },
        ]}
      />

      {(ciVerdict || acceptanceVerdict) && (
        <div className="grid gap-3 md:grid-cols-2">
          <div className={`rounded-2xl border p-4 ${ciVerdict?.passed ? 'border-emerald-400/25 bg-emerald-500/10' : 'border-amber-400/25 bg-amber-500/10'}`}>
            <div className="text-xs font-semibold uppercase tracking-[0.18em] text-gray-400">CI 门禁</div>
            <div className={`mt-2 text-lg font-black ${ciVerdict?.passed ? 'text-emerald-200' : 'text-amber-200'}`}>
              {ciVerdict ? `${ciVerdict.summary} · ${Number(ciVerdict.score || 0).toFixed(2)}/${Number(ciVerdict.minimum_score || 0).toFixed(2)}` : '未加载'}
            </div>
            <div className="mt-1 text-xs leading-relaxed text-gray-400">
              {ciVerdict?.passed ? '代码级测试、构建与门禁脚本均通过。' : (summarizeFailedChecks(ciVerdict) || 'CI 阻塞详情待补充')}
            </div>
          </div>
          <div className={`rounded-2xl border p-4 ${acceptanceVerdict?.passed ? 'border-emerald-400/25 bg-emerald-500/10' : 'border-amber-400/25 bg-amber-500/10'}`}>
            <div className="text-xs font-semibold uppercase tracking-[0.18em] text-gray-400">Acceptance 验收</div>
            <div className={`mt-2 text-lg font-black ${acceptanceVerdict?.passed ? 'text-emerald-200' : 'text-amber-200'}`}>
              {acceptanceVerdict ? `${acceptanceVerdict.summary} · ${Number(acceptanceVerdict.score || 0).toFixed(2)}/${Number(acceptanceVerdict.minimum_score || 0).toFixed(2)}` : '未加载'}
            </div>
            <div className="mt-1 text-xs leading-relaxed text-gray-400">
              {acceptanceVerdict?.passed ? '当前默认基准已满足 artifact、runtime 与信息隔离要求。' : (summarizeFailedChecks(acceptanceVerdict) || 'Acceptance 阻塞详情待补充')}
            </div>
          </div>
        </div>
      )}

      <section className="arena-glass-strong overflow-hidden rounded-3xl p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <div className="arena-chip inline-flex rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em]">Evaluation Command Center</div>
            <h2 className="arena-title mt-3 text-3xl font-black text-white">Reports / Evaluation</h2>
            <p className="mt-2 max-w-3xl text-sm leading-relaxed text-gray-400">
              真实 LLM 报告优先展示；FakeLLM 仅作为离线测试证据。页面主指标始终跟随显式选中的基准报告。
            </p>
          </div>
          <ModeBadge enabled={llmStatus.configured} modelName={llmStatus.model_name} />
        </div>

        <div className="mt-5 grid gap-3 md:grid-cols-[repeat(3,minmax(0,1fr))_auto]">
          <MetricCard label="真实报告" value={formatNumber(summary.real_count)} tone="text-emerald-300" />
          <div className="relative">
            <MetricCard label="标准 Demo" value={formatNumber(summary.real_demo_count || 0)} tone="text-cyan-300" detail="max_days=10 · max_workers=1" />
            <span className="sr-only">标准 Demo {summary.real_demo_count || 0}</span>
          </div>
          <MetricCard label="离线报告" value={formatNumber(summary.offline_count)} tone="text-gray-200" />
          <label className="inline-flex items-center justify-center gap-2 rounded-2xl border border-white/10 bg-gray-950/55 px-4 py-3 text-sm text-gray-300">
            <input
              type="checkbox"
              checked={showOffline}
              onChange={(event) => setShowOffline(event.target.checked)}
              className="h-4 w-4 rounded border-gray-600 bg-gray-900"
            />
            显示离线/FakeLLM 报告
          </label>
        </div>

        {error && <div className="mt-3 text-sm text-red-300">{error}</div>}
      </section>

      {reports.length > 0 && (
        <section className="arena-glass-strong overflow-hidden rounded-3xl p-5">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Baseline Report</div>
                <h3 className="arena-title mt-1 text-2xl font-black text-white">基准报告选择</h3>
                <p className="mt-1 max-w-3xl text-sm leading-relaxed text-gray-400">
                当前页面所有主指标、门禁和 leaderboard 都以这里选中的报告为基准，不再依赖后端排序作为隐式真相。
                </p>
                {preferredBaselineReportId && (
                  <p className="mt-1 text-xs uppercase tracking-[0.18em] text-gray-500">
                    默认基准：{preferredBaselineReportId}
                  </p>
                )}
              </div>
            <label className="flex min-w-[280px] flex-col gap-2 text-sm text-gray-300">
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-gray-500">Active Baseline</span>
              <select
                aria-label="选择基准报告"
                value={primaryReport?.report_id || ''}
                onChange={(event) => setSelectedReportId(event.target.value)}
                className="rounded-2xl border border-white/10 bg-gray-950/80 px-4 py-3 text-sm font-semibold text-white outline-none"
              >
                {reports.map(report => (
                  <option key={report.report_id} value={report.report_id}>
                    {report.report_id} · {report.use_real_llm ? 'Real LLM' : 'Offline'} · games {report.game_count || 0}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="mt-5 grid gap-3 lg:grid-cols-2">
            {baselineReports.slice(0, 6).map(report => {
              const isSelected = report.report_id === primaryReport?.report_id;
              return (
                <button
                  key={report.report_id}
                  type="button"
                  onClick={() => setSelectedReportId(report.report_id)}
                  className={`rounded-2xl border p-4 text-left text-sm transition ${
                    isSelected
                      ? 'border-cyan-300/45 bg-cyan-500/15 text-cyan-50 shadow-lg'
                      : 'border-white/10 bg-black/20 text-gray-200 hover:border-cyan-300/25 hover:bg-gray-900/65'
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-cyan-200">{report.report_id}</span>
                    <span className={`rounded-full border px-2 py-0.5 text-xs ${
                      report.demo_standard
                        ? 'border-emerald-400/25 bg-emerald-500/10 text-emerald-100'
                        : 'border-gray-500/25 bg-gray-700/40 text-gray-200'
                    }`}>
                      {report.demo_standard ? '标准 Demo' : '非标准'}
                    </span>
                    {report.report_id === preferredBaselineReportId && (
                      <span className="rounded-full border border-blue-300/25 bg-blue-500/15 px-2 py-0.5 text-xs text-blue-100">
                        默认基准
                      </span>
                    )}
                    {isSelected && (
                      <span className="rounded-full border border-cyan-300/25 bg-cyan-500/15 px-2 py-0.5 text-xs text-cyan-100">
                        当前基准
                      </span>
                    )}
                  </div>
                  <div className="mt-2 text-xs text-gray-400">
                    {report.use_real_llm ? 'Real LLM' : 'Offline'} · {report.model_name || 'unknown'} · games {report.game_count || 0} · success {report.success_count || report.completed_game_count || 0} · max_days {report.max_days || '-'}
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      )}

      <section className="arena-glass-strong overflow-hidden rounded-3xl p-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Evidence Readiness</div>
            <h3 className="arena-title mt-1 text-2xl font-black text-white">标准 Demo 证据状态</h3>
            <p className="mt-1 max-w-3xl text-sm leading-relaxed text-gray-400">
              先判断真实对局是否完成归档，再判断是否形成符合 `max_days=10 / game_count=3 / max_workers=1` 的评审标准报告。
            </p>
          </div>
          <EvidenceStatusBadge tone={evidenceStatus.tone} label={evidenceStatus.label} detail={evidenceStatus.detail} />
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <MetricCard label="真实对局" value={formatNumber(evidence.real_game_count)} tone="text-cyan-300" />
          <MetricCard label="完成证据局" value={formatNumber(evidence.completed_game_count)} tone={evidence.completed_game_count > 0 ? 'text-emerald-300' : 'text-amber-300'} />
          <MetricCard label="待归档真实局" value={formatNumber(evidence.pending_game_count)} tone={evidence.pending_game_count > 0 ? 'text-blue-300' : 'text-gray-200'} />
          <MetricCard label="标准报告" value={formatNumber(summary.real_demo_count || 0)} tone={(summary.real_demo_count || 0) > 0 ? 'text-emerald-300' : 'text-amber-300'} />
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-4">
          <GatePill label="Game Count" passed={aggregate.games >= 3} value={`${formatNumber(aggregate.games)} / 3`} />
          <GatePill label="Success Count" passed={aggregate.successGames >= 3} value={`${formatNumber(aggregate.successGames)} / 3`} />
          <GatePill label="Max Days" passed={aggregate.maxDays === 10} value={aggregate.maxDays || '-'} />
          <GatePill label="Workers" passed={aggregate.maxWorkers === 1} value={aggregate.maxWorkers || '-'} />
        </div>

        {!primaryReport && evidence.latest_pending_game && (
          <div className="mt-4 rounded-2xl border border-blue-400/20 bg-blue-500/10 p-4">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <div className="text-sm font-semibold text-blue-100">最近真实 LLM 运行痕迹</div>
                <div className="mt-1 font-mono text-sm text-white">{evidence.latest_pending_game.game_id}</div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm lg:grid-cols-4">
                <div className="rounded-lg bg-black/20 px-3 py-2 text-gray-100">状态：{evidence.latest_pending_game.status || '-'}</div>
                <div className="rounded-lg bg-black/20 px-3 py-2 text-gray-100">阶段：Day {evidence.latest_pending_game.current_day || '-'} · {evidence.latest_pending_game.current_phase || '-'}</div>
                <div className="rounded-lg bg-black/20 px-3 py-2 text-gray-100">模型：{evidence.latest_pending_game.config?.model_name || 'unknown'}</div>
                <div className="rounded-lg bg-black/20 px-3 py-2 text-gray-100">启动：{formatDateTime(evidence.latest_pending_game.started_at)}</div>
              </div>
            </div>
          </div>
        )}
      </section>

      {primaryReport ? (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-9">
            <MetricCard label="对局数" value={formatNumber(aggregate.games)} />
            <MetricCard label="完成局" value={formatNumber(aggregate.successGames)} tone={aggregate.successGames >= 3 ? 'text-emerald-300' : 'text-amber-300'} />
            <MetricCard label="max_days" value={formatNumber(aggregate.maxDays)} tone={aggregate.maxDays === 10 ? 'text-emerald-300' : 'text-amber-300'} />
            <MetricCard label="并发" value={formatNumber(aggregate.maxWorkers)} tone={aggregate.maxWorkers === 1 ? 'text-emerald-300' : 'text-amber-300'} />
            <MetricCard label="平均天数" value={Number(aggregate.avgDays || 0).toFixed(1)} tone="text-cyan-300" />
            <MetricCard label="Fallback" value={formatPercent(aggregate.fallbackRate)} tone="text-amber-300" />
            <MetricCard label="Token" value={formatNumber(aggregate.totalTokens)} tone="text-emerald-300" />
            <MetricCard label="费用" value={formatCost(aggregate.estimatedCost)} tone="text-red-300" />
            <MetricCard label="延迟(ms)" value={formatNumber(aggregate.avgLlmLatency)} tone="text-blue-300" />
          </div>

          <section className="arena-glass-strong overflow-hidden rounded-3xl">
            <div className="border-b border-white/10 bg-black/20 p-5">
              <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <div>
                <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Primary Evidence Report</div>
                <h3 className="arena-title mt-1 text-2xl font-black text-white">{primaryReport.report_id}</h3>
                <p className="mt-1 text-sm text-gray-400">
                  {primaryReport.use_real_llm ? 'Real LLM' : 'FakeLLM / Offline'} · {primaryReport.model_name || 'unknown model'} · {primaryReport.demo_standard ? '标准 Demo 证据' : '非标准/历史报告'}
                </p>
              </div>
              <div className="rounded-2xl border border-white/10 bg-gray-950/55 px-4 py-3 text-sm text-gray-400">
                Leaderboard：{primaryReport.has_leaderboard ? '已生成' : '缺失'} · Markdown：{primaryReport.has_markdown ? '已生成' : '缺失'}
              </div>
              </div>
            </div>

            <div className="p-5">
            <div className="grid grid-cols-2 gap-3 text-sm lg:grid-cols-5">
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">模型：{primaryReport.model_name || 'unknown'}</div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">game_count：{formatNumber(primaryReport.game_count)}</div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">max_days：{formatNumber(primaryReport.max_days)}</div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">max_workers：{formatNumber(primaryReport.max_workers)}</div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">生成时间：{formatDateTime(primaryReport.generated_at || primaryReport.updated_at)}</div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">讨论事件：{formatNumber(aggregate.discussionCount)}</div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">LLM 调用：{formatNumber(aggregate.llmCallCount)}</div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">Fallback 次数：{formatNumber(aggregate.fallbackCount)}</div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">Invalid Action：{formatNumber(aggregate.invalidActionCount)}</div>
              <div className={`rounded-2xl border border-white/10 bg-black/25 p-3 ${aggregate.infoLeakCheckPassed ? 'text-emerald-300' : 'text-red-300'}`}>
                信息隔离：{aggregate.infoLeakCheckPassed ? '通过' : `需复核 (${formatNumber(aggregate.privateInfoLeakCount)})`}
              </div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200">Memory Usage：{formatNumber(aggregate.memoryUsageCount)}</div>
              <div className={`rounded-2xl border border-white/10 bg-black/25 p-3 ${
                aggregate.targetAgentGames === 0 || aggregate.agentMemoryTargetMet ? 'text-emerald-300' : 'text-amber-300'
              }`}>
                Agent 记忆覆盖：{aggregate.targetAgentGames > 0
                  ? `${formatNumber(aggregate.minScheduledAgentGames)} / ${formatNumber(aggregate.targetAgentGames)}`
                  : 'Demo 覆盖'}
              </div>
              <div className="rounded-2xl border border-white/10 bg-black/25 p-3 text-gray-200 md:col-span-2">报告生成：{formatDateTime(primaryReport.generated_at || primaryReport.updated_at)}</div>
            </div>

            <RuntimeAttestationPanel report={primaryReport} />
            <InfoLeakEvidencePanel examples={aggregate.privateInfoLeakExamples} />

            <div className="mt-5 overflow-hidden rounded-2xl border border-white/10 bg-black/20">
              <div className="border-b border-white/10 px-4 py-3 text-sm font-semibold text-white">Leaderboard Snapshot</div>
              <div className="overflow-auto">
              <table className="min-w-full text-left text-sm">
                <thead className="text-xs uppercase text-gray-500">
                  <tr>
                    <th className="px-4 py-3">Agent</th>
                    <th className="px-4 py-3">局数</th>
                    <th className="px-4 py-3">胜率</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/10">
                  {(primaryReport.top_agents || []).map(agent => (
                    <tr key={agent.agent_id} className="text-gray-200">
                      <td className="px-4 py-3 font-mono text-cyan-100">{agent.agent_id}</td>
                      <td className="px-4 py-3">{agent.games_played}</td>
                      <td className="px-4 py-3 text-emerald-200">{formatPercent(agent.win_rate)}</td>
                    </tr>
                  ))}
                  {(!primaryReport.top_agents || primaryReport.top_agents.length === 0) && (
                    <tr>
                      <td colSpan="3" className="px-4 py-4 text-gray-400">暂无 leaderboard 数据。</td>
                    </tr>
                  )}
                </tbody>
              </table>
              </div>
            </div>
            </div>
          </section>

          <MemoryTruthAuditSection aggregate={memoryAggregate} memoryAudit={memoryAudit} />
        </>
      ) : (
        <>
          <section className="arena-glass-strong rounded-3xl border border-amber-500/30 p-5 text-amber-100">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <div className="text-xs font-semibold uppercase tracking-[0.22em] text-amber-200">Evidence Gap</div>
                <h3 className="arena-title mt-1 text-2xl font-black text-white">标准 Demo 报告缺失</h3>
                <p className="mt-2 text-sm leading-relaxed text-amber-100/85">
                  {isLoading ? '正在加载报告...' : '尚未找到符合 max_days=10 的真实 LLM 标准 Demo 报告。请在确认 API 调用成本后运行真实 LLM Demo batch。'}
                </p>
              </div>
              <EvidenceStatusBadge tone="amber" label="等待人工执行" detail="外部 API 调用前必须确认费用与数据写入风险" />
            </div>
            <div className="mt-4">
              <CommandBlock command={REAL_LLM_DEMO_COMMAND} />
            </div>
          </section>
          <MemoryTruthAuditSection aggregate={memoryAggregate} memoryAudit={memoryAudit} />
        </>
      )}
    </div>
  );
};

export default ReportsPage;
