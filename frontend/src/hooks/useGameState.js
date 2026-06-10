import { useState, useEffect, useCallback, useRef } from 'react';
import { ENDPOINTS, apiFetch } from '../api';

const LAST_GAME_KEY = 'werewolf.lastGameId';

export const useGameState = () => {
  const [games, setGames] = useState([]);
  const [currentGame, setCurrentGame] = useState(null);
  const [savedGameId, setSavedGameId] = useState(() => {
    try {
      return window.localStorage.getItem(LAST_GAME_KEY);
    } catch {
      return null;
    }
  });
  const [gameState, setGameState] = useState(null);
  const [logs, setLogs] = useState([]);
  const [events, setEvents] = useState([]);
  const [isConnected, setIsConnected] = useState(false);
  const [viewMode, setViewMode] = useState('public');
  const [viewerId, setViewerId] = useState(null);
  const [error, setError] = useState(null);
  const websocketRef = useRef(null);

  const clearError = useCallback(() => setError(null), []);

  const rememberGame = useCallback((gameId) => {
    setSavedGameId(gameId);
    try {
      window.localStorage.setItem(LAST_GAME_KEY, gameId);
    } catch {
      // localStorage may be unavailable in private or test environments.
    }
  }, []);

  const forgetGame = useCallback(() => {
    setSavedGameId(null);
    try {
      window.localStorage.removeItem(LAST_GAME_KEY);
    } catch {
      // localStorage may be unavailable in private or test environments.
    }
  }, []);

  const fetchGames = useCallback(async () => {
    try {
      const data = await apiFetch(ENDPOINTS.games());
      setGames(data.games || []);
    } catch (err) {
      console.error('Failed to fetch games:', err);
      setError(`获取游戏列表失败: ${err.message}`);
    }
  }, []);

  const fetchGameState = useCallback(async (gameId, mode = viewMode, vId = viewerId) => {
    try {
      const stateUrl = mode === 'public'
        ? ENDPOINTS.publicGameState(gameId)
        : ENDPOINTS.gameState(gameId, mode, vId);
      const data = await apiFetch(stateUrl);
      if (data.error) throw new Error(data.error);
      setGameState(data);
      rememberGame(gameId);
      return data;
    } catch (err) {
      console.error('Failed to fetch game state:', err);
      if (gameId === savedGameId) forgetGame();
      setError(`获取游戏状态失败: ${err.message}`);
      return { error: err.message };
    }
  }, [viewMode, viewerId, savedGameId, rememberGame, forgetGame]);

  const fetchGameEvents = useCallback(async (gameId) => {
    try {
      const data = await apiFetch(ENDPOINTS.gameEvents(gameId));
      setLogs(data.events || []);
      setEvents(data.events || []);
    } catch (err) {
      console.error('Failed to fetch game events:', err);
      setError(`获取事件流失败: ${err.message}`);
    }
  }, []);

  const startGame = useCallback(async (playerCount = 12, agentIds = [], options = {}) => {
    try {
      const humanPlayerIds = options?.humanPlayerIds || [];
      const data = await apiFetch(ENDPOINTS.startGame(), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          player_count: playerCount,
          agent_ids: agentIds,
          human_player_ids: humanPlayerIds
        })
      });
      if (data.game_id) {
        rememberGame(data.game_id);
        setCurrentGame(data.game_id);
      }
      return data;
    } catch (err) {
      console.error('Failed to start game:', err);
      setError(`创建游戏失败: ${err.message}`);
      return { error: err.message };
    }
  }, [rememberGame]);

  const submitHumanAction = useCallback(async (gameId, actionPayload) => {
    try {
      const data = await apiFetch(ENDPOINTS.humanAction(gameId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(actionPayload)
      });
      return data;
    } catch (err) {
      console.error('Failed to submit human action:', err);
      setError(`Human 行动提交失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const advancePhase = useCallback(async (gameId) => {
    try {
      const data = await apiFetch(ENDPOINTS.advancePhase(gameId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      return data;
    } catch (err) {
      console.error('Failed to advance phase:', err);
      setError(`推进阶段失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const pauseGame = useCallback(async (gameId) => {
    try {
      const data = await apiFetch(ENDPOINTS.pauseGame(gameId), { method: 'POST' });
      setGameState(data);
      return data;
    } catch (err) {
      console.error('Failed to pause game:', err);
      setError(`暂停游戏失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const resumeGame = useCallback(async (gameId) => {
    try {
      const data = await apiFetch(ENDPOINTS.resumeGame(gameId), { method: 'POST' });
      setGameState(data);
      return data;
    } catch (err) {
      console.error('Failed to resume game:', err);
      setError(`继续游戏失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const setGameSpeed = useCallback(async (gameId, speed) => {
    try {
      const data = await apiFetch(ENDPOINTS.speedGame(gameId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ speed })
      });
      setGameState(data);
      return data;
    } catch (err) {
      console.error('Failed to set game speed:', err);
      setError(`设置倍速失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const restartGame = useCallback(async (gameId) => {
    try {
      const data = await apiFetch(ENDPOINTS.restartGame(gameId), { method: 'POST' });
      if (data.game_id) {
        rememberGame(data.game_id);
        setCurrentGame(data.game_id);
        setGameState(data);
      }
      return data;
    } catch (err) {
      console.error('Failed to restart game:', err);
      setError(`重新开局失败: ${err.message}`);
      return { error: err.message };
    }
  }, [rememberGame]);

  const aiAct = useCallback(async (gameId, playerId) => {
    try {
      const data = await apiFetch(ENDPOINTS.aiAct(gameId, playerId), {
        method: 'POST'
      });
      return data;
    } catch (err) {
      console.error('Failed to AI act:', err);
      setError(`AI 行动失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const aiSpeak = useCallback(async (gameId, playerId) => {
    try {
      const data = await apiFetch(ENDPOINTS.aiSpeak(gameId, playerId), {
        method: 'POST'
      });
      return data;
    } catch (err) {
      console.error('Failed to AI speak:', err);
      setError(`AI 发言失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const aiVote = useCallback(async (gameId, playerId) => {
    try {
      const data = await apiFetch(ENDPOINTS.aiVote(gameId, playerId), {
        method: 'POST'
      });
      return data;
    } catch (err) {
      console.error('Failed to AI vote:', err);
      setError(`AI 投票失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const castVote = useCallback(async (gameId, voterId, targetId = 'abstain') => {
    try {
      const data = await apiFetch(ENDPOINTS.castVote(gameId, voterId, targetId), {
        method: 'POST'
      });
      return data;
    } catch (err) {
      console.error('Failed to cast vote:', err);
      setError(`投票失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const aiHunterShoot = useCallback(async (gameId, playerId = '') => {
    try {
      const data = await apiFetch(ENDPOINTS.aiHunterShoot(gameId, playerId), {
        method: 'POST'
      });
      return data;
    } catch (err) {
      console.error('Failed to hunter shoot:', err);
      setError(`猎人开枪失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const aiAutoNight = useCallback(async (gameId) => {
    try {
      const data = await apiFetch(ENDPOINTS.aiAutoNight(gameId), {
        method: 'POST'
      });
      return data;
    } catch (err) {
      console.error('Failed to auto night:', err);
      setError(`夜晚自动执行失败: ${err.message}`);
      return { error: err.message };
    }
  }, []);

  const connectWebSocket = useCallback((gameId, mode = viewMode, vId = viewerId) => {
    if (websocketRef.current) {
      websocketRef.current.close();
    }

    const ws = new WebSocket(ENDPOINTS.wsGames(gameId));

    ws.onopen = () => {
      setIsConnected(true);
      ws.send(JSON.stringify({ action: 'subscribe', view_mode: mode, viewer_id: vId }));
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        setEvents(prev => [...prev.slice(-50), data]);

        if (data.event_type === 'initial_state' || data.event_type === 'state_update') {
          setGameState(data.data);
        } else if (data.event_type === 'vote') {
          const voteData = data.data || {};
          setGameState(prev => {
            if (!prev) return prev;
            return {
              ...prev,
              votes: voteData.voter && voteData.target
                ? { ...(prev.votes || {}), [voteData.voter]: voteData.target }
                : (prev.votes || {}),
              vote_results: voteData.vote_results || prev.vote_results || {}
            };
          });
        } else if (data.event_type === 'game_end') {
          setGameState(prev => prev ? { ...prev, phase: 'game_over', winner: data.data.winner } : null);
        }
      } catch (error) {
        console.error('Failed to parse WebSocket message:', error);
      }
    };

    ws.onerror = () => setIsConnected(false);
    ws.onclose = () => setIsConnected(false);

    websocketRef.current = ws;
  }, [viewMode, viewerId]);

  const disconnectWebSocket = useCallback(() => {
    if (websocketRef.current) {
      websocketRef.current.close();
      websocketRef.current = null;
    }
    setIsConnected(false);
  }, []);

  const resetCurrentGame = useCallback(() => {
    disconnectWebSocket();
    setCurrentGame(null);
    setGameState(null);
    setLogs([]);
    setEvents([]);
    forgetGame();
  }, [disconnectWebSocket, forgetGame]);

  const resumeSavedGame = useCallback(async () => {
    if (!savedGameId) return { error: '没有可恢复的对局' };
    const data = await fetchGameState(savedGameId);
    if (data?.error) return data;
    setCurrentGame(savedGameId);
    return data;
  }, [savedGameId, fetchGameState]);

  const changeViewMode = useCallback((mode, vId = null) => {
    setViewMode(mode);
    setViewerId(vId);
    if (currentGame) {
      fetchGameState(currentGame, mode, vId);
      if (websocketRef.current && isConnected) {
        websocketRef.current.send(JSON.stringify({
          action: 'subscribe',
          view_mode: mode,
          viewer_id: vId
        }));
      }
    }
  }, [currentGame, fetchGameState, isConnected]);

  useEffect(() => {
    fetchGames();
    const interval = setInterval(fetchGames, 5000);
    return () => clearInterval(interval);
  }, [fetchGames]);

  useEffect(() => {
    if (!savedGameId || currentGame) return;
    let cancelled = false;
    const stateUrl = viewMode === 'public'
      ? ENDPOINTS.publicGameState(savedGameId)
      : ENDPOINTS.gameState(savedGameId, viewMode, viewerId);
    apiFetch(stateUrl)
      .then(data => {
        if (cancelled) return;
        if (data?.error) {
          forgetGame();
          return;
        }
        setGameState(data);
        setCurrentGame(savedGameId);
      })
      .catch(() => {
        if (!cancelled) forgetGame();
      });
    return () => {
      cancelled = true;
    };
  }, [savedGameId, currentGame, viewMode, viewerId, forgetGame]);

  useEffect(() => {
    if (currentGame) {
      connectWebSocket(currentGame);
      fetchGameState(currentGame);
      fetchGameEvents(currentGame);
    }
    return () => {
      disconnectWebSocket();
    };
  }, [currentGame, connectWebSocket, disconnectWebSocket, fetchGameState, fetchGameEvents]);

  return {
    games,
    currentGame,
    gameState,
    logs,
    events,
    savedGameId,
    error,
    isConnected,
    viewMode,
    viewerId,
    clearError,
    fetchGames,
    startGame,
    fetchGameState,
    fetchGameEvents,
    resumeSavedGame,
    resetCurrentGame,
    advancePhase,
    pauseGame,
    resumeGame,
    setGameSpeed,
    restartGame,
    aiAct,
    aiSpeak,
    aiVote,
    castVote,
    submitHumanAction,
    aiHunterShoot,
    aiAutoNight,
    setCurrentGame,
    setGameState,
    changeViewMode
  };
};
