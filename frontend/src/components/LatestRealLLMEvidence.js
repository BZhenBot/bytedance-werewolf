import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiFetch, ENDPOINTS } from '../api';
import { summarizeRealHistoryGames } from '../utils/realLlmEvidence';

export const REAL_LLM_DEMO_COMMAND = 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --num-games 3 --max-workers 1 --max-days 10';

const evidenceEventTypes = new Set([
  'speech',
  'discussion',
  'vote',
  'vote_result',
  'wolf_discussion',
  'hunter_shoot',
]);

const winnerLabel = (winner) => {
  if (winner === 'villager' || winner === 'villagers') return '好人阵营';
  if (winner === 'werewolf' || winner === 'werewolves') return '狼人阵营';
  if (winner === 'draw') return '平局';
  return winner || '-';
};

const formatDateTime = (value) => {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
};

const eventText = (event) => {
  const data = event?.data || event?.payload || {};
  const type = event?.event_type || event?.type;
  if (type === 'speech') {
    return `${data.player_id || data.player || 'player'}：${data.content || data.public_message || data.message || ''}`;
  }
  if (type === 'discussion') {
    return `${data.player_id || data.player || 'player'}：${data.content || data.message || data.discussion_type || ''}`;
  }
  if (type === 'vote') {
    return `${data.voter || data.player_id || 'player'} -> ${data.target || 'abstain'}`;
  }
  if (type === 'vote_result') {
    return `投票结果：出局 ${data.eliminated || data.target || '-'}，弃票 ${data.abstain_count || 0}`;
  }
  if (type === 'wolf_discussion') {
    return `狼人讨论：${data.discussion || data.content || data.message || ''}`;
  }
  if (type === 'hunter_shoot') {
    return `猎人开枪：${data.shooter || '-'} -> ${data.target || '-'}`;
  }
  return data.content || data.message || type || 'event';
};

