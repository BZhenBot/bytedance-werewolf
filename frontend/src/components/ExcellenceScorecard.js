import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiFetch, ENDPOINTS } from '../api';
import { summarizeRealHistoryGames } from '../utils/realLlmEvidence';

const REAL_LLM_MEMORY_COMMAND = 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10';

const toneStyles = {
  ready: {
    card: 'border-emerald-400/25 bg-emerald-500/10',
    dot: 'bg-emerald-400',
    text: 'text-emerald-200',
    label: '达标',
  },
  pending: {
    card: 'border-amber-400/25 bg-amber-500/10',
    dot: 'bg-amber-400',
    text: 'text-amber-200',
    label: '待验收',
  },
  blocked: {
    card: 'border-red-400/25 bg-red-500/10',
    dot: 'bg-red-400',
    text: 'text-red-200',
    label: '阻塞',
  },
  neutral: {
    card: 'border-gray-500/25 bg-gray-700/25',
    dot: 'bg-gray-400',
    text: 'text-gray-200',
    label: '观察',
  },
};

const countStandardReports = (reports = []) => (
  reports.filter(report => (
    report.use_real_llm === true &&
    report.demo_standard === true &&
    Number(report.max_days || 0) === 10 &&
    Number(report.game_count || 0) >= 3 &&
    Number(report.success_count || report.completed_game_count || 0) >= 3
  )).length
);

const summarizeFailedChecks = (report) => (
  (report?.failed_checks || [])
    .slice(0, 2)
    .map(item => `${item.check_id}: ${item.detail}`)
    .join('；')
);

const buildDimensions = ({ llmStatus, reportsData, historySummary, preflight, excellence }) => {
  const standardReportCount = Math.max(
    countStandardReports(reportsData.reports || []),
    Number(reportsData.real_demo_count || 0)
  );
  const completedRealGames = historySummary.completedEvidenceGames.length;
  const preflightReady = preflight.safety_confirmation_required && preflight.no_auto_execute;
  const ciPassed = excellence?.ci?.passed === true;
  const acceptancePassed = excellence?.acceptance?.passed === true;
  const acceptanceFailed = (excellence?.acceptance?.failed_count || 0) > 0;
  const memoryPlanReady = (
    Number(preflight.required_games || 0) === 17 &&
    Number(preflight.max_days || 0) === 10 &&
    Number(preflight.max_workers || 0) === 1 &&
    Number(preflight.target_agent_games || 0) === 10 &&
    preflight.agent_memory_target_met_by_schedule === true
  );
  const memoryCoverageReady = (
    Number(preflight.agent_roster_size || 0) > 0 &&
    Number(preflight.ready_agent_count || 0) >= Number(preflight.agent_roster_size || 0)
  );

  return [
    {
      id: 'business_value',
      title: '业务价值',
      status: acceptancePassed ? 'ready' : (standardReportCount > 0 ? 'pending' : 'pending'),
      metric: standardReportCount > 0 ? `${standardReportCount} 份标准报告` : `${completedRealGames} 个完成证据局`,
      detail: acceptancePassed
        ? 'Acceptance 证据已闭环'
        : standardReportCount > 0
          ? '标准报告已存在，但 acceptance 仍有阻塞'
          : '等待真实 Demo 产出',
    },
    {
      id: 'architecture',
      title: '架构稳健',
      status: 'ready',
      metric: 'Harness + API',
      detail: '统一 Agent / 契约边界',
    },
    {
      id: 'quality',
      title: '质量证明',
      status: ciPassed ? 'ready' : 'blocked',
      metric: ciPassed ? `CI ${Number(excellence?.ci?.score || 0).toFixed(0)}` : 'CI 待修复',
      detail: ciPassed
        ? '测试 / 构建 / 门禁通过'
        : (summarizeFailedChecks(excellence?.ci) || 'CI 尚未通过'),
    },
    {
      id: 'security',
      title: '安全合规',
      status: preflightReady ? 'ready' : 'blocked',
      metric: preflightReady ? '确认机制已启用' : '确认机制缺失',
      detail: '真实调用不自动执行',
    },
    {
      id: 'observability',
      title: '可观测性',
      status: llmStatus.configured ? 'ready' : 'pending',
      metric: llmStatus.configured ? `${Number(llmStatus.total_tokens || 0).toLocaleString()} tokens` : 'LLM 未配置',
      detail: `调用 ${Number(llmStatus.llm_call_count || 0).toLocaleString()} · 延迟 ${Number(llmStatus.average_latency_ms || 0).toFixed(0)}ms`,
    },
    {
      id: 'delivery',
      title: '交付可预测',
      status: memoryPlanReady ? 'ready' : 'pending',
      metric: `${preflight.required_games || 17} 局计划`,
      detail: `max_days=${preflight.max_days || 10} · workers=${preflight.max_workers || 1}`,
    },
    {
      id: 'governance',
      title: '治理机制',
      status: acceptancePassed ? 'ready' : acceptanceFailed ? 'blocked' : 'pending',
      metric: acceptancePassed ? 'Acceptance 通过' : acceptanceFailed ? 'Acceptance 阻塞' : 'Acceptance 待运行',
      detail: acceptancePassed
        ? 'artifact / 信息隔离 / runtime 证明一致'
        : (summarizeFailedChecks(excellence?.acceptance) || '等待 acceptance 结果'),
    },
    {
      id: 'evolution',
      title: '持续演进',
      status: memoryCoverageReady ? 'ready' : 'pending',
      metric: `${preflight.ready_agent_count || 0}/${preflight.agent_roster_size || 20} Agent`,
      detail: memoryCoverageReady ? `目标 ${preflight.target_agent_games || 10} 局/Agent` : '等待真实 memory 覆盖',
    },
  ];
};

