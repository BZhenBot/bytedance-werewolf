import { buildSpeechFeedEvents } from './speechFeedEvents';

test('仅 public_history 存在 discussion 时也会进入发言流', () => {
  const events = [];
  const gameState = {
    public_history: [
      {
        type: 'discussion',
        player_id: 'player_3',
        target_id: 'player_5',
        discussion_type: 'defense',
        content: '我先回应一下这个问题。',
        day: 1,
      },
    ],
  };

  const result = buildSpeechFeedEvents(events, gameState);
  expect(result).toHaveLength(1);
  expect(result[0].event_type).toBe('discussion');
  expect(result[0].data.player_id).toBe('player_3');
  expect(result[0].data.target).toBe('player_5');
  expect(result[0].data.content).toContain('回应');
});

test('会去重重复的 discussion 事件', () => {
  const events = [
    {
      event_type: 'discussion',
      data: {
        player_id: 'player_2',
        target: 'player_4',
        discussion_type: 'challenge',
        content: '请正面回答你的票型。',
        day: 2,
      },
    },
  ];
  const gameState = {
    speech_log: [
      {
        event_type: 'discussion',
        player_id: 'player_2',
        target: 'player_4',
        discussion_type: 'challenge',
        content: '请正面回答你的票型。',
        day: 2,
      },
    ],
  };

  const result = buildSpeechFeedEvents(events, gameState);
  expect(result).toHaveLength(1);
  expect(result[0].event_type).toBe('discussion');
});
