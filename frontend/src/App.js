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
import AgentSelector from './components/AgentSelector';
import ReportsPage from './components/ReportsPage';
import LatestRealLLMEvidence from './components/LatestRealLLMEvidence';
import ExcellenceScorecard from './components/ExcellenceScorecard';
import MissionNavigation from './components/MissionNavigation';
import WorkspaceEvidenceSummary from './components/WorkspaceEvidenceSummary';
import { useGameState } from './hooks/useGameState';
import { apiFetch, ENDPOINTS } from './api';
import { getPhaseLabel } from './utils/constants';
import { buildSpeechFeedEvents } from './utils/speechFeedEvents';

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
  phase: 'day',
  subphase: 'day_discussion',
  day_count: 1,
  alive_players: ['player_2', 'player_3', 'player_4', 'player_5', 'player_6', 'player_7', 'player_8', 'player_9', 'player_10', 'player_11', 'player_12'],
  eliminated_players: ['player_1'],
  vote_results: { player_1: 3, player_5: 2 },
  votes: { player_5: 'player_1', player_6: 'abstain', player_7: 'player_1', player_2: 'player_5', player_3: 'player_5' },
  players: mockPlayers,
  winner: null,
  current_actor: 'player_2',
  llm_stats: {
    model_used: 'deepseek-v4-flash',
    llm_call_count: 24,
    total_tokens: 38640,
    total_prompt_tokens: 29120,
    total_completion_tokens: 9520,
    average_latency_ms: 1640,
    estimated_cost: 0.4286,
    fallback_count: 0,
    representative_speeches: [
      { message: 'P5 以查验结果建立公共事实锚点，明确要求所有好人集中票型。' },
      { message: 'P1 选择反打预言家身份，但缺少可验证信息，导致防守可信度下降。' }
    ],
    key_vote_explanations: [
      { reason: 'P7 将 P5 的查杀与 P1 的反应时间合并判断，形成决定性归票。' },
      { reason: 'P6 弃票未进入任何玩家票仓，保留了当前票差压力。' }
    ]
  },
  summary: {
    winner: 'good',
    mvp: { name: 'P5 预言家', player_id: 'player_5' },
    scapegoat: { name: 'P1 狼人', player_id: 'player_1' },
    best_speech: {
      name: 'P7 猎人',
      player_id: 'player_7',
      content: '如果被投票出局，我会带走最可疑的玩家。'
    },
    timeline_summary: '好人阵营依靠首日查杀、关键归票与猎人开枪建立优势，最终压缩狼人阵营生存空间。',
    key_turning_points: [
      'P5 首日公开查杀 P1，迫使狼人阵营提前防守。',
      'P6 弃票没有进入玩家票仓，让 P1 与 P5 的票差保持紧张。',
      'P7 出局后开枪带走 P3，直接削弱狼人阵营。'
    ],
    decisive_vote: { voter_name: 'P7 猎人', target_name: 'P1 狼人' },
    share_text: '示例复盘：好人阵营通过查杀、归票和猎人开枪建立优势。'
  }
};

const BoardPreview = () => {
  const seats = Array.from({ length: 12 }, (_, index) => index + 1);
  return (
    <div className="arena-glass-strong rounded-2xl p-4">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm font-bold text-white">12 人标准局</div>
          <div className="text-xs text-gray-500">4 狼人 / 4 神职 / 4 平民</div>
        </div>
        <div className="rounded-full border border-emerald-400/25 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-200">
          Public-safe
        </div>
      </div>
      <div className="mt-4 grid grid-cols-4 gap-2">
        {seats.map(seat => (
          <div key={seat} className="aspect-[1.15] rounded-xl border border-white/10 bg-gradient-to-br from-slate-800/85 to-slate-950/90 p-2 shadow-lg">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-gray-200">P{seat}</span>
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
            </div>
            <div className="mt-2 h-1.5 rounded bg-gray-700" />
            <div className="mt-1.5 h-1.5 w-2/3 rounded bg-gray-800" />
          </div>
        ))}
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 text-center text-xs">
        <div className="rounded-md bg-red-500/10 px-2 py-2 text-red-200">欺骗识别</div>
        <div className="rounded-md bg-cyan-500/10 px-2 py-2 text-cyan-200">推理协作</div>
        <div className="rounded-md bg-amber-500/10 px-2 py-2 text-amber-200">投票博弈</div>
      </div>
    </div>
  );
};

