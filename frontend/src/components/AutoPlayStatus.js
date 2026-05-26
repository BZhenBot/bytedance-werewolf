import { getPhaseLabel } from '../utils/constants';

const ACTION_LABELS = {
  act: { label: '行动中', icon: '🎯', color: 'text-purple-400' },
  speak: { label: '发言中', icon: '💬', color: 'text-cyan-400' },
  vote: { label: '投票中', icon: '🗳️', color: 'text-orange-400' },
  advance: { label: '推进阶段', icon: '⏭️', color: 'text-blue-400' },
  idle: { label: '等待中', icon: '⏸️', color: 'text-gray-400' },
};

const AutoPlayStatus = ({ isAutoPlaying, currentStep, llmCalls, phase }) => {
  if (!isAutoPlaying) return null;

  const action = ACTION_LABELS[currentStep?.action] || ACTION_LABELS.idle;
  const playerLabel = currentStep?.playerId
    ? `P${String(currentStep.playerId).replace('player_', '')}`
    : null;

  return (
    <div className="bg-gradient-to-r from-indigo-900/60 to-purple-900/60 border border-indigo-500/40 rounded-xl p-3 mb-4 animate-pulse">
      <div className="flex items-center gap-3">
        {/* Spinning indicator */}
        <div className="flex-shrink-0">
          <svg className="animate-spin h-5 w-5 text-indigo-400" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
          </svg>
        </div>

        {/* Status text */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-indigo-200 font-bold text-sm">自动运行中</span>
            {playerLabel && (
              <>
                <span className="text-gray-400">·</span>
                <span className={`font-mono font-bold text-sm ${action.color}`}>
                  {action.icon} {playerLabel} {action.label}
                </span>
              </>
            )}
            {!playerLabel && (
              <span className={`text-sm ${action.color}`}>
                {action.icon} {action.label}
              </span>
            )}
          </div>
          <div className="flex items-center gap-3 mt-1 text-xs text-gray-400">
            {phase && <span>{getPhaseLabel(phase)}</span>}
            {llmCalls > 0 && (
              <>
                <span>·</span>
                <span>LLM 调用: {llmCalls} 次</span>
              </>
            )}
          </div>
        </div>

        {/* Progress dots */}
        <div className="flex gap-1">
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce"
              style={{ animationDelay: `${i * 150}ms` }}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

export const RunStatusBanner = ({ run }) => {
  if (!run?.active && !run?.error) return null;

  const action = ACTION_LABELS[run.type] || ACTION_LABELS.idle;
  const playerLabel = run.playerId ? `P${String(run.playerId).replace('player_', '')}` : null;
  const progress = run.total > 0 ? `${run.completed}/${run.total}` : null;

  return (
    <div className={`border rounded-xl p-3 mb-4 ${run.error ? 'bg-red-900/40 border-red-500/40' : 'bg-gradient-to-r from-indigo-900/60 to-purple-900/60 border-indigo-500/40'}`}>
      <div className="flex items-center gap-3">
        <div className="flex-shrink-0">
          {run.error ? (
            <span className="text-red-300 text-lg">&#9888;</span>
          ) : (
            <svg className="animate-spin h-5 w-5 text-indigo-400" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
            </svg>
          )}
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={`font-bold text-sm ${run.error ? 'text-red-200' : 'text-indigo-200'}`}>
              {run.error ? '操作失败' : (run.label || '正在执行')}
            </span>
            {playerLabel && !run.error && (
              <>
                <span className="text-gray-400">·</span>
                <span className={`font-mono font-bold text-sm ${action.color}`}>
                  {action.icon} {playerLabel} {action.label}
                </span>
              </>
            )}
            {progress && !run.error && (
              <>
                <span className="text-gray-400">·</span>
                <span className="text-xs text-gray-300">{progress}</span>
              </>
            )}
          </div>
          <div className={`mt-1 text-xs ${run.error ? 'text-red-200' : 'text-gray-400'}`}>
            {run.error || '真实 LLM 响应可能需要几十秒，请稍候'}
          </div>
        </div>
      </div>
    </div>
  );
};

export default AutoPlayStatus;
