import { ROLES } from '../utils/constants';

const seatPalettes = {
  'calm-analyst': ['#1d4ed8', '#0f172a'],
  'bold-pusher': ['#b91c1c', '#111827'],
  'soft-observer': ['#0f766e', '#111827'],
  'logic-scribe': ['#4338ca', '#111827'],
  'dramatic-seer': ['#7c3aed', '#111827'],
  'quiet-voter': ['#475569', '#111827'],
  'chaos-maker': ['#c2410c', '#111827'],
  'steady-guard': ['#15803d', '#111827'],
  'empathy-reader': ['#be185d', '#111827'],
  'risk-taker': ['#ca8a04', '#111827'],
  'patient-healer': ['#0369a1', '#111827'],
  'late-game-closer': ['#334155', '#111827'],
};

export const PlayerSeat = ({
  player,
  selected = false,
  onSelect,
  compact = false
}) => {
  const playerId = player?.player_id || player?.id;
  const seat = player?.seat || playerId?.replace('player_', '') || '?';
  const displayName = player?.display_name || `玩家${seat}`;
  const isAlive = player?.is_alive ?? player?.alive ?? true;
  const isSpeaking = !!player?.is_current_speaker;
  const role = player?.public_role || player?.role;
  const roleVisible = !!(player?.role_revealed && role);
  const roleColor = ROLES[role] || ROLES.villager;
  const voteTarget = player?.vote_target;
  const statusTags = Array.isArray(player?.status_tags) ? player.status_tags : [];
  const palette = seatPalettes[player?.avatar_key] || ['#2563eb', '#111827'];

  return (
    <button
      type="button"
      data-testid="player-seat"
      onClick={() => onSelect && onSelect(player)}
      className={`
        arena-seat-enter relative w-full text-left transition-all duration-300
        ${compact ? 'p-2' : 'p-2.5'}
        rounded-2xl border shadow-lg
        ${selected ? 'border-amber-300 ring-2 ring-amber-300/40' : 'border-white/10'}
        ${isSpeaking ? 'shadow-[0_0_0_2px_rgba(34,197,94,0.45),0_18px_34px_rgba(0,0,0,0.36)]' : 'shadow-[0_16px_30px_rgba(0,0,0,0.28)]'}
        ${isAlive ? 'bg-gradient-to-br from-slate-800/95 to-slate-950/95 hover:-translate-y-0.5 hover:border-white/25 hover:from-slate-800 hover:to-slate-900' : 'bg-gray-950/70 opacity-55 grayscale'}
      `}
      title={`${displayName} ${player?.title || ''}`}
    >
      {isSpeaking && (
        <span className="absolute -top-2 left-2 rounded-full bg-green-400 px-2 py-0.5 text-[10px] font-bold text-gray-950 shadow-lg shadow-green-950/30">
          发言中
        </span>
      )}

      <div className="flex items-center gap-2">
        <div
          className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl border border-white/15 text-sm font-black text-white shadow-inner"
          style={{ background: `linear-gradient(135deg, ${palette[0]}, ${palette[1]})` }}
        >
          P{seat}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate text-sm font-bold text-white">{displayName}</span>
            <span className={`h-2 w-2 rounded-full flex-shrink-0 ${isAlive ? 'bg-green-400' : 'bg-gray-500'}`} />
          </div>
          <div className="truncate text-[11px] text-gray-400">
            {player?.title || 'AI 玩家'}
          </div>
        </div>
      </div>

      <div className="mt-2 flex flex-wrap gap-1.5">
        <span
          className="rounded-full px-2 py-0.5 text-[11px] font-medium"
          style={{
            color: roleVisible ? roleColor.text : '#cbd5e1',
            backgroundColor: roleVisible ? `${roleColor.border}24` : 'rgba(51, 65, 85, 0.7)'
          }}
        >
          {roleVisible ? roleColor.label : '身份隐藏'}
        </span>
        {player?.personality && (
          <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[11px] text-cyan-100">
            {player.personality}
          </span>
        )}
      </div>

      {(voteTarget || statusTags.length > 0) && (
        <div className="mt-1.5 flex flex-wrap gap-1.5">
          {voteTarget && (
            <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-200">
              {voteTarget === 'abstain' ? '弃票' : `投 P${voteTarget.replace('player_', '')}`}
            </span>
          )}
          {statusTags.slice(0, voteTarget ? 1 : 2).map(tag => (
            <span key={tag} className="rounded-full bg-black/25 px-2 py-0.5 text-[11px] text-gray-300">
              {tag}
            </span>
          ))}
        </div>
      )}
    </button>
  );
};

export default PlayerSeat;
