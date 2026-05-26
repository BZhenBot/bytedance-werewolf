const AgentMemoryList = ({ agents = [], selectedAgentId, onSelect }) => {
  if (!agents.length) {
    return <div className="text-gray-400 text-sm p-4">暂无 Agent Memory。跑几局后这里会长出经验。</div>;
  }

  return (
    <div className="space-y-3">
      {agents.map(agent => (
        <button
          key={agent.agent_id}
          onClick={() => onSelect(agent.agent_id)}
          className={`w-full text-left rounded-xl border p-4 transition ${
            selectedAgentId === agent.agent_id
              ? 'border-fuchsia-400 bg-fuchsia-500/10'
              : 'border-gray-700 bg-gray-800/70 hover:border-gray-500'
          }`}
        >
          <div className="font-mono text-sm text-white">{agent.agent_id}</div>
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-gray-300">
            <span>总数：{agent.memory_count}</span>
            <span>自我：{agent.self_lesson_count}</span>
            <span>角色：{agent.role_lesson_count}</span>
            <span>风格：{agent.opponent_style_count}</span>
          </div>
          <div className="mt-2 text-xs text-gray-500">更新：{agent.last_updated_at || '-'}</div>
        </button>
      ))}
    </div>
  );
};

export default AgentMemoryList;

