import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import AgentMemoryList from './AgentMemoryList';

test('AgentMemoryList 展示 mock agent memory 统计', () => {
  render(
    <AgentMemoryList
      selectedAgentId="agent_1"
      onSelect={() => {}}
      agents={[{
        agent_id: 'agent_1',
        memory_count: 3,
        self_lesson_count: 1,
        role_lesson_count: 1,
        opponent_style_count: 1,
        last_updated_at: '2026-05-26T00:00:00',
      }]}
    />
  );

  expect(screen.getByText('agent_1')).toBeInTheDocument();
  expect(screen.getByText('总数：3')).toBeInTheDocument();
});
