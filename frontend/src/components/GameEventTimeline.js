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

const GameEventTimeline = ({ events, viewMode, players, currentPlayerId }) => {
  const isGodView = viewMode === 'god';
  
  const getEventStyle = (eventType) => {
    switch (eventType) {
      case 'phase_change':
        return { color: 'text-blue-400', bg: 'bg-blue-500/15', border: 'border-blue-500/40' };
      case 'game_start':
        return { color: 'text-green-400', bg: 'bg-green-500/15', border: 'border-green-500/40' };
      case 'game_end':
        return { color: 'text-yellow-400', bg: 'bg-yellow-500/15', border: 'border-yellow-500/40' };
      case 'night_action':
        return { color: 'text-purple-400', bg: 'bg-purple-500/15', border: 'border-purple-500/40' };
      case 'night_end':
        return { color: 'text-orange-400', bg: 'bg-orange-500/15', border: 'border-orange-500/40' };
      case 'speech':
        return { color: 'text-cyan-400', bg: 'bg-cyan-500/15', border: 'border-cyan-500/40' };
      case 'vote':
        return { color: 'text-orange-400', bg: 'bg-orange-500/15', border: 'border-orange-500/40' };
      case 'vote_end':
        return { color: 'text-red-400', bg: 'bg-red-500/15', border: 'border-red-500/40' };
      case 'player_eliminated':
        return { color: 'text-red-500', bg: 'bg-red-500/15', border: 'border-red-500/40' };
      case 'wolf_discussion':
        return { color: 'text-red-400', bg: 'bg-red-500/10', border: 'border-red-500/30' };
      default:
        return { color: 'text-gray-400', bg: 'bg-gray-700/30', border: 'border-gray-600' };
    }
  };

  const getEventIcon = (eventType) => {
    switch (eventType) {
      case 'phase_change':
        return '🔄';
      case 'game_start':
        return '🎮';
      case 'game_end':
        return '🏆';
      case 'night_action':
        return '🌙';
      case 'night_end':
        return '🌅';
      case 'speech':
        return '💬';
      case 'vote':
        return '🗳️';
      case 'vote_end':
        return '📊';
      case 'player_eliminated':
        return '💀';
      case 'wolf_discussion':
        return '🐺';
      default:
        return '📝';
    }
  };

  const formatEventText = (event) => {
    const { event_type, data } = event;
    
    switch (event_type) {
      case 'game_start':
        return '🎮 游戏开始！';
      
      case 'phase_change':
        const phaseMap = {
          'night': '🌙 夜晚阶段开始',
          'day': '☀️ 白天阶段开始',
          'vote': '🗳️ 进入投票阶段',
          'judgement': '⚖️ 进入裁决阶段',
          'game_over': '🏆 游戏结束'
        };
        return phaseMap[data?.phase] || `阶段变化: ${data?.phase}`;
      
      case 'wolf_discussion':
        if (isGodView) {
          const wolves = data?.players?.map(p => `P${p.replace('player_', '')}`)?.join(', ') || '狼人们';
          return `🐺 狼人讨论: ${data?.discussion || '讨论战术中...'}`;
        }
        return null;
      
      case 'night_action':
        const actor = data?.player?.replace('player_', '');
        const target = data?.target?.replace('player_', '');
        const action = data?.action;
        
        if (!isGodView) {
          return '🌙 夜晚阶段进行中...';
        }
        
        const actionMap = {
          'kill': `🐺 P${actor} 刀杀 P${target}`,
          'check': `🔮 P${actor} 查验 P${target} → ${data?.result || '未知'}`,
          'heal': `🧙 P${actor} 使用解药救 P${target}`,
          'poison': `🧙 P${actor} 使用毒药毒杀 P${target}`,
          'guard': `🛡️ P${actor} 守护 P${target}`,
          'pass': `P${actor} 选择不行动${data?.reason ? ` (${data.reason})` : ''}`
        };
        return actionMap[action] || `P${actor} 执行 ${action}`;
      
      case 'night_end':
        const eliminated = data?.eliminated?.map(p => `P${p.replace('player_', '')}`)?.join(', ');
        if (eliminated && eliminated.length > 0) {
          return `🌅 夜晚结束，${eliminated} 被淘汰`;
        }
        return '🌅 夜晚结束，无人死亡';
      
      case 'speech':
        const speaker = data?.player_id?.replace('player_', '');
        const content = data?.content?.substring(0, 30) || '发言';
        return `💬 P${speaker}: ${content}${data?.content?.length > 30 ? '...' : ''}`;
      
      case 'vote':
        const voter = data?.voter?.replace('player_', '');
        const voteTarget = data?.target?.replace('player_', '');
        return `🗳️ P${voter} → P${voteTarget}`;
      
      case 'vote_end':
        const eliminatedVote = data?.eliminated?.replace('player_', '');
        return `📊 投票结束，P${eliminatedVote} 被淘汰`;
      
      case 'player_eliminated':
        const deadPlayer = data?.player_id?.replace('player_', '');
        const deadRole = isGodView ? ` (${data?.role || '未知'})` : '';
        return `💀 P${deadPlayer}${deadRole} 被淘汰`;
      
      case 'game_end':
        const winner = data?.winner === 'werewolf' ? '🐺 狼人阵营' : '🔮 好人阵营';
        return `🏆 ${winner} 获胜！`;
      
      default:
        return JSON.stringify(data || event);
    }
  };

  const visibleEvents = events.filter(event => {
    if (!isGodView && event.event_type === 'wolf_discussion') {
      return false;
    }
    if (!isGodView && event.event_type === 'night_action') {
      return false;
    }
    return true;
  });

  if (!visibleEvents || visibleEvents.length === 0) {
    return (
      <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700 h-full flex flex-col">
        <h2 className="text-lg font-bold text-white flex items-center gap-2 mb-3">
          <span>📜</span> 游戏事件
        </h2>
        <div className="text-center text-gray-500 py-10 my-auto">
          <div className="text-4xl mb-3">🎯</div>
          <p className="text-lg">暂无游戏事件</p>
          <p className="text-sm mt-1">开始游戏后将显示实时事件</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700 h-full flex flex-col">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>📜</span> 游戏事件
        </h2>
        <span className="text-sm text-gray-400">{visibleEvents.length} 条</span>
      </div>

      <div className="flex-1 overflow-y-auto space-y-2 pr-1">
        {visibleEvents.map((event, index) => {
          const eventText = formatEventText(event);
          if (!eventText) return null;
          
          const style = getEventStyle(event.event_type);
          const icon = getEventIcon(event.event_type);
          const time = formatTime(event.timestamp);

          return (
            <div
              key={index}
              className={`p-3 rounded-lg border ${style.bg} ${style.border} hover:opacity-90 transition-opacity`}
            >
              <div className="flex items-start gap-2">
                <span className="text-base">{icon}</span>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-gray-500 text-xs font-mono w-16">{time}</span>
                  </div>
                  <p className={`text-sm font-medium ${style.color}`}>{eventText}</p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const getSystemEvents = (events) => {
  const gameEventTypes = [
    'game_start', 'game_end', 'phase_change', 'night_action', 
    'night_end', 'speech', 'vote', 'vote_end', 'judgement', 
    'player_eliminated', 'hunter_shoot', 'wolf_discussion'
  ];
  return events.filter(e => !gameEventTypes.includes(e.event_type));
};

export default GameEventTimeline;
