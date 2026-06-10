import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { AgentReasoningPanel } from './AgentReasoningPanel';

test('AgentReasoningPanel 在 debug 视角展示推理摘要', () => {
  render(
    <AgentReasoningPanel
      viewMode="debug"
      gameState={{
        players: {
          player_1: {
            player_id: 'player_1',
            role: 'seer',
            reasoning_summary: '我更怀疑 P4 的发言链条不一致。',
            confidence: 0.82,
            timestamp: 1710000000,
            last_action: { action: 'check', target: 'player_4' },
          },
        },
      }}
    />
  );

  expect(screen.getByText('Agent 推理摘要')).toBeInTheDocument();
  expect(screen.getByText('P1')).toBeInTheDocument();
  expect(screen.getByText('预言家')).toBeInTheDocument();
  expect(screen.getByText(/我更怀疑 P4 的发言链条不一致/)).toBeInTheDocument();
});
