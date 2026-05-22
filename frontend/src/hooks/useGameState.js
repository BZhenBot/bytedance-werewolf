import { useState, useEffect, useCallback, useRef } from 'react';

const API_BASE = 'http://localhost:8000';

export const useGameState = () => {
  const [games, setGames] = useState([]);
  const [currentGame, setCurrentGame] = useState(null);
  const [gameState, setGameState] = useState(null);
  const [logs, setLogs] = useState([]);
  const [events, setEvents] = useState([]);
  const [isConnected, setIsConnected] = useState(false);
  const [viewMode, setViewMode] = useState('public');
  const [viewerId, setViewerId] = useState(null);
  const websocketRef = useRef(null);

  const fetchGames = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/games`);
      const data = await response.json();
      setGames(data.games || []);
    } catch (error) {
      console.error('Failed to fetch games:', error);
    }
  }, []);

  const fetchGameState = useCallback(async (gameId, mode = viewMode, vId = viewerId) => {
    try {
      let url = `${API_BASE}/api/games/${gameId}?view_mode=${mode}`;
      if (mode === 'player' && vId) {
        url += `&viewer_id=${vId}`;
      }
      const response = await fetch(url);
      const data = await response.json();
      if (!data.error) {
        setGameState(data);
      }
    } catch (error) {
      console.error('Failed to fetch game state:', error);
    }
  }, [viewMode, viewerId]);

  const fetchGameLogs = useCallback(async (gameId) => {
    try {
      const response = await fetch(`${API_BASE}/api/games/${gameId}/logs`);
      const data = await response.json();
      if (!data.error) {
        setLogs(data.logs || []);
      }
    } catch (error) {
      console.error('Failed to fetch game logs:', error);
    }
  }, []);

  const startGame = useCallback(async (playerCount = 12) => {
    try {
      const response = await fetch(`${API_BASE}/api/games/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player_count: playerCount })
      });
      const data = await response.json();
      if (data.game_id) {
        setCurrentGame(data.game_id);
      }
      return data;
    } catch (error) {
      console.error('Failed to start game:', error);
    }
  }, []);

  const advancePhase = useCallback(async (gameId) => {
    try {
      const response = await fetch(`${API_BASE}/api/games/${gameId}/advance`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      const data = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to advance phase:', error);
    }
  }, []);

  const aiAct = useCallback(async (gameId, playerId) => {
    try {
      const response = await fetch(`${API_BASE}/api/games/${gameId}/ai/act`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player_id: playerId })
      });
      return await response.json();
    } catch (error) {
      console.error('Failed to AI act:', error);
    }
  }, []);

  const aiSpeak = useCallback(async (gameId, playerId) => {
    try {
      const response = await fetch(`${API_BASE}/api/games/${gameId}/ai/speak`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player_id: playerId })
      });
      return await response.json();
    } catch (error) {
      console.error('Failed to AI speak:', error);
    }
  }, []);

  const aiVote = useCallback(async (gameId, playerId) => {
    try {
      const response = await fetch(`${API_BASE}/api/games/${gameId}/ai/vote`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player_id: playerId })
      });
      return await response.json();
    } catch (error) {
      console.error('Failed to AI vote:', error);
    }
  }, []);

  const connectWebSocket = useCallback((gameId, mode = viewMode, vId = viewerId) => {
    if (websocketRef.current) {
      websocketRef.current.close();
    }

    const ws = new WebSocket(`ws://localhost:8000/ws/games/${gameId}`);
    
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
        } else if (data.event_type === 'game_end') {
          setGameState(prev => prev ? { ...prev, phase: 'game_over', winner: data.data.winner } : null);
        }
      } catch (error) {
        console.error('Failed to parse WebSocket message:', error);
      }
    };

    ws.onerror = () => {
      setIsConnected(false);
    };

    ws.onclose = () => {
      setIsConnected(false);
    };

    websocketRef.current = ws;
  }, [viewMode, viewerId]);

  const disconnectWebSocket = useCallback(() => {
    if (websocketRef.current) {
      websocketRef.current.close();
      websocketRef.current = null;
    }
    setIsConnected(false);
  }, []);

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
    if (currentGame) {
      connectWebSocket(currentGame);
      fetchGameState(currentGame);
      fetchGameLogs(currentGame);
    }
    return () => {
      disconnectWebSocket();
    };
  }, [currentGame, connectWebSocket, disconnectWebSocket, fetchGameState, fetchGameLogs]);

  return {
    games,
    currentGame,
    gameState,
    logs,
    events,
    isConnected,
    viewMode,
    viewerId,
    fetchGames,
    startGame,
    fetchGameState,
    fetchGameLogs,
    advancePhase,
    aiAct,
    aiSpeak,
    aiVote,
    setCurrentGame,
    setGameState,
    changeViewMode
  };
};
