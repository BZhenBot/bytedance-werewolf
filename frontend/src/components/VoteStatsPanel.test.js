import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { VoteStatsPanel } from './VoteStatsPanel';

test('VoteStatsPanel 展示弃票且不计入玩家得票', () => {
  render(
    <VoteStatsPanel
      gameState={{
        phase: 'vote',
        alive_players: ['player_1', 'player_2', 'player_3', 'player_4'],
        votes: { player_1: 'abstain', player_2: 'player_3' },
        vote_results: { player_3: 1 },
        abstain_count: 1,
      }}
    />
  );

  expect(screen.getAllByText('弃票').length).toBeGreaterThan(0);
  expect(screen.getByText('弃票数：1，不计入任何玩家得票。')).toBeInTheDocument();
  expect(screen.getAllByText('P3').length).toBeGreaterThan(0);
  expect(screen.getByText('1 票')).toBeInTheDocument();
  expect(screen.getByText('50%')).toBeInTheDocument();
  expect(screen.getByText('2/4 seats locked')).toBeInTheDocument();
  expect(screen.getByText('一票差')).toBeInTheDocument();
  expect(screen.getByText('1 张弃票')).toBeInTheDocument();
});

test('VoteStatsPanel 从投票流向派生弃票风险', () => {
  render(
    <VoteStatsPanel
      gameState={{
        phase: 'vote',
        alive_players: ['player_1', 'player_2', 'player_3'],
        votes: { player_1: 'abstain', player_2: 'player_3', player_3: 'player_2' },
        vote_results: { player_3: 1, player_2: 1 },
      }}
    />
  );

  expect(screen.getByText('100%')).toBeInTheDocument();
  expect(screen.getByText('并列高压')).toBeInTheDocument();
  expect(screen.getByText('弃票数：1，不计入任何玩家得票。')).toBeInTheDocument();
});
