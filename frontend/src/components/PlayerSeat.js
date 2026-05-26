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
        relative w-full text-left transition-all duration-200
        ${compact ? 'p-2' : 'p-2.5'}
        rounded-lg border
        ${selected ? 'border-amber-300 ring-2 ring-amber-300/40' : 'border-white/10'}
        ${isSpeaking ? 'shadow-[0_0_0_2px_rgba(34,197,94,0.45)]' : ''}
        ${isAlive ? 'bg-gray-900/85 hover:bg-gray-800/95' : 'bg-gray-950/70 opacity-55 grayscale'}
      `}
      title={`${displayName} ${player?.title || ''}`}
    >
      {isSpeaking && (
        <span className="absolute -top-2 left-2 px-1.5 py-0.5 rounded bg-green-500 text-[10px] font-bold text-gray-950">
          发言中
        </span>
      )}

      <div className="flex items-center gap-2">
        <div
          className="h-9 w-9 flex-shrink-0 rounded-lg flex items-center justify-center text-sm font-bold text-white border border-white/15"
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
          className="px-1.5 py-0.5 rounded text-[11px] font-medium"
          style={{
            color: roleVisible ? roleColor.text : '#cbd5e1',
            backgroundColor: roleVisible ? `${roleColor.border}24` : 'rgba(51, 65, 85, 0.7)'
          }}
        >
          {roleVisible ? roleColor.label : '身份隐藏'}
        </span>
        {player?.personality && (
          <span className="px-1.5 py-0.5 rounded bg-slate-800 text-[11px] text-cyan-100">
            {player.personality}
          </span>
        )}
      </div>

      {(voteTarget || statusTags.length > 0) && (
        <div className="mt-1.5 flex flex-wrap gap-1.5">
          {voteTarget && (
            <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-[11px] text-amber-200">
              {voteTarget === 'abstain' ? '弃票' : `投 P${voteTarget.replace('player_', '')}`}
            </span>
          )}
          {statusTags.slice(0, voteTarget ? 1 : 2).map(tag => (
            <span key={tag} className="px-1.5 py-0.5 rounded bg-black/25 text-[11px] text-gray-300">
              {tag}
            </span>
          ))}
        </div>
      )}
    </button>
  );
};

export default PlayerSeat;
