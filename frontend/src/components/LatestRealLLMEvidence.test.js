import { render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import LatestRealLLMEvidence, { REAL_LLM_DEMO_COMMAND } from './LatestRealLLMEvidence';

afterEach(() => {
  jest.restoreAllMocks();
});

test('LatestRealLLMEvidence 默认加载最近真实 LLM 完成局', async () => {
  jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        games: [{
          game_id: 'game_real_001',
          status: 'completed',
          winner: 'villagers',
          current_day: 3,
          event_count: 42,
          ended_at: '2026-05-26T15:00:00',
          config: { use_real_llm: true, model_name: 'deepseek-v4-flash' },
        }],
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        events: [{
          event_id: 1,
          event_type: 'speech',
          data: { player_id: 'player_1', content: '我认为今天应该先归票。' },
        }],
      }),
    });

  render(<LatestRealLLMEvidence onOpenHistory={jest.fn()} />);

  expect(await screen.findByText('game_real_001')).toBeInTheDocument();
  expect(screen.getByText('deepseek-v4-flash')).toBeInTheDocument();
  expect(screen.getByText(/player_1：我认为今天应该先归票/)).toBeInTheDocument();
  await waitFor(() => expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('real_llm_only=true'), {}));
  expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('include_test_data=false'), {});
});

test('LatestRealLLMEvidence 无真实完成局时展示固定 Demo 命令', async () => {
  jest.spyOn(global, 'fetch').mockResolvedValue({
    ok: true,
    json: async () => ({ games: [] }),
  });

  render(<LatestRealLLMEvidence onOpenHistory={jest.fn()} />);

  expect(await screen.findByTestId('real-llm-demo-entry')).toBeInTheDocument();
  expect(screen.getByText(REAL_LLM_DEMO_COMMAND)).toBeInTheDocument();
  expect(REAL_LLM_DEMO_COMMAND).toContain('--max-days 10');
});

test('LatestRealLLMEvidence 检测到未归档真实局时展示等待状态', async () => {
  jest.spyOn(global, 'fetch').mockResolvedValue({
    ok: true,
    json: async () => ({
      games: [{
        game_id: 'real_pending_001',
        status: 'finished',
        winner: null,
        current_day: 1,
        current_phase: 'night',
        event_count: 0,
        started_at: '2026-06-02T17:20:09',
        ended_at: null,
        config: { use_real_llm: true, model_name: 'deepseek-v4-flash', max_days: 10 },
      }],
    }),
  });

  render(<LatestRealLLMEvidence onOpenHistory={jest.fn()} />);

  expect(await screen.findByTestId('real-llm-pending-entry')).toBeInTheDocument();
  expect(screen.getByText('real_pending_001')).toBeInTheDocument();
  expect(screen.getByText(/尚未形成可展示完成局/)).toBeInTheDocument();
});
