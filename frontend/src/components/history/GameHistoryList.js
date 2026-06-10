const winnerLabel = (winner) => {
  if (winner === 'villager' || winner === 'villagers' || winner === 'good') return '好人阵营';
  if (winner === 'werewolf' || winner === 'werewolves') return '狼人阵营';
  if (winner === 'draw') return '平局';
  return winner || '-';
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

const statusTone = (status) => {
  switch (status) {
    case 'completed':
    case 'game_over':
      return 'border-emerald-400/30 bg-emerald-500/15 text-emerald-100';
    case 'running':
    case 'active':
      return 'border-cyan-400/30 bg-cyan-500/15 text-cyan-100';
    case 'failed':
    case 'error':
      return 'border-red-400/30 bg-red-500/15 text-red-100';
    default:
      return 'border-gray-500/30 bg-gray-700/50 text-gray-200';
  }
};

const winnerTone = (winner) => {
  if (winner === 'werewolf' || winner === 'werewolves') return 'text-red-200';
  if (winner === 'villager' || winner === 'villagers' || winner === 'good') return 'text-cyan-200';
  return 'text-gray-200';
};

const GameHistoryList = ({ games = [], selectedGameId, onSelect, emptyMessage = '暂无历史对局。运行对局后会在这里展示复盘记录。' }) => {
  if (!games.length) {
    return (
      <div className="arena-glass rounded-3xl border-dashed p-6 text-sm text-gray-400">
        <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Match Archive</div>
        <div className="mt-2 text-lg font-bold text-white">暂无历史对局</div>
        <p className="mt-1">{emptyMessage}</p>
      </div>
    );
  }

  return (
    <aside className="arena-glass rounded-3xl p-3">
      <div className="mb-3 px-1">
        <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Match Archive</div>
        <div className="mt-1 text-sm text-gray-400">选择一局查看公开时间线、debug 审计与 Agent 决策链。</div>
      </div>
      <div className="arena-scroll max-h-[760px] space-y-3 overflow-y-auto pr-1">
        {games.map(game => (
          <button
            key={game.game_id}
            onClick={() => onSelect(game.game_id)}
            className={`group relative w-full overflow-hidden rounded-2xl border p-4 text-left transition ${
              selectedGameId === game.game_id
                ? 'border-emerald-300/70 bg-emerald-500/10 shadow-[0_20px_42px_rgba(0,0,0,0.28)]'
                : 'border-white/10 bg-gray-950/55 hover:-translate-y-0.5 hover:border-cyan-300/35 hover:bg-gray-900/80'
            }`}
          >
            <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-cyan-400/10 via-transparent to-amber-400/10 opacity-70" />
            <div className="relative">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="truncate font-mono text-sm font-semibold text-white">{game.game_id}</div>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] ${game.config?.use_real_llm ? 'border-emerald-400/25 bg-emerald-500/15 text-emerald-200' : 'border-gray-600 bg-gray-700/70 text-gray-200'}`}>
                      {game.config?.use_real_llm ? 'Real LLM' : 'Offline'}
                    </span>
                    {game.config?.model_name && (
                      <span className="rounded-full border border-cyan-400/20 bg-cyan-500/10 px-2 py-0.5 text-[11px] text-cyan-200">
                        {game.config.model_name}
                      </span>
                    )}
                  </div>
                </div>
                <span className={`rounded-full border px-2 py-1 text-xs font-semibold ${statusTone(game.status)}`}>{game.status}</span>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-gray-300">
                <span className="rounded-xl bg-black/25 px-2 py-1">开始：{formatDateTime(game.started_at)}</span>
                <span className="rounded-xl bg-black/25 px-2 py-1">结束：{formatDateTime(game.ended_at)}</span>
                <span className="rounded-xl bg-black/25 px-2 py-1">玩家：{game.player_count}</span>
                <span className={`rounded-xl bg-black/25 px-2 py-1 ${winnerTone(game.winner)}`}>胜方：{winnerLabel(game.winner)}</span>
                <span className="rounded-xl bg-black/25 px-2 py-1">天数：{game.current_day}</span>
                <span className="rounded-xl bg-black/25 px-2 py-1">事件：{game.event_count}</span>
              </div>
              {game.config?.agent_ids?.length > 0 && (
                <div className="mt-3 rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-xs text-gray-400">
                  Agent 阵容：{game.config.agent_ids.slice(0, 3).join('、')}{game.config.agent_ids.length > 3 ? ` 等 ${game.config.agent_ids.length} 个` : ''}
                </div>
              )}
              <div className="mt-3 text-right text-xs text-gray-500 group-hover:text-cyan-200">打开回放</div>
            </div>
          </button>
        ))}
      </div>
    </aside>
  );
};

export default GameHistoryList;
