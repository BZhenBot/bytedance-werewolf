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

const SectionTitle = ({ title, detail }) => (
  <div className="mb-2 flex items-center justify-between gap-2">
    <h3 className="text-sm font-semibold text-gray-200">{title}</h3>
    {detail && <span className="rounded-full border border-white/10 bg-white/[0.06] px-2 py-0.5 text-xs text-gray-400">{detail}</span>}
  </div>
);

const StatTile = ({ label, value, tone = 'text-white' }) => (
  <div className="rounded-2xl border border-white/10 bg-gray-950/55 px-3 py-2 text-center">
    <div className="text-xs text-gray-500">{label}</div>
    <div className={`mt-1 font-bold ${tone}`}>{value}</div>
  </div>
);

const ReadinessBar = ({ completed, total }) => {
  const percentage = total > 0 ? Math.round((completed / total) * 100) : 0;
  return (
    <div className="rounded-2xl border border-cyan-400/20 bg-cyan-500/10 p-3">
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold uppercase tracking-[0.18em] text-cyan-200">Prediction Lock</span>
        <span className="font-bold text-white">{completed}/{total}</span>
      </div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-gray-900">
        <div
          className="h-full rounded-full bg-gradient-to-r from-cyan-300 via-emerald-300 to-amber-300 transition-all duration-500"
          style={{ width: `${percentage}%` }}
        />
      </div>
      <div className="mt-2 text-xs text-gray-400">
        {percentage >= 100 ? '预测档案已完整，可等待结果校验。' : `还差 ${total - completed} 项即可完成完整预测档案。`}
      </div>
    </div>
  );
};

const SelectedSeats = ({ title, seats, emptyText }) => (
  <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
    <div className="text-xs font-semibold uppercase tracking-[0.18em] text-gray-500">{title}</div>
    <div className="mt-2 flex flex-wrap gap-2">
      {seats.length > 0 ? seats.map(seat => (
        <span key={seat} className="rounded-full border border-white/10 bg-white/[0.07] px-2 py-1 text-xs font-bold text-gray-100">
          {seat}
        </span>
      )) : (
        <span className="text-xs text-gray-500">{emptyText}</span>
      )}
    </div>
  </div>
);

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
  const winnerSelected = prediction.winner ? 1 : 0;
  const deathSelected = prediction.nightDeathId ? 1 : 0;
  const completedPredictions = prediction.wolfIds.length + winnerSelected + deathSelected;
  const totalPredictions = 6;
  const selectedWolfSeats = prediction.wolfIds.map(getSeatLabel);
  const selectedDeathSeat = prediction.nightDeathId ? [getSeatLabel(prediction.nightDeathId)] : [];

  return (
    <div data-testid="prediction-panel" className="arena-glass rounded-3xl p-4">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Prediction Desk</div>
          <h2 className="arena-title mt-1 text-lg font-black text-white">观众预测</h2>
          <p className="mt-1 text-xs text-gray-400">猜狼坑、胜方和今晚刀口，结果按 game_id 本地保存。</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${
            canPick ? 'border-emerald-400/25 bg-emerald-500/10 text-emerald-200' : 'border-gray-500/30 bg-gray-700/30 text-gray-300'
          }`}>
            {canPick ? `Local Archive · ${gameId}` : '等待 game_id'}
          </span>
          <button
            type="button"
            onClick={clearPrediction}
            disabled={!canPick}
            className="rounded-xl border border-white/10 bg-white/[0.06] px-3 py-1.5 text-xs font-semibold text-gray-200 transition hover:bg-white/[0.11] disabled:cursor-not-allowed disabled:opacity-40"
          >
            清空
          </button>
        </div>
      </div>

      <div className="mb-4 grid grid-cols-3 gap-2 text-center text-sm">
        <StatTile label="狼人位" value={`${prediction.wolfIds.length}/4`} tone="text-red-200" />
        <StatTile label="胜方预测" value={winnerSelected ? '已选择' : '未选择'} tone="text-cyan-200" />
        <StatTile label="死亡预测" value={deathSelected ? '已选择' : '未选择'} tone="text-amber-200" />
      </div>

      <div className="mb-4 space-y-3">
        <ReadinessBar completed={completedPredictions} total={totalPredictions} />
        <div className="grid gap-2 md:grid-cols-2">
          <SelectedSeats title="Locked Wolf Seats" seats={selectedWolfSeats} emptyText="尚未锁定狼人位" />
          <SelectedSeats title="Night Risk Seat" seats={selectedDeathSeat} emptyText="尚未锁定刀口" />
        </div>
      </div>

      <div className="space-y-5">
        <section>
          <SectionTitle title="锁定 4 名狼人" detail={`${prediction.wolfIds.length}/4`} />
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
                    rounded-2xl border px-2 py-2 text-sm font-black transition-all
                    ${selected
                      ? 'border-red-300 bg-red-500/25 text-red-100 shadow-[0_0_0_1px_rgba(248,113,113,0.2)]'
                      : 'border-white/10 bg-gray-950/65 text-gray-300 hover:border-red-400/60 hover:bg-red-500/10'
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
            <div className="mt-2 rounded-xl border border-white/10 bg-black/25 px-3 py-2 text-xs text-gray-300">
              命中 {result.wolfPartial}/4
              {result.wolfHit && <span className="ml-2 text-green-300 font-bold">全中</span>}
            </div>
          )}
        </section>

        <section>
          <SectionTitle title="研判胜方" />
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
                  rounded-2xl border px-3 py-2 text-sm font-bold transition-all
                  ${prediction.winner === value
                    ? 'border-cyan-300 bg-cyan-500/20 text-cyan-100'
                    : 'border-white/10 bg-gray-950/65 text-gray-300 hover:border-cyan-400/60 hover:bg-cyan-500/10'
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
          <SectionTitle title="研判今晚死亡玩家" detail={`${alivePlayers.length} alive`} />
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
                    rounded-2xl border px-2 py-2 text-sm font-black transition-all
                    ${selected
                      ? 'border-purple-300 bg-purple-500/25 text-purple-100'
                      : 'border-white/10 bg-gray-950/65 text-gray-300 hover:border-purple-400/60 hover:bg-purple-500/10'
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

        {!canPick && (
          <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/40 px-3 py-3 text-xs text-gray-400">
            尚未进入真实对局，预测结果会按 `game_id` 自动保存在本地浏览器。
          </div>
        )}
      </div>
    </div>
  );
};

export default PredictionPanel;
