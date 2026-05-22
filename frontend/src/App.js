import { useState, useEffect, useCallback } from 'react';
import GameHeader from './components/GameHeader';
import PlayerPanel from './components/PlayerPanel';
import { PhaseProgress } from './components/PhaseProgress';
import GameEventTimeline from './components/GameEventTimeline';
import RightSideTabs from './components/RightSideTabs';
import SpeechFeed from './components/SpeechFeed';
import LLMStatsPanel from './components/LLMStatsPanel';
import { useGameState } from './hooks/useGameState';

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
  { event_type: 'phase_change', data: { phase: 'vote' }, timestamp: Date.now() / 1000 - 400 },
  { event_type: 'vote', data: { voter: 'player_5', target: 'player_1' }, timestamp: Date.now() / 1000 - 380 },
  { event_type: 'vote', data: { voter: 'player_6', target: 'player_1' }, timestamp: Date.now() / 1000 - 360 },
  { event_type: 'vote', data: { voter: 'player_7', target: 'player_1' }, timestamp: Date.now() / 1000 - 340 },
  { event_type: 'vote', data: { voter: 'player_2', target: 'player_5' }, timestamp: Date.now() / 1000 - 320 },
  { event_type: 'vote', data: { voter: 'player_3', target: 'player_5' }, timestamp: Date.now() / 1000 - 300 },
  { event_type: 'vote_end', data: { eliminated: 'player_1' }, timestamp: Date.now() / 1000 - 280 },
  { event_type: 'player_eliminated', data: { player_id: 'player_1', role: 'werewolf' }, timestamp: Date.now() / 1000 - 275 },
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
  votes: { player_5: 'player_1', player_6: 'player_1', player_7: 'player_1', player_2: 'player_5', player_3: 'player_5' },
  players: mockPlayers,
  winner: null,
  current_actor: 'player_2'
};

