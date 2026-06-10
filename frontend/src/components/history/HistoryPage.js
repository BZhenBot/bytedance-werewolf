import { useEffect, useState, useCallback, useMemo } from 'react';
import { apiFetch, ENDPOINTS } from '../../api';
import GameHistoryList from './GameHistoryList';
import GameTimelineViewer from './GameTimelineViewer';
import GameDecisionViewer from './GameDecisionViewer';
import { summarizeRealHistoryGames } from '../../utils/realLlmEvidence';
import WorkspaceEvidenceSummary from '../WorkspaceEvidenceSummary';

const HistoryPage = () => {
  const [games, setGames] = useState([]);
  const [selectedGameId, setSelectedGameId] = useState(null);
  const [searchValue, setSearchValue] = useState('');
  const [events, setEvents] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [visibility, setVisibility] = useState('public');
  const [showOfflineData, setShowOfflineData] = useState(false);
  const [error, setError] = useState('');
  const [summary, setSummary] = useState({
    realGameCount: 0,
    completedEvidenceCount: 0,
    hiddenPendingCount: 0,
  });
  const visibilityStatus = useMemo(() => {
    if (visibility === 'public') {
      return {
        label: 'public 视角',
        detail: '默认只请求公开 timeline；private / debug 不进入默认视图。',
        tone: 'emerald',
      };
    }
    if (visibility === 'player') {
      return {
        label: 'player 视角',
        detail: '仅展开当前玩家可见信息，便于核对个体视野。',
        tone: 'blue',
      };
    }
    return {
      label: 'debug 视角',
      detail: '会显示调试与私有信息，仅用于排障与审计。',
      tone: 'amber',
    };
  }, [visibility]);

  const loadGames = useCallback(async () => {
    try {
      setError('');
      const query = {
        limit: '50',
        include_test_data: showOfflineData ? 'true' : 'false',
        real_llm_only: showOfflineData ? 'false' : 'true',
      };
      if (!showOfflineData) query.status = 'completed';
      const params = new URLSearchParams(query).toString();
      const data = await apiFetch(ENDPOINTS.historyGames(params));
      const incomingGames = data.games || [];
      const evidence = summarizeRealHistoryGames(incomingGames);
      const visibleGames = showOfflineData ? incomingGames : evidence.completedEvidenceGames;
      setGames(visibleGames);
      setSummary({
        realGameCount: evidence.realGames.length,
        completedEvidenceCount: evidence.completedEvidenceGames.length,
        hiddenPendingCount: evidence.pendingGames.length,
      });
      setSelectedGameId(currentSelected => (
        visibleGames.some(game => game.game_id === currentSelected)
          ? currentSelected
          : (visibleGames[0]?.game_id || null)
      ));
    } catch (err) {
      setError(err.message);
    }
  }, [showOfflineData]);

  const loadGameData = useCallback(async () => {
    if (!selectedGameId) return;
    try {
      const params = new URLSearchParams({ visibility, limit: '300' }).toString();
      const decisionParams = new URLSearchParams({ visibility, limit: '200' }).toString();
      const [eventData, decisionData] = await Promise.all([
        apiFetch(ENDPOINTS.historyEvents(selectedGameId, params)),
        apiFetch(ENDPOINTS.historyDecisions(selectedGameId, decisionParams)),
      ]);
      setEvents(eventData.events || []);
      setDecisions(decisionData.decisions || []);
    } catch (err) {
      setError(err.message);
    }
  }, [selectedGameId, visibility]);

  useEffect(() => { loadGames(); }, [loadGames]);
  useEffect(() => { loadGameData(); }, [loadGameData]);

  const filteredGames = useMemo(() => {
    const keyword = searchValue.trim().toLowerCase();
    if (!keyword) return games;
    return games.filter(game => {
      const haystack = [
        game.game_id,
        game.config?.model_name,
        game.winner,
        ...(game.config?.agent_ids || []),
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return haystack.includes(keyword);
    });
  }, [games, searchValue]);

  const selectedGame = useMemo(
    () => filteredGames.find(game => game.game_id === selectedGameId) || games.find(game => game.game_id === selectedGameId) || null,
    [filteredGames, games, selectedGameId]
  );

  return (
    <div className="space-y-4">
      <WorkspaceEvidenceSummary
        laneLabel="Audit Desk"
        title="历史对局审计"
        subtitle="默认只展示可用于评审的真实 LLM 完成局；public 视角隐藏私密与 debug 事件。"
        statusLabel={visibilityStatus.label}
        statusDetail={`${visibilityStatus.detail}${summary.hiddenPendingCount > 0 ? ` 已隐藏 ${summary.hiddenPendingCount} 个尚未形成完成证据的真实 LLM 对局。` : ''}`}
        statusTone={visibilityStatus.tone}
        stats={[
          { label: '真实局', value: summary.realGameCount, detail: 'real_llm_only=true', tone: 'emerald' },
          { label: '完成证据局', value: summary.completedEvidenceCount, detail: 'status=completed/finished', tone: 'blue' },
          { label: '待归档局', value: summary.hiddenPendingCount, detail: '不进入默认公开列表', tone: summary.hiddenPendingCount > 0 ? 'amber' : 'gray' },
          { label: '可见边界', value: visibility, detail: visibilityStatus.detail, tone: visibility === 'debug' ? 'amber' : visibility === 'player' ? 'blue' : 'emerald' },
        ]}
      />

      <div className="rounded-2xl border border-gray-700 bg-gray-800/70 p-5">
        <div className="mt-1 grid gap-3 lg:grid-cols-[minmax(0,1fr)_auto]">
          <label className="flex items-center gap-2 rounded-lg border border-gray-700 bg-gray-950/60 px-3 py-2 text-sm text-gray-300">
            <span className="text-xs uppercase tracking-wide text-gray-500">Search</span>
            <input
              value={searchValue}
              onChange={(event) => setSearchValue(event.target.value)}
              placeholder="按 Game ID、模型或 Agent 筛选"
              className="w-full bg-transparent text-sm text-white outline-none placeholder:text-gray-500"
            />
          </label>
          <label className="inline-flex items-center gap-2 rounded-lg border border-gray-700 bg-gray-950/60 px-3 py-2 text-sm text-gray-300">
            <input
              type="checkbox"
              checked={showOfflineData}
              onChange={(event) => {
                setShowOfflineData(event.target.checked);
                setSelectedGameId(null);
              }}
              className="h-4 w-4 rounded border-gray-600 bg-gray-900"
            />
            显示离线/FakeLLM/测试对局
          </label>
        </div>
        <div className="mt-4 rounded-lg border border-white/10 bg-black/25 p-3 text-sm text-gray-300">
          默认 History 只拉取 `public` 事件；切换到 `player` 或 `debug` 后才会请求更高可见度的数据。公开 timeline 与调试信息保持分区展示。
        </div>
        {!showOfflineData && summary.hiddenPendingCount > 0 && (
          <div className="mt-4 rounded-lg border border-blue-400/20 bg-blue-500/10 p-3 text-sm text-blue-100">
            已隐藏 {summary.hiddenPendingCount} 个尚未形成完成证据的真实 LLM 对局。默认 History 只展示可用于评审的完成局。
          </div>
        )}
        {selectedGame && (
          <div className="mt-4 rounded-lg border border-gray-700 bg-gray-950/60 p-3 text-sm text-gray-300">
            当前选中：<span className="font-mono text-white">{selectedGame.game_id}</span>
            <span className="mx-2 text-gray-500">·</span>
            <span>{selectedGame.config?.use_real_llm ? 'Real LLM' : 'Offline'}</span>
            <span className="mx-2 text-gray-500">·</span>
            <span>{selectedGame.config?.model_name || 'unknown model'}</span>
          </div>
        )}
        {error && <div className="mt-3 text-sm text-red-300">{error}</div>}
      </div>
      <div className="grid grid-cols-1 xl:grid-cols-[360px_1fr] gap-4">
        <GameHistoryList
          games={filteredGames}
          selectedGameId={selectedGameId}
          onSelect={setSelectedGameId}
          emptyMessage={showOfflineData ? '暂无历史对局。' : '暂无可展示的真实 LLM 完成局；可运行真实 LLM Demo batch，或勾选显示离线/FakeLLM/测试对局。'}
        />
        <div className="space-y-4">
          <GameTimelineViewer events={events} visibility={visibility} onVisibilityChange={setVisibility} />
          <GameDecisionViewer decisions={decisions} visibility={visibility} />
        </div>
      </div>
    </div>
  );
};

export default HistoryPage;
