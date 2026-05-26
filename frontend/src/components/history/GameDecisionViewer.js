const GameDecisionViewer = ({ decisions = [], visibility = 'public' }) => (
  <div className="rounded-2xl border border-gray-700 bg-gray-800/80 p-4">
    <h3 className="text-white font-bold mb-4">Agent 决策记录</h3>
    <div className="space-y-3 max-h-[420px] overflow-auto pr-2">
      {decisions.map(decision => {
        const payload = decision.payload || {};
        return (
          <div key={decision.id || decision.event_index} className="rounded-xl bg-gray-900/60 border border-gray-700 p-3">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-xs text-gray-300">
              <span>Agent：{payload.agent_id || decision.actor_id}</span>
              <span>角色：{payload.role || '-'}</span>
              <span>阶段：{decision.phase || payload.phase}</span>
              <span>来源：{payload.action_source || '-'}</span>
              <span>修复：{payload.repair_reason || '-'}</span>
              <span>Memory：{(payload.memory_ids_used || []).length > 0 ? '是' : '否'}</span>
            </div>
            <div className="mt-2 text-sm text-gray-100">
              最终行动：{JSON.stringify(payload.final_action || {}, null, 0)}
            </div>
            {visibility === 'debug' && (
              <pre className="mt-2 max-h-48 overflow-auto rounded-lg bg-black/40 p-2 text-xs text-gray-300">
                {JSON.stringify(payload, null, 2)}
              </pre>
            )}
          </div>
        );
      })}
    </div>
  </div>
);

export default GameDecisionViewer;

