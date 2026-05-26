const GameHistoryList = ({ games = [], selectedGameId, onSelect }) => {
  if (!games.length) {
    return <div className="text-gray-400 text-sm p-4">暂无历史对局。先运行一局，黑匣子就会开始发光。</div>;
  }

  return (
    <div className="space-y-3">
      {games.map(game => (
        <button
          key={game.game_id}
          onClick={() => onSelect(game.game_id)}
          className={`w-full text-left rounded-xl border p-4 transition ${
            selectedGameId === game.game_id
              ? 'border-emerald-400 bg-emerald-500/10'
              : 'border-gray-700 bg-gray-800/70 hover:border-gray-500'
          }`}
        >
          <div className="flex items-center justify-between gap-3">
            <div className="font-mono text-sm text-white">{game.game_id}</div>
            <span className="text-xs rounded-full px-2 py-1 bg-gray-700 text-gray-200">{game.status}</span>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-gray-300">
            <span>开始：{game.started_at || '-'}</span>
            <span>结束：{game.ended_at || '-'}</span>
            <span>玩家：{game.player_count}</span>
            <span>胜方：{game.winner || '-'}</span>
            <span>天数：{game.current_day}</span>
            <span>事件：{game.event_count}</span>
          </div>
        </button>
      ))}
    </div>
  );
};

export default GameHistoryList;

