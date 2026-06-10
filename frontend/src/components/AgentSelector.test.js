import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom';
import AgentSelector from './AgentSelector';

const agents = [
  {
    agent_id: 'agent_linzhou_001',
    name: '林舟',
    persona: '冷静分析位',
    description: '重视票型和逻辑。',
    strategy_tags: ['analysis'],
  },
  {
    agent_id: 'agent_xuran_002',
    name: '许燃',
    persona: '强势推进位',
    description: '擅长追问。',
    strategy_tags: ['pressure'],
  },
];

beforeEach(() => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ agents }),
  });
});

afterEach(() => {
  jest.restoreAllMocks();
});

test('开局选择 Agent 后回传 agent_ids', async () => {
  const onStart = jest.fn();
  render(<AgentSelector playerCount={2} onStart={onStart} />);

  await waitFor(() => expect(screen.getAllByText('林舟').length).toBeGreaterThan(0));
  await userEvent.click(screen.getByText('开始游戏'));

  expect(onStart).toHaveBeenCalledWith(2, ['agent_linzhou_001', 'agent_xuran_002'], { humanPlayerIds: [] });
});
