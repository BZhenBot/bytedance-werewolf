const truncate = (value, limit = 220) => {
  const text = typeof value === 'string' ? value : JSON.stringify(value || '');
  return text.length > limit ? `${text.slice(0, limit)}...` : text;
};

const sourceTone = (source) => {
  if (source === 'llm') return 'border-emerald-400/25 bg-emerald-500/15 text-emerald-200';
  if (source === 'fallback') return 'border-amber-400/25 bg-amber-500/15 text-amber-200';
  if (source === 'human') return 'border-cyan-400/25 bg-cyan-500/15 text-cyan-200';
  return 'border-gray-600 bg-gray-700/70 text-gray-200';
};

const GameDecisionViewer = ({ decisions = [], visibility = 'public' }) => (
  <section className="arena-glass-strong overflow-hidden rounded-3xl">
    <div className="border-b border-white/10 bg-black/20 p-4">
      <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Decision Ledger</div>
      <div className="mt-1 flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
        <div>
          <h3 className="arena-title text-xl font-black text-white">Agent 决策记录</h3>
          <p className="mt-1 text-xs text-gray-400">串联 RolePolicy、Memory 注入、Fallback 修复与最终行动。</p>
        </div>
        <span className="rounded-full border border-white/10 bg-white/[0.06] px-3 py-1 text-xs font-semibold text-gray-300">
          {decisions.length} 条记录
        </span>
      </div>
    </div>
    <div className="arena-scroll max-h-[460px] space-y-3 overflow-auto p-4 pr-3">
      {decisions.map(decision => {
        const payload = decision.payload || {};
        const policy = payload.policy_suggestion || {};
        const memoryIds = payload.memory_ids_used || [];
        const fallbackReason = payload.fallback_reason || (payload.fallback_used ? payload.repair_reason : '');
        return (
          <div key={decision.id || decision.event_index} className="rounded-2xl border border-white/10 bg-gray-950/55 p-4 shadow-lg transition hover:-translate-y-0.5 hover:border-fuchsia-300/25 hover:bg-gray-900/75">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded-full border border-cyan-400/20 bg-cyan-500/10 px-2 py-0.5 font-mono text-cyan-100">
                {payload.agent_id || decision.actor_id || 'unknown-agent'}
              </span>
              <span className="rounded-full border border-blue-400/20 bg-blue-500/10 px-2 py-0.5 text-blue-200">角色：{payload.role || '-'}</span>
              <span className="rounded-full border border-purple-400/20 bg-purple-500/10 px-2 py-0.5 text-purple-200">阶段：{decision.phase || payload.phase || '-'}</span>
              <span className={`rounded-full border px-2 py-0.5 ${sourceTone(payload.action_source)}`}>来源：{payload.action_source || '-'}</span>
              <span className={`rounded-full border px-2 py-0.5 ${fallbackReason ? 'border-amber-400/25 bg-amber-500/15 text-amber-200' : 'border-emerald-400/25 bg-emerald-500/15 text-emerald-200'}`}>Fallback：{fallbackReason || '无'}</span>
              <span className={`rounded-full border px-2 py-0.5 ${memoryIds.length ? 'border-fuchsia-400/25 bg-fuchsia-500/15 text-fuchsia-200' : 'border-gray-600 bg-gray-700/70 text-gray-200'}`}>
                Memory：{memoryIds.length ? `${memoryIds.length} 条` : '未注入'}
              </span>
            </div>
            <div className="mt-3 grid gap-3 text-sm text-gray-100 md:grid-cols-2">
              <div className="rounded-xl border border-white/10 bg-black/25 p-3">
                <div className="text-xs text-gray-400">RolePolicy 建议</div>
                <div className="mt-1 font-semibold text-white">{policy.suggested_action_type || '-'} {policy.suggested_target ? `→ ${policy.suggested_target}` : ''}</div>
                {policy.suggested_reason && <div className="mt-1 text-xs text-gray-400">{truncate(policy.suggested_reason, 120)}</div>}
              </div>
              <div className="rounded-xl border border-white/10 bg-black/25 p-3">
                <div className="text-xs text-gray-400">最终行动</div>
                <div className="mt-1 font-mono text-xs text-cyan-100">{JSON.stringify(payload.final_action || {}, null, 0)}</div>
              </div>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-gray-400 md:grid-cols-3">
              <span className="rounded-xl bg-black/20 px-2 py-1">修复：{payload.repair_reason || '无'}</span>
              <span className="rounded-xl bg-black/20 px-2 py-1">事件：#{decision.event_index || decision.id || '-'}</span>
              <span className="rounded-xl bg-black/20 px-2 py-1">可见性：{visibility}</span>
            </div>
            {visibility === 'debug' && (
              <div className="mt-3 rounded-xl border border-fuchsia-400/15 bg-black/45 p-3 text-xs text-gray-300">
                <div className="text-gray-500">LLM raw output 摘要</div>
                <div className="mt-1 whitespace-pre-wrap">{truncate(payload.llm_raw_output || '无 LLM 输出记录')}</div>
                {memoryIds.length > 0 && (
                  <div className="mt-2 text-emerald-300">Memory IDs：{memoryIds.join(', ')}</div>
                )}
              </div>
            )}
          </div>
        );
      })}
      {decisions.length === 0 && (
        <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/40 p-6 text-sm text-gray-400">
          暂无 Agent 决策记录。Debug 视角下完成 AI 行动后会显示 LLM 输出、策略建议和最终行动。
        </div>
      )}
    </div>
  </section>
);

export default GameDecisionViewer;
