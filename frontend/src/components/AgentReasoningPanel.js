import { formatTime, getRoleLabel, getRoleIcon } from '../utils/constants';

const actionNames = {
  kill: '刀杀',
  check: '查验',
  heal: '使用解药',
  poison: '使用毒药',
  guard: '守护',
  speech: '发言',
  vote: '投票'
};

const getConfidenceTone = (confidence = 0) => {
  if (confidence >= 0.8) return 'from-emerald-400 to-cyan-400';
  if (confidence >= 0.55) return 'from-amber-400 to-orange-400';
  return 'from-slate-400 to-slate-500';
};

export const AgentReasoningPanel = ({ gameState, viewMode }) => {
  const { players = {} } = gameState || {};
  const allowDebugView = viewMode === 'god' || viewMode === 'debug';
  
  const playerList = Object.values(players)
    .filter(p => p.reasoning_summary)
    .sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0));
  
  const recentPlayers = playerList.slice(0, 5);

  if (!allowDebugView) {
    return (
      <div className="arena-glass rounded-3xl p-4">
        <div className="flex items-center justify-between mb-3">
          <div>
            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Decision Trace</div>
            <h2 className="arena-title mt-1 text-lg font-black text-white">Agent 推理摘要</h2>
          </div>
        </div>
        <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/40 px-4 py-6 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-amber-300/20 bg-amber-500/10 text-amber-200">
            隐
          </div>
          <p className="text-sm text-gray-400">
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
    <div className="arena-glass rounded-3xl p-4">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Decision Trace</div>
          <h2 className="arena-title mt-1 text-lg font-black text-white">Agent 推理摘要</h2>
          <p className="mt-1 text-xs text-gray-400">仅 debug / god 视角可见，用于审计 Agent 最近决策链。</p>
        </div>
        {recentPlayers.length > 0 && (
          <span className="rounded-full border border-white/10 bg-white/[0.06] px-3 py-1 text-xs font-semibold text-gray-300">
            {recentPlayers.length} 条记录
          </span>
        )}
      </div>

      {recentPlayers.length > 0 ? (
        <div className="arena-scroll max-h-72 space-y-3 overflow-y-auto pr-1">
          {recentPlayers.map((player, index) => {
            const playerNum = player.player_id?.replace('player_', '') || '?';
            const action = actionNames[player.last_action?.action] || player.last_action?.action;
            const target = player.last_action?.target?.replace('player_', '');
            const confidence = Number(player.confidence || 0);
            
            return (
              <div 
                key={player.player_id}
                className="rounded-2xl border border-white/10 bg-gray-950/55 p-3 shadow-lg transition hover:-translate-y-0.5 hover:bg-gray-900/75"
              >
                <div className="flex items-start gap-3">
                  <div className="flex-shrink-0">
                    <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-gradient-to-br from-indigo-600 to-purple-700 text-xl shadow-inner">
                      {getRoleIcon(player.role)}
                    </div>
                  </div>
                  
                  <div className="flex-1 min-w-0">
                    <div className="mb-1 flex flex-wrap items-center gap-2">
                      <span className="font-bold text-white">P{playerNum}</span>
                      <span className={`rounded-full px-2 py-0.5 text-xs ${
                        player.role === 'werewolf' ? 'bg-red-600/50 text-red-300' : 'bg-blue-600/50 text-blue-300'
                      }`}>
                        {getRoleLabel(player.role)}
                      </span>
                      {action && (
                        <span className="rounded-full bg-gray-700/70 px-2 py-0.5 text-xs text-gray-300">
                          {action}{target && ` P${target}`}
                        </span>
                      )}
                      <span className="ml-auto font-mono text-[11px] text-gray-500">#{index + 1}</span>
                    </div>
                    
                    <div className="mb-3 rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-sm leading-relaxed text-gray-200">
                      {player.reasoning_summary}
                    </div>
                    
                    <div className="flex items-center gap-3">
                      {player.confidence !== undefined && (
                        <div className="flex items-center gap-2 flex-1">
                          <span className="text-xs text-gray-500">置信度:</span>
                          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-gray-800">
                            <div 
                              className={`h-full bg-gradient-to-r ${getConfidenceTone(confidence)} transition-all`}
                              style={{ width: `${confidence * 100}%` }}
                            />
                          </div>
                          <span className="text-xs font-semibold text-emerald-300">{Math.round(confidence * 100)}%</span>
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
        <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/40 py-6 text-center">
          <p className="text-sm text-gray-400">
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
