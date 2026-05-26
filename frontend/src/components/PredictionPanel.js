import { useEffect, useMemo, useState } from 'react';

const getPlayerId = (player) => player?.player_id || player?.id;

const normalizePlayers = (players = {}) => {
  const list = Array.isArray(players) ? players : Object.values(players);
  return list
    .filter(Boolean)
    .sort((a, b) => {
      const seatA = Number(a.seat || getPlayerId(a)?.replace('player_', '') || 0);
      const seatB = Number(b.seat || getPlayerId(b)?.replace('player_', '') || 0);
      return seatA - seatB;
    });
};

const emptyPrediction = {
  wolfIds: [],
  winner: null,
  nightDeathId: null,
};

const getStorageKey = (gameId) => `werewolf.prediction.${gameId || 'draft'}`;

const getSeatLabel = (playerId) => playerId ? `P${playerId.replace('player_', '')}` : '-';

const arraysEqualAsSets = (left, right) => {
  if (left.length !== right.length) return false;
  const rightSet = new Set(right);
  return left.every(item => rightSet.has(item));
};

const buildResult = (prediction, gameState, players) => {
  const gameOver = !!(gameState?.game_over || gameState?.phase === 'game_over');
  const revealedWolfIds = players
    .filter(player => (player.role_revealed || gameOver) && (player.public_role || player.role) === 'werewolf')
    .map(getPlayerId)
    .filter(Boolean);
  const revealedDeathIds = (gameState?.revealed_deaths || [])
    .map(item => item.player_id)
    .filter(Boolean);
  const eliminatedIds = gameState?.eliminated_players || [];
  const publicDeathIds = revealedDeathIds.length ? revealedDeathIds : eliminatedIds;

  return {
    wolfReady: gameOver || revealedWolfIds.length >= 4,
    wolfHit: revealedWolfIds.length > 0 && arraysEqualAsSets(prediction.wolfIds, revealedWolfIds),
    wolfPartial: prediction.wolfIds.filter(pid => revealedWolfIds.includes(pid)).length,
    revealedWolfIds,
    winnerReady: gameOver && !!gameState?.winner,
    winnerHit: !!prediction.winner && prediction.winner === gameState?.winner,
    deathReady: publicDeathIds.length > 0,
    deathHit: !!prediction.nightDeathId && publicDeathIds.includes(prediction.nightDeathId),
    publicDeathIds,
  };
};

