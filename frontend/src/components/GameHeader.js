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
  players,
  llmStatus
}) => {
  const name = phaseNames[phase] || '未知';
  const bgColor = phaseColors[phase] || 'bg-gray-600';

  const getViewModeLabel = () => {
    switch (viewMode) {
      case 'public': return '公众视角';
      case 'player': return `${viewerId || '玩家'}视角`;
      case 'debug': return '调试视角';
      default: return '观战';
    }
  };

  const getPlayerOptions = () => {
    if (!players) return [];
    if (Array.isArray(players)) {
      return players.map(player => player.player_id || player.id).filter(Boolean);
    }
    return Object.keys(players).sort();
  };

  const ViewButton = ({ mode, label, activeClass, title }) => (
    <button
      type="button"
      onClick={() => onViewModeChange(mode, mode === 'player' ? (viewerId || 'player_1') : undefined)}
      className={`rounded-xl px-3 py-1.5 text-sm font-semibold transition-all ${
        viewMode === mode
          ? `${activeClass} text-white shadow-lg`
          : 'text-gray-400 hover:bg-white/10 hover:text-white'
      }`}
      title={title}
    >
      {label}
    </button>
  );

  return (
    <div className="arena-glass mb-6 rounded-3xl p-4 md:p-5">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="hidden h-12 w-12 items-center justify-center rounded-2xl border border-amber-300/25 bg-amber-400/10 text-2xl shadow-inner md:flex">
            ◐
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-amber-200/80">
              Live Operations
            </div>
            <h1 className="arena-title mt-1 text-xl font-black text-white md:text-2xl">
              狼人杀 Multi-Agent Arena
            </h1>
            <div className="mt-0.5 flex items-center gap-2 text-xs text-gray-400 md:text-sm">
              <span className="font-mono">Game ID:</span>
              <span className="text-cyan-400 font-mono">{gameId || '-'}</span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className={`rounded-2xl px-3 py-2 text-sm font-bold text-white ${bgColor}`}>
            第 {dayCount} 天
          </div>
          <div className="rounded-2xl border border-white/10 bg-white/[0.06] px-3 py-2 text-sm text-white">
            {name}
          </div>
          <div className="rounded-2xl border border-emerald-400/20 bg-emerald-500/10 px-3 py-2 text-sm">
            <span className="text-green-400 font-bold">{aliveCount}</span>
            <span className="text-gray-500 mx-1">/</span>
            <span className="text-white">{totalCount}</span>
            <span className="text-gray-400 ml-1">存活</span>
          </div>
          <div className="rounded-2xl border border-red-400/20 bg-red-500/10 px-3 py-2 text-sm">
            <span className="text-red-400 font-bold">{eliminatedCount}</span>
            <span className="text-gray-400 ml-1">死亡</span>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex items-center gap-1.5 rounded-2xl border border-white/10 bg-white/[0.06] px-3 py-2">
            <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
            <span className="text-xs text-gray-300">
              {isConnected ? '实时' : '离线'}
            </span>
          </div>

          <div
            className={`flex items-center gap-1.5 rounded-2xl border px-3 py-2 ${
              llmStatus?.configured
                ? 'border-emerald-400/25 bg-emerald-500/15 text-emerald-200'
                : 'border-amber-400/25 bg-amber-500/15 text-amber-200'
            }`}
            title={llmStatus?.configured ? `Real LLM: ${llmStatus.model_name || 'unknown'}` : '真实 LLM 未配置'}
          >
            <span className={`h-2 w-2 rounded-full ${llmStatus?.configured ? 'bg-emerald-400' : 'bg-amber-400'}`} />
            <span className="text-xs">
              {llmStatus?.configured ? `Real LLM · ${llmStatus.model_name || 'unknown'}` : 'LLM 未配置'}
            </span>
          </div>

          <div className="flex items-center rounded-2xl border border-white/10 bg-black/20 p-1">
            <ViewButton mode="public" label="公众" activeClass="bg-emerald-600" title="公众视角 - 无隐藏信息" />
            <ViewButton mode="player" label="玩家" activeClass="bg-cyan-600" title="玩家视角 - 单玩家视角" />
            <ViewButton mode="debug" label="调试" activeClass="bg-amber-600" title="调试视角 - 上帝视角" />
          </div>

          {viewMode === 'player' && (
            <select
              value={viewerId || ''}
              onChange={(e) => onViewModeChange('player', e.target.value)}
              className="rounded-2xl border border-white/10 bg-gray-950/80 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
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

      <div className="mt-4 flex flex-wrap items-center gap-2 rounded-2xl border border-white/10 bg-black/20 px-3 py-2 text-xs text-gray-400">
        <span className="font-bold text-gray-300">当前视角:</span>
        <span className="text-cyan-400">{getViewModeLabel()}</span>
        {viewMode === 'public' && (
          <span className="text-yellow-500">(无隐藏身份信息)</span>
        )}
        {viewMode === 'debug' && (
          <span className="text-orange-400">(可查看所有信息)</span>
        )}
        {llmStatus?.configured && (
          <span className="text-emerald-300">
            LLM 调用 {llmStatus.llm_call_count || 0} 次 · Token {Number(llmStatus.total_tokens || 0).toLocaleString()} · 费用 ¥{Number(llmStatus.estimated_cost || 0).toFixed(4)} · 延迟 {Number(llmStatus.average_latency_ms || 0).toFixed(0)}ms
          </span>
        )}
      </div>

      {winner && (
        <div className="mt-4 rounded-2xl border border-yellow-500/30 bg-black/30 p-3 text-center">
          <span className="text-lg font-bold text-yellow-400">
            {winner === 'werewolf' ? '狼人阵营' : '好人阵营'} 获胜
          </span>
        </div>
      )}
    </div>
  );
};

export default GameHeader;
