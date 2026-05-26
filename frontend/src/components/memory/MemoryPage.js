import { useEffect, useState, useCallback } from 'react';
import { apiFetch, ENDPOINTS } from '../../api';
import AgentMemoryList from './AgentMemoryList';
import AgentMemoryDetail from './AgentMemoryDetail';
import MemoryUsageTimeline from './MemoryUsageTimeline';

const MemoryPage = () => {
  const [agents, setAgents] = useState([]);
  const [selectedAgentId, setSelectedAgentId] = useState(null);
  const [memories, setMemories] = useState([]);
  const [usage, setUsage] = useState([]);
  const [filter, setFilter] = useState('');
  const [error, setError] = useState('');

  const loadAgents = useCallback(async () => {
    try {
      const data = await apiFetch(ENDPOINTS.memoryAgents());
      setAgents(data.agents || []);
      if (!selectedAgentId && data.agents?.length) setSelectedAgentId(data.agents[0].agent_id);
    } catch (err) {
      setError(err.message);
    }
  }, [selectedAgentId]);

  const loadAgent = useCallback(async () => {
    if (!selectedAgentId) return;
    try {
      const params = filter ? new URLSearchParams({ memory_type: filter }).toString() : '';
      const [memoryData, usageData] = await Promise.all([
        apiFetch(ENDPOINTS.agentMemories(selectedAgentId, params)),
        apiFetch(ENDPOINTS.agentMemoryUsage(selectedAgentId, 'limit=100')),
      ]);
      setMemories(memoryData.memories || []);
      setUsage(usageData.usage || []);
    } catch (err) {
      setError(err.message);
    }
  }, [selectedAgentId, filter]);

  useEffect(() => { loadAgents(); }, [loadAgents]);
  useEffect(() => { loadAgent(); }, [loadAgent]);

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-gray-700 bg-gray-800/70 p-5">
        <h2 className="text-2xl font-bold text-white">Agent Memory</h2>
        <p className="text-gray-400 text-sm mt-1">查看跨局长期记忆和 retrieved / injected_to_prompt 使用记录。</p>
        {error && <div className="mt-3 text-sm text-red-300">{error}</div>}
      </div>
      <div className="grid grid-cols-1 xl:grid-cols-[360px_1fr] gap-4">
        <AgentMemoryList agents={agents} selectedAgentId={selectedAgentId} onSelect={setSelectedAgentId} />
        <div className="space-y-4">
          <AgentMemoryDetail memories={memories} filter={filter} onFilterChange={setFilter} />
          <MemoryUsageTimeline usage={usage} />
        </div>
      </div>
    </div>
  );
};

export default MemoryPage;

