import React, { useMemo } from 'react';
import { formatTime, getRoleLabel } from '../utils/constants';

const ROLE_STYLES = {
  werewolf: { text: 'text-red-400', bg: 'bg-red-900/30', border: 'border-red-700' },
  seer: { text: 'text-purple-400', bg: 'bg-purple-900/30', border: 'border-purple-700' },
  witch: { text: 'text-pink-400', bg: 'bg-pink-900/30', border: 'border-pink-700' },
  hunter: { text: 'text-orange-400', bg: 'bg-orange-900/30', border: 'border-orange-700' },
  guard: { text: 'text-green-400', bg: 'bg-green-900/30', border: 'border-green-700' },
  villager: { text: 'text-gray-300', bg: 'bg-gray-700/30', border: 'border-gray-600' },
};

const getPayload = (speech) => speech?.data || speech?.payload || speech || {};
const getEventType = (speech) => {
  const payload = getPayload(speech);
  return speech?.event_type || speech?.type || payload?.event_type || payload?.type || 'speech';
};

const getDiscussionLabel = (discussionType) => {
  const discussionLabelMap = {
    challenge: '自由讨论',
    question: '自由讨论',
    push_vote: '带票',
    defense: '回应',
    rebuttal: '追问',
  };
  return discussionLabelMap[discussionType] || (discussionType === 'defense' ? '回应' : '自由讨论');
};

