const privateTypes = new Set(['night_action', 'agent_decision', 'action_repair', 'action_fallback', 'memory_retrieved', 'memory_updated']);

const eventTone = (eventType) => {
  switch (eventType) {
    case 'speech':
    case 'discussion':
      return 'border-emerald-400/25 bg-emerald-500/15 text-emerald-200';
    case 'vote':
    case 'vote_result':
      return 'border-amber-400/25 bg-amber-500/15 text-amber-200';
    case 'night_action':
    case 'hunter_shoot':
      return 'border-red-400/25 bg-red-500/15 text-red-200';
    case 'agent_decision':
    case 'memory_retrieved':
    case 'memory_updated':
      return 'border-fuchsia-400/25 bg-fuchsia-500/15 text-fuchsia-200';
    default:
      return 'border-gray-600 bg-gray-700/70 text-gray-200';
  }
};

const visibilityTone = (visibility) => {
  if (visibility === 'public') return 'border-cyan-400/25 bg-cyan-500/10 text-cyan-200';
  if (visibility === 'debug') return 'border-fuchsia-400/25 bg-fuchsia-500/10 text-fuchsia-200';
  return 'border-amber-400/25 bg-amber-500/10 text-amber-200';
};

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
    const target = String(payload.target || payload.target_id || event.target_id || '').replace('player_', 'P');
    const dtype = payload.discussion_type || payload.intent || 'discussion';
    const labelMap = {
      challenge: '自由讨论',
      question: '自由讨论',
      push_vote: '自由讨论',
      defense: '回应',
      rebuttal: '追问',
    };
    const label = labelMap[dtype] || '自由讨论';
    return `[${label}] ${speaker}${target ? ` -> ${target}` : ''}：${String(payload.content || event.content || '').slice(0, 40)}`;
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
    <section className="arena-glass-strong overflow-hidden rounded-3xl">
      <div className="flex flex-col gap-3 border-b border-white/10 bg-black/20 p-4 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Replay Timeline</div>
          <h3 className="arena-title mt-1 text-xl font-black text-white">单局全过程</h3>
          <p className="mt-1 text-xs text-gray-400">
            当前显示 {safeEvents.length}/{events.length} 条事件；public 视角会过滤私密和 debug 信息。
          </p>
        </div>
        <select
          value={visibility}
          onChange={event => onVisibilityChange(event.target.value)}
          className="rounded-xl border border-white/10 bg-gray-950/80 px-3 py-2 text-sm text-gray-100 outline-none"
        >
          <option value="public">public</option>
          <option value="player">player</option>
          <option value="debug">debug</option>
        </select>
      </div>
      <div className="arena-scroll max-h-[560px] space-y-3 overflow-auto p-4 pr-3">
        {safeEvents.map(event => (
          <div key={event.id || event.event_index} className="group relative overflow-hidden rounded-2xl border border-white/10 bg-gray-950/55 p-4 shadow-lg transition hover:-translate-y-0.5 hover:border-cyan-300/25 hover:bg-gray-900/75">
            <div className="pointer-events-none absolute inset-y-0 left-0 w-1 bg-gradient-to-b from-cyan-300 via-amber-300 to-fuchsia-300 opacity-70" />
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-mono text-gray-400">#{event.event_index}</span>
              <span className="rounded-full border border-blue-400/20 bg-blue-500/10 px-2 py-0.5 text-blue-200">D{event.day || '-'}</span>
              <span className="rounded-full border border-purple-400/20 bg-purple-500/10 px-2 py-0.5 text-purple-200">{event.phase || '-'}</span>
              <span className={`rounded-full border px-2 py-0.5 ${eventTone(event.event_type)}`}>{event.event_type}</span>
              <span className={`rounded-full border px-2 py-0.5 ${visibilityTone(event.visibility)}`}>{event.visibility}</span>
            </div>
            <div className="mt-3 rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-sm leading-relaxed text-gray-100">{renderEventContent(event)}</div>
            {visibility === 'debug' && (
              <pre className="mt-3 max-h-44 overflow-auto rounded-xl border border-fuchsia-400/15 bg-black/45 p-3 text-xs text-gray-300">
                {JSON.stringify(event.payload || {}, null, 2)}
              </pre>
            )}
          </div>
        ))}
        {safeEvents.length === 0 && (
          <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/40 p-6 text-sm text-gray-400">
            当前视角下暂无可展示事件。
          </div>
        )}
      </div>
    </section>
  );
};

export default GameTimelineViewer;
