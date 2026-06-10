import { useState } from 'react';

const formatNumber = (value) => Number(value || 0).toLocaleString();
const formatCost = (value) => `¥${Number(value || 0).toFixed(4)}`;
const formatLatency = (value) => `${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })} ms`;

const getLatencyStatus = (latencyMs) => {
  const latency = Number(latencyMs || 0);
  if (latency === 0) return { label: '待采样', tone: 'text-gray-300', bar: 'bg-gray-500', width: '12%' };
  if (latency <= 1800) return { label: '健康', tone: 'text-emerald-300', bar: 'bg-emerald-400', width: '72%' };
  if (latency <= 5000) return { label: '关注', tone: 'text-amber-300', bar: 'bg-amber-400', width: '48%' };
  return { label: '高延迟', tone: 'text-rose-300', bar: 'bg-rose-400', width: '28%' };
};

const getCostStatus = (cost) => {
  const estimatedCost = Number(cost || 0);
  if (estimatedCost === 0) return { label: '无费用样本', tone: 'text-gray-300' };
  if (estimatedCost <= 1) return { label: '预算健康', tone: 'text-emerald-300' };
  if (estimatedCost <= 5) return { label: '预算关注', tone: 'text-amber-300' };
  return { label: '预算高压', tone: 'text-rose-300' };
};

const getTokenMix = (llmStats) => {
  const promptTokens = Number(llmStats.total_prompt_tokens || 0);
  const completionTokens = Number(llmStats.total_completion_tokens || 0);
  const totalTokens = promptTokens + completionTokens || Number(llmStats.total_tokens || 0);
  const promptRatio = totalTokens > 0 ? Math.round((promptTokens / totalTokens) * 100) : 0;
  const completionRatio = totalTokens > 0 ? Math.max(0, 100 - promptRatio) : 0;
  return { promptTokens, completionTokens, totalTokens, promptRatio, completionRatio };
};

const getAuditReadiness = (llmStats) => {
  const speechCount = llmStats.representative_speeches?.length || 0;
  const voteCount = llmStats.key_vote_explanations?.length || 0;
  const fallbackCount = Number(llmStats.fallback_count || 0);
  const evidenceCount = speechCount + voteCount;

  if (fallbackCount > 0) {
    return {
      label: '需复核',
      detail: `${fallbackCount} 次 fallback 需要追踪原因`,
      tone: 'border-amber-400/25 bg-amber-500/10 text-amber-200',
    };
  }

  if (evidenceCount >= 2) {
    return {
      label: '证据充分',
      detail: `${evidenceCount} 条代表性证据可用于复盘`,
      tone: 'border-emerald-400/25 bg-emerald-500/10 text-emerald-200',
    };
  }

  return {
    label: '证据不足',
    detail: '等待更多发言或投票理由样本',
    tone: 'border-gray-500/25 bg-gray-500/10 text-gray-300',
  };
};

const MetricCard = ({ label, value, detail, tone = 'text-white' }) => (
  <div className="arena-sheen rounded-2xl border border-white/10 bg-white/[0.055] p-3">
    <div className="text-[11px] uppercase tracking-[0.18em] text-gray-500">{label}</div>
    <div className={`mt-1 text-lg font-black ${tone}`}>{value}</div>
    {detail && <div className="mt-1 text-xs leading-relaxed text-gray-400">{detail}</div>}
  </div>
);

