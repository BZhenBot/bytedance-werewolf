import { useEffect, useState, useCallback } from 'react';
import { apiFetch, ENDPOINTS } from '../../api';
import GameHistoryList from './GameHistoryList';
import GameTimelineViewer from './GameTimelineViewer';
import GameDecisionViewer from './GameDecisionViewer';

const HistoryPage = () => {
  const [games, setGames] = useState([]);
  const [selectedGameId, setSelectedGameId] = useState(null);
  const [events, setEvents] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [visibility, setVisibility] = useState('public');
  const [error, setError] = useState('');

  const loadGames = useCallback(async () => {
    try {
      const data = await apiFetch(ENDPOINTS.historyGames('limit=50'));
      setGames(data.games || []);
      if (!selectedGameId && data.games?.length) setSelectedGameId(data.games[0].game_id);
    } catch (err) {
      setError(err.message);
    }
  }, [selectedGameId]);

  const loadGameData = useCallback(async () => {
    if (!selectedGameId) return;
    try {
      const params = new URLSearchParams({ visibility, limit: '300' }).toString();
      const [eventData, decisionData] = await Promise.all([
        apiFetch(ENDPOINTS.historyEvents(selectedGameId, params)),
        apiFetch(ENDPOINTS.historyDecisions(selectedGameId, 'limit=200')),
      ]);
      setEvents(eventData.events || []);
      setDecisions(decisionData.decisions || []);
    } catch (err) {
      setError(err.message);
    }
  }, [selectedGameId, visibility]);

  useEffect(() => { loadGames(); }, [loadGames]);
  useEffect(() => { loadGameData(); }, [loadGameData]);

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-gray-700 bg-gray-800/70 p-5">
        <h2 className="text-2xl font-bold text-white">历史对局</h2>
        <p className="text-gray-400 text-sm mt-1">查询 SQLite 中保存的比赛全过程，public 视角默认隐藏私密与 debug 事件。</p>
        {error && <div className="mt-3 text-sm text-red-300">{error}</div>}
      </div>
      <div className="grid grid-cols-1 xl:grid-cols-[360px_1fr] gap-4">
        <GameHistoryList games={games} selectedGameId={selectedGameId} onSelect={setSelectedGameId} />
        <div className="space-y-4">
          <GameTimelineViewer events={events} visibility={visibility} onVisibilityChange={setVisibility} />
          <GameDecisionViewer decisions={decisions} visibility={visibility} />
        </div>
      </div>
    </div>
  );
};

export default HistoryPage;

