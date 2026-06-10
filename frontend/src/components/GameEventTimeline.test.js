import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import GameEventTimeline, { getSystemEvents } from './GameEventTimeline';

const events = [
  { event_type: 'game_start', data: {}, timestamp: 1780450000 },
  { event_type: 'phase_change', data: { phase: 'night' }, timestamp: 1780450010 },
  { event_type: 'wolf_discussion', data: { discussion: '今晚刀 P5' }, timestamp: 1780450020 },
  { event_type: 'night_action', data: { player: 'player_2', action: 'kill', target: 'player_5' }, timestamp: 1780450030 },
  { event_type: 'speech', data: { player_id: 'player_5', content: '昨晚查验 P1 是狼人。' }, timestamp: 1780450040 },
  { event_type: 'vote', data: { voter: 'player_5', target: 'player_1' }, timestamp: 1780450050 },
  { event_type: 'player_eliminated', data: { player_id: 'player_1', role: 'werewolf' }, timestamp: 1780450060 },
];

test('GameEventTimeline public 视角隐藏私有夜晚事件并展示安全提示', () => {
  render(<GameEventTimeline events={events} viewMode="public" />);

  expect(screen.getByText('Audit Timeline')).toBeInTheDocument();
  expect(screen.getByText('Public 视角：隐藏夜晚身份与私有战术')).toBeInTheDocument();
  expect(screen.getByText('隐藏 2 条私有事件')).toBeInTheDocument();
  expect(screen.getByText('Pivotal')).toBeInTheDocument();
  expect(screen.getByText('Signal Mix')).toBeInTheDocument();
  expect(screen.getByText('P5 -> P1')).toBeInTheDocument();
  expect(screen.queryByText(/狼人讨论/)).not.toBeInTheDocument();
  expect(screen.queryByText(/刀杀/)).not.toBeInTheDocument();
});

test('GameEventTimeline debug 视角展示完整战术和 pivotal 标签', () => {
  render(<GameEventTimeline events={events} viewMode="debug" />);

  expect(screen.getByText('Debug 视角：展示完整战术与夜晚行动')).toBeInTheDocument();
  expect(screen.getByText('狼人讨论: 今晚刀 P5')).toBeInTheDocument();
  expect(screen.getByText('P2 刀杀 P5')).toBeInTheDocument();
  expect(screen.getAllByText('P1 (werewolf) 被淘汰')).toHaveLength(2);
  expect(screen.getAllByText('pivotal').length).toBeGreaterThanOrEqual(2);
  expect(screen.getByText('裁决 · 2')).toBeInTheDocument();
});

test('GameEventTimeline 空态展示加载或无事件状态', () => {
  const { rerender } = render(<GameEventTimeline events={[]} viewMode="public" isLoading />);

  expect(screen.getByText('正在加载事件...')).toBeInTheDocument();

  rerender(<GameEventTimeline events={[]} viewMode="public" isLoading={false} />);
  expect(screen.getByText('暂无游戏事件')).toBeInTheDocument();
  expect(screen.getByText('开始游戏后将显示实时事件')).toBeInTheDocument();
});

test('getSystemEvents 保持调试面板依赖的系统事件分类', () => {
  const systemEvents = getSystemEvents([
    ...events,
    { event_type: 'vote_result', data: { eliminated: 'player_1' } },
    { event_type: 'memory_write', data: { actor_id: 'player_5' } },
  ]);

  expect(systemEvents.map(event => event.event_type)).toEqual(['vote_result', 'memory_write']);
});
