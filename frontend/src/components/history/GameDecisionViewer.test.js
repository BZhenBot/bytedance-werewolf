import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import GameDecisionViewer from './GameDecisionViewer';

test('GameDecisionViewer 在 debug 视角展示 fallback 原因和 LLM 摘要', () => {
  render(<GameDecisionViewer
    visibility="debug"
    decisions={[{
      id: 1,
      phase: 'vote',
      payload: {
        agent_id: 'agent_linzhou_001',
        role: 'villager',
        action_source: 'fallback',
        repair_reason: 'parse_failure',
        fallback_reason: 'llm_timeout',
        fallback_used: true,
        memory_ids_used: ['mem-1'],
        policy_suggestion: { suggested_action_type: 'vote', suggested_target: 'player_3' },
        final_action: { action_type: 'vote', target: 'player_3' },
        llm_raw_output: 'raw model output',
      },
    }]}
  />);

  expect(screen.getByText('Fallback：llm_timeout')).toBeInTheDocument();
  expect(screen.getByText('LLM raw output 摘要')).toBeInTheDocument();
  expect(screen.getByText('Memory IDs：mem-1')).toBeInTheDocument();
});