const LatestRealLLMEvidence = ({ onOpenHistory }) => {
  const [game, setGame] = useState(null);
  const [pendingGame, setPendingGame] = useState(null);
  const [events, setEvents] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const loadEvidence = useCallback(async () => {
    setIsLoading(true);
    setError('');
    try {
      const gameParams = new URLSearchParams({
        limit: '20',
        include_test_data: 'false',
        real_llm_only: 'true',
      }).toString();
      const gameData = await apiFetch(ENDPOINTS.historyGames(gameParams));
      const summary = summarizeRealHistoryGames(gameData.games || []);
      const latestGame = summary.latestCompletedGame;
      setPendingGame(summary.latestPendingGame);
      setGame(latestGame);

      if (!latestGame?.game_id) {
        setEvents([]);
        return;
      }

      const eventParams = new URLSearchParams({
        visibility: 'public',
        limit: '160',
      }).toString();
      const eventData = await apiFetch(ENDPOINTS.historyEvents(latestGame.game_id, eventParams));
      const evidenceEvents = (eventData.events || [])
        .filter(event => evidenceEventTypes.has(event?.event_type || event?.type))
        .slice(-6);
      setEvents(evidenceEvents);
    } catch (err) {
      setError(err.message);
      setGame(null);
      setPendingGame(null);
      setEvents([]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => { loadEvidence(); }, [loadEvidence]);

  const modelName = game?.config?.model_name || game?.config?.llm_model || 'unknown model';
  const metricItems = useMemo(() => ([
    ['胜方', winnerLabel(game?.winner)],
    ['天数', game?.current_day || '-'],
    ['事件', game?.event_count || 0],
    ['模型', modelName],
  ]), [game, modelName]);

  if (isLoading) {
    return (
      <div className="w-full max-w-5xl rounded-lg border border-gray-700 bg-gray-800/70 p-5 text-sm text-gray-300">
        正在加载最近真实 LLM 完成局...
      </div>
    );
  }

  if (error) {
    return (
      <div className="w-full max-w-5xl rounded-lg border border-red-500/30 bg-red-500/10 p-5 text-sm text-red-200">
        真实 LLM 证据加载失败：{error}
      </div>
    );
  }

  if (!game) {
    if (pendingGame) {
      return (
        <div data-testid="real-llm-pending-entry" className="w-full max-w-5xl rounded-lg border border-blue-500/30 bg-blue-500/10 p-5 text-left text-blue-100">
          <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
            <div>
              <div className="text-base font-bold">检测到真实 LLM 对局，但尚未形成可展示完成局</div>
              <div className="mt-1 text-sm text-blue-100/80">
                当前已有真实 LLM 运行痕迹；在完成归档、生成公开事件和标准报告前，不作为首屏主证据。
              </div>
            </div>
            <button
              type="button"
              onClick={onOpenHistory}
              className="rounded-lg border border-blue-300/40 px-3 py-2 text-sm font-semibold text-blue-50 hover:bg-blue-300/10"
            >
              查看 History
            </button>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            <div className="rounded-lg border border-blue-400/20 bg-gray-950/25 p-3">
              <div className="text-xs text-blue-100/70">Game ID</div>
              <div className="mt-1 truncate font-mono text-sm font-bold text-white">{pendingGame.game_id}</div>
            </div>
            <div className="rounded-lg border border-blue-400/20 bg-gray-950/25 p-3">
              <div className="text-xs text-blue-100/70">状态</div>
              <div className="mt-1 text-sm font-bold text-white">{pendingGame.status || '-'}</div>
            </div>
            <div className="rounded-lg border border-blue-400/20 bg-gray-950/25 p-3">
              <div className="text-xs text-blue-100/70">阶段</div>
              <div className="mt-1 text-sm font-bold text-white">
                Day {pendingGame.current_day || '-'} · {pendingGame.current_phase || '-'}
              </div>
            </div>
            <div className="rounded-lg border border-blue-400/20 bg-gray-950/25 p-3">
              <div className="text-xs text-blue-100/70">启动时间</div>
              <div className="mt-1 text-sm font-bold text-white">{formatDateTime(pendingGame.started_at)}</div>
            </div>
          </div>

          <div className="mt-4 rounded-lg border border-blue-400/20 bg-black/20 p-3 text-sm text-blue-50/90">
            模型 {pendingGame?.config?.model_name || 'unknown'} · max_days {pendingGame?.config?.max_days || '-'} · 事件 {pendingGame?.event_count || 0}
          </div>
        </div>
      );
    }

    return (
      <div data-testid="real-llm-demo-entry" className="w-full max-w-5xl rounded-lg border border-amber-500/30 bg-amber-500/10 p-5 text-left text-amber-100">
        <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="text-base font-bold">尚未找到真实 LLM 完成局</div>
            <div className="mt-1 text-sm text-amber-100/80">执行真实 Demo 前需要确认外部 API 调用和费用；代码不会自动触发真实 LLM。</div>
          </div>
          <button
            type="button"
            onClick={onOpenHistory}
            className="rounded-lg border border-amber-300/40 px-3 py-2 text-sm font-semibold text-amber-50 hover:bg-amber-300/10"
          >
            查看 History
          </button>
        </div>
        <div className="mt-3 overflow-x-auto rounded-lg bg-black/25 p-3 font-mono text-xs text-amber-50/90">
          {REAL_LLM_DEMO_COMMAND}
        </div>
      </div>
    );
  }

  return (
    <div data-testid="latest-real-llm-evidence" className="w-full max-w-5xl rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-5 text-left">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="text-sm font-semibold uppercase text-emerald-200">Real LLM Evidence</div>
          <div className="mt-1 font-mono text-base font-bold text-white">{game.game_id}</div>
          <div className="mt-1 text-sm text-emerald-100/80">
            最近真实 LLM 完成局 · {formatDateTime(game.ended_at || game.started_at)}
          </div>
        </div>
        <button
          type="button"
          onClick={onOpenHistory}
          className="rounded-lg bg-emerald-500 px-3 py-2 text-sm font-semibold text-white hover:bg-emerald-600"
        >
          在 History 查看决策链
        </button>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        {metricItems.map(([label, value]) => (
          <div key={label} className="rounded-lg border border-emerald-400/20 bg-gray-950/25 p-3">
            <div className="text-xs text-emerald-100/70">{label}</div>
            <div className="mt-1 truncate text-sm font-bold text-white" title={String(value)}>{value}</div>
          </div>
        ))}
      </div>

      <div className="mt-4 space-y-2">
        <div className="text-xs font-semibold uppercase text-emerald-100/70">公开事件摘录</div>
        {events.length ? events.map(event => (
          <div key={event.event_id || `${event.event_type}-${event.event_index}`} className="rounded-lg border border-gray-700 bg-gray-900/45 px-3 py-2 text-sm text-gray-200">
            <span className="mr-2 text-xs text-gray-500">{event.event_type || event.type}</span>
            {eventText(event)}
          </div>
        )) : (
          <div className="rounded-lg border border-gray-700 bg-gray-900/45 px-3 py-2 text-sm text-gray-400">
            该真实局暂无可公开展示的发言/投票摘录，请在 History 中查看完整事件。
          </div>
        )}
      </div>
    </div>
  );
};

export default LatestRealLLMEvidence;
