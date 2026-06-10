const phaseLabels = {
  night: '夜晚行动',
  day: '白天发言',
  day_speech: '白天发言',
  day_discussion: '自由讨论',
  discussion: '自由讨论',
  vote: '投票阶段',
  hunter_shoot: '猎人开枪',
  judgement: '裁决阶段',
  game_over: '游戏结束'
};

const phasePlaybooks = {
  night: {
    lane: 'Night Ops',
    operatorHint: '按角色顺序收集私有行动，public timeline 不泄露身份。',
    primaryAction: '夜晚行动',
    risk: '身份隔离',
  },
  day: {
    lane: 'Day Ops',
    operatorHint: '沉淀公开发言证据，观察焦点和反打链路。',
    primaryAction: '全员发言',
    risk: '公开证据',
  },
  discussion: {
    lane: 'Day Ops',
    operatorHint: '推动追问、防守和反驳，形成可审计讨论链。',
    primaryAction: '自由讨论',
    risk: '发言质量',
  },
  vote: {
    lane: 'Decision',
    operatorHint: '锁定票仓压力，保留弃票与归票解释。',
    primaryAction: '全员投票',
    risk: '票型审计',
  },
  hunter_shoot: {
    lane: 'Decision',
    operatorHint: '处理猎人遗言与开枪目标，确保规则可追溯。',
    primaryAction: '猎人开枪',
    risk: '规则校验',
  },
  judgement: {
    lane: 'Decision',
    operatorHint: '结算胜负条件并生成复盘证据。',
    primaryAction: '裁决阶段',
    risk: '结算一致性',
  },
  game_over: {
    lane: 'Postgame',
    operatorHint: '查看战报、memory 提炼和批量评估结果。',
    primaryAction: '查看战报',
    risk: '复盘沉淀',
  },
};

const normalizePhaseKey = (phase, subphase) => {
  if (subphase === 'day_discussion') return 'discussion';
  if (subphase === 'day_speech') return 'day';
  return phase;
};

const ActionButton = ({
  children,
  onClick,
  disabled,
  variant = 'secondary',
  size = 'md',
  title
}) => {
  const variants = {
    primary: disabled
      ? 'border-gray-700 bg-gray-800 text-gray-500'
      : 'border-emerald-400/50 bg-emerald-500 text-gray-950 shadow-lg shadow-emerald-950/30 hover:bg-emerald-400',
    secondary: disabled
      ? 'border-gray-700 bg-gray-800 text-gray-500'
      : 'border-white/10 bg-white/[0.07] text-gray-100 hover:border-white/20 hover:bg-white/[0.11]',
    warning: disabled
      ? 'border-gray-700 bg-gray-800 text-gray-500'
      : 'border-amber-400/45 bg-amber-500 text-gray-950 shadow-lg shadow-amber-950/30 hover:bg-amber-400',
    danger: disabled
      ? 'border-gray-700 bg-gray-800 text-gray-500'
      : 'border-red-400/45 bg-red-950/80 text-red-100 hover:bg-red-900'
  };
  const sizes = {
    lg: 'px-4 py-3 text-base',
    md: 'px-3 py-2.5 text-sm',
    sm: 'px-2.5 py-2 text-xs'
  };

  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={title}
      className={`w-full rounded-2xl border font-semibold transition-all ${sizes[size]} ${variants[variant]} ${
        disabled ? 'cursor-not-allowed' : ''
      }`}
    >
      {children}
    </button>
  );
};

const Section = ({ title, children }) => (
  <section className="border-t border-white/10 pt-4 first:border-t-0 first:pt-0">
    <h3 className="mb-2 text-xs font-semibold uppercase tracking-[0.2em] text-gray-400">{title}</h3>
    {children}
  </section>
);

const MetricCard = ({ label, value, detail, tone = 'text-white' }) => (
  <div className="rounded-2xl border border-white/10 bg-gray-950/60 px-3 py-2">
    <div className="text-[11px] uppercase tracking-[0.14em] text-gray-500">{label}</div>
    <div className={`mt-1 text-sm font-black ${tone}`}>{value}</div>
    {detail && <div className="mt-1 text-[11px] leading-relaxed text-gray-500">{detail}</div>}
  </div>
);

