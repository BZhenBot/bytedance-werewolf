const API_BASE = process.env.REACT_APP_API_BASE_URL || 'http://localhost:8000';

const ENDPOINTS = {
  games:       ()                    => `${API_BASE}/api/games`,
  gameState:   (gameId, mode, vId)   => `${API_BASE}/api/games/${gameId}?view_mode=${mode}${mode === 'player' && vId ? `&viewer_id=${vId}` : ''}`,
  publicGameState:(gameId)           => `${API_BASE}/api/games/${gameId}/public-state`,
  gameEvents:  (gameId)              => `${API_BASE}/api/games/${gameId}/events`,
  gameSummary: (gameId)              => `${API_BASE}/api/games/${gameId}/summary`,
  llmStatus:  ()                     => `${API_BASE}/api/llm/status`,
  reports:    (params = '')          => `${API_BASE}/api/reports${params ? `?${params}` : ''}`,
  historyGames:(params = '')         => `${API_BASE}/api/history/games${params ? `?${params}` : ''}`,
  historyGame: (gameId)              => `${API_BASE}/api/history/games/${gameId}`,
  historyEvents:(gameId, params = '')=> `${API_BASE}/api/history/games/${gameId}/events${params ? `?${params}` : ''}`,
  historyDecisions:(gameId, params = '')=> `${API_BASE}/api/history/games/${gameId}/decisions${params ? `?${params}` : ''}`,
  memoryAgents:()                    => `${API_BASE}/api/memory/agents`,
  realLlmMemoryPreflight:()          => `${API_BASE}/api/memory/real-llm-preflight`,
  agentRegistry:()                   => `${API_BASE}/api/agents`,
  agentDefinition:(agentId)          => `${API_BASE}/api/agents/${agentId}`,
  agentMemories:(agentId, params = '')=> `${API_BASE}/api/memory/agents/${agentId}${params ? `?${params}` : ''}`,
  agentMemoryUsage:(agentId, params = '')=> `${API_BASE}/api/memory/agents/${agentId}/usage${params ? `?${params}` : ''}`,
  startGame:   ()                    => `${API_BASE}/api/games`,
  pauseGame:   (gameId)              => `${API_BASE}/api/games/${gameId}/pause`,
  resumeGame:  (gameId)              => `${API_BASE}/api/games/${gameId}/resume`,
  speedGame:   (gameId)              => `${API_BASE}/api/games/${gameId}/speed`,
  restartGame: (gameId)              => `${API_BASE}/api/games/${gameId}/restart`,
  advancePhase:(gameId)              => `${API_BASE}/api/games/${gameId}/step`,
  aiAct:       (gameId, playerId)      => `${API_BASE}/api/games/${gameId}/ai/act?player_id=${playerId}`,
  aiSpeak:     (gameId, playerId)      => `${API_BASE}/api/games/${gameId}/ai/speak?player_id=${playerId}`,
  aiVote:      (gameId, playerId)      => `${API_BASE}/api/games/${gameId}/ai/vote?player_id=${playerId}`,
  castVote:    (gameId, voterId, targetId) => `${API_BASE}/api/games/${gameId}/vote?voter_id=${voterId}&target_id=${targetId}`,
  humanAction: (gameId)                => `${API_BASE}/api/games/${gameId}/human/action`,
  aiHunterShoot:(gameId, playerId = '') => `${API_BASE}/api/games/${gameId}/ai/hunter-shoot${playerId ? `?player_id=${playerId}` : ''}`,
  aiAutoNight: (gameId)              => `${API_BASE}/api/games/${gameId}/ai/auto-night`,
  wsGames:     (gameId)              => `${API_BASE.startsWith('https') ? 'wss' : 'ws'}://${API_BASE.replace(/^https?:\/\//, '')}/ws/games/${gameId}`,
};

async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.detail || `HTTP ${response.status}`);
  }
  const data = await response.json();
  if (data.error) throw new Error(data.error);
  return data;
}

export { API_BASE, ENDPOINTS, apiFetch };
