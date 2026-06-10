import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import MemoryCoverageMatrix from './MemoryCoverageMatrix';

test('MemoryCoverageMatrix 展示真实 LLM memory 覆盖矩阵', () => {
  render(
    <MemoryCoverageMatrix
      targetGames={10}
      agentStatuses={[
        {
          agent_id: 'agent_linzhou_001',
          name: '林舟',
          persona: '冷静逻辑派',
          current_real_llm_games: 0,
          target_real_llm_games: 10,
          scheduled_games: 11,
          real_llm_memory_ready: false,
        },
        {
          agent_id: 'agent_xuran_002',
          name: '许燃',
          persona: '进攻带队派',
          current_real_llm_games: 10,
          target_real_llm_games: 10,
          scheduled_games: 10,
          real_llm_memory_ready: true,
        },
      ]}
    />
  );

  expect(screen.getByText('20 Agent 覆盖矩阵')).toBeInTheDocument();
  expect(screen.getByText(/已达标 1\/2/)).toBeInTheDocument();
  expect(screen.getByText('A001')).toBeInTheDocument();
  expect(screen.getByText('林舟')).toBeInTheDocument();
  expect(screen.getByText('计划 11 局')).toBeInTheDocument();
  expect(screen.getByText('差 10 局')).toBeInTheDocument();
  expect(screen.getByText('等待真实 LLM batch')).toBeInTheDocument();
});
