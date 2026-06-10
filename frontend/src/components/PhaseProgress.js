const phaseLabelMap = {
  night: '夜晚阶段',
  werewolf_action: '狼人行动',
  seer_action: '预言家行动',
  witch_action: '女巫行动',
  guard_action: '守卫行动',
  night_resolve: '夜晚结算',
  day_speech: '白天发言',
  day_discussion: '自由讨论',
  vote: '投票阶段',
  hunter_shoot: '猎人开枪',
  judgement: '裁决阶段',
  game_over: '游戏结束'
};

const phaseSteps = [
  { id: 'werewolf_action', name: '狼人行动', phase: 'night', lane: 'Night Ops', code: 'WLF' },
  { id: 'seer_action', name: '预言家行动', phase: 'night', lane: 'Night Ops', code: 'SEE' },
  { id: 'witch_action', name: '女巫行动', phase: 'night', lane: 'Night Ops', code: 'WCH' },
  { id: 'guard_action', name: '守卫行动', phase: 'night', lane: 'Night Ops', code: 'GRD' },
  { id: 'night_resolve', name: '夜晚结算', phase: 'night', lane: 'Night Ops', code: 'RES' },
  { id: 'day_speech', name: '白天发言', phase: 'day', lane: 'Day Ops', code: 'SPK' },
  { id: 'day_discussion', name: '自由讨论', phase: 'day', lane: 'Day Ops', code: 'DSC' },
  { id: 'vote', name: '投票阶段', phase: 'vote', lane: 'Decision', code: 'VTE' },
  { id: 'hunter_shoot', name: '猎人开枪', phase: 'hunter_shoot', lane: 'Decision', code: 'HNT' },
  { id: 'judgement', name: '裁决阶段', phase: 'judgement', lane: 'Decision', code: 'JDG' }
];

const phaseBriefMap = {
  night: '隐藏行动进行中，公众视角只展示安全进度',
  werewolf_action: '狼人阵营选择夜晚刀口',
  seer_action: '预言家执行查验并形成信息优势',
  witch_action: '女巫决策解药、毒药或保留资源',
  guard_action: '守卫选择保护目标并规避连续守护',
  night_resolve: '系统结算夜晚行动并生成公开结果',
  day: '白天公开发言，建立可审计推理链',
  day_speech: '玩家依次发言，沉淀公开证据',
  day_discussion: '自由讨论阶段，追问、防守和带票',
  vote: '归票压力最高，票型将决定放逐结果',
  hunter_shoot: '猎人遗言开枪，可能改变胜负结构',
  judgement: '系统检查胜负条件并推进下一轮',
  game_over: '对局已结束，可进入战报与复盘'
};

const laneLabels = ['Night Ops', 'Day Ops', 'Decision'];

const getPhaseIndex = (phase, subphase) => {
  if (phase === 'game_over') return phaseSteps.length;
  if (phase === 'vote') return 7;
  if (phase === 'hunter_shoot') return 8;
  if (phase === 'judgement') return 9;
  if (phase === 'day') return subphase === 'day_discussion' ? 6 : 5;
  if (phase === 'night') {
    if (subphase === 'guard_action') return 3;
    if (subphase === 'night_resolve') return 4;
    if (subphase === 'werewolf_action') return 0;
    if (subphase === 'seer_action') return 1;
    if (subphase === 'witch_action') return 2;
    return 4;
  }
  return -1;
};

const getPhaseTone = (phase) => {
  if (phase === 'night') return 'border-cyan-400/25 bg-cyan-500/10 text-cyan-100';
  if (phase === 'vote' || phase === 'hunter_shoot' || phase === 'judgement') return 'border-amber-400/25 bg-amber-500/10 text-amber-100';
  if (phase === 'game_over') return 'border-emerald-400/25 bg-emerald-500/10 text-emerald-100';
  return 'border-emerald-400/25 bg-emerald-500/10 text-emerald-100';
};

