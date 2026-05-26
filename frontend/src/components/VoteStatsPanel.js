export const VoteStatsPanel = ({ gameState }) => {
  const { vote_results = {}, votes = {}, phase, abstain_count = 0 } = gameState || {};
  
  const hasVotes = Object.keys(votes).length > 0;
  const hasResults = Object.keys(vote_results).length > 0;

  const sortedResults = Object.entries(vote_results)
    .sort((a, b) => b[1] - a[1]);

  const totalVotes = Object.values(vote_results).reduce((sum, count) => sum + count, 0);

  const voteFlows = Object.entries(votes).map(([voter, target]) => ({
    voter: voter.replace('player_', ''),
    target,
    targetLabel: target === 'abstain' ? '弃票' : `P${String(target || '').replace('player_', '')}`,
    isAbstain: target === 'abstain'
  }));

  return (
    <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>📊</span> 投票统计
        </h2>
        {hasVotes && <span className="text-sm text-gray-400">{voteFlows.length} 票已投</span>}
      </div>

      {hasResults || hasVotes ? (
        <div className="space-y-4">
          {hasVotes && (
            <div>
              <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
                <span>🗳️</span> 投票流向
              </h3>
              <div className="flex flex-wrap gap-2">
                {voteFlows.map((flow, index) => (
                  <div 
                    key={index}
                    className={`flex items-center gap-1 px-3 py-1.5 rounded-lg border ${
                      flow.isAbstain ? 'bg-slate-500/20 border-slate-500/30' : 'bg-orange-500/20 border-orange-500/30'
                    }`}
                  >
                    <span className="text-white font-bold text-sm">P{flow.voter}</span>
                    <span className={flow.isAbstain ? 'text-slate-300' : 'text-orange-400'}>→</span>
                    <span className="text-white font-bold text-sm">{flow.targetLabel}</span>
                  </div>
                ))}
              </div>
              {abstain_count > 0 && (
                <p className="mt-2 text-xs text-slate-300">弃票数：{abstain_count}，不计入任何玩家得票。</p>
              )}
            </div>
          )}

          {hasResults && (
            <div>
              <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
                <span>📈</span> 票数统计
              </h3>
              <div className="space-y-2">
                {sortedResults.map(([target, count]) => {
                  const percentage = totalVotes > 0 ? (count / totalVotes) * 100 : 0;
                  const playerNum = target?.replace('player_', '') || target;
                  
                  return (
                    <div key={target} className="relative">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-sm text-white font-medium">P{playerNum}</span>
                        <span className="text-sm text-orange-400 font-bold">{count} 票</span>
                      </div>
                      <div className="h-2.5 bg-gray-700 rounded-full overflow-hidden">
                        <div 
                          className="h-full bg-gradient-to-r from-orange-500 to-red-500 transition-all duration-500"
                          style={{ width: `${percentage}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {sortedResults[0] && (
                <div className="mt-3 p-3 bg-orange-500/20 rounded-lg border border-orange-500/30">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-gray-300">当前领先:</span>
                    <span className="text-base font-bold text-orange-400">
                      P{sortedResults[0][0]?.replace('player_', '')} ({sortedResults[0][1]}票)
                    </span>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <div className="text-center py-6">
          <div className="text-4xl mb-2">🗳️</div>
          <p className="text-gray-400 text-sm">
            当前阶段暂无投票
          </p>
          <p className="text-gray-500 text-xs mt-1">
            进入投票阶段后展示投票流向
          </p>
          {phase !== 'vote' && (
            <p className="text-gray-600 text-xs mt-2">
              当前阶段: {phase === 'night' ? '🌙 夜晚' : phase === 'day' ? '☀️ 白天发言' : phase === 'judgement' ? '⚖️ 裁决' : phase || '准备中'}
            </p>
          )}
        </div>
      )}
    </div>
  );
};
