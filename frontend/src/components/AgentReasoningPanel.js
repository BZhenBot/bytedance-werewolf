const roleIcons = {
  werewolf: '🐺',
  seer: '🔮',
  witch: '🧙',
  hunter: '🏹',
  guard: '🛡️',
  villager: '👤'
};

const roleNames = {
  werewolf: '狼人',
  seer: '预言家',
  witch: '女巫',
  hunter: '猎人',
  guard: '守卫',
  villager: '平民'
};

const actionNames = {
  kill: '刀杀',
  check: '查验',
  heal: '使用解药',
  poison: '使用毒药',
  guard: '守护',
  speech: '发言',
  vote: '投票'
};

const formatTime = (timestamp) => {
  if (!timestamp || isNaN(timestamp)) return '--:--:--';
  const date = new Date(timestamp * 1000);
  if (isNaN(date.getTime())) return '--:--:--';
  return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}:${date.getSeconds().toString().padStart(2, '0')}`;
};

export const AgentReasoningPanel = ({ gameState, viewMode }) => {
  const { players = {} } = gameState || {};
  
  const playerList = Object.values(players)
    .filter(p => p.reasoning_summary)
    .sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0));
  
  const recentPlayers = playerList.slice(0, 5);

  if (viewMode !== 'god') {
    return (
      <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <span>🧠</span> Agent 推理摘要
          </h2>
        </div>
        <div className="text-center py-6">
          <div className="text-4xl mb-2">🔒</div>
          <p className="text-gray-400 text-sm">
            玩家视角下隐藏 Agent 推理信息
          </p>
          <p className="text-gray-500 text-xs mt-1">
            切换到上帝视角查看详细推理
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>🧠</span> Agent 推理摘要
        </h2>
        {recentPlayers.length > 0 && (
          <span className="text-xs text-gray-400">{recentPlayers.length} 条记录</span>
        )}
      </div>

      {recentPlayers.length > 0 ? (
        <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
          {recentPlayers.map((player, index) => {
            const playerNum = player.player_id?.replace('player_', '') || '?';
            const action = actionNames[player.last_action?.action] || player.last_action?.action;
            const target = player.last_action?.target?.replace('player_', '');
            
            return (
              <div 
                key={player.player_id}
                className="p-3 bg-gray-700/50 rounded-lg hover:bg-gray-700 transition-colors border border-gray-600"
              >
                <div className="flex items-start gap-3">
                  <div className="flex-shrink-0">
                    <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-indigo-600 to-purple-600 flex items-center justify-center text-xl">
                      {roleIcons[player.role]}
                    </div>
                  </div>
                  
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="font-bold text-white">P{playerNum}</span>
                      <span className={`text-xs px-1.5 py-0.5 rounded ${
                        player.role === 'werewolf' ? 'bg-red-600/50 text-red-300' : 'bg-blue-600/50 text-blue-300'
                      }`}>
                        {roleNames[player.role]}
                      </span>
                      {action && (
                        <span className="text-xs text-gray-400 bg-gray-600/50 px-1.5 py-0.5 rounded">
                          {action}{target && ` P${target}`}
                        </span>
                      )}
                    </div>
                    
                    <div className="text-sm text-gray-300 mb-2 line-clamp-2">
                      {player.reasoning_summary}
                    </div>
                    
                    <div className="flex items-center gap-3">
                      {player.confidence !== undefined && (
                        <div className="flex items-center gap-2 flex-1">
                          <span className="text-xs text-gray-500">置信度:</span>
                          <div className="flex-1 h-1.5 bg-gray-600 rounded-full overflow-hidden">
                            <div 
                              className="h-full bg-gradient-to-r from-green-500 to-emerald-500 transition-all"
                              style={{ width: `${player.confidence * 100}%` }}
                            />
                          </div>
                          <span className="text-xs text-green-400 font-medium">{Math.round(player.confidence * 100)}%</span>
                        </div>
                      )}
                      {player.timestamp && (
                        <span className="text-xs text-gray-500">{formatTime(player.timestamp)}</span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="text-center py-6">
          <div className="text-4xl mb-2">🤔</div>
          <p className="text-gray-400 text-sm">
            等待 Agent 行动后展示推理摘要
          </p>
          <p className="text-gray-500 text-xs mt-1">
            夜晚行动、发言、投票后将显示 AI 推理过程
          </p>
        </div>
      )}
    </div>
  );
};