export const PredictionPanel = ({ gameState }) => {
  const gameId = gameState?.game_id;
  const players = useMemo(() => normalizePlayers(gameState?.players), [gameState?.players]);
  const alivePlayers = useMemo(() => {
    const aliveSet = new Set(gameState?.alive_players || []);
    return players.filter(player => aliveSet.has(getPlayerId(player)) || (player.is_alive ?? player.alive));
  }, [gameState?.alive_players, players]);
  const [prediction, setPrediction] = useState(emptyPrediction);

  useEffect(() => {
    if (!gameId) {
      setPrediction(emptyPrediction);
      return;
    }
    try {
      const raw = window.localStorage.getItem(getStorageKey(gameId));
      setPrediction(raw ? { ...emptyPrediction, ...JSON.parse(raw) } : emptyPrediction);
    } catch {
      setPrediction(emptyPrediction);
    }
  }, [gameId]);

  const savePrediction = (next) => {
    setPrediction(next);
    if (!gameId) return;
    try {
      window.localStorage.setItem(getStorageKey(gameId), JSON.stringify(next));
    } catch {
      // localStorage may be unavailable in private or test environments.
    }
  };

  const toggleWolf = (playerId) => {
    const selected = prediction.wolfIds.includes(playerId);
    const nextWolfIds = selected
      ? prediction.wolfIds.filter(id => id !== playerId)
      : [...prediction.wolfIds, playerId].slice(0, 4);
    savePrediction({ ...prediction, wolfIds: nextWolfIds });
  };

  const clearPrediction = () => savePrediction(emptyPrediction);
  const result = buildResult(prediction, gameState, players);
  const canPick = !!gameId;

  return (
    <div data-testid="prediction-panel" className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>🎯</span> 观众预测
        </h2>
        <button
          type="button"
          onClick={clearPrediction}
          disabled={!canPick}
          className="px-2 py-1 rounded bg-gray-700 hover:bg-gray-600 disabled:opacity-40 disabled:cursor-not-allowed text-xs text-gray-200"
        >
          清空
        </button>
      </div>

      <div className="space-y-5">
        <section>
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-sm font-medium text-gray-300">猜 4 名狼人</h3>
            <span className="text-xs text-gray-500">{prediction.wolfIds.length}/4</span>
          </div>
          <div className="grid grid-cols-3 gap-2">
            {players.map(player => {
              const playerId = getPlayerId(player);
              const selected = prediction.wolfIds.includes(playerId);
              return (
                <button
                  key={playerId}
                  type="button"
                  onClick={() => toggleWolf(playerId)}
                  disabled={!canPick || (!selected && prediction.wolfIds.length >= 4)}
                  className={`
                    px-2 py-2 rounded-lg text-sm font-bold border transition-all
                    ${selected
                      ? 'bg-red-600/80 border-red-300 text-white'
                      : 'bg-gray-900/70 border-gray-700 text-gray-300 hover:border-red-400/60'
                    }
                    ${!canPick || (!selected && prediction.wolfIds.length >= 4) ? 'disabled:opacity-45 disabled:cursor-not-allowed' : ''}
                  `}
                >
                  {getSeatLabel(playerId)}
                </button>
              );
            })}
          </div>
          {result.wolfReady && (
            <div className="mt-2 text-xs text-gray-300">
              命中 {result.wolfPartial}/4
              {result.wolfHit && <span className="ml-2 text-green-300 font-bold">全中</span>}
            </div>
          )}
        </section>

        <section>
          <h3 className="text-sm font-medium text-gray-300 mb-2">猜胜方</h3>
          <div className="grid grid-cols-2 gap-2">
            {[
              ['good', '好人阵营'],
              ['werewolf', '狼人阵营'],
            ].map(([value, label]) => (
              <button
                key={value}
                type="button"
                onClick={() => savePrediction({ ...prediction, winner: value })}
                disabled={!canPick}
                className={`
                  px-3 py-2 rounded-lg text-sm font-bold border transition-all
                  ${prediction.winner === value
                    ? 'bg-blue-600/80 border-blue-300 text-white'
                    : 'bg-gray-900/70 border-gray-700 text-gray-300 hover:border-blue-400/60'
                  }
                `}
              >
                {label}
              </button>
            ))}
          </div>
          {result.winnerReady && prediction.winner && (
            <div className={`mt-2 text-xs font-bold ${result.winnerHit ? 'text-green-300' : 'text-red-300'}`}>
              {result.winnerHit ? '胜方预测命中' : '胜方预测未命中'}
            </div>
          )}
        </section>

        <section>
          <h3 className="text-sm font-medium text-gray-300 mb-2">猜今晚死亡玩家</h3>
          <div className="grid grid-cols-3 gap-2">
            {alivePlayers.map(player => {
              const playerId = getPlayerId(player);
              const selected = prediction.nightDeathId === playerId;
              return (
                <button
                  key={playerId}
                  type="button"
                  onClick={() => savePrediction({ ...prediction, nightDeathId: selected ? null : playerId })}
                  disabled={!canPick}
                  className={`
                    px-2 py-2 rounded-lg text-sm font-bold border transition-all
                    ${selected
                      ? 'bg-purple-600/80 border-purple-300 text-white'
                      : 'bg-gray-900/70 border-gray-700 text-gray-300 hover:border-purple-400/60'
                    }
                  `}
                >
                  {getSeatLabel(playerId)}
                </button>
              );
            })}
          </div>
          {result.deathReady && prediction.nightDeathId && (
            <div className={`mt-2 text-xs font-bold ${result.deathHit ? 'text-green-300' : 'text-gray-400'}`}>
              {result.deathHit ? '死亡预测命中' : `已公开死亡：${result.publicDeathIds.map(getSeatLabel).join('、') || '-'}`}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};

export default PredictionPanel;
