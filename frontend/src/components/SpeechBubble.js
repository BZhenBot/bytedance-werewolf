const roleColors = {
  werewolf: { label: '狼人', color: '#ff0000' },
  seer: { label: '预言家', color: '#9b59b6' },
  witch: { label: '女巫', color: '#ba55d3' },
  hunter: { label: '猎人', color: '#e74c3c' },
  guard: { label: '守卫', color: '#27ae60' },
  villager: { label: '平民', color: '#7f8c8d' }
};

export const SpeechBubble = ({ 
  playerId, 
  player, 
  content, 
  timestamp, 
  viewMode,
  phase,
  isAgent = true 
}) => {
  const formatTime = (ts) => {
    if (!ts || isNaN(ts)) return '--:--:--';
    const date = new Date(ts * 1000);
    if (isNaN(date.getTime())) return '--:--:--';
    return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}:${date.getSeconds().toString().padStart(2, '0')}`;
  };

  const playerNum = playerId?.replace('player_', '') || '?';
  const role = player?.role;
  const roleInfo = roleColors[role] || { label: '未知', color: '#666' };
  const showRole = viewMode === 'god';

  const phaseNames = {
    night: '🌙 夜晚',
    day: '☀️ 白天',
    vote: '🗳️ 投票',
    judgement: '⚖️ 裁决'
  };

  return (
    <div className="bg-gray-700/50 rounded-xl p-4 border border-gray-600 hover:bg-gray-700/70 transition-all">
      <div className="flex items-start gap-3">
        <div className="flex-shrink-0">
          <div className="w-12 h-12 rounded-full bg-gradient-to-br from-gray-600 to-gray-700 flex items-center justify-center text-xl font-bold text-white">
            {playerNum}
          </div>
        </div>
        
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <span className="font-bold text-white">P{playerNum}</span>
            {showRole && (
              <span 
                className="text-xs px-2 py-0.5 rounded-full font-medium"
                style={{ backgroundColor: `${roleInfo.color}30`, color: roleInfo.color }}
              >
                {roleInfo.label}
              </span>
            )}
            {isAgent && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-blue-500/30 text-blue-300">
                🤖 AI
              </span>
            )}
            <span className="text-xs text-gray-500 ml-auto">
              {formatTime(timestamp)}
            </span>
          </div>
          
          <div className="bg-gray-800/80 rounded-lg p-3 border border-gray-600">
            <p className="text-gray-200 leading-relaxed whitespace-pre-wrap">
              {content || '(无发言内容)'}
            </p>
          </div>
          
          {phase && (
            <div className="mt-2 text-xs text-gray-500">
              {phaseNames[phase] || phase}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export const SpeechList = ({ speeches, viewMode, players, phase }) => {
  if (!speeches || speeches.length === 0) {
    return (
      <div className="bg-gray-800/50 rounded-xl p-6 border border-gray-700 text-center">
        <div className="text-4xl mb-2">💬</div>
        <p className="text-gray-400">
          进入白天发言阶段后，将展示所有玩家公开发言
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {speeches.map((speech, index) => (
        <SpeechBubble
          key={index}
          playerId={speech.player_id}
          player={players[speech.player_id]}
          content={speech.data?.content || speech.content}
          timestamp={speech.timestamp}
          viewMode={viewMode}
          phase={phase}
          isAgent={true}
        />
      ))}
    </div>
  );
};
