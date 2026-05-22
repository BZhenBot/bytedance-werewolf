const roleColors = {
  werewolf: { bg: '#2d1515', text: '#e57373', border: '#c62828', label: '狼人', icon: '🐺' },
  seer: { bg: '#1a1a3d', text: '#b39ddb', border: '#5e35b1', label: '预言家', icon: '🔮' },
  witch: { bg: '#2d1f2d', text: '#ce93d8', border: '#8e24aa', label: '女巫', icon: '🧙' },
  hunter: { bg: '#2d1a1a', text: '#ef9a9a', border: '#d32f2f', label: '猎人', icon: '🏹' },
  guard: { bg: '#1a2d1a', text: '#a5d6a7', border: '#388e3c', label: '守卫', icon: '🛡️' },
  villager: { bg: '#1f2937', text: '#9ca3af', border: '#6b7280', label: '平民', icon: '👤' }
};

export const PlayerCard = ({ 
  player, 
  isAlive = true, 
  roleRevealed = false, 
  isHighlighted = false,
  isCurrentActor = false,
  voteCount = 0,
  isHighestVote = false,
  onClick 
}) => {
  const color = roleColors[player?.role] || roleColors.villager;
  const playerNum = player?.player_id?.replace('player_', '') || '?';
  const playerName = `玩家${playerNum}`;
  const isWolf = player?.role === 'werewolf';

  return (
    <div
      onClick={onClick}
      className={`
        w-full p-3 rounded-xl cursor-pointer transition-all duration-300
        border-2 relative
        ${isAlive ? 'hover:scale-[1.02]' : 'opacity-40 grayscale'}
        ${isHighlighted ? 'ring-2 ring-yellow-400' : ''}
        ${isCurrentActor && isAlive ? 'ring-2 ring-green-400' : ''}
        ${isHighestVote && isAlive ? 'ring-2 ring-orange-400' : ''}
      `}
      style={{
        backgroundColor: isAlive ? color.bg : '#1f1f1f',
        borderColor: isHighestVote && isAlive ? '#f97316' : (isAlive ? color.border : '#4b5563'),
        boxShadow: isAlive ? (isHighestVote ? '0 0 12px rgba(249, 115, 22, 0.3)' : `0 4px 12px ${color.border}20`) : 'none'
      }}
    >
      {isCurrentActor && isAlive && (
        <div className="absolute -top-2 left-1/2 -translate-x-1/2 px-2 py-0.5 bg-green-500 text-black text-xs font-bold rounded-full z-10">
          行动中
        </div>
      )}

      {isHighestVote && isAlive && !isCurrentActor && (
        <div className="absolute -top-2 left-1/2 -translate-x-1/2 px-2 py-0.5 bg-orange-500 text-white text-xs font-bold rounded-full z-10">
          🔥 最高票
        </div>
      )}

      <div className="flex items-start gap-3">
        <div 
          className="w-10 h-10 rounded-lg flex items-center justify-center text-xl flex-shrink-0"
          style={{ backgroundColor: isAlive ? `${color.border}25` : '#374151' }}
        >
          {color.icon}
        </div>
        
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="font-bold text-white text-base">P{playerNum}</span>
              <span className="text-xs text-gray-400">{playerName}</span>
            </div>
            <div className={`w-2.5 h-2.5 rounded-full ${isAlive ? 'bg-green-500' : 'bg-gray-500'}`} />
          </div>
          
          <div className="flex items-center gap-2 mt-1.5">
            <span 
              className="text-xs px-1.5 py-0.5 rounded-full font-medium"
              style={{ backgroundColor: `${color.border}30`, color: color.text }}
            >
              {roleRevealed ? color.label : '未知'}
            </span>
            <span className={`text-xs px-1.5 py-0.5 rounded-full ${
              isWolf ? 'bg-red-900/30 text-red-300' : 'bg-blue-900/30 text-blue-300'
            }`}>
              {roleRevealed ? (isWolf ? '狼' : '好') : '?'}
            </span>
          </div>

          {voteCount > 0 && isAlive && (
            <div className="mt-1.5 text-xs text-red-400 bg-red-500/10 px-2 py-0.5 rounded-full inline-block">
              被投 {voteCount} 票
            </div>
          )}
        </div>
      </div>

      {!isAlive && (
        <div className="absolute top-2 right-2">
          <span className="text-lg">💀</span>
        </div>
      )}
    </div>
  );
};

export const getRoleName = (role) => roleColors[role]?.label || '未知';

export const getTeamName = (role) => role === 'werewolf' ? '狼人阵营' : '好人阵营';

export const getRoleDescription = (role) => {
  const descriptions = {
    werewolf: '每晚刀杀一名玩家',
    seer: '每晚查验一名玩家身份',
    witch: '拥有解药和毒药各一瓶',
    hunter: '被投票出局时可开枪带走一人',
    guard: '每晚守护一名玩家',
    villager: '无特殊能力'
  };
  return descriptions[role] || '';
};
