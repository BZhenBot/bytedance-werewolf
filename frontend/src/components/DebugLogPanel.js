import { useState } from 'react';
import { getSystemEvents } from './GameEventTimeline';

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

export const DebugLogPanel = ({ events, gameState }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const systemEvents = getSystemEvents(events);

  return (
    <div className="bg-gray-800/80 rounded-2xl border border-gray-700 overflow-hidden">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between p-4 hover:bg-gray-700/50 transition-colors"
      >
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>🔧</span> 开发者调试信息
        </h2>
        <div className="flex items-center gap-2">
          {systemEvents.length > 0 && (
            <span className="text-xs text-gray-400 bg-gray-700 px-2 py-1 rounded">{systemEvents.length} 条</span>
          )}
          <span className={`text-gray-400 transition-transform duration-300 ${isExpanded ? 'rotate-180' : ''}`}>
            ▼
          </span>
        </div>
      </button>

      {isExpanded && (
        <div className="p-4 border-t border-gray-700 space-y-4 max-h-96 overflow-y-auto">
          {systemEvents.length > 0 && (
            <div>
              <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
                <span>📡</span> 系统事件 ({systemEvents.length})
              </h3>
              <div className="space-y-1 max-h-32 overflow-y-auto">
                {systemEvents.slice(-10).map((event, index) => (
                  <div 
                    key={index}
                    className="flex items-start gap-2 text-xs p-2 bg-gray-900/50 rounded"
                  >
                    <span className="text-gray-500 whitespace-nowrap w-16">
                      {formatTime(event.timestamp)}
                    </span>
                    <span className="text-blue-400 font-mono w-24">{event.event_type}</span>
                    <span className="text-gray-400 flex-1 truncate">
                      {event.data ? JSON.stringify(event.data) : ''}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div>
            <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
              <span>📋</span> 游戏状态 (Game State)
            </h3>
            <pre className="text-xs bg-gray-900 p-3 rounded-lg overflow-x-auto text-gray-300 font-mono max-h-40 overflow-y-auto border border-gray-700">
              {JSON.stringify(gameState, null, 2) || '{}'}
            </pre>
          </div>

          <div>
            <h3 className="text-sm font-medium text-gray-400 mb-2 flex items-center gap-2">
              <span>📜</span> 最近事件 (Raw)
            </h3>
            <pre className="text-xs bg-gray-900 p-3 rounded-lg overflow-x-auto text-gray-300 font-mono max-h-32 overflow-y-auto border border-gray-700">
              {JSON.stringify(events.slice(-5), null, 2) || '[]'}
            </pre>
          </div>

          <div className="text-xs text-blue-400 bg-blue-900/20 p-3 rounded border border-blue-500/30">
            <p className="font-medium mb-1">💡 调试提示:</p>
            <ul className="list-disc list-inside text-blue-300 space-y-1">
              <li>此面板仅用于开发调试</li>
              <li>WebSocket 连接状态在顶部实时显示</li>
              <li>API 请求可在浏览器开发者工具中查看</li>
              <li>正式观战时建议折叠此面板</li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
};