const DimensionTile = ({ dimension }) => {
  const tone = toneStyles[dimension.status] || toneStyles.neutral;
  return (
    <div className={`rounded-lg border p-3 ${tone.card}`}>
      <div className="flex items-center justify-between gap-2">
        <div className="text-sm font-semibold text-white">{dimension.title}</div>
        <span className={`inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-[11px] font-semibold ${tone.text} bg-black/20`}>
          <span className={`h-1.5 w-1.5 rounded-full ${tone.dot}`} />
          {tone.label}
        </span>
      </div>
      <div className={`mt-2 text-lg font-bold ${tone.text}`}>{dimension.metric}</div>
      <div className="mt-1 text-xs leading-relaxed text-gray-400">{dimension.detail}</div>
    </div>
  );
};

const ExcellenceScorecard = ({ onOpenReports }) => {
  const [state, setState] = useState({
    isLoading: true,
    error: '',
    llmStatus: {},
    reportsData: { reports: [], real_demo_count: 0 },
    historySummary: { realGames: [], completedEvidenceGames: [], pendingGames: [] },
    preflight: {},
    excellence: null,
  });

  const loadScorecard = useCallback(async () => {
    setState(prev => ({ ...prev, isLoading: true, error: '' }));
    try {
      const reportParams = new URLSearchParams({
        real_llm_only: 'true',
        demo_standard_only: 'true',
        limit: '20',
      }).toString();
      const historyParams = new URLSearchParams({
        limit: '20',
        include_test_data: 'false',
        real_llm_only: 'true',
      }).toString();
      const [llmStatus, reportsData, historyData, preflight] = await Promise.all([
        apiFetch(ENDPOINTS.llmStatus()),
        apiFetch(ENDPOINTS.reports(reportParams)),
        apiFetch(ENDPOINTS.historyGames(historyParams)),
        apiFetch(ENDPOINTS.realLlmMemoryPreflight()),
      ]);

      setState({
        isLoading: false,
        error: '',
        llmStatus,
        reportsData,
        historySummary: summarizeRealHistoryGames(historyData.games || []),
        preflight,
        excellence: reportsData.excellence_status || null,
      });
    } catch (err) {
      setState(prev => ({
        ...prev,
        isLoading: false,
        error: err.message,
      }));
    }
  }, []);

  useEffect(() => { loadScorecard(); }, [loadScorecard]);

  const dimensions = useMemo(() => buildDimensions(state), [state]);
  const readyCount = dimensions.filter(item => item.status === 'ready').length;
  const score = state.excellence?.acceptance?.score ?? Math.round((readyCount / dimensions.length) * 100);
  const ciVerdict = state.excellence?.ci || null;
  const acceptanceVerdict = state.excellence?.acceptance || null;
  const standardReportCount = Math.max(
    countStandardReports(state.reportsData.reports || []),
    Number(state.reportsData.real_demo_count || 0)
  );

  if (state.isLoading) {
    return (
      <div className="rounded-lg border border-gray-700 bg-gray-950/50 p-4 text-sm text-gray-300">
        正在加载卓越验收看板...
      </div>
    );
  }

  if (state.error) {
    return (
      <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
        卓越验收看板加载失败：{state.error}
      </div>
    );
  }

  return (
    <section className="rounded-lg border border-gray-700 bg-gray-950/55 p-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wide text-cyan-300">Enterprise Excellence Gate</div>
          <h3 className="mt-1 text-xl font-bold text-white">8 维卓越验收看板</h3>
          <div className="mt-1 text-sm text-gray-400">
            Real LLM · {state.llmStatus.model_name || 'unknown'} · 标准报告 {standardReportCount} · Memory 目标 {state.preflight.target_agent_games || 10} 局/Agent
          </div>
        </div>
        <div className="min-w-[180px] rounded-lg border border-cyan-400/20 bg-cyan-500/10 p-3">
          <div className="flex items-end justify-between gap-3">
            <div>
              <div className="text-xs text-cyan-100/70">Acceptance 真实验收</div>
              <div className={`mt-1 text-2xl font-bold ${acceptanceVerdict?.passed ? 'text-cyan-200' : 'text-amber-200'}`}>{score}</div>
            </div>
            <div className={`pb-1 text-sm ${acceptanceVerdict?.passed ? 'text-cyan-100/80' : 'text-amber-100/80'}`}>
              {acceptanceVerdict ? (acceptanceVerdict.passed ? '已通过' : `${acceptanceVerdict.failed_count} 项阻塞`) : `${readyCount}/8 达标`}
            </div>
          </div>
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-black/30">
            <div className="h-full rounded-full bg-cyan-300" style={{ width: `${score}%` }} />
          </div>
        </div>
      </div>

      {(ciVerdict || acceptanceVerdict) && (
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <div className={`rounded-lg border p-3 ${ciVerdict?.passed ? 'border-emerald-400/25 bg-emerald-500/10' : 'border-amber-400/25 bg-amber-500/10'}`}>
            <div className="text-xs uppercase tracking-wide text-gray-400">CI 门禁</div>
            <div className={`mt-2 text-lg font-bold ${ciVerdict?.passed ? 'text-emerald-200' : 'text-amber-200'}`}>
              {ciVerdict ? `${ciVerdict.summary} · ${Number(ciVerdict.score || 0).toFixed(2)}/${Number(ciVerdict.minimum_score || 0).toFixed(2)}` : '未加载'}
            </div>
            <div className="mt-1 text-xs text-gray-400">
              {ciVerdict?.passed ? '代码结构、测试、构建与门禁脚本已通过。' : (summarizeFailedChecks(ciVerdict) || 'CI 阻塞详情待补充')}
            </div>
          </div>
          <div className={`rounded-lg border p-3 ${acceptanceVerdict?.passed ? 'border-emerald-400/25 bg-emerald-500/10' : 'border-amber-400/25 bg-amber-500/10'}`}>
            <div className="text-xs uppercase tracking-wide text-gray-400">Acceptance 验收</div>
            <div className={`mt-2 text-lg font-bold ${acceptanceVerdict?.passed ? 'text-emerald-200' : 'text-amber-200'}`}>
              {acceptanceVerdict ? `${acceptanceVerdict.summary} · ${Number(acceptanceVerdict.score || 0).toFixed(2)}/${Number(acceptanceVerdict.minimum_score || 0).toFixed(2)}` : '未加载'}
            </div>
            <div className="mt-1 text-xs text-gray-400">
              {acceptanceVerdict?.passed ? '真实 artifact、runtime 证明与信息隔离检查均已闭环。' : (summarizeFailedChecks(acceptanceVerdict) || 'Acceptance 阻塞详情待补充')}
            </div>
          </div>
        </div>
      )}

      <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {dimensions.map(dimension => (
          <DimensionTile key={dimension.id} dimension={dimension} />
        ))}
      </div>

      <div className="mt-4 grid gap-3 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="overflow-x-auto rounded-md bg-black/25 p-3 font-mono text-xs text-gray-200">
          {REAL_LLM_MEMORY_COMMAND}
        </div>
        <button
          type="button"
          onClick={onOpenReports}
          className="rounded-md border border-cyan-400/30 bg-cyan-500/10 px-4 py-2 text-sm font-semibold text-cyan-100 hover:bg-cyan-500/20"
        >
          查看 Reports
        </button>
      </div>
    </section>
  );
};

export default ExcellenceScorecard;
