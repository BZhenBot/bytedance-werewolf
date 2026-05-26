import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { VoteStatsPanel } from './VoteStatsPanel';

test('VoteStatsPanel 展示弃票且不计入玩家得票', () => {
  render(
    <VoteStatsPanel
      gameState={{
        phase: 'vote',
        votes: { player_1: 'abstain', player_2: 'player_3' },
        vote_results: { player_3: 1 },
        abstain_count: 1,
      }}
    />
  );

  expect(screen.getByText('弃票')).toBeInTheDocument();
  expect(screen.getByText('弃票数：1，不计入任何玩家得票。')).toBeInTheDocument();
  expect(screen.getAllByText('P3').length).toBeGreaterThan(0);
  expect(screen.getByText('1 票')).toBeInTheDocument();
});