const App = () => {
  const [useMockData, setUseMockData] = useState(false);
  const [isAutoPlaying, setIsAutoPlaying] = useState(false);
  const [selectedPlayer, setSelectedPlayer] = useState(null);
  
  const {
    currentGame,
    gameState: realGameState,
    events: realEvents,
    isConnected,
    viewMode,
    viewerId,
    startGame,
    fetchGameState,
    advancePhase,
    aiAct,
    aiSpeak,
    aiVote,
    changeViewMode
  } = useGameState();

  const gameState = useMockData ? mockGameState : realGameState;
  const events = useMockData ? mockEvents : realEvents;

  const handleStartGame = useCallback(async (playerCount = 12) => {
    setUseMockData(false);
    const result = await startGame(playerCount);
    if (result?.game_id) {
      await fetchGameState(result.game_id);
    }
  }, [startGame, fetchGameState]);

  const handleAdvancePhase = useCallback(async () => {
    if (!currentGame) return;
    await advancePhase(currentGame);
    await fetchGameState(currentGame);
  }, [currentGame, advancePhase, fetchGameState]);

  const handleAiAct = useCallback(async (playerId) => {
    if (!currentGame) return;
    await aiAct(currentGame, playerId);
    await fetchGameState(currentGame);
  }, [currentGame, aiAct, fetchGameState]);

  const handleAiSpeak = useCallback(async (playerId) => {
    if (!currentGame) return;
    await aiSpeak(currentGame, playerId);
    await fetchGameState(currentGame);
  }, [currentGame, aiSpeak, fetchGameState]);

  const handleAiVote = useCallback(async (playerId) => {
    if (!currentGame) return;
    await aiVote(currentGame, playerId);
    await fetchGameState(currentGame);
  }, [currentGame, aiVote, fetchGameState]);

  const handleAutoPlay = useCallback(() => {
    setIsAutoPlaying(!isAutoPlaying);
  }, [isAutoPlaying]);

  const handleResetGame = useCallback(() => {
    if (window.confirm('确定要重置游戏吗？')) {
      setUseMockData(false);
      setIsAutoPlaying(false);
    }
  }, []);



  const handleViewModeChange = useCallback((mode, viewerId = null) => {
    changeViewMode(mode, viewerId);
  }, [changeViewMode]);

  const getCurrentPhaseLabel = () => {
    const phase = gameState?.phase;
    const phaseMap = {
      'night': '🌙 夜晚阶段',
      'day': '☀️ 白天发言',
      'speech': '💬 发言阶段',
      'vote': '🗳️ 投票阶段',
      'judgement': '⚖️ 裁决阶段',
      'game_over': '🏆 游戏结束'
    };
    return phaseMap[phase] || '准备中';
  };

  const aliveCount = gameState?.alive_players?.length || 0;
  const totalCount = gameState?.players ? Object.keys(gameState.players).length : 0;
  const eliminatedCount = gameState?.eliminated_players?.length || 0;

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-900 via-gray-800 to-gray-900">
      <div className="p-4 md:p-6">
        <div className="max-w-[1440px] mx-auto">
          {gameState?.game_id || useMockData ? (
            <>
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

              {/* LLM Stats Panel - only visible in debug mode */}
              <LLMStatsPanel llmStats={gameState?.llm_stats} viewMode={viewMode} />

              <div className="grid grid-cols-1 xl:grid-cols-[280px_1fr_340px] gap-4">
                <div className="space-y-4">
                  <PlayerPanel
                    gameState={gameState}
                    viewMode={viewMode}
                    selectedPlayer={selectedPlayer}
                    onPlayerSelect={setSelectedPlayer}
                    currentActor={gameState?.current_actor}
                  />
                  <PhaseProgress
                    phase={gameState?.phase}
                    subphase={gameState?.subphase}
                  />
                </div>

                <div className="space-y-4">
                  <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
                    <h2 className="text-lg font-bold text-white mb-4 flex items-center gap-2">
                      <span>💬</span> 公开发言流
                      <span className="text-sm font-normal text-gray-400 ml-auto">
                        {getCurrentPhaseLabel()}
                      </span>
                    </h2>
                    <SpeechFeed
                      speeches={events.filter(e => e.event_type === 'speech')}
                      viewMode={viewMode}
                      players={gameState?.players}
                      phase={gameState?.phase}
                      dayCount={gameState?.day_count}
                    />
                  </div>
                  <div className="h-[calc(100vh-650px)] min-h-[350px]">
                    <GameEventTimeline
                      events={events}
                      viewMode={viewMode}
                      players={gameState?.players}
                      currentPlayerId={null}
                    />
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
                    onAutoPlay={handleAutoPlay}
                    onResetGame={handleResetGame}
                  />
                </div>
              </div>
            </>
          ) : (
            <div className="flex flex-col items-center justify-center py-20">
              <div className="text-7xl mb-6 animate-bounce">🐺</div>
              <h2 className="text-3xl md:text-4xl font-bold text-white mb-4">
                狼人杀 Multi-Agent Arena
              </h2>
              <p className="text-gray-400 mb-10 text-center max-w-xl">
                观看AI智能体之间的精彩博弈！体验多Agent狼人杀系统的独特魅力。
              </p>
              <div className="flex gap-4 flex-wrap justify-center">
                <button
                  onClick={() => handleStartGame(12)}
                  className="px-10 py-4 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700 text-white font-bold text-xl rounded-xl transition-all duration-300 shadow-lg hover:shadow-green-500/30 hover:scale-105"
                >
                  🎮 开始游戏
                </button>
                <button
                  onClick={() => setUseMockData(true)}
                  className="px-10 py-4 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white font-bold text-xl rounded-xl transition-all duration-300 shadow-lg hover:shadow-blue-500/30 hover:scale-105"
                >
                  📊 加载示例数据
                </button>
              </div>
              <div className="mt-12 grid grid-cols-2 md:grid-cols-4 gap-4 text-center max-w-2xl">
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700">
                  <div className="text-3xl mb-2">👥</div>
                  <div className="text-lg text-white font-bold">12人局</div>
                </div>
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700">
                  <div className="text-3xl mb-2">🐺</div>
                  <div className="text-lg text-red-400 font-bold">4狼人</div>
                </div>
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700">
                  <div className="text-3xl mb-2">🔮</div>
                  <div className="text-lg text-purple-400 font-bold">4神民</div>
                </div>
                <div className="p-5 bg-gray-800/50 rounded-xl border border-gray-700">
                  <div className="text-3xl mb-2">👤</div>
                  <div className="text-lg text-blue-400 font-bold">4平民</div>
                </div>
              </div>
              <div className="mt-10 p-6 bg-blue-900/20 rounded-xl border border-blue-500/30 max-w-2xl">
                <h3 className="text-lg font-bold text-blue-400 mb-3 flex items-center gap-2">
                  <span>👁️</span> 多种视角模式
                </h3>
                <ul className="text-gray-300 space-y-2 text-sm">
                  <li className="flex items-start gap-2">
                    <span className="text-green-400">✓</span>
                    <span>公众视角 (public) - 无隐藏信息泄露，适合观众观看</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-green-400">✓</span>
                    <span>玩家视角 (player) - 只能看到自己的角色和信息</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-green-400">✓</span>
                    <span>调试视角 (debug) - 上帝视角，查看所有隐藏信息</span>
                  </li>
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