export const ControlPanel = ({
  gameState,
  isAutoPlaying,
  onStartGame,
  onAdvancePhase,
  onAiAct,
  onAiSpeak,
  onAiVote,
  onAiActAll,
  onAiSpeakAll,
  onAiVoteAll,
  onAbstainAll,
  onAutoPlay,
  onResetGame,
  onRestartGame,
  onSpeedChange,
  manualRun
}) => {
  const { phase, subphase, alive_players = [], speed = 1, is_paused = false } = gameState || {};
  const hasGame = !!gameState;
  const isGameOver = phase === 'game_over';
  const isRunning = isAutoPlaying || !!manualRun?.active;
  const phaseKey = normalizePhaseKey(phase, subphase);
  const playbook = phasePlaybooks[phaseKey] || {
    lane: 'Standby',
    operatorHint: '等待系统提供下一步阶段信号。',
    primaryAction: '推进阶段',
    risk: '待确认',
  };

  const canStart = !hasGame;
  const canAdvance = hasGame && !isGameOver && !isRunning;
  const canAutoPlay = hasGame && !isGameOver && !isRunning;
  const canStopAuto = isAutoPlaying;
  const canAiAct = hasGame && !isGameOver && !isRunning && phase === 'night';
  const canAiSpeak = hasGame && !isGameOver && !isRunning && (phase === 'day' || phase === 'discussion');
  const canAiVote = hasGame && !isGameOver && !isRunning && phase === 'vote';

  const getPhaseHint = () => {
    if (!hasGame) return '等待创建真实 LLM 或观战对局';
    if (isGameOver) return '对局已结束，可查看战报或重新开局';
    if (manualRun?.active) return manualRun.label || '真实 LLM 操作执行中';
    if (is_paused && !isAutoPlaying) return `已暂停，当前倍速 ${speed}x`;
    if (canAiAct) return '可执行夜晚行动';
    if (canAiSpeak) return '可执行白天发言';
    if (canAiVote) return '可执行投票';
    return phaseLabels[phase] || phase || '未知阶段';
  };

  const getRecommendedAction = () => {
    if (!hasGame) return '创建 12 人局';
    if (manualRun?.active) return manualRun.label || '等待当前操作完成';
    if (isAutoPlaying) return '观察自动运行';
    if (isGameOver) return '查看战报与 memory';
    if (canAiAct) return '执行夜晚行动';
    if (canAiSpeak) return phaseKey === 'discussion' ? '展开自由讨论' : '全员公开发言';
    if (canAiVote) return '收束票型';
    return '推进到下一阶段';
  };

  const readinessItems = [
    { label: 'Game', value: hasGame ? 'Online' : 'Idle', ok: hasGame },
    { label: 'Run', value: isRunning ? 'Busy' : 'Ready', ok: !isRunning },
    { label: 'Guard', value: phaseKey === 'night' ? 'Private' : 'Public', ok: true },
  ];

  const handleAllAiAct = async () => {
    if (onAiActAll) return onAiActAll(alive_players);
    for (const pid of alive_players) await onAiAct(pid);
  };

  const handleAllAiSpeak = async () => {
    if (onAiSpeakAll) return onAiSpeakAll(alive_players);
    for (const pid of alive_players) await onAiSpeak(pid);
  };

  const handleAllAiVote = async () => {
    if (onAiVoteAll) return onAiVoteAll(alive_players);
    for (const pid of alive_players) await onAiVote(pid);
  };

  const handleAllAbstain = async () => {
    if (onAbstainAll) return onAbstainAll(alive_players);
  };

  return (
    <div className="arena-glass rounded-3xl p-4">
      <div className="arena-sheen mb-4 overflow-hidden rounded-3xl border border-cyan-400/20 bg-[radial-gradient(circle_at_top_left,rgba(34,211,238,0.18),transparent_36%),linear-gradient(135deg,rgba(15,23,42,0.94),rgba(2,6,23,0.88))] p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Director Console</div>
            <h2 className="arena-title mt-1 text-xl font-black text-white">对局指挥台</h2>
            <p className="mt-1 text-xs leading-relaxed text-gray-400">{getPhaseHint()}</p>
          </div>
          <div className={`rounded-full border px-3 py-1 text-xs font-semibold ${
            isRunning
              ? 'border-amber-400/35 bg-amber-500/10 text-amber-200'
              : 'border-emerald-400/30 bg-emerald-500/10 text-emerald-200'
          }`}>
            {isRunning ? 'Running' : 'Ready'}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-2">
          {readinessItems.map(item => (
            <div
              key={item.label}
              className={`rounded-2xl border px-3 py-2 ${
                item.ok
                  ? 'border-emerald-400/20 bg-emerald-500/10'
                  : 'border-amber-400/25 bg-amber-500/10'
              }`}
            >
              <div className="text-[10px] uppercase tracking-[0.16em] text-gray-500">{item.label}</div>
              <div className={`mt-1 text-xs font-black ${item.ok ? 'text-emerald-200' : 'text-amber-200'}`}>{item.value}</div>
            </div>
          ))}
        </div>

        <div className="mt-4 rounded-2xl border border-white/10 bg-black/25 p-3">
          <div className="flex items-center justify-between gap-3">
            <div>
              <div className="text-[11px] uppercase tracking-[0.16em] text-gray-500">Next Best Action</div>
              <div className="mt-1 text-sm font-black text-white">{getRecommendedAction()}</div>
            </div>
            <div className="rounded-full border border-cyan-400/25 bg-cyan-500/10 px-3 py-1 text-[11px] font-bold text-cyan-100">
              {playbook.lane}
            </div>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-gray-400">{playbook.operatorHint}</p>
        </div>
      </div>

      <div className="mb-4 grid grid-cols-3 gap-2 text-center text-sm">
        <MetricCard label="Phase" value={phaseLabels[subphase] || phaseLabels[phase] || phase || '-'} detail={playbook.risk} />
        <MetricCard label="Alive" value={alive_players.length} detail="active seats" tone="text-emerald-200" />
        <MetricCard label="Speed" value={`${speed}x`} detail={is_paused ? 'paused' : 'live'} tone="text-cyan-200" />
      </div>

      <div className="mb-4 rounded-2xl border border-amber-400/20 bg-amber-500/10 p-3">
        <div className="text-[11px] font-bold uppercase tracking-[0.18em] text-amber-200">Safety Rails</div>
        <div className="mt-2 grid grid-cols-1 gap-2 text-xs text-amber-50/85">
          <div>public 视角不展示身份与夜晚私有行动。</div>
          <div>真实 LLM 批量 memory 与 git 上传需独立确认。</div>
        </div>
      </div>

      <div className="space-y-4">
        <Section title="主流程">
          <div className="space-y-2">
            <ActionButton onClick={onStartGame} disabled={!canStart || isRunning} variant="primary" size="lg">
              开始游戏
            </ActionButton>
            <ActionButton onClick={onAdvancePhase} disabled={!canAdvance} variant="secondary" size="lg">
              推进阶段
            </ActionButton>
            {canAutoPlay && (
              <ActionButton onClick={onAutoPlay} variant="primary" size="lg">
                {is_paused ? '继续运行' : '自动运行'}
              </ActionButton>
            )}
            {canStopAuto && (
              <ActionButton onClick={onAutoPlay} variant="warning" size="lg">
                暂停
              </ActionButton>
            )}
          </div>
        </Section>

        <Section title="速度">
          <div className="grid grid-cols-4 gap-2">
            {[1, 2, 4, 8].map(value => (
              <button
                key={value}
                type="button"
                onClick={() => onSpeedChange && onSpeedChange(value)}
              disabled={!hasGame || isRunning}
                className={`rounded-2xl border px-2 py-2 text-sm font-semibold transition-colors ${
                  speed === value
                    ? 'border-emerald-400 bg-emerald-500 text-gray-950'
                    : hasGame && !isRunning
                      ? 'border-white/10 bg-white/[0.06] text-gray-200 hover:bg-white/[0.11]'
                      : 'border-gray-700 bg-gray-900 text-gray-600'
                }`}
              >
                {value}x
              </button>
            ))}
          </div>
        </Section>

        <Section title="阶段动作">
          <div className="space-y-2">
            <ActionButton onClick={handleAllAiAct} disabled={!canAiAct}>
              夜晚行动
            </ActionButton>
            <ActionButton onClick={handleAllAiSpeak} disabled={!canAiSpeak}>
              {phaseKey === 'discussion' ? '自由讨论' : '全员发言'}
            </ActionButton>
            <ActionButton onClick={handleAllAiVote} disabled={!canAiVote}>
              全员投票
            </ActionButton>
            <ActionButton onClick={handleAllAbstain} disabled={!canAiVote} variant="warning">
              全员弃票
            </ActionButton>
          </div>
        </Section>

        <Section title="系统">
          <div className="space-y-2">
            <ActionButton onClick={onResetGame} variant="secondary">
              重置游戏
            </ActionButton>
            <ActionButton onClick={onRestartGame} disabled={!hasGame || isRunning} variant="danger">
              重新开局
            </ActionButton>
          </div>
        </Section>
      </div>
    </div>
  );
};
