const MemoryUsageTimeline = ({ usage = [] }) => (
  <div className="rounded-2xl border border-gray-700 bg-gray-800/80 p-4">
    <h3 className="text-white font-bold mb-4">Memory Usage</h3>
    <div className="space-y-2 max-h-[320px] overflow-auto pr-2">
      {usage.map(item => (
        <div key={item.id} className="rounded-lg bg-gray-900/60 border border-gray-700 p-3 text-xs text-gray-300">
          <div className="flex flex-wrap gap-3">
            <span>game：{item.game_id || '-'}</span>
            <span>memory：{item.memory_id || '-'}</span>
            <span>type：{item.usage_type}</span>
            <span>score：{item.score ?? '-'}</span>
          </div>
          <div className="mt-1 text-gray-500">{item.created_at}</div>
        </div>
      ))}
    </div>
  </div>
);

export default MemoryUsageTimeline;

