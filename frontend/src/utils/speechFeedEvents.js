const SPEECH_TYPES = new Set(['speech', 'discussion', 'public_speech']);

const toTimestampSeconds = (value) => {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return value > 1e12 ? value / 1000 : value;
  }
  if (typeof value === 'string') {
    const parsed = Date.parse(value);
    if (Number.isFinite(parsed)) return parsed / 1000;
  }
  return undefined;
};

const eventSignature = (event) => {
  const payload = event?.data || event?.payload || {};
  return JSON.stringify({
    type: event?.event_type || event?.type,
    player_id: payload?.player_id || payload?.speaker_id || event?.player_id,
    target: payload?.target || payload?.target_id || event?.target,
    discussion_type: payload?.discussion_type || payload?.intent,
    content: payload?.content || payload?.message || event?.content,
    day: payload?.day ?? event?.day,
  });
};

const normalizeSpeechLogEvent = (item) => {
  const type = item?.event_type === 'discussion' ? 'discussion' : 'speech';
  const payload = {
    player_id: item?.player_id,
    content: item?.content,
    target: item?.target,
    discussion_type: item?.discussion_type || item?.intent,
    intent: item?.intent,
    topic: item?.topic,
    discussion_turn_id: item?.discussion_turn_id,
    day: item?.day,
  };
  return {
    event_type: type,
    data: payload,
    timestamp: toTimestampSeconds(item?.created_at),
  };
};

const normalizePublicHistoryEvent = (item) => {
  const rawType = item?.type || item?.event_type;
  if (!SPEECH_TYPES.has(rawType)) return null;
  const type = rawType === 'discussion' ? 'discussion' : 'speech';
  const payload = {
    player_id: item?.player_id || item?.speaker_id,
    content: item?.content || item?.message,
    target: item?.target || item?.target_id,
    discussion_type: item?.discussion_type || item?.intent,
    intent: item?.intent,
    topic: item?.topic,
    discussion_turn_id: item?.discussion_turn_id || item?.turn_id,
    day: item?.day ?? item?.day_count ?? item?.round_number,
  };
  return {
    event_type: type,
    data: payload,
    timestamp: toTimestampSeconds(item?.timestamp || item?.created_at),
  };
};

export const buildSpeechFeedEvents = (events = [], gameState = {}) => {
  const liveSpeechEvents = (events || []).filter((event) => {
    const type = event?.event_type || event?.type;
    return type === 'speech' || type === 'discussion';
  });

  const signatureSet = new Set(liveSpeechEvents.map(eventSignature));
  const mergedStateEvents = [
    ...(gameState?.speech_log || []).map(normalizeSpeechLogEvent),
    ...(gameState?.public_history || []).map(normalizePublicHistoryEvent).filter(Boolean),
  ].filter((event) => {
    const signature = eventSignature(event);
    if (signatureSet.has(signature)) return false;
    signatureSet.add(signature);
    return true;
  });

  return [...liveSpeechEvents, ...mergedStateEvents];
};
