import { fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { DebugLogPanel } from './DebugLogPanel';

const gameState = {
  game_id: 'game_debug_001',
  phase: 'vote',
  day_count: 2,
};

const events = [
  { event_type: 'game_start', data: {}, timestamp: 1780450000 },
  { event_type: 'system', data: { message: 'websocket connected' }, timestamp: 1780450010 },
  {
    event_type: 'memory_write',
    data: { actor_id: 'player_5', scope: 'private', source_event_id: 'evt_1' },
    timestamp: 1780450020,
  },
  {
    event_type: 'fallback',
    data: { actor_id: 'player_7', fallback_reason: 'parse_failure' },
    timestamp: 1780450030,
  },
  {
    event_type: 'agent_decision',
    data: { actor_id: 'player_8', action_source: 'llm' },
    timestamp: 1780450040,
  },
];

test('DebugLogPanel 展示企业级调试审计入口和风险状态', () => {
  render(<DebugLogPanel events={events} gameState={gameState} />);

  expect(screen.getByText('Debug Audit Console')).toBeInTheDocument();
  expect(screen.getByText('5 events')).toBeInTheDocument();
  expect(screen.getByText('需要复核')).toBeInTheDocument();
  expect(screen.getByText(/系统事件、fallback、memory 写入/)).toBeInTheDocument();
});

test('DebugLogPanel 展开后展示 fallback、memory 和 raw state 审计内容', () => {
  render(<DebugLogPanel events={events} gameState={gameState} />);

  fireEvent.click(screen.getByRole('button', { name: /Debug Audit Console/ }));

  expect(screen.getByText('System')).toBeInTheDocument();
  expect(screen.getByText('Fallback')).toBeInTheDocument();
  expect(screen.getByText('Memory')).toBeInTheDocument();
  expect(screen.getByText('Audit Signals')).toBeInTheDocument();
  expect(screen.getAllByText('memory_write').length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText('fallback').length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText('agent_decision').length).toBeGreaterThanOrEqual(1);
  expect(screen.getByText('player_7 · parse_failure')).toBeInTheDocument();
  expect(screen.getByText('player_5 · private memory')).toBeInTheDocument();
  expect(screen.getByText('System Events (4)')).toBeInTheDocument();
  expect(screen.getByText('Game State Snapshot')).toBeInTheDocument();
  expect(screen.getByText('Recent Raw Events')).toBeInTheDocument();
  expect(screen.getByText('Debug Visibility Guard')).toBeInTheDocument();
});

test('DebugLogPanel 无审计事件时展示安全空态', () => {
  render(<DebugLogPanel events={[events[0]]} gameState={{ phase: 'night' }} />);

  expect(screen.getByText('正常')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /Debug Audit Console/ }));
  expect(screen.getByText('当前没有 fallback、memory 或 agent decision 审计事件。')).toBeInTheDocument();
});
