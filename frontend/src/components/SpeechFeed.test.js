import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import SpeechFeed from './SpeechFeed';

const players = {
  player_1: { role: 'werewolf' },
  player_2: { role: 'seer' },
  player_3: { role: 'villager' },
};

const speeches = [
  {
    event_type: 'speech',
    data: { player_id: 'player_1', content: '我是好人，先听后置位发言。', day: 2 },
    timestamp: 1780450000,
  },
  {
    event_type: 'discussion',
    data: { player_id: 'player_2', target: 'player_1', discussion_type: 'challenge', content: '请解释你的票型。', day: 2 },
    timestamp: 1780450010,
  },
  {
    event_type: 'discussion',
    data: { player_id: 'player_3', target: 'player_2', discussion_type: 'defense', content: '我先回应这个问题。', day: 2 },
    timestamp: 1780450020,
  },
  {
    event_type: 'speech',
    data: { player_id: 'player_3', content: '昨天的票型需要复盘。', day: 1 },
    timestamp: 1780450030,
  },
];

test('SpeechFeed public 视角展示发言证据统计但隐藏身份', () => {
  render(<SpeechFeed speeches={speeches} players={players} phase="day" dayCount={2} viewMode="public" />);

  expect(screen.getByText('Speech Intelligence')).toBeInTheDocument();
  expect(screen.getByText('第 2 天公开发言证据')).toBeInTheDocument();
  expect(screen.getByText('Public 视角：隐藏身份，仅展示公开发言')).toBeInTheDocument();
  expect(screen.getByText('Speech')).toBeInTheDocument();
  expect(screen.getByText('Discuss')).toBeInTheDocument();
  expect(screen.getByText('Seats')).toBeInTheDocument();
  expect(screen.getByText('Latest')).toBeInTheDocument();
  expect(screen.getAllByText('P3')).toHaveLength(2);
  expect(screen.queryByText('狼人')).not.toBeInTheDocument();
  expect(screen.queryByText('预言家')).not.toBeInTheDocument();
});

test('SpeechFeed debug 视角展示角色和讨论类型标签', () => {
  render(
    <SpeechFeed
      speeches={speeches}
      players={players}
      phase="discussion"
      dayCount={2}
      viewMode="debug"
      phaseSummaries={['今日焦点：P1 的防守是否可信。']}
    />
  );

  expect(screen.getByText('Debug 视角：角色标签可见')).toBeInTheDocument();
  expect(screen.getByText('今日焦点：P1 的防守是否可信。')).toBeInTheDocument();
  expect(screen.getByText('狼人')).toBeInTheDocument();
  expect(screen.getByText('预言家')).toBeInTheDocument();
  expect(screen.getAllByText('自由讨论').length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText('回应').length).toBeGreaterThanOrEqual(1);
  expect(screen.getByText('[自由讨论] P2 -> P1：请解释你的票型。')).toBeInTheDocument();
  expect(screen.getByText('[回应] P3 -> P2：我先回应这个问题。')).toBeInTheDocument();
});

test('SpeechFeed 夜晚阶段展示安全占位', () => {
  render(<SpeechFeed speeches={speeches} players={players} phase="night" dayCount={2} viewMode="public" />);

  expect(screen.getByText('夜晚阶段')).toBeInTheDocument();
  expect(screen.getByText('现在是夜晚，所有玩家闭眼，各职业单独行动')).toBeInTheDocument();
});

test('SpeechFeed 当天无发言时展示等待状态', () => {
  render(<SpeechFeed speeches={speeches} players={players} phase="day" dayCount={3} viewMode="public" />);

  expect(screen.getByText('第 3 天公开发言证据')).toBeInTheDocument();
  expect(screen.getByText('第 3 天尚无发言，等待开场')).toBeInTheDocument();
});
