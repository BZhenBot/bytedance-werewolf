import PlayerSeat from './PlayerSeat';
import { getPhaseLabel } from '../utils/constants';

const normalizePlayers = (players = {}) => {
  const list = Array.isArray(players) ? players : Object.values(players);
  return list
    .filter(Boolean)
    .sort((a, b) => {
      const seatA = Number(a.seat || a.player_id?.replace('player_', '') || 0);
      const seatB = Number(b.seat || b.player_id?.replace('player_', '') || 0);
      return seatA - seatB;
    });
};

const getSeatPosition = (index, total) => {
  const angle = -90 + (360 / total) * index;
  const rad = (angle * Math.PI) / 180;
  const x = 50 + Math.cos(rad) * 41;
  const y = 50 + Math.sin(rad) * 41;
  return { left: `${x}%`, top: `${y}%` };
};

const phaseSteps = ['night', 'day', 'speech', 'discussion', 'vote', 'hunter_shoot'];

export const GameTable = ({
  gameState,
  selectedPlayer,
  onPlayerSelect,
  isAutoPlaying,
  viewMode
}) => {
  const players = normalizePlayers(gameState?.players);
  const isPrivilegedView = viewMode === 'god' || viewMode === 'debug';
  const currentSpeaker = gameState?.current_speaker || gameState?.current_actor;
  const selected = selectedPlayer || players.find(p => (p.player_id || p.id) === currentSpeaker) || players[0];
  const aliveCount = gameState?.alive_players?.length || players.filter(p => p.is_alive ?? p.alive).length;
  const totalCount = players.length;
  const phaseLabel = getPhaseLabel(gameState?.phase);
  const keyEvent = gameState?.key_event || (gameState?.is_paused ? '对局已暂停' : '等待下一步行动');
  const phaseIndex = Math.max(0, phaseSteps.indexOf(gameState?.phase));
  const focusName = selected?.display_name || selected?.name || selected?.player_id || '等待玩家';

  return (
    <section data-testid="game-table" className="arena-glass-strong overflow-hidden rounded-3xl">
      <div className="flex flex-col gap-2 border-b border-white/10 px-4 py-4 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Live Table</div>
          <h2 className="arena-title mt-1 text-xl font-black text-white md:text-2xl">12 人 AI 狼人杀游戏桌</h2>
          <p className="mt-1 text-xs text-gray-400">
            第 {gameState?.day_count || gameState?.day || 1} 天 · {phaseLabel}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <span className="rounded-full border border-green-400/20 bg-green-500/15 px-3 py-1 text-green-200">
            存活 {aliveCount}/{totalCount}
          </span>
          <span className="rounded-full border border-blue-400/20 bg-blue-500/15 px-3 py-1 text-blue-200">
            {gameState?.speed || 1}x
          </span>
          <span className={`rounded-full border px-3 py-1 ${isAutoPlaying ? 'bg-emerald-500/15 text-emerald-200 border-emerald-400/20' : 'bg-slate-700/70 text-slate-200 border-slate-500/30'}`}>
            {isAutoPlaying ? '自动运行' : gameState?.is_paused ? '已暂停' : '手动'}
          </span>
        </div>
      </div>

      <div className="p-3 md:p-5">
        <div className="md:hidden grid grid-cols-2 gap-2">
          {players.map(player => {
            const playerId = player.player_id || player.id;
            return (
              <PlayerSeat
                key={playerId}
                player={{
                  ...player,
                  is_current_speaker: player.is_current_speaker || playerId === currentSpeaker,
                  role_revealed: player.role_revealed || isPrivilegedView
                }}
                selected={(selected?.player_id || selected?.id) === playerId}
                onSelect={onPlayerSelect}
                compact
              />
            );
          })}
        </div>

        <div className="relative hidden min-h-[650px] md:block">
          <div className="absolute inset-x-[10%] top-2 z-20 flex items-center justify-center gap-2 text-xs">
            {phaseSteps.map((phase, index) => (
              <div
                key={phase}
                className={`h-1.5 flex-1 rounded-full ${index <= phaseIndex ? 'bg-[var(--arena-gold)] shadow-[0_0_18px_rgba(241,184,98,0.42)]' : 'bg-white/10'}`}
                title={getPhaseLabel(phase)}
              />
            ))}
          </div>

          <div className="pointer-events-none absolute inset-[19%] z-0 rounded-full border border-cyan-200/20 bg-[radial-gradient(circle_at_center,rgba(20,38,48,0.94),rgba(5,10,16,0.92)_62%,rgba(0,0,0,0.78))] shadow-[inset_0_0_90px_rgba(107,213,232,0.16),0_0_80px_rgba(0,0,0,0.34)]">
            <div className="arena-orbit absolute inset-[6%] rounded-full border border-dashed border-amber-200/12" />
            <div className="absolute inset-[13%] rounded-full border border-white/10 bg-gray-900/55" />
            <div className="absolute inset-0 flex items-center justify-center p-10">
              <div className="max-w-sm text-center">
                <div className="text-xs uppercase tracking-[0.24em] text-cyan-200/70">
                  当前焦点
                </div>
                <div className="arena-title mt-2 text-3xl font-black text-white">
                  {phaseLabel}
                </div>
                <div className="mt-3 inline-flex items-center gap-2 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-200">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  {focusName}
                </div>
                <div className="mt-3 text-sm leading-relaxed text-gray-300">
                  {keyEvent}
                </div>
                {selected && (
                  <div className="mt-5 rounded-2xl border border-white/10 bg-gray-950/65 p-3 text-left shadow-xl">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <div className="text-sm font-bold text-white">
                          P{selected.seat || selected.player_id?.replace('player_', '')} · {selected.display_name || selected.name}
                        </div>
                        <div className="text-xs text-cyan-200 mt-0.5">
                          {selected.title || 'AI 玩家'}
                        </div>
                      </div>
                      <div className={`h-2.5 w-2.5 rounded-full ${(selected.is_alive ?? selected.alive) ? 'bg-green-400' : 'bg-gray-500'}`} />
                    </div>
                    {selected.short_bio && (
                      <p className="mt-2 text-xs leading-relaxed text-gray-300">
                        {selected.short_bio}
                      </p>
                    )}
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {(selected.status_tags || []).slice(0, 3).map(tag => (
                        <span key={tag} className="rounded-full bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-200">
                          {tag}
                        </span>
                      ))}
                      {selected.vote_target && (
                        <span className="rounded-full bg-cyan-500/10 px-2 py-0.5 text-[11px] text-cyan-200">
                          投向 {selected.vote_target === 'abstain' ? '弃票' : selected.vote_target}
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>

          {players.map((player, index) => {
            const playerId = player.player_id || player.id;
            const position = getSeatPosition(index, players.length || 12);
            return (
              <div
                key={playerId}
                className="absolute z-30 w-[144px]"
                style={{
                  left: position.left,
                  top: position.top,
                  transform: 'translate(-50%, -50%)',
                  zIndex: 30
                }}
              >
                <PlayerSeat
                  player={{
                    ...player,
                    is_current_speaker: player.is_current_speaker || playerId === currentSpeaker,
                    role_revealed: player.role_revealed || isPrivilegedView
                  }}
                  selected={(selected?.player_id || selected?.id) === playerId}
                  onSelect={onPlayerSelect}
                />
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
};

export default GameTable;
