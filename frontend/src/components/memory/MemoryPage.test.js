import { act, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import MemoryPage from './MemoryPage';
import AgentMemoryList from './AgentMemoryList';

const MEMORY_COMMAND = 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10';
const flushAsyncEffects = async () => {
  await Promise.resolve();
  await Promise.resolve();
};

afterEach(() => {
  delete navigator.clipboard;
  jest.restoreAllMocks();
});

const mockMemoryPageApis = () => {
  const fetchSpy = jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        agents: [{
          agent_id: 'agent_linzhou_001',
          memory_count: 0,
          real_llm_game_count: 0,
          target_real_llm_games: 10,
          remaining_real_llm_games: 10,
          real_llm_memory_ready: false,
        }],
        real_llm_memory_target_games: 10,
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        agents: [{
          agent_id: 'agent_linzhou_001',
          name: '林舟',
          persona: '冷静逻辑派',
          enabled: true,
          strategy_tags: ['逻辑'],
        }],
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        required_games: 17,
        min_scheduled_agent_games: 10,
        current_min_real_llm_games: 0,
        total_remaining_agent_games: 200,
        command: MEMORY_COMMAND,
        llm_status: { model_name: 'deepseek-v4-flash' },
        agent_statuses: [{
          agent_id: 'agent_linzhou_001',
          name: '林舟',
          persona: '冷静逻辑派',
          current_real_llm_games: 0,
          target_real_llm_games: 10,
          scheduled_games: 17,
          real_llm_memory_ready: false,
        }],
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ memories: [] }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ usage: [] }),
    });

  fetchSpy.mockImplementation(async () => ({
    ok: true,
    json: async () => ({ memories: [], usage: [], agents: [] }),
  }));
};

const renderMemoryPage = async () => {
  render(<MemoryPage />);
  await act(async () => {
    await flushAsyncEffects();
    await flushAsyncEffects();
  });
};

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

  expect(screen.getAllByText('agent_1').length).toBeGreaterThan(0);
  expect(screen.getByText('总数：3')).toBeInTheDocument();
});

test('MemoryPage 展示真实 LLM memory preflight 计划', async () => {
  mockMemoryPageApis();

  await renderMemoryPage();

  expect(screen.getByText('真实 LLM memory preflight')).toBeInTheDocument();
  expect(await screen.findByText('Real LLM · deepseek-v4-flash')).toBeInTheDocument();
  expect(screen.getByText('17 局')).toBeInTheDocument();
  expect(screen.getAllByText('10/10').length).toBeGreaterThan(0);
  expect(screen.getAllByText('0/10').length).toBeGreaterThan(0);
  expect(screen.getByText('200')).toBeInTheDocument();
  expect(screen.getByText('20 Agent 覆盖矩阵')).toBeInTheDocument();
  expect(screen.getByText('计划 17 局')).toBeInTheDocument();
  expect(screen.getByText(/--target-agent-games 10/)).toBeInTheDocument();
  expect(screen.getByText(/不自动执行/)).toBeInTheDocument();
  expect(await screen.findByText('当前筛选条件下暂无 memory 记录。')).toBeInTheDocument();
  expect(await screen.findByText('暂无 memory usage 记录。运行真实或离线对局后，这里会显示 retrieved / injected_to_prompt 轨迹。')).toBeInTheDocument();
});

test('MemoryPage 复制真实 LLM memory 命令但不执行', async () => {
  mockMemoryPageApis();
  const writeText = jest.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: { writeText },
  });

  await renderMemoryPage();

  expect(await screen.findByText('Real LLM · deepseek-v4-flash')).toBeInTheDocument();
  fireEvent.click(await screen.findByRole('button', { name: '复制命令' }));

  expect(writeText).toHaveBeenCalledWith(MEMORY_COMMAND);
  expect(await screen.findByText(/命令已复制/)).toBeInTheDocument();
  expect(screen.getByText(/只复制文本，不会执行真实 LLM API 调用/)).toBeInTheDocument();
  expect(await screen.findByText('当前筛选条件下暂无 memory 记录。')).toBeInTheDocument();
  expect(await screen.findByText('暂无 memory usage 记录。运行真实或离线对局后，这里会显示 retrieved / injected_to_prompt 轨迹。')).toBeInTheDocument();
});

test('MemoryPage 在剪贴板不可用时提示手动复制', async () => {
  mockMemoryPageApis();

  await renderMemoryPage();

  expect(await screen.findByText('Real LLM · deepseek-v4-flash')).toBeInTheDocument();
  fireEvent.click(await screen.findByRole('button', { name: '复制命令' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('复制失败或被浏览器拦截，请手动选择命令');
  expect(await screen.findByText('当前筛选条件下暂无 memory 记录。')).toBeInTheDocument();
  expect(await screen.findByText('暂无 memory usage 记录。运行真实或离线对局后，这里会显示 retrieved / injected_to_prompt 轨迹。')).toBeInTheDocument();
});
