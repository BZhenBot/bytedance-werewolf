const privateTypes = new Set(['night_action', 'agent_decision', 'action_repair', 'action_fallback', 'memory_retrieved', 'memory_updated']);

const renderEventContent = (event) => {
  const payload = event.payload || {};
  if (event.event_type === 'vote') {
    const voter = String(event.actor_id || payload.voter_id || payload.voter || '').replace('player_', 'P');
    if (payload.is_abstain || event.target_id == null) {
      return `${voter} 弃票`;
    }
    return `${voter} 投给 ${String(event.target_id || payload.target_id || payload.target || '').replace('player_', 'P')}`;
  }
  if (event.event_type === 'vote_result') {
    const abstain = payload.abstain_count || 0;
    return payload.eliminated
      ? `投票放逐 ${String(payload.eliminated).replace('player_', 'P')}，弃票 ${abstain}`
      : `无人被放逐，弃票 ${abstain}`;
  }
  if (event.event_type === 'discussion') {
    const speaker = String(event.actor_id || payload.speaker_id || payload.player_id || '').replace('player_', 'P');
    return `${speaker} 自由讨论：${String(payload.content || event.content || '').slice(0, 40)}`;
  }
  if (event.event_type === 'hunter_shoot') {
    const shooter = String(event.actor_id || payload.shooter_id || '').replace('player_', 'P');
    return payload.is_pass
      ? `${shooter} 选择不开枪`
      : `${shooter} 开枪带走 ${String(event.target_id || payload.target_id || '').replace('player_', 'P')}`;
  }
  return event.content || payload.content || payload.message || '-';
};

const GameTimelineViewer = ({ events = [], visibility = 'public', onVisibilityChange }) => {
  const safeEvents = visibility === 'public'
    ? events.filter(event => event.visibility === 'public' && !privateTypes.has(event.event_type))
    : events;

  return (
    <div className="rounded-2xl border border-gray-700 bg-gray-800/80 p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-white font-bold">单局全过程</h3>
        <select
          value={visibility}
          onChange={event => onVisibilityChange(event.target.value)}
          className="bg-gray-900 border border-gray-600 text-gray-100 rounded-lg px-3 py-2 text-sm"
        >
          <option value="public">public</option>
          <option value="player">player</option>
          <option value="debug">debug</option>
        </select>
      </div>
      <div className="space-y-3 max-h-[520px] overflow-auto pr-2">
        {safeEvents.map(event => (
          <div key={event.id || event.event_index} className="rounded-xl border border-gray-700 bg-gray-900/60 p-3">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-mono text-gray-400">#{event.event_index}</span>
              <span className="text-blue-300">D{event.day || '-'}</span>
              <span className="text-purple-300">{event.phase || '-'}</span>
              <span className={`px-2 py-0.5 rounded-full ${
                event.event_type === 'speech' ? 'bg-green-500/20 text-green-200' :
                event.event_type === 'vote' ? 'bg-amber-500/20 text-amber-200' :
                'bg-gray-700 text-gray-200'
              }`}>{event.event_type}</span>
              <span className="text-gray-500">{event.visibility}</span>
            </div>
            <div className="mt-2 text-sm text-gray-100">{renderEventContent(event)}</div>
            {visibility === 'debug' && (
              <pre className="mt-2 max-h-40 overflow-auto rounded-lg bg-black/40 p-2 text-xs text-gray-300">
                {JSON.stringify(event.payload || {}, null, 2)}
              </pre>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export default GameTimelineViewer;
