export const isFinishedGameStatus = (status) => {
  const normalized = String(status || '').toLowerCase();
  return normalized === 'finished' || normalized === 'completed';
};

export const isRenderableRealHistoryGame = (game) => {
  const config = game?.config || {};
  if (!config.use_real_llm) {
    return false;
  }
  if (!isFinishedGameStatus(game?.status)) {
    return false;
  }
  if (!game?.ended_at) {
    return false;
  }
  return Number(game?.event_count || 0) > 0 || !!game?.winner;
};

export const summarizeRealHistoryGames = (games = []) => {
  const realGames = games.filter(game => game?.config?.use_real_llm);
  const completedEvidenceGames = realGames.filter(isRenderableRealHistoryGame);
  const pendingGames = realGames.filter(game => !isRenderableRealHistoryGame(game));

  return {
    realGames,
    completedEvidenceGames,
    pendingGames,
    latestCompletedGame: completedEvidenceGames[0] || null,
    latestPendingGame: pendingGames[0] || null,
  };
};
