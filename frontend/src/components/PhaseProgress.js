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
  { id: 'werewolf_action', name: '狼人行动', icon: '🐺', phase: 'night' },
  { id: 'seer_action', name: '预言家行动', icon: '🔮', phase: 'night' },
  { id: 'witch_action', name: '女巫行动', icon: '🧙', phase: 'night' },
  { id: 'guard_action', name: '守卫行动', icon: '🛡️', phase: 'night' },
  { id: 'night_resolve', name: '夜晚结算', icon: '🌙', phase: 'night' },
  { id: 'day_speech', name: '白天发言', icon: '💬', phase: 'day' },
  { id: 'day_discussion', name: '自由讨论', icon: '🗣️', phase: 'day' },
  { id: 'vote', name: '投票阶段', icon: '🗳️', phase: 'vote' },
  { id: 'hunter_shoot', name: '猎人开枪', icon: '🔫', phase: 'hunter_shoot' },
  { id: 'judgement', name: '裁决阶段', icon: '⚖️', phase: 'judgement' }
];

export const PhaseProgress = ({ phase, subphase }) => {
  const getPhaseIndex = () => {
    if (phase === 'game_over') return 9;
    if (phase === 'vote') return 6;
    if (phase === 'hunter_shoot') return 7;
    if (phase === 'judgement') return 8;
    if (phase === 'day') return 5;
    if (phase === 'night') {
      if (subphase === 'guard_action') return 4;
      if (subphase === 'night_resolve') return 5;
      if (subphase === 'werewolf_action') return 0;
      if (subphase === 'seer_action') return 1;
      if (subphase === 'witch_action') return 2;
      return 4;
    }
    return -1;
  };

  const currentIndex = getPhaseIndex();
  const currentPhaseName = phase === 'night'
    ? (phaseLabelMap[subphase] || phaseLabelMap.night)
    : (phaseLabelMap[phase] || '准备中');

  return (
    <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>📊</span> 阶段进度
        </h2>
        <span className="text-sm text-yellow-400 font-medium">
          {currentPhaseName}
        </span>
      </div>

      <div className="grid grid-cols-4 gap-2">
        {phaseSteps.map((step, index) => {
          const isCompleted = index < currentIndex;
          const isCurrent = index === currentIndex && phase !== 'game_over';
          const isPending = index > currentIndex;

          return (
            <div 
              key={step.id}
              className={`
                relative p-2 rounded-lg text-center transition-all duration-300
                ${isCompleted ? 'bg-green-600/30 border border-green-600/50' : ''}
                ${isCurrent ? 'bg-yellow-600/30 border-2 border-yellow-500 animate-pulse' : ''}
                ${isPending ? 'bg-gray-700/50 border border-gray-600/50' : ''}
              `}
            >
              <div className="text-xl mb-1">{step.icon}</div>
              <div className={`text-xs font-medium ${
                isCompleted ? 'text-green-400' : 
                isCurrent ? 'text-yellow-400' : 
                'text-gray-500'
              }`}>
                {step.name}
              </div>
              {isCompleted && (
                <div className="absolute top-1 right-1">
                  <span className="text-green-400 text-xs">✓</span>
                </div>
              )}
              {isCurrent && (
                <div className="absolute -top-1 -right-1 w-3 h-3 bg-yellow-500 rounded-full animate-ping"></div>
              )}
            </div>
          );
        })}
      </div>

      {phase === 'game_over' && (
        <div className="mt-3 text-center py-2 bg-green-600/20 rounded-lg border border-green-600/30">
          <span className="text-green-400 font-bold">🎉 游戏结束！</span>
        </div>
      )}
    </div>
  );
};

export const getPhaseName = (phase) => phaseLabelMap[phase] || phase;
