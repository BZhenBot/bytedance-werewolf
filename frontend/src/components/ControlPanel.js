export const ControlPanel = ({ 
  gameState, 
  isAutoPlaying,
  onStartGame, 
  onAdvancePhase, 
  onAiAct, 
  onAiSpeak, 
  onAiVote,
  onAutoPlay,
  onResetGame
}) => {
  const { phase, alive_players = [] } = gameState || {};
  const hasGame = !!gameState;
  const isGameOver = phase === 'game_over';

  const canStart = !hasGame;
  const canAdvance = hasGame && !isGameOver;
  const canAutoPlay = hasGame && !isGameOver && !isAutoPlaying;
  const canStopAuto = isAutoPlaying;
  const canAiAct = hasGame && !isGameOver && phase === 'night';
  const canAiSpeak = hasGame && !isGameOver && phase === 'day';
  const canAiVote = hasGame && !isGameOver && phase === 'vote';

  const getPhaseHint = () => {
    if (!hasGame) return '请先开始游戏';
    if (isGameOver) return '游戏已结束';
    if (canAiAct) return '当前可执行：执行夜晚行动';
    if (canAiSpeak) return '当前可执行：所有玩家发言';
    if (canAiVote) return '当前可执行：所有玩家投票';
    return `当前阶段：${phase === 'night' ? '夜晚行动' : phase === 'day' ? '白天发言' : phase === 'vote' ? '投票阶段' : phase}`;
  };

  const handleAllAiAct = async () => {
    for (const pid of alive_players) {
      await onAiAct(pid);
    }
  };

  const handleAllAiSpeak = async () => {
    for (const pid of alive_players) {
      await onAiSpeak(pid);
    }
  };

  const handleAllAiVote = async () => {
    for (const pid of alive_players) {
      await onAiVote(pid);
    }
  };

  return (
    <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>🎛️</span> 操作控制
        </h2>
      </div>

      <div className="mb-4 p-3 bg-blue-500/10 rounded-lg border border-blue-500/30">
        <p className="text-sm text-blue-400">
          💡 {getPhaseHint()}
        </p>
      </div>

      <div className="space-y-4">
        <div>
          <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
            <span>⚡</span> 主要操作
          </h3>
          <div className="space-y-2">
            <button
              onClick={onStartGame}
              disabled={!canStart}
              className={`
                w-full px-4 py-3 rounded-xl font-bold text-lg transition-all duration-300
                ${canStart 
                  ? 'bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700 text-white hover:shadow-lg hover:shadow-green-500/30' 
                  : 'bg-gray-700 text-gray-500 cursor-not-allowed'
                }
              `}
            >
              🎮 开始游戏
              {!canStart && <span className="text-xs ml-2 opacity-70">(游戏进行中)</span>}
            </button>

            <button
              onClick={onAdvancePhase}
              disabled={!canAdvance}
              className={`
                w-full px-4 py-3 rounded-xl font-bold text-lg transition-all duration-300
                ${canAdvance 
                  ? 'bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white hover:shadow-lg hover:shadow-blue-500/30' 
                  : 'bg-gray-700 text-gray-500 cursor-not-allowed'
                }
              `}
            >
              ⏭️ 推进阶段
              {!canAdvance && <span className="text-xs ml-2 opacity-70">{isGameOver ? '(游戏已结束)' : '(请先开始游戏)'}</span>}
            </button>

            {canAutoPlay && (
              <button
                onClick={onAutoPlay}
                className="w-full px-4 py-3 bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700 text-white font-bold text-lg rounded-xl transition-all duration-300 hover:shadow-lg hover:shadow-purple-500/30"
              >
                ▶️ 自动运行
              </button>
            )}

            {canStopAuto && (
              <button
                onClick={onAutoPlay}
                className="w-full px-4 py-3 bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-700 hover:to-orange-700 text-white font-bold text-lg rounded-xl transition-all duration-300 hover:shadow-lg hover:shadow-red-500/30"
              >
                ⏹️ 暂停自动
              </button>
            )}
          </div>
        </div>

        <div className="border-t border-gray-700 pt-4">
          <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
            <span>🔄</span> 阶段操作
          </h3>
          <div className="space-y-2">
            <div>
              <button
                onClick={handleAllAiAct}
                disabled={!canAiAct}
                className={`
                  w-full px-3 py-2.5 rounded-lg font-medium transition-all duration-300
                  ${canAiAct 
                    ? 'bg-indigo-600 hover:bg-indigo-700 text-white' 
                    : 'bg-gray-700 text-gray-500 cursor-not-allowed'
                  }
                `}
              >
                🌙 执行夜晚行动
              </button>
              {!canAiAct && (
                <p className="text-xs text-gray-500 mt-1 px-1">
                  {hasGame && phase !== 'night' ? '(当前不是夜晚阶段)' : !hasGame ? '(请先开始游戏)' : '(游戏已结束)'}
                </p>
              )}
            </div>

            <div>
              <button
                onClick={handleAllAiSpeak}
                disabled={!canAiSpeak}
                className={`
                  w-full px-3 py-2.5 rounded-lg font-medium transition-all duration-300
                  ${canAiSpeak 
                    ? 'bg-cyan-600 hover:bg-cyan-700 text-white' 
                    : 'bg-gray-700 text-gray-500 cursor-not-allowed'
                  }
                `}
              >
                💬 所有玩家发言
              </button>
              {!canAiSpeak && (
                <p className="text-xs text-gray-500 mt-1 px-1">
                  {hasGame && phase !== 'day' ? '(当前不是白天发言阶段)' : !hasGame ? '(请先开始游戏)' : '(游戏已结束)'}
                </p>
              )}
            </div>

            <div>
              <button
                onClick={handleAllAiVote}
                disabled={!canAiVote}
                className={`
                  w-full px-3 py-2.5 rounded-lg font-medium transition-all duration-300
                  ${canAiVote 
                    ? 'bg-orange-600 hover:bg-orange-700 text-white' 
                    : 'bg-gray-700 text-gray-500 cursor-not-allowed'
                  }
                `}
              >
                🗳️ 所有玩家投票
              </button>
              {!canAiVote && (
                <p className="text-xs text-gray-500 mt-1 px-1">
                  {hasGame && phase !== 'vote' ? '(当前不是投票阶段)' : !hasGame ? '(请先开始游戏)' : '(游戏已结束)'}
                </p>
              )}
            </div>
          </div>
        </div>

        <div className="border-t border-gray-700 pt-4">
          <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
            <span>⚙️</span> 系统操作
          </h3>
          <button
            onClick={onResetGame}
            className="w-full px-3 py-2.5 bg-gray-700 hover:bg-gray-600 text-gray-300 font-medium rounded-lg transition-all duration-300"
          >
            🔄 重置游戏
          </button>
        </div>
      </div>
    </div>
  );
};
