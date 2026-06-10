import { getPhaseLabel } from '../utils/constants';

const ACTION_LABELS = {
  act: { label: '行动中', code: 'ACT' },
  speak: { label: '发言中', code: 'SPK' },
  vote: { label: '投票中', code: 'VTE' },
  advance: { label: '推进阶段', code: 'ADV' },
  idle: { label: '等待中', code: 'IDL' },
};

const OperationShell = ({ tone = 'indigo', title, subtitle, meta, children }) => {
  const tones = {
    indigo: 'border-cyan-400/25 bg-cyan-500/10',
    red: 'border-red-400/35 bg-red-500/10',
  };

  return (
    <div className={`arena-sheen mb-4 overflow-hidden rounded-2xl border p-3 shadow-xl ${tones[tone] || tones.indigo}`}>
      <div className="flex items-start gap-3">
        <div className={`mt-1 h-3 w-3 flex-shrink-0 rounded-full ${
          tone === 'red' ? 'bg-red-300 shadow-[0_0_18px_rgba(252,165,165,0.65)]' : 'bg-cyan-300 shadow-[0_0_18px_rgba(103,232,249,0.65)]'
        }`} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`text-sm font-black ${tone === 'red' ? 'text-red-100' : 'text-white'}`}>{title}</span>
            {meta && (
              <span className="rounded-full border border-white/10 bg-black/25 px-2 py-0.5 text-[11px] font-semibold text-gray-300">
                {meta}
              </span>
            )}
          </div>
          {subtitle && <div className={`mt-1 text-xs ${tone === 'red' ? 'text-red-100/80' : 'text-gray-400'}`}>{subtitle}</div>}
        </div>
        {children}
      </div>
    </div>
  );
};

const ProgressDots = () => (
  <div className="flex gap-1 pt-1" aria-label="运行中">
    {[0, 1, 2].map((i) => (
      <div
        key={i}
        className="h-2 w-2 rounded-full bg-cyan-300 animate-bounce"
        style={{ animationDelay: `${i * 150}ms` }}
      />
    ))}
  </div>
);

const AutoPlayStatus = ({ isAutoPlaying, currentStep, llmCalls, phase }) => {
  if (!isAutoPlaying) return null;

  const action = ACTION_LABELS[currentStep?.action] || ACTION_LABELS.idle;
  const playerLabel = currentStep?.playerId
    ? `P${String(currentStep.playerId).replace('player_', '')}`
    : null;

  return (
    <OperationShell
      title="自动运行中"
      subtitle={[
        phase ? getPhaseLabel(phase) : null,
        llmCalls > 0 ? `LLM 调用 ${llmCalls} 次` : null,
      ].filter(Boolean).join(' · ')}
      meta={playerLabel ? `${action.code} · ${playerLabel} · ${action.label}` : `${action.code} · ${action.label}`}
    >
      <ProgressDots />
    </OperationShell>
  );
};

export const RunStatusBanner = ({ run }) => {
  if (!run?.active && !run?.error) return null;

  const action = ACTION_LABELS[run.type] || ACTION_LABELS.idle;
  const playerLabel = run.playerId ? `P${String(run.playerId).replace('player_', '')}` : null;
  const progress = run.total > 0 ? `${run.completed}/${run.total}` : null;

  if (run.error) {
    return (
      <OperationShell
        tone="red"
        title="操作失败"
        subtitle={run.error}
        meta="需要人工复核"
      />
    );
  }

  return (
    <OperationShell
      title={run.label || '正在执行'}
      subtitle="真实 LLM 响应可能需要几十秒，请保持页面开启"
      meta={[
        action.code,
        playerLabel,
        action.label,
        progress,
      ].filter(Boolean).join(' · ')}
    >
      <ProgressDots />
    </OperationShell>
  );
};

export default AutoPlayStatus;
