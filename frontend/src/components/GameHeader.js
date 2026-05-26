const phaseIcons = {
  night: '🌙',
  day: '☀️',
  vote: '🗳️',
  hunter_shoot: '🔫',
  judgement: '⚖️',
  game_over: '🏆'
};

const phaseNames = {
  night: '夜晚阶段',
  day: '白天发言',
  vote: '投票阶段',
  hunter_shoot: '猎人开枪',
  judgement: '裁决阶段',
  game_over: '游戏结束'
};

const phaseColors = {
  night: 'bg-indigo-600',
  day: 'bg-amber-500',
  vote: 'bg-red-600',
  hunter_shoot: 'bg-orange-600',
  judgement: 'bg-purple-600',
  game_over: 'bg-yellow-500'
};

export const GameHeader = ({ 
  gameId, 
  phase, 
  dayCount, 
  aliveCount, 
  totalCount, 
  eliminatedCount,
  winner, 
  isConnected,
  viewMode,
  viewerId,
  onViewModeChange,
  players
}) => {
  const icon = phaseIcons[phase] || '❓';
  const name = phaseNames[phase] || '未知';
  const bgColor = phaseColors[phase] || 'bg-gray-600';

  const getViewModeLabel = () => {
    switch (viewMode) {
      case 'public': return '👥 公众视角';
      case 'player': return `👤 ${viewerId || '玩家'}视角`;
      case 'debug': return '🔧 调试视角';
      default: return '👁️ 观战';
    }
  };

  const getPlayerOptions = () => {
    if (!players) return [];
    if (Array.isArray(players)) {
      return players.map(player => player.player_id || player.id).filter(Boolean);
    }
    return Object.keys(players).sort();
  };

  return (
    <div className="bg-gradient-to-r from-gray-900 via-gray-800 to-gray-900 backdrop-blur-sm rounded-2xl p-4 md:p-5 mb-6 border border-gray-700">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="text-3xl md:text-4xl">{icon}</div>
          <div>
            <h1 className="text-lg md:text-xl font-bold text-white">
              狼人杀 Multi-Agent Arena
            </h1>
            <div className="flex items-center gap-2 mt-0.5 text-xs md:text-sm text-gray-400">
              <span>🎮</span>
              <span className="font-mono">Game ID:</span>
              <span className="text-cyan-400 font-mono">{gameId || '-'}</span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className={`px-3 py-1.5 rounded-lg text-sm font-bold text-white ${bgColor}`}>
            第 {dayCount} 天
          </div>
          <div className="px-3 py-1.5 bg-gray-700/50 rounded-lg text-sm text-white">
            {name}
          </div>
          <div className="px-3 py-1.5 bg-gray-700/50 rounded-lg text-sm">
            <span className="text-green-400 font-bold">{aliveCount}</span>
            <span className="text-gray-500 mx-1">/</span>
            <span className="text-white">{totalCount}</span>
            <span className="text-gray-400 ml-1">存活</span>
          </div>
          <div className="px-3 py-1.5 bg-gray-700/50 rounded-lg text-sm">
            <span className="text-red-400 font-bold">{eliminatedCount}</span>
            <span className="text-gray-400 ml-1">死亡</span>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex items-center gap-1.5 px-2 py-1.5 bg-gray-700/50 rounded-lg">
            <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
            <span className="text-xs text-gray-300">
              {isConnected ? '实时' : '离线'}
            </span>
          </div>

          <div className="flex items-center bg-gray-700/50 rounded-lg p-0.5">
            <button
              onClick={() => onViewModeChange('public')}
              className={`px-2.5 py-1 rounded-md text-sm font-medium transition-all ${
                viewMode === 'public'
                  ? 'bg-green-600 text-white shadow-lg'
                  : 'text-gray-400 hover:text-white'
              }`}
              title="公众视角 - 无隐藏信息"
            >
              👥 公众
            </button>
            <button
              onClick={() => onViewModeChange('player', viewerId || 'player_1')}
              className={`px-2.5 py-1 rounded-md text-sm font-medium transition-all ${
                viewMode === 'player'
                  ? 'bg-blue-600 text-white shadow-lg'
                  : 'text-gray-400 hover:text-white'
              }`}
              title="玩家视角 - 单玩家视角"
            >
              👤 玩家
            </button>
            <button
              onClick={() => onViewModeChange('debug')}
              className={`px-2.5 py-1 rounded-md text-sm font-medium transition-all ${
                viewMode === 'debug'
                  ? 'bg-orange-600 text-white shadow-lg'
                  : 'text-gray-400 hover:text-white'
              }`}
              title="调试视角 - 上帝视角"
            >
              🔧 调试
            </button>
          </div>

          {viewMode === 'player' && (
            <select
              value={viewerId || ''}
              onChange={(e) => onViewModeChange('player', e.target.value)}
              className="px-2.5 py-1 bg-gray-700 text-white text-sm rounded-lg border border-gray-600 focus:border-blue-500 focus:outline-none"
            >
              {getPlayerOptions().map(pid => (
                <option key={pid} value={pid}>
                  {pid}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      <div className="mt-3 flex items-center gap-2 text-xs text-gray-400">
        <span className="font-bold text-gray-300">当前视角:</span>
        <span className="text-cyan-400">{getViewModeLabel()}</span>
        {viewMode === 'public' && (
          <span className="text-yellow-500">(无隐藏身份信息)</span>
        )}
        {viewMode === 'debug' && (
          <span className="text-orange-400">(可查看所有信息)</span>
        )}
      </div>

      {winner && (
        <div className="mt-4 p-3 bg-black/30 rounded-xl text-center border border-yellow-500/30">
          <span className="text-2xl mr-2">🏆</span>
          <span className="text-lg font-bold text-yellow-400">
            {winner === 'werewolf' ? '🐺 狼人阵营' : '🔮 好人阵营'} 获胜！
          </span>
        </div>
      )}
    </div>
  );
};

export default GameHeader;
