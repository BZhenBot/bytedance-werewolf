import { formatTime } from '../utils/constants';

// Events to hide from the timeline (internal/state-sync only)
const HIDDEN_TYPES = new Set([
  'initial_state', 'state_update', 'game_state',
]);

const pivotalTypes = new Set(['vote', 'vote_end', 'player_eliminated', 'hunter_shoot', 'game_end', 'fallback']);
const safetyHiddenTypes = new Set(['wolf_discussion', 'night_action', 'role_assignment']);

const GameEventTimeline = ({ events, viewMode, players, currentPlayerId, isLoading }) => {
  const isGodView = viewMode === 'god' || viewMode === 'debug';

  const getEventStyle = (eventType) => {
    switch (eventType) {
      case 'phase_change':
      case 'phase_changed':
        return { color: 'text-blue-400', bg: 'bg-blue-500/15', border: 'border-blue-500/40' };
      case 'game_start':
      case 'game_created':
        return { color: 'text-green-400', bg: 'bg-green-500/15', border: 'border-green-500/40' };
      case 'game_end':
        return { color: 'text-yellow-400', bg: 'bg-yellow-500/15', border: 'border-yellow-500/40' };
      case 'night_action':
        return { color: 'text-purple-400', bg: 'bg-purple-500/15', border: 'border-purple-500/40' };
      case 'night_end':
      case 'death':
        return { color: 'text-orange-400', bg: 'bg-orange-500/15', border: 'border-orange-500/40' };
      case 'speech':
        return { color: 'text-cyan-400', bg: 'bg-cyan-500/15', border: 'border-cyan-500/40' };
      case 'discussion':
        return { color: 'text-cyan-300', bg: 'bg-cyan-500/10', border: 'border-cyan-500/30' };
      case 'vote':
        return { color: 'text-orange-400', bg: 'bg-orange-500/15', border: 'border-orange-500/40' };
      case 'vote_end':
        return { color: 'text-red-400', bg: 'bg-red-500/15', border: 'border-red-500/40' };
      case 'player_eliminated':
        return { color: 'text-red-500', bg: 'bg-red-500/15', border: 'border-red-500/40' };
      case 'wolf_discussion':
        return { color: 'text-red-400', bg: 'bg-red-500/10', border: 'border-red-500/30' };
      case 'system':
      case 'role_assignment':
        return { color: 'text-gray-400', bg: 'bg-gray-600/20', border: 'border-gray-600/30' };
      case 'memory_write':
        return { color: 'text-indigo-400', bg: 'bg-indigo-500/15', border: 'border-indigo-500/40' };
      case 'fallback':
        return { color: 'text-amber-400', bg: 'bg-amber-500/15', border: 'border-amber-500/40' };
      default:
        return { color: 'text-gray-400', bg: 'bg-gray-700/30', border: 'border-gray-600' };
    }
  };

  // Normalize event type: contract API uses "type", WS uses "event_type"
  const getType = (event) => event.event_type || event.type;
  const getEventCategory = (eventType) => {
    if (['game_start', 'game_created', 'game_end', 'phase_change', 'phase_changed', 'night_end'].includes(eventType)) return '系统';
    if (['speech', 'discussion', 'wolf_discussion'].includes(eventType)) return '发言';
    if (['vote', 'vote_end', 'player_eliminated', 'hunter_shoot'].includes(eventType)) return '裁决';
    if (['night_action', 'death'].includes(eventType)) return '夜晚';
    if (['memory_write', 'fallback'].includes(eventType)) return '审计';
    return '其他';
  };

  const formatEventText = (event) => {
    const data = event.data || event.payload || {};
    const etype = getType(event);

    switch (etype) {
      case 'game_start':
      case 'game_created':
        return '游戏开始';

      case 'phase_change':
      case 'phase_changed': {
        if (data?.message) return data.message;
        const phaseMap = {
          'night': '夜晚阶段开始',
          'day': '白天阶段开始',
          'vote': '进入投票阶段',
          'judgement': '进入裁决阶段',
          'game_over': '游戏结束'
        };
        return phaseMap[data?.phase] || `阶段变化: ${data?.phase}`;
      }

      case 'wolf_discussion':
        if (isGodView) {
          return `狼人讨论: ${data?.discussion || '讨论战术中...'}`;
        }
        return null;

      case 'night_action': {
        const actor = String(data?.player || '').replace('player_', '');
        const target = String(data?.target || '').replace('player_', '');
        const action = data?.action;

        if (!isGodView) return '夜晚阶段进行中...';

        const actionMap = {
          'kill': `P${actor} 刀杀 P${target}`,
          'check': `P${actor} 查验 P${target} -> ${data?.result || '未知'}`,
          'heal': `P${actor} 使用解药救 P${target}`,
          'poison': `P${actor} 使用毒药毒杀 P${target}`,
          'guard': `P${actor} 守护 P${target}`,
          'pass': `P${actor} 选择不行动${data?.reason ? ` (${data.reason})` : ''}`
        };
        return actionMap[action] || `P${actor} 执行 ${action}`;
      }

      case 'night_end': {
        const eliminated = data?.eliminated?.map(p => `P${String(p).replace('player_', '')}`)?.join(', ');
        if (isGodView && data?.night_actions) {
          const actions = data.night_actions;
          const details = [
            actions.kill_target ? `刀口 P${String(actions.kill_target).replace('player_', '')}` : null,
            actions.guard_target ? `守护 P${String(actions.guard_target).replace('player_', '')}` : null,
            actions.heal_target ? `解药 P${String(actions.heal_target).replace('player_', '')}` : null,
            actions.poison_target ? `毒药 P${String(actions.poison_target).replace('player_', '')}` : null,
            actions.seer_target ? `查验 P${String(actions.seer_target).replace('player_', '')}` : null,
          ].filter(Boolean).join('，');
          const result = eliminated && eliminated.length > 0 ? `死亡：${eliminated}` : '平安夜';
          return `夜晚结算：${result}${details ? `（${details}）` : ''}`;
        }
        if (eliminated && eliminated.length > 0) return `夜晚结束，${eliminated} 被淘汰`;
        return '夜晚结束，无人死亡';
      }

      case 'death': {
        const who = String(data?.player_id || data?.player || '').replace('player_', '');
        return `P${who} 死亡`;
      }

      case 'speech': {
        const speaker = String(data?.player_id || '').replace('player_', '');
        const content = (data?.content || '').substring(0, 40);
        return `P${speaker}: ${content}${data?.content?.length > 40 ? '...' : ''}`;
      }
      case 'discussion': {
        const speaker = String(data?.player_id || data?.speaker_id || '').replace('player_', '');
        const target = String(data?.target || data?.target_id || '').replace('player_', '');
        const dtype = data?.discussion_type || data?.intent || 'discussion';
        const labelMap = {
          challenge: '自由讨论',
          question: '自由讨论',
          push_vote: '自由讨论',
          defense: '回应',
          rebuttal: '追问',
        };
        const label = labelMap[dtype] || '自由讨论';
        const content = (data?.content || '').substring(0, 40);
        const targetText = target ? ` -> P${target}` : '';
        return `[${label}] P${speaker}${targetText}: ${content}${data?.content?.length > 40 ? '...' : ''}`;
      }

      case 'vote': {
        const voter = String(data?.voter || '').replace('player_', '');
        if (data?.is_abstain || data?.target === 'abstain' || data?.target == null) {
          return `P${voter} 弃票`;
        }
        const voteTarget = String(data?.target || '').replace('player_', '');
        return `P${voter} -> P${voteTarget}`;
      }

      case 'vote_end': {
        const ev = String(data?.eliminated || '').replace('player_', '');
        return data?.eliminated ? `投票结束，P${ev} 被淘汰` : '投票结束，无人被放逐';
      }

      case 'hunter_shoot': {
        const shooter = String(data?.shooter || data?.shooter_id || '').replace('player_', '');
        const target = String(data?.target || data?.target_id || '').replace('player_', '');
        return data?.is_pass ? `P${shooter} 选择不开枪` : `P${shooter} 开枪带走 P${target}`;
      }

      case 'player_eliminated': {
        const dp = String(data?.player_id || '').replace('player_', '');
        const dr = isGodView ? ` (${data?.role || '未知'})` : '';
        return `P${dp}${dr} 被淘汰`;
      }

      case 'game_end': {
        const winner = data?.winner === 'werewolf' ? '狼人阵营' : '好人阵营';
        return `${winner} 获胜`;
      }

      case 'system':
        return data?.message || data?.text || '系统事件';

      case 'role_assignment':
        if (!isGodView) return null;
        return '角色分配完成';

      case 'memory_write':
        if (!isGodView) return null;
        return `${String(data?.player_id || data?.player || '').replace('player_', '')} 写入记忆`;

      case 'fallback': {
        const fbPlayer = String(data?.player_id || data?.player || '').replace('player_', '');
        return `P${fbPlayer} 触发 fallback (${data?.reason || '未知原因'})`;
      }

      default:
        // Graceful degradation: show a summary instead of raw JSON
        if (data?.message) return data.message;
        if (data?.text) return data.text.substring(0, 60);
        return null;
    }
  };

  const visibleEvents = (events || []).filter(event => {
    const etype = getType(event);
    // Hide internal state-sync events
    if (HIDDEN_TYPES.has(etype)) return false;
    // Hide role info from non-debug views
    if (!isGodView && (etype === 'wolf_discussion' || etype === 'night_action' || etype === 'role_assignment')) return false;
    return true;
  });
  const hiddenBySafetyCount = (events || []).filter(event => !isGodView && safetyHiddenTypes.has(getType(event))).length;
  const pivotalEvents = visibleEvents.filter(event => pivotalTypes.has(getType(event)));
  const recentPivotalEvent = pivotalEvents[pivotalEvents.length - 1];
  const recentPivotalText = recentPivotalEvent ? formatEventText(recentPivotalEvent) : '暂无关键裁决';
  const categoryCounts = visibleEvents.reduce((accumulator, event) => {
    const category = getEventCategory(getType(event));
    accumulator[category] = (accumulator[category] || 0) + 1;
    return accumulator;
  }, {});

  if (visibleEvents.length === 0) {
    return (
      <div className="arena-glass flex h-full flex-col rounded-3xl p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Audit Timeline</div>
            <h2 className="arena-title mt-1 text-lg font-black text-white">游戏事件</h2>
          </div>
          <span className="rounded-full border border-white/10 bg-white/[0.06] px-3 py-1 text-xs font-semibold text-gray-400">
            {isGodView ? 'debug-safe' : 'public-safe'}
          </span>
        </div>
        <div className="my-auto rounded-2xl border border-dashed border-white/10 bg-gray-950/35 py-10 text-center text-gray-500">
          <p className="text-lg font-semibold">{isLoading ? '正在加载事件...' : '暂无游戏事件'}</p>
          <p className="text-sm mt-1">{isLoading ? '' : '开始游戏后将显示实时事件'}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="arena-glass flex h-full flex-col rounded-3xl p-4">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Audit Timeline</div>
          <h2 className="arena-title mt-1 text-lg font-black text-white">游戏事件</h2>
          <p className="mt-1 text-xs text-gray-500">
            {isGodView ? 'Debug 视角：展示完整战术与夜晚行动' : 'Public 视角：隐藏夜晚身份与私有战术'}
          </p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <span className="rounded-full border border-white/10 bg-white/[0.06] px-3 py-1 text-sm font-semibold text-gray-300">{visibleEvents.length} 条</span>
          {hiddenBySafetyCount > 0 && (
            <span className="rounded-full border border-amber-400/20 bg-amber-500/10 px-2 py-0.5 text-[11px] font-semibold text-amber-200">
              隐藏 {hiddenBySafetyCount} 条私有事件
            </span>
          )}
        </div>
      </div>

      <div className="mb-3 grid grid-cols-2 gap-2">
        <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
          <div className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Pivotal</div>
          <div className="mt-1 text-xl font-black text-amber-200">{pivotalEvents.length}</div>
          <div className="mt-1 truncate text-xs text-gray-400">{recentPivotalText}</div>
        </div>
        <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
          <div className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Signal Mix</div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {Object.entries(categoryCounts).map(([category, count]) => (
              <span key={category} className="rounded-full border border-white/10 bg-white/[0.055] px-2 py-0.5 text-[11px] font-semibold text-gray-300">
                {category} · {count}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="arena-scroll flex-1 space-y-2 overflow-y-auto pr-1">
        {visibleEvents.map((event, index) => {
          const etype = getType(event);
          const eventText = formatEventText(event);
          if (!eventText) return null;

          const style = getEventStyle(etype);
          const time = formatTime(event.timestamp || event.created_at);
          const isPivotal = pivotalTypes.has(etype);
          const category = getEventCategory(etype);

          return (
            <div
              key={index}
              className={`rounded-2xl border p-3 shadow-lg transition hover:-translate-y-0.5 ${
                isPivotal ? 'ring-1 ring-amber-300/20' : ''
              } ${style.bg} ${style.border}`}
            >
              <div className="flex items-start gap-2">
                <span className={`mt-1 h-2.5 w-2.5 flex-shrink-0 rounded-full ${style.bg} border ${style.border} shadow-[0_0_14px_currentColor]`} />
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <span className="w-16 font-mono text-xs text-gray-500">{time}</span>
                    <span className="rounded-full border border-white/10 bg-black/20 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-gray-400">
                      {category}
                    </span>
                    {isPivotal && (
                      <span className="rounded-full border border-amber-400/25 bg-amber-500/10 px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.12em] text-amber-200">
                        pivotal
                      </span>
                    )}
                  </div>
                  <p className={`text-sm font-medium ${style.color}`}>{eventText}</p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const getSystemEvents = (events) => {
  const gameEventTypes = new Set([
    'game_start', 'game_created', 'game_end', 'phase_change', 'phase_changed',
    'night_action', 'night_end', 'death', 'speech', 'vote', 'vote_end',
    'judgement', 'player_eliminated', 'hunter_shoot', 'wolf_discussion',
  ]);
  return (events || []).filter(e => !gameEventTypes.has(e.event_type || e.type));
};

export default GameEventTimeline;
