import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import GameTimelineViewer from './GameTimelineViewer';

test('public 视角不渲染 debug-only 事件', () => {
  render(
    <GameTimelineViewer
      visibility="public"
      onVisibilityChange={() => {}}
      events={[
        { id: 1, event_index: 1, event_type: 'speech', visibility: 'public', content: '公开发言' },
        { id: 2, event_index: 2, event_type: 'agent_decision', visibility: 'debug', content: 'private_state' },
      ]}
    />
  );

  expect(screen.getByText('公开发言')).toBeInTheDocument();
  expect(screen.queryByText('private_state')).not.toBeInTheDocument();
});

test('时间线可读展示弃票与猎人不开枪', () => {
  render(
    <GameTimelineViewer
      visibility="public"
      onVisibilityChange={() => {}}
      events={[
        { id: 1, event_index: 1, event_type: 'vote', visibility: 'public', actor_id: 'player_1', target_id: null, payload: { is_abstain: true } },
        { id: 2, event_index: 2, event_type: 'hunter_shoot', visibility: 'public', actor_id: 'player_2', target_id: null, payload: { is_pass: true } },
      ]}
    />
  );

  expect(screen.getByText('P1 弃票')).toBeInTheDocument();
  expect(screen.getByText('P2 选择不开枪')).toBeInTheDocument();
});

test('自由讨论展示区分普通讨论与回应', () => {
  render(
    <GameTimelineViewer
      visibility="public"
      onVisibilityChange={() => {}}
      events={[
        {
          id: 1,
          event_index: 1,
          event_type: 'discussion',
          visibility: 'public',
          actor_id: 'player_2',
          target_id: 'player_3',
          payload: { discussion_type: 'defense', content: '我先回应这个问题。' },
        },
      ]}
    />
  );

  expect(screen.getByText('[回应] P2 -> P3：我先回应这个问题。')).toBeInTheDocument();
});
