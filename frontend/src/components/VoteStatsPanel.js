export const VoteStatsPanel = ({ gameState }) => {
  const { vote_results = {}, votes = {}, phase, abstain_count = 0, alive_players = [] } = gameState || {};
  
  const hasVotes = Object.keys(votes).length > 0;
  const hasResults = Object.keys(vote_results).length > 0;

  const sortedResults = Object.entries(vote_results)
    .sort((a, b) => b[1] - a[1]);

  const totalVotes = Object.values(vote_results).reduce((sum, count) => sum + count, 0);
  const leader = sortedResults[0];
  const runnerUp = sortedResults[1];

  const voteFlows = Object.entries(votes).map(([voter, target]) => ({
    voter: voter.replace('player_', ''),
    target,
    targetLabel: target === 'abstain' ? '弃票' : `P${String(target || '').replace('player_', '')}`,
    isAbstain: target === 'abstain'
  }));
  const derivedAbstainCount = abstain_count || voteFlows.filter(flow => flow.isAbstain).length;
  const expectedVotes = alive_players.length || voteFlows.length;
  const turnoutPercent = expectedVotes > 0 ? Math.round((voteFlows.length / expectedVotes) * 100) : 0;
  const leaderMargin = leader ? leader[1] - (runnerUp?.[1] || 0) : 0;
  const pressureLabel = !leader
    ? '等待票型'
    : leaderMargin === 0
      ? '并列高压'
      : leaderMargin === 1
        ? '一票差'
        : '领先稳定';
  const pressureTone = !leader
    ? 'text-gray-300'
    : leaderMargin <= 1
      ? 'text-red-200'
      : 'text-emerald-200';

  return (
    <div className="arena-glass rounded-3xl p-4">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Vote War Room</div>
          <h2 className="arena-title mt-1 text-lg font-black text-white">投票统计</h2>
          <p className="mt-1 text-xs text-gray-400">跟踪票型流向、领先目标和弃票风险。</p>
        </div>
        {hasVotes && (
          <span className="rounded-full border border-white/10 bg-white/[0.06] px-3 py-1 text-sm font-semibold text-gray-300">
            {voteFlows.length} 票已投
          </span>
        )}
      </div>

      <div className="mb-4 grid grid-cols-3 gap-2 text-center text-sm">
        <div className="rounded-2xl border border-white/10 bg-gray-950/60 px-3 py-2">
          <div className="text-xs text-gray-500">已投票</div>
          <div className="mt-1 font-bold text-white">{voteFlows.length}</div>
        </div>
        <div className="rounded-2xl border border-cyan-400/15 bg-cyan-500/10 px-3 py-2">
          <div className="text-xs text-gray-500">有效票</div>
          <div className="mt-1 font-bold text-cyan-200">{totalVotes}</div>
        </div>
        <div className="rounded-2xl border border-amber-400/15 bg-amber-500/10 px-3 py-2">
          <div className="text-xs text-gray-500">弃票</div>
          <div className="mt-1 font-bold text-amber-200">{derivedAbstainCount}</div>
        </div>
      </div>

      <div className="mb-4 grid gap-2 md:grid-cols-3">
        <div className="rounded-2xl border border-cyan-400/15 bg-cyan-500/10 p-3">
          <div className="text-xs font-semibold uppercase tracking-[0.18em] text-cyan-200">Turnout</div>
          <div className="mt-1 text-xl font-black text-white">{turnoutPercent}%</div>
          <div className="mt-1 text-xs text-gray-400">{voteFlows.length}/{expectedVotes || 0} seats locked</div>
        </div>
        <div className="rounded-2xl border border-orange-400/15 bg-orange-500/10 p-3">
          <div className="text-xs font-semibold uppercase tracking-[0.18em] text-orange-200">Pressure</div>
          <div className={`mt-1 text-xl font-black ${pressureTone}`}>{pressureLabel}</div>
          <div className="mt-1 text-xs text-gray-400">领先差距 {leader ? `${leaderMargin} 票` : '-'}</div>
        </div>
        <div className={`rounded-2xl border p-3 ${
          derivedAbstainCount > 0
            ? 'border-amber-400/25 bg-amber-500/10'
            : 'border-emerald-400/15 bg-emerald-500/10'
        }`}>
          <div className="text-xs font-semibold uppercase tracking-[0.18em] text-gray-400">Abstain Risk</div>
          <div className={`mt-1 text-xl font-black ${derivedAbstainCount > 0 ? 'text-amber-200' : 'text-emerald-200'}`}>
            {derivedAbstainCount > 0 ? `${derivedAbstainCount} 张弃票` : '无弃票'}
          </div>
          <div className="mt-1 text-xs text-gray-400">弃票不进入任何玩家票仓</div>
        </div>
      </div>

      {hasResults || hasVotes ? (
        <div className="space-y-4">
          {leader && (
            <div className="rounded-2xl border border-orange-400/25 bg-orange-500/10 p-3">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-[0.18em] text-orange-200/80">Current Heat</div>
                  <div className="mt-1 text-sm text-gray-300">当前领先</div>
                </div>
                <span className="text-xl font-black text-orange-200">
                  P{leader[0]?.replace('player_', '')} ({leader[1]}票)
                </span>
              </div>
            </div>
          )}

          {hasVotes && (
            <div>
              <h3 className="mb-2 text-sm font-semibold text-gray-300">投票流向</h3>
              <div className="flex flex-wrap gap-2">
                {voteFlows.map((flow, index) => (
                  <div 
                    key={index}
                    className={`flex items-center gap-1 rounded-2xl border px-3 py-1.5 shadow-lg ${
                      flow.isAbstain ? 'bg-slate-500/20 border-slate-500/30' : 'bg-orange-500/20 border-orange-500/30'
                    }`}
                  >
                    <span className="text-white font-bold text-sm">P{flow.voter}</span>
                    <span className={flow.isAbstain ? 'text-slate-300' : 'text-orange-400'}>→</span>
                    <span className="text-white font-bold text-sm">{flow.targetLabel}</span>
                  </div>
                ))}
              </div>
              {derivedAbstainCount > 0 && (
                <p className="mt-2 text-xs text-slate-300">弃票数：{derivedAbstainCount}，不计入任何玩家得票。</p>
              )}
            </div>
          )}

          {hasResults && (
            <div>
              <h3 className="mb-2 text-sm font-semibold text-gray-300">票数统计</h3>
              <div className="space-y-2">
                {sortedResults.map(([target, count]) => {
                  const percentage = totalVotes > 0 ? (count / totalVotes) * 100 : 0;
                  const playerNum = target?.replace('player_', '') || target;
                  
                  return (
                    <div key={target} className="relative rounded-2xl border border-white/10 bg-gray-950/45 p-3">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-sm text-white font-medium">P{playerNum}</span>
                        <span className="text-sm text-orange-400 font-bold">{count} 票</span>
                      </div>
                      <div className="h-2.5 overflow-hidden rounded-full bg-gray-800">
                        <div 
                          className="h-full bg-gradient-to-r from-orange-500 to-red-500 transition-all duration-500"
                          style={{ width: `${percentage}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

            </div>
          )}
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/35 py-6 text-center">
          <p className="text-sm text-gray-400">
            当前阶段暂无投票
          </p>
          <p className="text-gray-500 text-xs mt-1">
            进入投票阶段后展示投票流向
          </p>
          {phase !== 'vote' && (
            <p className="mt-2 text-xs text-gray-600">
              当前阶段: {phase === 'night' ? '🌙 夜晚' : phase === 'day' ? '☀️ 白天发言' : phase === 'judgement' ? '⚖️ 裁决' : phase || '准备中'}
            </p>
          )}
        </div>
      )}
    </div>
  );
};
