import { fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import PredictionPanel from './PredictionPanel';

const players = Array.from({ length: 12 }, (_, index) => ({
  player_id: `player_${index + 1}`,
  seat: index + 1,
  is_alive: true,
}));

beforeEach(() => {
  window.localStorage.clear();
});

test('PredictionPanel 展示预测档案完整度与本地归档状态', () => {
  render(
    <PredictionPanel
      gameState={{
        game_id: 'game_enterprise_001',
        players,
        alive_players: players.map(player => player.player_id),
      }}
    />
  );

  expect(screen.getByText('Prediction Lock')).toBeInTheDocument();
  expect(screen.getByText('0/6')).toBeInTheDocument();
  expect(screen.getByText('Local Archive · game_enterprise_001')).toBeInTheDocument();
  expect(screen.getByText('尚未锁定狼人位')).toBeInTheDocument();
  expect(screen.getByText('尚未锁定刀口')).toBeInTheDocument();
});

test('PredictionPanel 选择席位后更新锁定摘要并写入 localStorage', () => {
  render(
    <PredictionPanel
      gameState={{
        game_id: 'game_enterprise_002',
        players,
        alive_players: players.map(player => player.player_id),
      }}
    />
  );

  fireEvent.click(screen.getAllByRole('button', { name: 'P1' })[0]);
  fireEvent.click(screen.getByRole('button', { name: '好人阵营' }));
  fireEvent.click(screen.getAllByRole('button', { name: 'P5' }).at(-1));

  expect(screen.getByText('3/6')).toBeInTheDocument();
  expect(screen.getAllByText('P1').length).toBeGreaterThan(1);
  expect(screen.getAllByText('P5').length).toBeGreaterThan(1);

  const stored = JSON.parse(window.localStorage.getItem('werewolf.prediction.game_enterprise_002'));
  expect(stored).toEqual({
    wolfIds: ['player_1'],
    winner: 'good',
    nightDeathId: 'player_5',
  });
});
