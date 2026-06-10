import { render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import ExcellenceScorecard from './ExcellenceScorecard';

afterEach(() => {
  jest.restoreAllMocks();
});

test('ExcellenceScorecard 展示企业级 8 维验收状态和 memory 覆盖命令', async () => {
  jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        model_name: 'deepseek-v4-flash',
        llm_call_count: 0,
        total_tokens: 0,
        average_latency_ms: 0,
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        reports: [],
        real_demo_count: 0,
        excellence_status: {
          ci: {
            score: 100,
            minimum_score: 90,
            passed: true,
            failed_count: 0,
            failed_checks: [],
            summary: '通过',
          },
          acceptance: {
            score: 88,
            minimum_score: 95,
            passed: false,
            failed_count: 2,
            failed_checks: [
              { check_id: 'real_llm_demo_artifact', detail: 'latest real report runtime attestation missing' },
              { check_id: 'real_llm_memory_artifact', detail: 'info_leak_check_passed!=true (3 leaks)' },
            ],
            summary: '未通过',
          },
        },
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        games: [{
          game_id: 'real_pending_001',
          status: 'finished',
          winner: null,
          current_day: 1,
          current_phase: 'night',
          ended_at: null,
          event_count: 0,
          config: { use_real_llm: true, model_name: 'deepseek-v4-flash' },
        }],
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        agent_roster_size: 20,
        target_agent_games: 10,
        required_games: 17,
        max_days: 10,
        max_workers: 1,
        ready_agent_count: 0,
        safety_confirmation_required: true,
        no_auto_execute: true,
        agent_memory_target_met_by_schedule: true,
      }),
    });

  render(<ExcellenceScorecard onOpenReports={jest.fn()} />);

  expect(await screen.findByText('8 维卓越验收看板')).toBeInTheDocument();
  expect(screen.getByText(/Real LLM · deepseek-v4-flash/)).toBeInTheDocument();
  expect(screen.getByText('业务价值')).toBeInTheDocument();
  expect(screen.getByText('安全合规')).toBeInTheDocument();
  expect(screen.getByText('持续演进')).toBeInTheDocument();
  expect(screen.getByText('0 个完成证据局')).toBeInTheDocument();
  expect(screen.getByText('17 局计划')).toBeInTheDocument();
  expect(screen.getByText('0/20 Agent')).toBeInTheDocument();
  expect(screen.getByText('等待真实 memory 覆盖')).toBeInTheDocument();
  expect(screen.getByText(/--target-agent-games 10/)).toBeInTheDocument();
  expect(screen.getByText('CI 门禁')).toBeInTheDocument();
  expect(screen.getByText('Acceptance 验收')).toBeInTheDocument();
  expect(screen.getByText('2 项阻塞')).toBeInTheDocument();
  expect(screen.getAllByText(/real_llm_demo_artifact/).length).toBeGreaterThan(0);

  await waitFor(() => expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('/api/llm/status'), {}));
  expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('demo_standard_only=true'), {});
  expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('/api/memory/real-llm-preflight'), {});
});
