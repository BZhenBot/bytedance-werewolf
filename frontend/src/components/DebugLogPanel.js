import { useState } from 'react';
import { getSystemEvents } from './GameEventTimeline';
import { formatTime } from '../utils/constants';

const getEventType = (event) => event.event_type || event.type || 'unknown';
const getEventData = (event) => event.data || event.payload || {};

const auditEventTypes = new Set(['fallback', 'action_fallback', 'memory_write', 'memory_updated', 'memory_retrieved', 'agent_decision']);

const summarizeEvent = (event) => {
  const eventType = getEventType(event);
  const data = getEventData(event);
  if (eventType === 'fallback' || eventType === 'action_fallback') {
    return `${data.actor_id || data.player_id || data.player || 'unknown'} · ${data.fallback_reason || data.reason || 'fallback'}`;
  }
  if (eventType === 'memory_write' || eventType === 'memory_updated') {
    return `${data.actor_id || data.player_id || data.player || 'unknown'} · ${data.scope || 'unknown'} memory`;
  }
  if (eventType === 'agent_decision') {
    return `${data.actor_id || data.player_id || data.player || 'unknown'} · ${data.action_source || 'decision'}`;
  }
  return data.message || data.text || JSON.stringify(data).slice(0, 120);
};

const AuditMetric = ({ label, value, detail, tone = 'text-white' }) => (
  <div className="arena-sheen rounded-2xl border border-white/10 bg-white/[0.055] p-3">
    <div className="text-[11px] uppercase tracking-[0.18em] text-gray-500">{label}</div>
    <div className={`mt-1 text-xl font-black ${tone}`}>{value}</div>
    {detail && <div className="mt-1 text-xs leading-relaxed text-gray-400">{detail}</div>}
  </div>
);

