import React from 'react';

const formatTime = (timestamp) => {
  if (!timestamp || isNaN(timestamp)) {
    return '--:--:--';
  }
  const date = new Date(timestamp * 1000);
  if (isNaN(date.getTime())) {
    return '--:--:--';
  }
  return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}:${date.getSeconds().toString().padStart(2, '0')}`;
};

const SpeechFeed = ({ speeches, viewMode, players, phase, dayCount }) => {
  if (phase === 'night') {
    return (
      <div className="bg-purple-900/30 border border-purple-700/50 rounded-xl p-6 text-center">
        <div className="text-4xl mb-3">🌙</div>
        <h3 className="text-lg font-bold text-purple-300 mb-2">夜晚阶段</h3>
        <p className="text-gray-400">
          现在是夜晚，所有玩家闭眼，各职业单独行动
        </p>
      </div>
    );
  }

  if (!speeches || speeches.length === 0) {
    return (
      <div className="text-center text-gray-500 py-10">
        <div className="text-4xl mb-3">💬</div>
        <p>进入白天发言阶段后，将显示所有玩家的公开发言</p>
      </div>
    );
  }

  return (
    <div className="space-y-3 max-h-[400px] overflow-y-auto pr-2">
      {speeches.map((speech, index) => {
        const playerId = speech?.data?.player_id || speech?.player_id;
        const player = players?.[playerId];
        const playerNum = playerId?.replace('player_', '') || '?';
        const role = player?.role;
        const content = speech?.data?.content || speech?.content || '(无发言内容)';
        const time = formatTime(speech.timestamp);
        const isGodView = viewMode === 'god';
        
        const roleColors = {
          werewolf: { text: 'text-red-400', bg: 'bg-red-900/30', border: 'border-red-700' },
          seer: { text: 'text-purple-400', bg: 'bg-purple-900/30', border: 'border-purple-700' },
          witch: { text: 'text-pink-400', bg: 'bg-pink-900/30', border: 'border-pink-700' },
          hunter: { text: 'text-orange-400', bg: 'bg-orange-900/30', border: 'border-orange-700' },
          guard: { text: 'text-green-400', bg: 'bg-green-900/30', border: 'border-green-700' },
          villager: { text: 'text-gray-300', bg: 'bg-gray-700/30', border: 'border-gray-600' }
        };
        
        const roleNames = {
          werewolf: '狼人',
          seer: '预言家',
          witch: '女巫',
          hunter: '猎人',
          guard: '守卫',
          villager: '平民'
        };

        const roleStyle = roleColors[role] || roleColors.villager;

        return (
          <div 
            key={index} 
            className={`p-3 rounded-lg border ${roleStyle.bg} ${roleStyle.border}`}
          >
            <div className="flex items-start gap-3">
              <div className="flex-shrink-0">
                <div className={`w-10 h-10 rounded-full bg-gradient-to-br from-gray-600 to-gray-700 flex items-center justify-center text-base font-bold text-white`}>
                  {playerNum}
                </div>
              </div>

              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1 flex-wrap">
                  <span className="font-bold text-white text-sm">P{playerNum}</span>
                  {isGodView && (
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${roleStyle.text} ${roleStyle.bg}`}>
                      {roleNames[role] || '未知'}
                    </span>
                  )}
                  <span className="text-xs text-gray-500 ml-auto">
                    {time}
                  </span>
                </div>
                <p className="text-gray-200 text-sm leading-relaxed">
                  {content}
                </p>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default SpeechFeed;
