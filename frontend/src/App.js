import { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import GameHeader from './components/GameHeader';
import { PhaseProgress } from './components/PhaseProgress';
import GameEventTimeline from './components/GameEventTimeline';
import RightSideTabs from './components/RightSideTabs';
import SpeechFeed from './components/SpeechFeed';
import LLMStatsPanel from './components/LLMStatsPanel';
import AutoPlayStatus, { RunStatusBanner } from './components/AutoPlayStatus';
import GameTable from './components/GameTable';
import HistoryPage from './components/history/HistoryPage';
import MemoryPage from './components/memory/MemoryPage';
import { useGameState } from './hooks/useGameState';
import { apiFetch, ENDPOINTS } from './api';
import { getPhaseLabel } from './utils/constants';

const mockPlayers = {
  player_1: { player_id: 'player_1', role: 'werewolf', reasoning_summary: '根据发言分析，P5可能是预言家，今晚考虑刀杀他', confidence: 0.85, last_action: { action: 'kill', target: 'player_5' }, timestamp: Date.now() / 1000 - 100 },
  player_2: { player_id: 'player_2', role: 'werewolf', reasoning_summary: '需要伪装成好人，白天跟着投票', confidence: 0.7, timestamp: Date.now() / 1000 - 90 },
  player_3: { player_id: 'player_3', role: 'werewolf', reasoning_summary: 'P8的发言很可疑，可能是女巫', confidence: 0.75, timestamp: Date.now() / 1000 - 80 },
  player_4: { player_id: 'player_4', role: 'werewolf', reasoning_summary: '今晚先刀一个平民，减少好人票数', confidence: 0.6, timestamp: Date.now() / 1000 - 70 },
  player_5: { player_id: 'player_5', role: 'seer', reasoning_summary: '昨晚查验P1是狼人，今天必须把他投出去', confidence: 0.95, last_action: { action: 'check', target: 'player_1' }, timestamp: Date.now() / 1000 - 60 },
  player_6: { player_id: 'player_6', role: 'witch', reasoning_summary: '解药还在，毒药也在，需要谨慎使用', confidence: 0.8, timestamp: Date.now() / 1000 - 50 },
  player_7: { player_id: 'player_7', role: 'hunter', reasoning_summary: '如果被投票出局，我会带走最可疑的玩家', confidence: 0.7, timestamp: Date.now() / 1000 - 40 },
  player_8: { player_id: 'player_8', role: 'guard', reasoning_summary: '昨晚守护了预言家，今晚继续保护关键角色', confidence: 0.8, timestamp: Date.now() / 1000 - 30 },
  player_9: { player_id: 'player_9', role: 'villager', reasoning_summary: '我是平民，跟着预言家投票', confidence: 0.6, timestamp: Date.now() / 1000 - 20 },
  player_10: { player_id: 'player_10', role: 'villager', reasoning_summary: 'P1的发言有点怪，先观察一下', confidence: 0.5, timestamp: Date.now() / 1000 - 10 },
  player_11: { player_id: 'player_11', role: 'villager', reasoning_summary: '相信预言家的查验结果', confidence: 0.7, timestamp: Date.now() / 1000 - 5 },
  player_12: { player_id: 'player_12', role: 'villager', reasoning_summary: '局势还不明朗，谨慎投票', confidence: 0.4, timestamp: Date.now() / 1000 - 2 }
};

const mockEvents = [
  { event_type: 'game_start', data: {}, timestamp: Date.now() / 1000 - 600 },
  { event_type: 'phase_change', data: { phase: 'night' }, timestamp: Date.now() / 1000 - 580 },
  { event_type: 'wolf_discussion', data: { players: ['player_1', 'player_2', 'player_3', 'player_4'], discussion: 'P5可能是预言家，今晚刀P5' }, timestamp: Date.now() / 1000 - 570 },
  { event_type: 'night_action', data: { player: 'player_1', action: 'kill', target: 'player_5' }, timestamp: Date.now() / 1000 - 560 },
  { event_type: 'night_action', data: { player: 'player_5', action: 'check', target: 'player_1', result: 'werewolf' }, timestamp: Date.now() / 1000 - 540 },
  { event_type: 'night_action', data: { player: 'player_8', action: 'guard', target: 'player_5' }, timestamp: Date.now() / 1000 - 530 },
  { event_type: 'night_action', data: { player: 'player_6', action: 'pass', reason: '先看看情况' }, timestamp: Date.now() / 1000 - 525 },
  { event_type: 'night_end', data: { eliminated: [] }, timestamp: Date.now() / 1000 - 520 },
  { event_type: 'phase_change', data: { phase: 'day' }, timestamp: Date.now() / 1000 - 500 },
  { event_type: 'speech', data: { player_id: 'player_5', content: '昨晚查验P1是狼人，大家跟我一起投他！' }, timestamp: Date.now() / 1000 - 480, day: 1 },
  { event_type: 'speech', data: { player_id: 'player_1', content: '我是平民，预言家可能是假的！' }, timestamp: Date.now() / 1000 - 460, day: 1 },
  { event_type: 'speech', data: { player_id: 'player_2', content: '我觉得P5说得有道理，但我们还是要谨慎。' }, timestamp: Date.now() / 1000 - 440, day: 1 },
  { event_type: 'discussion', data: { player_id: 'player_3', discussion_type: 'defend_self', content: '我只是根据现有信息做判断，没有刻意带票。' }, timestamp: Date.now() / 1000 - 430, day: 1 },
  { event_type: 'phase_change', data: { phase: 'vote' }, timestamp: Date.now() / 1000 - 400 },
  { event_type: 'vote', data: { voter: 'player_5', target: 'player_1' }, timestamp: Date.now() / 1000 - 380 },
  { event_type: 'vote', data: { voter: 'player_6', target: 'abstain', is_abstain: true }, timestamp: Date.now() / 1000 - 360 },
  { event_type: 'vote', data: { voter: 'player_7', target: 'player_1' }, timestamp: Date.now() / 1000 - 340 },
  { event_type: 'vote', data: { voter: 'player_2', target: 'player_5' }, timestamp: Date.now() / 1000 - 320 },
  { event_type: 'vote', data: { voter: 'player_3', target: 'player_5' }, timestamp: Date.now() / 1000 - 300 },
  { event_type: 'vote_result', data: { eliminated: 'player_1', abstain_count: 1 }, timestamp: Date.now() / 1000 - 285 },
  { event_type: 'player_eliminated', data: { player_id: 'player_1', role: 'werewolf' }, timestamp: Date.now() / 1000 - 275 },
  { event_type: 'hunter_shoot', data: { shooter: 'player_7', target: 'player_3' }, timestamp: Date.now() / 1000 - 270 },
  { event_type: 'phase_change', data: { phase: 'night' }, timestamp: Date.now() / 1000 - 260 },
  { event_type: 'wolf_discussion', data: { players: ['player_2', 'player_3', 'player_4'], discussion: 'P5是真预言家，今晚必须刀他' }, timestamp: Date.now() / 1000 - 250 },
  { event_type: 'night_action', data: { player: 'player_2', action: 'kill', target: 'player_5' }, timestamp: Date.now() / 1000 - 240 }
];

const mockGameState = {
  game_id: 'mock_game_001',
  phase: 'night',
  day_count: 2,
  alive_players: ['player_2', 'player_3', 'player_4', 'player_5', 'player_6', 'player_7', 'player_8', 'player_9', 'player_10', 'player_11', 'player_12'],
  eliminated_players: ['player_1'],
  vote_results: { player_1: 3, player_5: 2 },
  votes: { player_5: 'player_1', player_6: 'abstain', player_7: 'player_1', player_2: 'player_5', player_3: 'player_5' },
  players: mockPlayers,
  winner: null,
  current_actor: 'player_2'
};

const App = () => {
  const mockEnabled = process.env.REACT_APP_USE_MOCK === 'true';
  const [useMockData, setUseMockData] = useState(mockEnabled);
  const [isAutoPlaying, setIsAutoPlaying] = useState(false);
  const [selectedPlayer, setSelectedPlayer] = useState(null);
  const [autoPlayStep, setAutoPlayStep] = useState(null);
  const [llmCallCount, setLlmCallCount] = useState(0);
  const [isLoadingGame, setIsLoadingGame] = useState(false);
  const [manualRun, setManualRun] = useState(null);
  const [activeTab, setActiveTab] = useState('live');

  const {
    currentGame,
    gameState: realGameState,
    events: realEvents,
    error,
    isConnected,
    viewMode,
    viewerId,
    startGame,
    fetchGameState,
    advancePhase,
    aiAct,
    aiSpeak,
    aiVote,
    castVote,
    aiHunterShoot,
    aiAutoNight,
    pauseGame,
    resumeGame,
    setGameSpeed,
    restartGame,
    clearError,
    changeViewMode,
    resumeSavedGame,
    resetCurrentGame,
    savedGameId
  } = useGameState();

  const gameState = useMockData ? mockGameState : realGameState;
  const events = useMockData ? mockEvents : realEvents;
  const phaseSummaries = useMemo(() => {
    const currentDay = gameState?.day_count || gameState?.day || 1;
    return events
      .filter(event => {
        const eventType = event?.event_type || event?.type;
        const data = event?.data || event?.payload || {};
        const eventDay = data?.day_count ?? data?.day ?? event?.day ?? currentDay;
        return (
          (eventType === 'day_opening' || eventType === 'vote_rally' || data?.event_kind === 'day_opening' || data?.event_kind === 'vote_rally') &&
          eventDay === currentDay
        );
      })
      .map(event => {
        const data = event?.data || event?.payload || {};
        return data?.message || data?.content;
      })
      .filter(Boolean);
  }, [events, gameState?.day_count, gameState?.day]);

  const handleStartGame = useCallback(async (playerCount = 12) => {
    setUseMockData(false);
    setIsLoadingGame(true);
    const result = await startGame(playerCount);
    if (result?.game_id) {
      await fetchGameState(result.game_id);
    }
    setIsLoadingGame(false);
  }, [startGame, fetchGameState]);

  const handleAdvancePhase = useCallback(async () => {
    if (!currentGame) return;
    setManualRun({ active: true, type: 'advance', label: '正在推进阶段', completed: 0, total: 1 });
    const result = await advancePhase(currentGame);
    if (result?.error) {
      setManualRun({ active: false, type: 'advance', label: '正在推进阶段', completed: 0, total: 1, error: result.error });
      return;
    }
    await fetchGameState(currentGame);
    setManualRun(null);
  }, [currentGame, advancePhase, fetchGameState]);

  const runPlayerAction = useCallback(async ({ type, label, playerId, completed = 0, total = 1, action }) => {
    if (!currentGame) return;
    setManualRun({ active: true, type, label, playerId, completed, total });
    const result = await action(currentGame, playerId);
    if (result?.error) {
      setManualRun({ active: false, type, label, playerId, completed, total, error: result.error });
      throw new Error(result.error);
    }
    await fetchGameState(currentGame);
    return result;
  }, [currentGame, fetchGameState]);

  const handleAiAct = useCallback(async (playerId, progress = {}) => runPlayerAction({ type: 'act', label: '正在执行夜晚行动', playerId, action: aiAct, ...progress }), [aiAct, runPlayerAction]);
  const handleAiSpeak = useCallback(async (playerId, progress = {}) => runPlayerAction({ type: 'speak', label: '正在生成玩家发言', playerId, action: aiSpeak, ...progress }), [aiSpeak, runPlayerAction]);
  const handleAiVote = useCallback(async (playerId, progress = {}) => runPlayerAction({ type: 'vote', label: '正在生成玩家投票', playerId, action: aiVote, ...progress }), [aiVote, runPlayerAction]);

  const runBatch = useCallback(async (players, runner) => {
    const total = players.length;
    try {
      for (let index = 0; index < players.length; index += 1) {
        await runner(players[index], { completed: index, total });
      }
      setManualRun(null);
    } catch {
      // runPlayerAction already exposes the concrete error in the status banner.
    }
  }, []);

  const alivePlayers = useMemo(() => gameState?.alive_players || [], [gameState?.alive_players]);
  const handleAllAiAct = useCallback(async () => {
    if (!currentGame) return;
    setManualRun({ active: true, type: 'act', label: '正在执行夜晚阶段', completed: 0, total: 1 });
    const result = await aiAutoNight(currentGame);
    if (result?.error) {
      setManualRun({ active: false, type: 'act', label: '正在执行夜晚阶段', completed: 0, total: 1, error: result.error });
      return;
    }
    await fetchGameState(currentGame);
    setManualRun(null);
  }, [currentGame, aiAutoNight, fetchGameState]);
  const handleAllAiSpeak = useCallback(() => runBatch(alivePlayers, handleAiSpeak), [alivePlayers, handleAiSpeak, runBatch]);
  const handleAllAiVote = useCallback(() => runBatch(alivePlayers, handleAiVote), [alivePlayers, handleAiVote, runBatch]);
  const handleAllAbstain = useCallback(() => {
    if (!currentGame) return;
    return runBatch(alivePlayers, async (playerId, progress = {}) => {
      setManualRun({ active: true, type: 'vote', label: '正在执行全员弃票', playerId, completed: progress.completed || 0, total: progress.total || alivePlayers.length });
      const result = await castVote(currentGame, playerId, 'abstain');
      if (result?.error) throw new Error(result.error);
      await fetchGameState(currentGame);
      return result;
    });
  }, [currentGame, alivePlayers, castVote, fetchGameState, runBatch]);

  const autoPlayTimerRef = useRef(null);
  const isAutoPlayingRef = useRef(false);

  const handleAutoPlay = useCallback(async () => {
    if (!currentGame) return;
    if (isAutoPlaying) {
      await pauseGame(currentGame);
      setIsAutoPlaying(false);
      return;
    }
    await resumeGame(currentGame);
    setIsAutoPlaying(prev => {
      if (!prev) {
        setLlmCallCount(0);
        setAutoPlayStep({ action: 'idle' });
      }
      return !prev;
    });
  }, [currentGame, isAutoPlaying, pauseGame, resumeGame]);

  const handleSpeedChange = useCallback(async (speed) => {
    if (!currentGame) return;
    await setGameSpeed(currentGame, speed);
  }, [currentGame, setGameSpeed]);

  useEffect(() => {
    isAutoPlayingRef.current = isAutoPlaying;
    if (!isAutoPlaying || !currentGame) return;

    let stopped = false;
    const stop = () => { stopped = true; };

    const step = async () => {
      if (stopped || !isAutoPlayingRef.current) return;

      let state;
      try {
        const stateUrl = viewMode === 'public'
          ? ENDPOINTS.publicGameState(currentGame)
          : ENDPOINTS.gameState(currentGame, viewMode, viewerId);
        const resp = await apiFetch(stateUrl);
        state = resp;
      } catch { return; }

      if (!state || state.phase === 'game_over') {
        setIsAutoPlaying(false);
        return;
      }

      if (state.phase === 'night') {
        setAutoPlayStep({ action: 'act', playerId: state.subphase || 'night' });
        await aiAutoNight(currentGame);
        setLlmCallCount(c => c + 1);
      } else if (state.phase === 'day' || state.phase === 'speech') {
        const alives = state.alive_players || state.alive_players_list || [];
        for (const pid of alives) {
          if (stopped || !isAutoPlayingRef.current) return;
          setAutoPlayStep({ action: 'speak', playerId: pid });
          await aiSpeak(currentGame, pid);
          setLlmCallCount(c => c + 1);
        }
      } else if (state.phase === 'discussion') {
        const participants = (state.discussion_participants || []).map(item => item.player_id || item).filter(Boolean);
        for (const pid of participants) {
          if (stopped || !isAutoPlayingRef.current) return;
          setAutoPlayStep({ action: 'speak', playerId: pid });
          await aiSpeak(currentGame, pid);
          setLlmCallCount(c => c + 1);
        }
      } else if (state.phase === 'vote') {
        const alives = state.alive_players || state.alive_players_list || [];
        for (const pid of alives) {
          if (stopped || !isAutoPlayingRef.current) return;
          setAutoPlayStep({ action: 'vote', playerId: pid });
          await aiVote(currentGame, pid);
          setLlmCallCount(c => c + 1);
        }
      } else if (state.phase === 'hunter_shoot') {
        setAutoPlayStep({ action: 'act', playerId: state.pending_hunter_shooter || 'hunter' });
        await aiHunterShoot(currentGame, state.pending_hunter_shooter || '');
        setLlmCallCount(c => c + 1);
      }

      setAutoPlayStep({ action: 'advance' });
      await advancePhase(currentGame);
      await fetchGameState(currentGame);

      const speed = Math.max(1, Number(state.speed || 1));
      autoPlayTimerRef.current = setTimeout(step, Math.max(150, 800 / speed));
    };

    autoPlayTimerRef.current = setTimeout(step, 500);

    return () => {
      stop();
      clearTimeout(autoPlayTimerRef.current);
    };
  }, [isAutoPlaying, currentGame, viewMode, viewerId, aiAutoNight, aiSpeak, aiVote, aiHunterShoot, advancePhase, fetchGameState]);

  const handleResetGame = useCallback(() => {
    if (window.confirm('确定要重置游戏吗？')) {
      setUseMockData(false);
      setIsAutoPlaying(false);
      setManualRun(null);
      resetCurrentGame();
    }
  }, [resetCurrentGame]);

  const handleRestartGame = useCallback(async () => {
    if (!currentGame) return;
    setUseMockData(false);
    setIsAutoPlaying(false);
    setManualRun(null);
    setIsLoadingGame(true);
    await restartGame(currentGame);
    setIsLoadingGame(false);
  }, [currentGame, restartGame]);

  const handleResumeGame = useCallback(async () => {
    setUseMockData(false);
    setIsLoadingGame(true);
    await resumeSavedGame();
    setIsLoadingGame(false);
  }, [resumeSavedGame]);

  const handleViewModeChange = useCallback((mode, viewerId = null) => {
    changeViewMode(mode, viewerId);
  }, [changeViewMode]);

  const aliveCount = gameState?.alive_players?.length || 0;
  const totalCount = gameState?.players
    ? (Array.isArray(gameState.players) ? gameState.players.length : Object.keys(gameState.players).length)
    : 0;
  const eliminatedCount = gameState?.eliminated_players?.length || 0;

  const renderLiveView = () => (
    <>
      {isLoadingGame && (
        <div className="mb-4 p-4 bg-blue-900/30 border border-blue-500/40 rounded-xl flex items-center gap-3">
          <svg className="animate-spin h-5 w-5 text-blue-400" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
          </svg>
          <span className="text-blue-300 text-sm">正在加载游戏状态...</span>
        </div>
      )}
      <AutoPlayStatus isAutoPlaying={isAutoPlaying} currentStep={autoPlayStep} llmCalls={llmCallCount} phase={gameState?.phase} />
      <RunStatusBanner run={manualRun} />
      <GameHeader
        gameId={gameState?.game_id}
        phase={gameState?.phase}
        dayCount={gameState?.day_count || 1}
        aliveCount={aliveCount}
        totalCount={totalCount}
        eliminatedCount={eliminatedCount}
        winner={gameState?.winner}
        isConnected={isConnected}
        viewMode={viewMode}
        viewerId={viewerId}
        onViewModeChange={handleViewModeChange}
        gameMode="ai"
        players={gameState?.players}
      />

      {useMockData && (
        <div className="mb-4 p-3 bg-yellow-600/20 border border-yellow-500/50 rounded-xl flex items-center gap-3">
          <span className="text-yellow-400 text-lg">&#9888;</span>
          <div>
            <span className="text-yellow-300 font-bold text-sm">MOCK 模式</span>
            <span className="text-yellow-400/70 text-xs ml-3">当前显示示例数据，非真实后端状态。仅在 REACT_APP_USE_MOCK=true 时可用</span>
          </div>
          <button onClick={() => setUseMockData(false)} className="ml-auto px-3 py-1 bg-yellow-600/30 hover:bg-yellow-600/50 text-yellow-200 text-xs rounded-lg transition-colors border border-yellow-500/30">退出 Mock</button>
        </div>
      )}

      <LLMStatsPanel llmStats={gameState?.llm_stats} viewMode={viewMode} />

      <div className="grid grid-cols-1 xl:grid-cols-[1fr_360px] gap-4">
        <div className="space-y-4">
          <GameTable gameState={gameState} selectedPlayer={selectedPlayer} onPlayerSelect={setSelectedPlayer} isAutoPlaying={isAutoPlaying} />
          <PhaseProgress phase={gameState?.phase} subphase={gameState?.subphase} />
          <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
            <h2 className="text-lg font-bold text-white mb-4 flex items-center gap-2">
              <span>💬</span> 公开发言流
              <span className="text-sm font-normal text-gray-400 ml-auto">{getPhaseLabel(gameState?.phase)}</span>
            </h2>
            <div className="mb-3 rounded-xl border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-sm text-amber-100">
              {gameState?.phase === 'day'
                ? `第 ${gameState?.day_count || 1} 天开场，先看昨夜结果与今日焦点`
                : gameState?.phase === 'discussion'
                  ? `第 ${gameState?.day_count || 1} 天自由讨论，回应质疑与追问`
                  : gameState?.phase === 'vote'
                    ? `第 ${gameState?.day_count || 1} 天归票阶段，当前发言已收束`
                    : `当前查看第 ${gameState?.day_count || 1} 天发言`}
            </div>
            <SpeechFeed
              speeches={events.filter(e => (e.event_type || e.type) === 'speech' || (e.event_type || e.type) === 'discussion')}
              viewMode={viewMode}
              players={gameState?.players}
              phase={gameState?.phase}
              dayCount={gameState?.day_count}
              phaseSummaries={phaseSummaries}
            />
          </div>
          <div className="h-[calc(100vh-650px)] min-h-[350px]">
            <GameEventTimeline events={events} viewMode={viewMode} players={gameState?.players} currentPlayerId={null} isLoading={isLoadingGame} />
          </div>
        </div>

        <div>
          <RightSideTabs
            gameState={gameState}
            isAutoPlaying={isAutoPlaying}
            viewMode={viewMode}
            debugMode={viewMode === 'debug'}
            events={events}
            onStartGame={() => handleStartGame(12)}
            onAdvancePhase={handleAdvancePhase}
            onAiAct={handleAiAct}
            onAiSpeak={handleAiSpeak}
            onAiVote={handleAiVote}
            onAiActAll={handleAllAiAct}
            onAiSpeakAll={handleAllAiSpeak}
            onAiVoteAll={handleAllAiVote}
            onAbstainAll={handleAllAbstain}
            onAutoPlay={handleAutoPlay}
            onResetGame={handleResetGame}
            onRestartGame={handleRestartGame}
            onSpeedChange={handleSpeedChange}
            manualRun={manualRun}
          />
        </div>
      </div>
    </>
  );

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-900 via-gray-800 to-gray-900">
      <div className="p-4 md:p-6">
        <div className="max-w-[1440px] mx-auto">
          {error && (
            <div className="mb-4 p-3 bg-red-600/20 border border-red-500/50 rounded-xl flex items-center gap-3">
              <span className="text-red-400 text-lg">&#9888;</span>
              <span className="text-red-300 text-sm">{error}</span>
              <button onClick={() => clearError && clearError()} className="ml-auto px-3 py-1 bg-red-600/30 hover:bg-red-600/50 text-red-200 text-xs rounded-lg transition-colors border border-red-500/30">关闭</button>
            </div>
          )}

          <div className="mb-5 flex flex-wrap gap-2 rounded-2xl border border-gray-700 bg-gray-800/70 p-2">
            {[
              ['live', 'Live Game'],
              ['history', 'History'],
              ['memory', 'Agent Memory'],
              ['reports', 'Reports / Evaluation'],
            ].map(([key, label]) => (
              <button
                key={key}
                onClick={() => setActiveTab(key)}
                className={`px-4 py-2 rounded-xl text-sm font-semibold transition ${activeTab === key ? 'bg-emerald-500 text-white' : 'text-gray-300 hover:bg-gray-700'}`}
              >
                {label}
              </button>
            ))}
          </div>

          {activeTab === 'history' ? (
            <HistoryPage />
          ) : activeTab === 'memory' ? (
            <MemoryPage />
          ) : activeTab === 'reports' ? (
            <div className="rounded-2xl border border-gray-700 bg-gray-800/80 p-6 text-gray-300">
              <h2 className="text-2xl font-bold text-white mb-2">Reports / Evaluation</h2>
              <p className="text-sm">批量评测报告输出到 <code className="text-emerald-300">reports/batch_*.json</code> 和 <code className="text-emerald-300">reports/batch_*.md</code>。</p>
              <p className="text-sm mt-2">运行命令：<code className="text-emerald-300">cd backend && python scripts/run_batch_games.py --num-games 10 --max-workers 2</code></p>
            </div>
          ) : gameState?.game_id || useMockData ? renderLiveView() : (
            <div className="flex flex-col items-center justify-center py-20">
              <div className="text-7xl mb-6 animate-bounce">🐺</div>
              <h2 className="text-3xl md:text-4xl font-bold text-white mb-4">狼人杀 Multi-Agent Arena</h2>
              <p className="text-gray-400 mb-10 text-center max-w-xl">观看AI智能体之间的精彩博弈！体验多Agent狼人杀系统的独特魅力。</p>
              <div className="flex gap-4 flex-wrap justify-center">
                <button onClick={() => handleStartGame(12)} className="px-10 py-4 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700 text-white font-bold text-xl rounded-xl transition-all duration-300 shadow-lg hover:shadow-green-500/30 hover:scale-105">🎮 开始游戏</button>
                {mockEnabled && <button onClick={() => setUseMockData(true)} className="px-10 py-4 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white font-bold text-xl rounded-xl transition-all duration-300 shadow-lg hover:shadow-blue-500/30 hover:scale-105">📊 加载示例数据</button>}
                {savedGameId && <button onClick={handleResumeGame} className="px-10 py-4 bg-gradient-to-r from-purple-600 to-fuchsia-600 hover:from-purple-700 hover:to-fuchsia-700 text-white font-bold text-xl rounded-xl transition-all duration-300 shadow-lg hover:shadow-purple-500/30 hover:scale-105">⏯️ 继续上次对局</button>}
              </div>
              <div className="mt-12 grid grid-cols-2 md:grid-cols-4 gap-4 text-center max-w-2xl">
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700"><div className="text-3xl mb-2">👥</div><div className="text-lg text-white font-bold">12人局</div></div>
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700"><div className="text-3xl mb-2">🐺</div><div className="text-lg text-red-400 font-bold">4狼人</div></div>
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700"><div className="text-3xl mb-2">🔮</div><div className="text-lg text-purple-400 font-bold">4神民</div></div>
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700"><div className="text-3xl mb-2">👤</div><div className="text-lg text-blue-400 font-bold">4平民</div></div>
              </div>
              <div className="mt-10 p-6 bg-blue-900/20 rounded-xl border border-blue-500/30 max-w-2xl">
                <h3 className="text-lg font-bold text-blue-400 mb-3 flex items-center gap-2"><span>👁️</span> 多种视角模式</h3>
                <ul className="text-gray-300 space-y-2 text-sm">
                  <li className="flex items-start gap-2"><span className="text-green-400">✓</span><span>公众视角 (public) - 无隐藏信息泄露，适合观众观看</span></li>
                  <li className="flex items-start gap-2"><span className="text-green-400">✓</span><span>玩家视角 (player) - 只能看到自己的角色和信息</span></li>
                  <li className="flex items-start gap-2"><span className="text-green-400">✓</span><span>调试视角 (debug) - 上帝视角，查看所有隐藏信息</span></li>
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default App;
