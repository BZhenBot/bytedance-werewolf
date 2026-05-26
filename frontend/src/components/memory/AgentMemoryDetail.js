const AgentMemoryDetail = ({ memories = [], filter, onFilterChange }) => (
  <div className="rounded-2xl border border-gray-700 bg-gray-800/80 p-4">
    <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
      <h3 className="text-white font-bold">Agent Memory</h3>
      <select
        value={filter}
        onChange={event => onFilterChange(event.target.value)}
        className="bg-gray-900 border border-gray-600 text-gray-100 rounded-lg px-3 py-2 text-sm"
      >
        <option value="">全部类型</option>
        <option value="self_lesson">self_lesson</option>
        <option value="role_lesson">role_lesson</option>
        <option value="opponent_style">opponent_style</option>
        <option value="game_summary">game_summary</option>
      </select>
    </div>
    <div className="space-y-3 max-h-[520px] overflow-auto pr-2">
      {memories.map(memory => (
        <div key={memory.memory_id} className="rounded-xl border border-gray-700 bg-gray-900/60 p-3">
          <div className="flex flex-wrap gap-2 text-xs">
            <span className="font-mono text-gray-400">#{memory.memory_id}</span>
            <span className="px-2 py-0.5 rounded-full bg-purple-500/20 text-purple-200">{memory.memory_type}</span>
            <span className="text-gray-400">{memory.source_role || '-'}</span>
          </div>
          <div className="mt-2 text-sm text-gray-100">{memory.content}</div>
          <div className="mt-3 grid grid-cols-2 md:grid-cols-4 gap-2 text-xs text-gray-400">
            <span>confidence：{Number(memory.confidence).toFixed(2)}</span>
            <span>importance：{Number(memory.importance).toFixed(2)}</span>
            <span>usage：{memory.usage_count}</span>
            <span>last_used：{memory.last_used_at || '-'}</span>
          </div>
        </div>
      ))}
    </div>
  </div>
);

export default AgentMemoryDetail;