const SpeechFeed = ({ speeches, viewMode, players, phase, dayCount, phaseSummaries = [] }) => {
  const currentDaySpeeches = useMemo(
    () => (speeches || []).filter(speech => {
      const payload = getPayload(speech);
      const speechDay = payload?.day ?? speech?.day ?? dayCount;
      return speechDay === dayCount;
    }),
    [speeches, dayCount]
  );
  const speechStats = useMemo(() => {
    const participantSet = new Set();
    let discussionCount = 0;
    let directSpeechCount = 0;

    currentDaySpeeches.forEach((speech) => {
      const payload = getPayload(speech);
      const playerId = payload?.player_id || speech?.player_id;
      if (playerId) participantSet.add(playerId);
      if (getEventType(speech) === 'discussion') discussionCount += 1;
      else directSpeechCount += 1;
    });

    const lastSpeech = currentDaySpeeches[currentDaySpeeches.length - 1];
    const lastPayload = getPayload(lastSpeech);
    const lastSpeaker = lastPayload?.player_id || lastSpeech?.player_id;

    return {
      participantCount: participantSet.size,
      discussionCount,
      directSpeechCount,
      lastSpeaker: lastSpeaker ? `P${String(lastSpeaker).replace('player_', '')}` : '-',
    };
  }, [currentDaySpeeches]);
  const isGodView = viewMode === 'god' || viewMode === 'debug';

  if (phase === 'night') {
    return (
      <div className="arena-sheen rounded-2xl border border-purple-500/30 bg-purple-500/10 p-6 text-center shadow-inner">
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full border border-purple-300/20 bg-purple-950/60 text-2xl text-purple-200">
          ◑
        </div>
        <h3 className="mb-2 text-xl font-black text-purple-200">夜晚阶段</h3>
        <p className="text-sm text-gray-400">
          现在是夜晚，所有玩家闭眼，各职业单独行动
        </p>
      </div>
    );
  }

  if (!speeches || speeches.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/35 py-10 text-center text-gray-500">
        <p className="text-sm">进入白天发言阶段后，将显示所有玩家的公开发言</p>
      </div>
    );
  }

  return (
    <div className="arena-scroll max-h-[420px] space-y-3 overflow-y-auto pr-2">
      <div className="rounded-2xl border border-white/10 bg-black/25 p-3">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-[0.22em] text-cyan-200">Speech Intelligence</div>
            <div className="mt-1 text-sm font-bold text-white">第 {dayCount} 天公开发言证据</div>
            <p className="mt-1 text-xs text-gray-500">
              {isGodView ? 'Debug 视角：角色标签可见' : 'Public 视角：隐藏身份，仅展示公开发言'}
            </p>
          </div>
          <div className="grid grid-cols-4 gap-2 text-center">
            <div className="rounded-xl border border-white/10 bg-white/[0.04] px-2 py-2">
              <div className="text-[10px] uppercase tracking-[0.14em] text-gray-500">Speech</div>
              <div className="mt-1 text-sm font-black text-cyan-100">{speechStats.directSpeechCount}</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.04] px-2 py-2">
              <div className="text-[10px] uppercase tracking-[0.14em] text-gray-500">Discuss</div>
              <div className="mt-1 text-sm font-black text-amber-100">{speechStats.discussionCount}</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.04] px-2 py-2">
              <div className="text-[10px] uppercase tracking-[0.14em] text-gray-500">Seats</div>
              <div className="mt-1 text-sm font-black text-emerald-100">{speechStats.participantCount}</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.04] px-2 py-2">
              <div className="text-[10px] uppercase tracking-[0.14em] text-gray-500">Latest</div>
              <div className="mt-1 text-sm font-black text-gray-100">{speechStats.lastSpeaker}</div>
            </div>
          </div>
        </div>
      </div>

      {phaseSummaries.length > 0 && (
        <div className="space-y-2">
          {phaseSummaries.map((summary, index) => (
            <div key={`summary-${dayCount}-${index}`} className="rounded-2xl border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-sm text-amber-100">
              {summary}
            </div>
          ))}
        </div>
      )}
      {currentDaySpeeches.length === 0 && (
        <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/35 py-8 text-center text-gray-500">
          <p className="text-sm">第 {dayCount} 天尚无发言，等待开场</p>
        </div>
      )}
      {currentDaySpeeches.map((speech, index) => {
        const payload = getPayload(speech);
        const eventType = getEventType(speech);
        const playerId = payload?.player_id || speech?.player_id;
        const player = players?.[playerId];
        const playerNum = playerId?.replace('player_', '') || '?';
        const role = player?.role;
        const content = payload?.content || payload?.message || speech?.content || '(无发言内容)';
        const isDiscussion = eventType === 'discussion';
        const targetId = payload?.target || payload?.target_id || payload?.discussion_target || null;
        const targetNum = targetId ? String(targetId).replace('player_', '') : null;
        const discussionType = payload?.discussion_type || payload?.intent || 'discussion';
        const discussionLabel = getDiscussionLabel(discussionType);
        const displayContent = isDiscussion
          ? `[${discussionLabel}] P${playerNum}${targetNum ? ` -> P${targetNum}` : ''}：${content}`
          : content;
        const time = formatTime(speech.timestamp || speech.created_at);
        const roleStyle = ROLE_STYLES[role] || ROLE_STYLES.villager;
        const eventLabel = isDiscussion ? discussionLabel : '公开发言';

        return (
          <div 
            key={`${dayCount}-${index}`} 
            className={`rounded-2xl border p-3 shadow-lg transition hover:-translate-y-0.5 ${
              isDiscussion ? 'ring-1 ring-amber-300/15' : ''
            } ${roleStyle.bg} ${roleStyle.border}`}
          >
            <div className="flex items-start gap-3">
              <div className="flex-shrink-0">
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-gray-950/80 text-base font-black text-white shadow-inner">
                  {playerNum}
                </div>
              </div>

              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1 flex-wrap">
                  <span className="font-bold text-white text-sm">P{playerNum}</span>
                  <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.12em] ${
                    isDiscussion ? 'border-amber-400/25 bg-amber-500/10 text-amber-200' : 'border-cyan-400/25 bg-cyan-500/10 text-cyan-200'
                  }`}>
                    {eventLabel}
                  </span>
                  {isGodView && (
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${roleStyle.text} ${roleStyle.bg}`}>
                      {getRoleLabel(role)}
                    </span>
                  )}
                  <span className="text-xs text-gray-500 ml-auto">
                    {time}
                  </span>
                </div>
                <p className="text-sm leading-relaxed text-gray-100">
                  {displayContent}
                </p>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default SpeechFeed;
