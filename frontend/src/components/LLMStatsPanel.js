import { useState } from 'react';

export const LLMStatsPanel = ({ llmStats, viewMode }) => {
  const [isExpanded, setIsExpanded] = useState(false);

  // 只在调试模式显示完整信息
  if (viewMode !== 'debug') {
    return null;
  }

  if (!llmStats) {
    return null;
  }

  return (
    <div className="bg-gray-800/80 rounded-2xl border border-gray-700 overflow-hidden mb-4">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between p-4 hover:bg-gray-700/50 transition-colors"
      >
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>🤖</span> LLM 观测信息
        </h2>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-400 bg-gray-700 px-2 py-1 rounded">
            {llmStats.llm_call_count || 0} 次调用
          </span>
          <span className={`text-gray-400 transition-transform duration-300 ${isExpanded ? 'rotate-180' : ''}`}>
            ▼
          </span>
        </div>
      </button>

      {isExpanded && (
        <div className="p-4 border-t border-gray-700 space-y-4">
          {/* 基本统计 */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-gray-900/50 rounded-lg p-3">
              <div className="text-xs text-gray-400 mb-1">使用模型</div>
              <div className="text-sm font-medium text-cyan-400">
                {llmStats.model_used || 'unknown'}
              </div>
            </div>
            <div className="bg-gray-900/50 rounded-lg p-3">
              <div className="text-xs text-gray-400 mb-1">总 Token</div>
              <div className="text-sm font-medium text-green-400">
                {llmStats.total_tokens?.toLocaleString() || 0}
              </div>
            </div>
            <div className="bg-gray-900/50 rounded-lg p-3">
              <div className="text-xs text-gray-400 mb-1">平均延迟</div>
              <div className="text-sm font-medium text-yellow-400">
                {llmStats.average_latency_ms?.toFixed(0) || 0} ms
              </div>
            </div>
            <div className="bg-gray-900/50 rounded-lg p-3">
              <div className="text-xs text-gray-400 mb-1">估算费用</div>
              <div className="text-sm font-medium text-red-400">
                ¥{llmStats.estimated_cost?.toFixed(4) || 0}
              </div>
            </div>
          </div>

          {/* Token 详细信息 */}
          <div className="bg-gray-900/30 rounded-lg p-3">
            <h3 className="text-sm font-medium text-gray-300 mb-2">📊 Token 分布</h3>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-400">输入 Token:</span>
                <span className="text-blue-400 font-mono">
                  {llmStats.total_prompt_tokens?.toLocaleString() || 0}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-400">输出 Token:</span>
                <span className="text-purple-400 font-mono">
                  {llmStats.total_completion_tokens?.toLocaleString() || 0}
                </span>
              </div>
            </div>
          </div>

          {/* 代表性发言样本 */}
          {llmStats.representative_speeches && llmStats.representative_speeches.length > 0 && (
            <div>
              <h3 className="text-sm font-medium text-gray-300 mb-2 flex items-center gap-2">
                <span>🗣️</span> 代表性发言样本
              </h3>
              <div className="space-y-2">
                {llmStats.representative_speeches.map((speech, index) => (
                  <div key={index} className="bg-gray-900/30 rounded-lg p-3 text-sm">
                    <div className="text-gray-400 text-xs mb-1">#{index + 1}</div>
                    <div className="text-gray-200">{speech.message}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 关键投票理由 */}
          {llmStats.key_vote_explanations && llmStats.key_vote_explanations.length > 0 && (
            <div>
              <h3 className="text-sm font-medium text-gray-300 mb-2 flex items-center gap-2">
                <span>📋</span> 关键投票理由
              </h3>
              <div className="space-y-2">
                {llmStats.key_vote_explanations.map((vote, index) => (
                  <div key={index} className="bg-gray-900/30 rounded-lg p-3 text-sm">
                    <div className="text-gray-400 text-xs mb-1">#{index + 1}</div>
                    <div className="text-gray-200">{vote.reason}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 提示信息 */}
          <div className="text-xs text-orange-400 bg-orange-900/20 p-3 rounded border border-orange-500/30">
            <p className="font-medium mb-1">⚠️ 调试信息</p>
            <ul className="list-disc list-inside text-orange-300 space-y-1">
              <li>此面板仅在调试模式可见</li>
              <li>包含 LLM 调用的详细信息</li>
              <li>Token 费用基于模型价格估算</li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
};

export default LLMStatsPanel;
