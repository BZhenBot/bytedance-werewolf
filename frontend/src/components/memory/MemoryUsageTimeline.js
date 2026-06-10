const usageTone = (usageType) => {
  switch (usageType) {
    case 'retrieved':
    case 'retrieve':
      return 'bg-emerald-500/15 text-emerald-200';
    case 'injected_to_prompt':
      return 'bg-cyan-500/15 text-cyan-200';
    case 'reflection':
      return 'bg-fuchsia-500/15 text-fuchsia-200';
    default:
      return 'bg-gray-700 text-gray-200';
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

const MemoryUsageTimeline = ({ usage = [] }) => {
  const normalizedUsage = [...usage].sort((left, right) => String(right.created_at || '').localeCompare(String(left.created_at || '')));
  const uniqueGames = new Set(normalizedUsage.map(item => item.game_id).filter(Boolean)).size;
  const uniqueMemories = new Set(normalizedUsage.map(item => item.memory_id).filter(Boolean)).size;

  return (
    <div className="rounded-2xl border border-gray-700 bg-gray-800/80 p-4">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wide text-cyan-300">Usage Timeline</div>
          <h3 className="mt-1 text-lg font-bold text-white">Memory Usage</h3>
        </div>
        <div className="text-sm text-gray-400">{normalizedUsage.length} 条记录</div>
      </div>
      <div className="mb-4 grid grid-cols-3 gap-3">
        <div className="rounded-lg border border-gray-700 bg-gray-950/60 p-3">
          <div className="text-xs text-gray-500">调用记录</div>
          <div className="mt-1 text-lg font-semibold text-white">{normalizedUsage.length}</div>
        </div>
        <div className="rounded-lg border border-gray-700 bg-gray-950/60 p-3">
          <div className="text-xs text-gray-500">涉及对局</div>
          <div className="mt-1 text-lg font-semibold text-cyan-200">{uniqueGames}</div>
        </div>
        <div className="rounded-lg border border-gray-700 bg-gray-950/60 p-3">
          <div className="text-xs text-gray-500">涉及 Memory</div>
          <div className="mt-1 text-lg font-semibold text-amber-200">{uniqueMemories}</div>
        </div>
      </div>
      <div className="space-y-2 max-h-[320px] overflow-auto pr-2">
        {normalizedUsage.map(item => (
          <div key={item.id} className="rounded-lg border border-gray-700 bg-gray-900/60 p-3 text-xs text-gray-300">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-full px-2 py-0.5 ${usageTone(item.usage_type)}`}>{item.usage_type}</span>
              <span className="font-mono text-gray-400">{item.memory_id || '-'}</span>
              <span className="rounded-full bg-black/25 px-2 py-0.5 text-gray-400">{item.game_id || '-'}</span>
            </div>
            <div className="mt-2 flex flex-wrap gap-3">
              <span>decision_event：{item.decision_event_id || '-'}</span>
              <span>score：{item.score ?? '-'}</span>
            </div>
            <div className="mt-1 text-gray-500">{formatDateTime(item.created_at)}</div>
          </div>
        ))}
        {normalizedUsage.length === 0 && (
          <div className="rounded-xl border border-dashed border-gray-700 bg-gray-900/40 p-6 text-sm text-gray-400">
            暂无 memory usage 记录。运行真实或离线对局后，这里会显示 retrieved / injected_to_prompt 轨迹。
          </div>
        )}
      </div>
    </div>
  );
};

export default MemoryUsageTimeline;