export const LLMStatsPanel = ({ llmStats, viewMode }) => {
  const [isExpanded, setIsExpanded] = useState(false);

  // 只在调试模式显示完整信息
  if (viewMode !== 'debug') {
    return null;
  }

  if (!llmStats) {
    return null;
  }

  const latencyStatus = getLatencyStatus(llmStats.average_latency_ms);
  const costStatus = getCostStatus(llmStats.estimated_cost);
  const tokenMix = getTokenMix(llmStats);
  const auditReadiness = getAuditReadiness(llmStats);
  const callCount = Number(llmStats.llm_call_count || 0);

  return (
    <div className="arena-glass-strong mb-4 overflow-hidden rounded-3xl">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full p-4 text-left transition-colors hover:bg-white/[0.04]"
      >
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="arena-chip inline-flex rounded-full px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.22em]">Debug Only</div>
            <h2 className="arena-title mt-2 text-2xl font-black text-white">LLM Ops Console</h2>
            <p className="mt-1 text-sm text-gray-400">成本、延迟、证据样本与 fallback 透明性总览</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-cyan-400/25 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-200">
              {callCount} 次调用
            </span>
            <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${auditReadiness.tone}`}>
              {auditReadiness.label}
            </span>
            <span className={`text-gray-400 transition-transform duration-300 ${isExpanded ? 'rotate-180' : ''}`}>
              ▼
            </span>
          </div>
        </div>
      </button>

      {isExpanded && (
        <div className="space-y-4 border-t border-white/10 p-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Model" value={llmStats.model_used || 'unknown'} detail="本局实际调用模型" tone="text-cyan-300" />
            <MetricCard label="Tokens" value={formatNumber(tokenMix.totalTokens)} detail={`${formatNumber(callCount)} 次调用累计`} tone="text-emerald-300" />
            <MetricCard label="Latency" value={formatLatency(llmStats.average_latency_ms)} detail={latencyStatus.label} tone={latencyStatus.tone} />
            <MetricCard label="Cost" value={formatCost(llmStats.estimated_cost)} detail={costStatus.label} tone={costStatus.tone} />
          </div>

          <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_300px]">
            <div className="rounded-2xl border border-white/10 bg-black/25 p-4">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-white">Token Mix</h3>
                  <p className="mt-1 text-xs text-gray-500">输入上下文与输出推理的比例，用于判断 prompt 成本压力。</p>
                </div>
                <div className="text-right font-mono text-xs text-gray-400">
                  {tokenMix.promptRatio}% / {tokenMix.completionRatio}%
                </div>
              </div>
              <div className="mt-4 h-3 overflow-hidden rounded-full bg-gray-900">
                <div className="h-full bg-gradient-to-r from-cyan-400 to-emerald-400" style={{ width: `${tokenMix.promptRatio}%` }} />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-sm">
                <div className="rounded-xl bg-cyan-500/10 p-3">
                  <div className="text-xs text-cyan-200">输入 Token</div>
                  <div className="mt-1 font-mono text-cyan-100">{formatNumber(tokenMix.promptTokens)}</div>
                </div>
                <div className="rounded-xl bg-emerald-500/10 p-3">
                  <div className="text-xs text-emerald-200">输出 Token</div>
                  <div className="mt-1 font-mono text-emerald-100">{formatNumber(tokenMix.completionTokens)}</div>
                </div>
              </div>
            </div>

            <div className="rounded-2xl border border-white/10 bg-black/25 p-4">
              <h3 className="text-sm font-bold text-white">Operational Health</h3>
              <div className="mt-3 space-y-3">
                <div>
                  <div className="flex justify-between text-xs">
                    <span className="text-gray-400">Latency SLA</span>
                    <span className={latencyStatus.tone}>{latencyStatus.label}</span>
                  </div>
                  <div className="mt-2 h-2 overflow-hidden rounded-full bg-gray-900">
                    <div className={`h-full ${latencyStatus.bar}`} style={{ width: latencyStatus.width }} />
                  </div>
                </div>
                <div className={`rounded-xl border p-3 text-xs leading-relaxed ${auditReadiness.tone}`}>
                  <div className="font-bold">{auditReadiness.label}</div>
                  <div className="mt-1 opacity-85">{auditReadiness.detail}</div>
                </div>
              </div>
            </div>
          </div>

          {llmStats.representative_speeches && llmStats.representative_speeches.length > 0 && (
            <div>
              <h3 className="text-sm font-bold text-gray-200 mb-2">Representative Speeches</h3>
              <div className="space-y-2">
                {llmStats.representative_speeches.map((speech, index) => (
                  <div key={index} className="rounded-2xl border border-white/10 bg-gray-950/40 p-3 text-sm">
                    <div className="text-gray-500 text-xs mb-1">样本 #{index + 1}</div>
                    <div className="leading-relaxed text-gray-200">{speech.message}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {llmStats.key_vote_explanations && llmStats.key_vote_explanations.length > 0 && (
            <div>
              <h3 className="text-sm font-bold text-gray-200 mb-2">Key Vote Explanations</h3>
              <div className="space-y-2">
                {llmStats.key_vote_explanations.map((vote, index) => (
                  <div key={index} className="rounded-2xl border border-white/10 bg-gray-950/40 p-3 text-sm">
                    <div className="text-gray-500 text-xs mb-1">理由 #{index + 1}</div>
                    <div className="leading-relaxed text-gray-200">{vote.reason}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-amber-400/25 bg-amber-500/10 p-3 text-xs text-amber-100">
            <p className="font-bold">Debug Visibility Guard</p>
            <p className="mt-1 leading-relaxed text-amber-100/80">
              此面板仅在 debug 模式可见；费用为估算值，fallback 与证据样本用于人工审计，不进入普通 public timeline。
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default LLMStatsPanel;