export const DebugLogPanel = ({ events, gameState }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const safeEvents = events || [];
  const systemEvents = getSystemEvents(safeEvents);
  const recentEvents = safeEvents.slice(-5);
  const auditEvents = safeEvents.filter(event => auditEventTypes.has(getEventType(event))).slice(-8);
  const fallbackEvents = safeEvents.filter(event => ['fallback', 'action_fallback'].includes(getEventType(event)));
  const memoryEvents = safeEvents.filter(event => ['memory_write', 'memory_updated', 'memory_retrieved'].includes(getEventType(event)));
  const debugEvents = safeEvents.filter(event => {
    const visibility = getEventData(event).visibility || getEventData(event).scope;
    return visibility === 'debug' || getEventType(event).includes('debug');
  });
  const eventTypeCounts = recentEvents.reduce((accumulator, event) => {
    const key = getEventType(event);
    accumulator[key] = (accumulator[key] || 0) + 1;
    return accumulator;
  }, {});
  const riskLevel = fallbackEvents.length > 0 ? '需要复核' : '正常';
  const riskTone = fallbackEvents.length > 0 ? 'text-amber-200' : 'text-emerald-200';

  return (
    <div className="arena-glass-strong overflow-hidden rounded-3xl">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full p-4 text-left transition-colors hover:bg-white/[0.04]"
      >
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="arena-chip inline-flex rounded-full px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.22em]">Debug Audit</div>
            <h2 className="arena-title mt-2 text-2xl font-black text-white">Debug Audit Console</h2>
            <p className="mt-1 text-sm text-gray-400">系统事件、fallback、memory 写入与原始状态的调试审计台</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-cyan-400/25 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-200">
              {safeEvents.length} events
            </span>
            <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${
              fallbackEvents.length > 0 ? 'border-amber-400/25 bg-amber-500/10 text-amber-200' : 'border-emerald-400/25 bg-emerald-500/10 text-emerald-200'
            }`}>
              {riskLevel}
            </span>
            <span className={`text-gray-400 transition-transform duration-300 ${isExpanded ? 'rotate-180' : ''}`}>
              ▼
            </span>
          </div>
        </div>
      </button>

      {isExpanded && (
        <div className="arena-scroll max-h-[34rem] space-y-4 overflow-y-auto border-t border-white/10 p-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <AuditMetric label="System" value={systemEvents.length} detail="非游戏主线事件" tone="text-cyan-200" />
            <AuditMetric label="Fallback" value={fallbackEvents.length} detail="需要解释的降级" tone={fallbackEvents.length > 0 ? 'text-amber-200' : 'text-emerald-200'} />
            <AuditMetric label="Memory" value={memoryEvents.length} detail="记忆读写/注入事件" tone="text-indigo-200" />
            <AuditMetric label="Phase" value={gameState?.phase || '-'} detail={`Debug events ${debugEvents.length}`} tone={riskTone} />
          </div>

          {Object.keys(eventTypeCounts).length > 0 && (
            <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
              <div className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Recent Event Mix</div>
              <div className="mt-2 flex flex-wrap gap-2">
                {Object.entries(eventTypeCounts).map(([eventType, count]) => (
                  <span key={eventType} className="rounded-full border border-white/10 bg-white/[0.055] px-3 py-1 text-xs font-semibold text-gray-300">
                    {eventType} · {count}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-gray-200">Audit Signals</h3>
              <span className="text-xs text-gray-500">{auditEvents.length} visible</span>
            </div>
            {auditEvents.length > 0 ? (
              <div className="mt-3 space-y-2">
                {auditEvents.map((event, index) => {
                  const eventType = getEventType(event);
                  const isFallback = eventType === 'fallback' || eventType === 'action_fallback';
                  return (
                    <div key={`${eventType}-${index}`} className={`rounded-xl border p-3 text-xs ${
                      isFallback ? 'border-amber-400/25 bg-amber-500/10' : 'border-white/10 bg-white/[0.035]'
                    }`}>
                      <div className="flex items-center justify-between gap-2">
                        <span className={isFallback ? 'font-bold text-amber-200' : 'font-bold text-cyan-200'}>{eventType}</span>
                        <span className="font-mono text-gray-500">{formatTime(event.timestamp || event.created_at)}</span>
                      </div>
                      <div className="mt-1 truncate text-gray-300">{summarizeEvent(event)}</div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="mt-3 rounded-xl border border-dashed border-white/10 bg-white/[0.03] p-4 text-sm text-gray-500">
                当前没有 fallback、memory 或 agent decision 审计事件。
              </div>
            )}
          </div>

          {systemEvents.length > 0 && (
            <div>
              <h3 className="text-sm font-bold text-gray-200 mb-2">System Events ({systemEvents.length})</h3>
              <div className="space-y-2 max-h-40 overflow-y-auto pr-1">
                {systemEvents.slice(-10).map((event, index) => (
                  <div 
                    key={index}
                    className="flex items-start gap-2 rounded-xl border border-white/10 bg-gray-950/45 p-2 text-xs"
                  >
                    <span className="text-gray-500 whitespace-nowrap w-16 font-mono">
                      {formatTime(event.timestamp || event.created_at)}
                    </span>
                    <span className="text-blue-300 font-mono w-28">{getEventType(event)}</span>
                    <span className="text-gray-400 flex-1 truncate">
                      {JSON.stringify(getEventData(event))}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div>
            <h3 className="text-sm font-bold text-gray-200 mb-2">Game State Snapshot</h3>
            <pre className="max-h-44 overflow-x-auto overflow-y-auto rounded-2xl border border-white/10 bg-gray-950/70 p-3 font-mono text-xs text-gray-300">
              {JSON.stringify(gameState, null, 2) || '{}'}
            </pre>
          </div>

          <div>
            <h3 className="text-sm font-bold text-gray-200 mb-2">Recent Raw Events</h3>
            <pre className="max-h-36 overflow-x-auto overflow-y-auto rounded-2xl border border-white/10 bg-gray-950/70 p-3 font-mono text-xs text-gray-300">
              {JSON.stringify(recentEvents, null, 2) || '[]'}
            </pre>
          </div>

          <div className="rounded-2xl border border-blue-400/25 bg-blue-500/10 p-3 text-xs text-blue-100">
            <p className="font-bold">Debug Visibility Guard</p>
            <p className="mt-1 leading-relaxed text-blue-100/80">
              此面板仅用于 debug 视角；private/debug memory、fallback 原因和 raw state 不应进入普通 public timeline。
            </p>
          </div>
        </div>
      )}
    </div>
  );
};