const EmptyLiveWorkspace = ({
  llmStatus,
  onOpenHistory,
  onOpenReports,
  onStartGame,
  disabled,
  mockEnabled,
  onLoadMock,
  savedGameId,
  onResumeGame,
}) => {
  const configured = !!llmStatus?.configured;
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
      <section className="arena-glass-strong rounded-3xl p-4 md:p-6">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <div className="arena-chip inline-flex rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em]">Multi-Agent Evaluation Console</div>
            <h2 className="arena-title mt-3 text-3xl font-black text-white md:text-5xl">狼人杀企业级评测控制台</h2>
            <p className="mt-3 max-w-2xl text-sm leading-relaxed text-gray-300 md:text-base">
              用真实 LLM 对局、可审计决策链和跨局记忆评估 Agent 的协作、欺骗识别、推理稳定性与安全隔离。
            </p>
          </div>
          <div className={`rounded-2xl border px-4 py-3 text-sm font-semibold shadow-lg ${
            configured ? 'border-emerald-400/30 bg-emerald-500/10 text-emerald-200' : 'border-amber-400/30 bg-amber-500/10 text-amber-200'
          }`}>
            {configured ? `Real LLM 已配置 · ${llmStatus.model_name || 'unknown'}` : '真实 LLM 未配置'}
          </div>
        </div>

        <div className="mt-4">
          <WorkspaceEvidenceSummary
            laneLabel="Command Deck"
            title="指挥台证据摘要"
            subtitle="Live 首屏只展示运行必需信息：实时状态、真实 LLM、标准 Demo 与治理信号。"
            statusLabel={configured ? 'Real LLM 已配置' : '真实 LLM 未配置'}
            statusDetail={configured ? `${llmStatus.model_name || 'unknown'} · 可进入正式对局` : '当前只能使用离线/Mock 预览，不可作为正式证据'}
            statusTone={configured ? 'emerald' : 'amber'}
            stats={[
              {
                label: 'LLM 调用',
                value: Number(llmStatus?.llm_call_count || 0).toLocaleString(),
                detail: `${Number(llmStatus?.total_tokens || 0).toLocaleString()} tokens`,
                tone: configured ? 'emerald' : 'gray',
              },
              {
                label: '费用估算',
                value: `¥${Number(llmStatus?.estimated_cost || 0).toFixed(4)}`,
                detail: `平均延迟 ${Number(llmStatus?.average_latency_ms || 0).toFixed(0)}ms`,
                tone: 'rose',
              },
              {
                label: '标准 Demo',
                value: '3 局 / 10 天',
                detail: 'preset_20 · max_workers=1',
                tone: 'blue',
              },
              {
                label: '治理能力',
                value: 'Memory + Fallback',
                detail: '公开 / 私有 / debug 信息隔离',
                tone: 'amber',
              },
            ]}
          />
        </div>

        <div className="mt-4">
          <ExcellenceScorecard onOpenReports={onOpenReports} />
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <BoardPreview />
          <div className="arena-glass rounded-2xl p-4">
            <div className="text-sm font-bold text-white">评审主证据</div>
            <div className="mt-2 text-xs leading-relaxed text-gray-400">
              Reports 默认只展示符合 `use_real_llm=true`、`game_count>=3`、`success_count>=3`、`failure_count=0`、`max_days=10`、`max_workers=1` 的标准报告。
            </div>
            <div className="mt-4 space-y-2">
              <button
                type="button"
                onClick={onOpenReports}
                className="w-full rounded-xl bg-emerald-500 px-3 py-2 text-sm font-semibold text-gray-950 shadow-lg shadow-emerald-950/40 hover:bg-emerald-400"
              >
                打开 Reports
              </button>
              <button
                type="button"
                onClick={onOpenHistory}
                className="w-full rounded-xl border border-white/15 px-3 py-2 text-sm font-semibold text-gray-200 hover:bg-white/10"
              >
                查看 History
              </button>
            </div>
            <div className="mt-4 rounded-xl border border-white/10 bg-black/35 p-3 font-mono text-[11px] leading-relaxed text-gray-300">
              cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --num-games 3 --max-workers 1 --max-days 10
            </div>
          </div>
        </div>

        <div className="mt-4">
          <LatestRealLLMEvidence onOpenHistory={onOpenHistory} />
        </div>

        {(mockEnabled || savedGameId) && (
          <div className="mt-4 flex flex-wrap gap-2">
            {mockEnabled && (
              <button onClick={onLoadMock} className="rounded-md border border-blue-400/30 bg-blue-500/10 px-3 py-2 text-sm font-semibold text-blue-200 hover:bg-blue-500/20">
                加载示例观战局
              </button>
            )}
            {savedGameId && (
              <button onClick={onResumeGame} className="rounded-md border border-purple-400/30 bg-purple-500/10 px-3 py-2 text-sm font-semibold text-purple-200 hover:bg-purple-500/20">
                继续上次对局
              </button>
            )}
          </div>
        )}
      </section>

      <AgentSelector playerCount={12} onStart={onStartGame} disabled={disabled} />
    </div>
  );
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
  const [humanActionDraft, setHumanActionDraft] = useState({ actionType: '', targetId: '', message: '' });
  const [activeTab, setActiveTab] = useState('live');
  const [llmStatus, setLlmStatus] = useState(null);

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
    submitHumanAction,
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

  useEffect(() => {
    let cancelled = false;
    apiFetch(ENDPOINTS.llmStatus())
      .then(data => {
        if (!cancelled) setLlmStatus(data);
      })
      .catch(() => {
        if (!cancelled) setLlmStatus({ configured: false, mode: 'unknown' });
      });
    return () => { cancelled = true; };
  }, []);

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
  const speechFeedEvents = useMemo(
    () => buildSpeechFeedEvents(events, gameState),
    [events, gameState]
  );

  const handleStartGame = useCallback(async (playerCount = 12, agentIds = [], options = {}) => {
    setUseMockData(false);
    setIsLoadingGame(true);
    const result = await startGame(playerCount, agentIds, options);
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
  const discussionTurnPlayers = useMemo(
    () => (gameState?.discussion_participants || []).map(item => item?.player_id || item).filter(Boolean),
    [gameState?.discussion_participants]
  );
  const pendingHumanAction = useMemo(() => gameState?.pending_human_action || null, [gameState?.pending_human_action]);
  const actionNeedsTarget = useMemo(() => new Set(['kill', 'check', 'heal', 'poison', 'guard', 'vote', 'shoot']), []);

  useEffect(() => {
    if (!pendingHumanAction) return;
    const defaultAction = pendingHumanAction.allowed_actions?.[0] || 'pass';
    const needsTarget = actionNeedsTarget.has(defaultAction);
    const defaultTarget = needsTarget ? (pendingHumanAction.legal_targets?.[0] || '') : '';
    setHumanActionDraft({
      actionType: defaultAction,
      targetId: defaultTarget,
      message: defaultAction === 'speak' || defaultAction === 'discuss' ? '我暂时没有补充。' : ''
    });
  }, [pendingHumanAction, actionNeedsTarget]);

  const handleSubmitHumanAction = useCallback(async () => {
    if (!currentGame || !pendingHumanAction) return;

    const actionType = humanActionDraft.actionType || pendingHumanAction.allowed_actions?.[0] || 'pass';
    const payload = {
      player_id: pendingHumanAction.player_id,
      action_type: actionType,
    };

    if (actionNeedsTarget.has(actionType)) {
      payload.target_id = humanActionDraft.targetId || pendingHumanAction.legal_targets?.[0];
    }
    if (actionType === 'speak' || actionType === 'discuss') {
      payload.message = humanActionDraft.message?.trim() || '我暂时没有补充。';
    }
    if (pendingHumanAction.discussion_type) {
      payload.discussion_type = pendingHumanAction.discussion_type;
    }
    if (pendingHumanAction.discussion_turn_id) {
      payload.discussion_turn_id = pendingHumanAction.discussion_turn_id;
    }
    if (pendingHumanAction.discussion_topic) {
      payload.topic = pendingHumanAction.discussion_topic;
    }
    if (pendingHumanAction.discussion_intent) {
      payload.intent = pendingHumanAction.discussion_intent;
    }

    setManualRun({
      active: true,
      type: 'human',
      label: `正在提交 Human 行动 (${pendingHumanAction.player_id})`,
      completed: 0,
      total: 1,
    });
    const result = await submitHumanAction(currentGame, payload);
    if (result?.error) {
      setManualRun({
        active: false,
        type: 'human',
        label: `正在提交 Human 行动 (${pendingHumanAction.player_id})`,
        completed: 0,
        total: 1,
        error: result.error
      });
      return;
    }
    await fetchGameState(currentGame);
    setManualRun(null);
  }, [
    currentGame,
    pendingHumanAction,
    humanActionDraft.actionType,
    humanActionDraft.targetId,
    humanActionDraft.message,
    actionNeedsTarget,
    submitHumanAction,
    fetchGameState
  ]);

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
  const handleAllAiSpeak = useCallback(() => {
    const queue = gameState?.phase === 'discussion' ? discussionTurnPlayers : alivePlayers;
    return runBatch(queue, handleAiSpeak);
  }, [gameState?.phase, discussionTurnPlayers, alivePlayers, handleAiSpeak, runBatch]);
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
      {pendingHumanAction && (
        <div className="mb-4 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4">
          <div className="flex flex-wrap items-center gap-2 text-amber-200">
            <span className="font-bold">Human 回合</span>
            <span className="text-xs px-2 py-1 rounded-full bg-amber-700/40 border border-amber-500/40">
              {pendingHumanAction.phase}{pendingHumanAction.subphase ? ` / ${pendingHumanAction.subphase}` : ''}
            </span>
            <span className="text-sm">当前玩家：{pendingHumanAction.player_id}</span>
          </div>
          <div className="mt-3 grid grid-cols-1 md:grid-cols-4 gap-2">
            <select
              value={humanActionDraft.actionType}
              onChange={(event) => {
                const nextAction = event.target.value;
                const nextNeedsTarget = actionNeedsTarget.has(nextAction);
                setHumanActionDraft(prev => ({
                  ...prev,
                  actionType: nextAction,
                  targetId: nextNeedsTarget ? (pendingHumanAction.legal_targets?.[0] || '') : ''
                }));
              }}
              className="rounded-lg border border-amber-500/40 bg-gray-900/80 px-3 py-2 text-sm text-amber-100"
            >
              {(pendingHumanAction.allowed_actions || []).map(action => (
                <option key={action} value={action}>{action}</option>
              ))}
            </select>

            {actionNeedsTarget.has(humanActionDraft.actionType) ? (
              <select
                value={humanActionDraft.targetId}
                onChange={(event) => setHumanActionDraft(prev => ({ ...prev, targetId: event.target.value }))}
                className="rounded-lg border border-amber-500/40 bg-gray-900/80 px-3 py-2 text-sm text-amber-100"
              >
                {(pendingHumanAction.legal_targets || []).map(target => (
                  <option key={target} value={target}>{target}</option>
                ))}
              </select>
            ) : (
              <div className="rounded-lg border border-dashed border-amber-500/30 px-3 py-2 text-xs text-amber-100/70">
                当前动作无需目标
              </div>
            )}

            {humanActionDraft.actionType === 'speak' || humanActionDraft.actionType === 'discuss' ? (
              <input
                value={humanActionDraft.message}
                onChange={(event) => setHumanActionDraft(prev => ({ ...prev, message: event.target.value }))}
                className="rounded-lg border border-amber-500/40 bg-gray-900/80 px-3 py-2 text-sm text-amber-100"
                placeholder="输入 Human 发言内容"
              />
            ) : (
              <div className="rounded-lg border border-dashed border-amber-500/30 px-3 py-2 text-xs text-amber-100/70">
                当前动作无需发言文本
              </div>
            )}

            <button
              onClick={handleSubmitHumanAction}
              disabled={actionNeedsTarget.has(humanActionDraft.actionType) && !(humanActionDraft.targetId || pendingHumanAction.legal_targets?.[0])}
              className="rounded-lg bg-amber-600 px-3 py-2 text-sm font-semibold text-white hover:bg-amber-500 disabled:cursor-not-allowed disabled:bg-gray-600"
            >
              提交 Human 行动
            </button>
          </div>
        </div>
      )}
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
        llmStatus={llmStatus}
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
          <GameTable
            gameState={gameState}
            selectedPlayer={selectedPlayer}
            onPlayerSelect={setSelectedPlayer}
            isAutoPlaying={isAutoPlaying}
            viewMode={viewMode}
          />
          <PhaseProgress phase={gameState?.phase} subphase={gameState?.subphase} />
          <div className="rounded-lg border border-gray-700 bg-gray-900/70 p-4">
            <h2 className="mb-4 flex items-center gap-2 text-lg font-bold text-white">
              公开发言流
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
              speeches={speechFeedEvents}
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
    <div className="arena-shell min-h-screen">
      <div className="p-4 md:p-6">
        <div className="max-w-[1440px] mx-auto">
          {error && (
            <div className="mb-4 p-3 bg-red-600/20 border border-red-500/50 rounded-xl flex items-center gap-3">
              <span className="text-red-400 text-lg">&#9888;</span>
              <span className="text-red-300 text-sm">{error}</span>
              <button onClick={() => clearError && clearError()} className="ml-auto px-3 py-1 bg-red-600/30 hover:bg-red-600/50 text-red-200 text-xs rounded-lg transition-colors border border-red-500/30">关闭</button>
            </div>
          )}

          <MissionNavigation activeTab={activeTab} onTabChange={setActiveTab} />

          {activeTab === 'history' ? (
            <HistoryPage />
          ) : activeTab === 'memory' ? (
            <MemoryPage />
          ) : activeTab === 'reports' ? (
            <ReportsPage />
          ) : gameState?.game_id || useMockData ? renderLiveView() : (
            <EmptyLiveWorkspace
              llmStatus={llmStatus}
              onOpenHistory={() => setActiveTab('history')}
              onOpenReports={() => setActiveTab('reports')}
              onStartGame={handleStartGame}
              disabled={isLoadingGame}
              mockEnabled={mockEnabled}
              onLoadMock={() => setUseMockData(true)}
              savedGameId={savedGameId}
              onResumeGame={handleResumeGame}
            />
          )}
        </div>
      </div>
    </div>
  );
};

export default App;