export const PhaseProgress = ({ phase, subphase }) => {
  const currentIndex = getPhaseIndex(phase, subphase);
  const currentPhaseName = phase === 'night'
    ? (phaseLabelMap[subphase] || phaseLabelMap.night)
    : (phaseLabelMap[phase] || '准备中');
  const completedCount = Math.max(0, Math.min(currentIndex, phaseSteps.length));
  const progressPercent = phase === 'game_over'
    ? 100
    : Math.max(0, Math.round((completedCount / phaseSteps.length) * 100));
  const nextStep = phaseSteps[currentIndex + 1];
  const currentBrief = phaseBriefMap[subphase] || phaseBriefMap[phase] || '等待系统推进下一阶段';
  const phaseTone = getPhaseTone(phase);

  return (
    <div className="arena-glass rounded-3xl p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-amber-200">Phase Command Rail</div>
          <h2 className="arena-title mt-1 text-xl font-black text-white">阶段进度</h2>
          <p className="mt-1 text-sm text-gray-400">{currentBrief}</p>
        </div>
        <div className={`rounded-2xl border px-4 py-3 text-sm font-semibold ${phaseTone}`}>
          <div className="text-[11px] uppercase tracking-[0.18em] opacity-75">Current Phase</div>
          <div className="mt-1 text-base text-white">{currentPhaseName}</div>
        </div>
      </div>

      <div className="mt-4 grid gap-3 lg:grid-cols-[220px_minmax(0,1fr)]">
        <div className="rounded-2xl border border-white/10 bg-black/25 p-4">
          <div className="flex items-end justify-between">
            <div>
              <div className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Completion</div>
              <div className="mt-1 text-3xl font-black text-white">{progressPercent}%</div>
            </div>
            <div className="text-right text-xs text-gray-400">
              <div>{completedCount}/{phaseSteps.length}</div>
              <div>steps locked</div>
            </div>
          </div>
          <div className="mt-4 h-2 overflow-hidden rounded-full bg-gray-900">
            <div
              className="h-full rounded-full bg-gradient-to-r from-cyan-400 via-emerald-400 to-amber-300"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
          <div className="mt-4 rounded-xl border border-white/10 bg-white/[0.04] p-3">
            <div className="text-xs text-gray-500">下一节点</div>
            <div className="mt-1 text-sm font-bold text-gray-200">
              {phase === 'game_over' ? '复盘与战报' : (nextStep?.name || '等待裁决')}
            </div>
          </div>
        </div>

        <div className="space-y-3">
          {laneLabels.map((lane) => (
            <div key={lane} className="rounded-2xl border border-white/10 bg-white/[0.035] p-3">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-gray-500">{lane}</span>
                <span className="text-xs text-gray-600">{phaseSteps.filter(step => step.lane === lane).length} nodes</span>
              </div>
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                {phaseSteps.filter(step => step.lane === lane).map((step) => {
                  const index = phaseSteps.findIndex(item => item.id === step.id);
                  const isCompleted = index < currentIndex || phase === 'game_over';
                  const isCurrent = index === currentIndex && phase !== 'game_over';
                  const isPending = !isCompleted && !isCurrent;

                  return (
                    <div
                      key={step.id}
                      className={`relative overflow-hidden rounded-xl border p-3 transition-all duration-300 ${
                        isCompleted ? 'border-emerald-400/25 bg-emerald-500/10' : ''
                      } ${
                        isCurrent ? 'border-amber-300/60 bg-amber-500/15 shadow-[0_0_28px_rgba(251,191,36,0.18)]' : ''
                      } ${
                        isPending ? 'border-white/10 bg-gray-950/25' : ''
                      }`}
                    >
                      {isCurrent && <div className="absolute right-2 top-2 h-2 w-2 rounded-full bg-amber-300 shadow-[0_0_18px_rgba(251,191,36,0.85)]" />}
                      <div className="flex items-center gap-2">
                        <span className={`rounded-md px-2 py-1 font-mono text-[11px] font-bold ${
                          isCompleted ? 'bg-emerald-400/15 text-emerald-200' :
                          isCurrent ? 'bg-amber-400/15 text-amber-100' :
                          'bg-gray-800 text-gray-500'
                        }`}>
                          {step.code}
                        </span>
                        <span className={`text-sm font-bold ${
                          isCompleted ? 'text-emerald-200' :
                          isCurrent ? 'text-amber-100' :
                          'text-gray-500'
                        }`}>
                          {step.name}
                        </span>
                      </div>
                      <div className="mt-2 flex items-center justify-between text-xs">
                        <span className={isCompleted ? 'text-emerald-300' : isCurrent ? 'text-amber-200' : 'text-gray-600'}>
                          {isCompleted ? '已锁定' : isCurrent ? '执行中' : '待触发'}
                        </span>
                        <span className="text-gray-600">#{index + 1}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>

      {phase === 'game_over' && (
        <div className="mt-3 rounded-2xl border border-emerald-400/25 bg-emerald-500/10 py-3 text-center">
          <span className="font-bold text-emerald-200">游戏结束，可进入 Postgame Report 复盘</span>
        </div>
      )}
    </div>
  );
};

export const getPhaseName = (phase) => phaseLabelMap[phase] || phase;
export const getPhaseProgressIndex = getPhaseIndex;
