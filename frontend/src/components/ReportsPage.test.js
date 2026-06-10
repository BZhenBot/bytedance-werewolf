import { fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import ReportsPage from './ReportsPage';

afterEach(() => {
  jest.restoreAllMocks();
});

test('ReportsPage 默认展示真实 LLM 报告和模型状态', async () => {
  jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        reports: [{
          report_id: 'batch_real_001',
          use_real_llm: true,
          model_name: 'deepseek-v4-flash',
          game_count: 3,
          success_count: 3,
          max_days: 10,
          max_workers: 1,
          demo_standard: true,
          win_metrics: { avg_days: 2.3 },
          agent_quality: { fallback_rate: 0.01 },
          event_metrics: { discussion_count: 6 },
          cost_metrics: { total_tokens: 12345, llm_call_count: 12, estimated_cost: 0.08, avg_llm_latency: 1200 },
          fallback_count: 1,
          invalid_action_count: 0,
          memory_usage_count: 5,
          target_agent_games: 10,
          min_scheduled_agent_games: 10,
          agent_memory_target_met_by_schedule: true,
          real_llm_runtime: {
            use_real_llm: true,
            api_key_configured: true,
            ready_for_real_llm: true,
            model_name: 'deepseek-v4-flash',
            base_url: 'https://api.deepseek.com',
            fail_fast_enforced: true,
          },
          info_leak_check_passed: true,
          has_leaderboard: true,
          has_markdown: true,
          top_agents: [{ agent_id: 'agent_linzhou_001', games_played: 3, win_rate: 0.67 }],
          generated_at: '2026-06-02T17:20:09',
        }],
        real_count: 1,
        real_demo_count: 1,
        offline_count: 2,
        llm_status: { configured: true, model_name: 'deepseek-v4-flash' },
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
            score: 100,
            minimum_score: 95,
            passed: true,
            failed_count: 0,
            failed_checks: [],
            summary: '通过',
            headline: 'acceptance 100.00/95.00 · 0 阻塞',
          },
        },
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        games: [{
          game_id: 'game_real_001',
          status: 'finished',
          winner: 'villagers',
          current_day: 3,
          current_phase: 'game_over',
          ended_at: '2026-06-02T17:20:09',
          event_count: 42,
          config: { use_real_llm: true, model_name: 'deepseek-v4-flash', max_days: 10 },
        }],
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        agent_pool: 'preset_20',
        agent_roster_size: 20,
        target_agent_games: 10,
        required_games: 17,
        min_scheduled_agent_games: 10,
        max_scheduled_agent_games: 11,
        agent_memory_target_met_by_schedule: true,
        current_min_real_llm_games: 3,
        current_max_real_llm_games: 7,
        ready_agent_count: 0,
        pending_agent_count: 20,
        total_remaining_agent_games: 120,
        command: 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10',
      }),
    });

  render(<ReportsPage />);

  expect(await screen.findByRole('heading', { name: 'batch_real_001' })).toBeInTheDocument();
  expect(screen.getAllByText('Real LLM · deepseek-v4-flash').length).toBeGreaterThan(0);
  expect(screen.getByText('标准 Demo 1')).toBeInTheDocument();
  expect(screen.getByText('agent_linzhou_001')).toBeInTheDocument();
  expect(screen.getByText('Agent 记忆覆盖：10 / 10')).toBeInTheDocument();
  expect(screen.getAllByText('Acceptance 已通过').length).toBeGreaterThan(0);
  expect(screen.getByText('Memory Truth Audit')).toBeInTheDocument();
  expect(screen.getByText('真实 LLM Memory 覆盖审计')).toBeInTheDocument();
  expect(screen.getByText('Real LLM Runtime Attestation')).toBeInTheDocument();
  expect(screen.getByText('Runtime 证明通过')).toBeInTheDocument();
  expect(screen.getByText('预检通过')).toBeInTheDocument();
  expect(screen.getByText('可读')).toBeInTheDocument();
  expect(screen.getByText('已启用')).toBeInTheDocument();
  expect(screen.getByText('https://api.deepseek.com')).toBeInTheDocument();
  expect(screen.getByText('调度覆盖达标，等待来源审计')).toBeInTheDocument();
  expect(screen.getByText('10 / 10')).toBeInTheDocument();
  expect(screen.getByText('待审计')).toBeInTheDocument();
  expect(screen.getByText('3 / 10')).toBeInTheDocument();
  expect(screen.getByText('0 ready / 20 agents')).toBeInTheDocument();
  expect(screen.getByText(/target-agent-games 10/)).toBeInTheDocument();
  expect(screen.getByText('CI 门禁')).toBeInTheDocument();
  expect(screen.getByText('Acceptance 验收')).toBeInTheDocument();
  expect(screen.getByText('通过 · 100.00/95.00')).toBeInTheDocument();
  expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('real_llm_only=true'), {});
  expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('demo_standard_only=true'), {});
});

test('ReportsPage 默认隐藏非标准真实 LLM 历史报告', async () => {
  jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        reports: [{
          report_id: 'batch_old_real',
          use_real_llm: true,
          model_name: 'deepseek-v4-flash',
          game_count: 1,
          success_count: 1,
          max_days: 0,
          max_workers: 0,
          demo_standard: false,
          cost_metrics: { total_tokens: 80302, estimated_cost: 0, avg_llm_latency: 0 },
        }],
        real_count: 1,
        real_demo_count: 0,
        offline_count: 2,
        llm_status: { configured: true, model_name: 'deepseek-v4-flash' },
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
          started_at: '2026-06-02T17:20:09',
          config: { use_real_llm: true, model_name: 'deepseek-v4-flash', max_days: 10 },
        }],
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        agent_pool: 'preset_20',
        agent_roster_size: 20,
        target_agent_games: 10,
        required_games: 17,
        min_scheduled_agent_games: 10,
        max_scheduled_agent_games: 11,
        agent_memory_target_met_by_schedule: true,
        current_min_real_llm_games: 0,
        current_max_real_llm_games: 1,
        ready_agent_count: 0,
        pending_agent_count: 20,
        total_remaining_agent_games: 199,
        command: 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10',
      }),
    });

  render(<ReportsPage />);

  expect(await screen.findByText(/尚未找到符合 max_days=10/)).toBeInTheDocument();
  expect(screen.getAllByText(/存在真实 LLM 对局，但尚未形成标准报告/).length).toBeGreaterThan(0);
  expect(screen.getByText('real_pending_001')).toBeInTheDocument();
  expect(screen.getByText('Memory Truth Audit')).toBeInTheDocument();
  expect(screen.getByText('计划覆盖达标，真实 memory 待补齐')).toBeInTheDocument();
  expect(screen.getByText(/target-agent-games 10/)).toBeInTheDocument();
  expect(screen.queryByText('batch_old_real')).not.toBeInTheDocument();
});

test('ReportsPage 支持显式切换基准报告', async () => {
  jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        reports: [
          {
            report_id: 'batch_real_baseline',
            use_real_llm: true,
            model_name: 'deepseek-v4-flash',
            game_count: 3,
            success_count: 3,
            max_days: 10,
            max_workers: 1,
            demo_standard: true,
            win_metrics: { avg_days: 2.0 },
            agent_quality: { fallback_rate: 0.01 },
            event_metrics: { discussion_count: 8 },
            cost_metrics: { total_tokens: 120000, llm_call_count: 40, estimated_cost: 0.4, avg_llm_latency: 1100 },
            top_agents: [{ agent_id: 'agent_baseline', games_played: 3, win_rate: 0.5 }],
            generated_at: '2026-06-03T10:00:00',
          },
          {
            report_id: 'batch_real_new',
            use_real_llm: true,
            model_name: 'deepseek-v4-flash',
            game_count: 17,
            success_count: 17,
            max_days: 10,
            max_workers: 1,
            demo_standard: true,
            win_metrics: { avg_days: 1.0 },
            agent_quality: { fallback_rate: 0.02 },
            event_metrics: { discussion_count: 20 },
            cost_metrics: { total_tokens: 300000, llm_call_count: 100, estimated_cost: 1.2, avg_llm_latency: 900 },
            top_agents: [{ agent_id: 'agent_new', games_played: 17, win_rate: 0.7 }],
            generated_at: '2026-06-04T10:00:00',
          },
        ],
        real_count: 2,
        real_demo_count: 2,
        offline_count: 0,
        llm_status: { configured: true, model_name: 'deepseek-v4-flash' },
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ games: [] }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        agent_roster_size: 20,
        target_agent_games: 10,
        required_games: 17,
        min_scheduled_agent_games: 10,
        agent_memory_target_met_by_schedule: true,
        current_min_real_llm_games: 10,
        current_max_real_llm_games: 11,
        ready_agent_count: 20,
        pending_agent_count: 0,
        total_remaining_agent_games: 0,
        command: 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10',
      }),
    });

  render(<ReportsPage />);

  expect(await screen.findByRole('heading', { name: 'batch_real_new' })).toBeInTheDocument();
  expect(screen.getByText('agent_new')).toBeInTheDocument();
  expect(screen.getByText('默认基准')).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText('选择基准报告'), {
    target: { value: 'batch_real_baseline' },
  });

  expect(await screen.findByRole('heading', { name: 'batch_real_baseline' })).toBeInTheDocument();
  expect(screen.getByText('agent_baseline')).toBeInTheDocument();
});

test('ReportsPage 查看离线报告时不会标记为标准 Demo 证据', async () => {
  jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        reports: [],
        real_count: 0,
        real_demo_count: 0,
        offline_count: 1,
        llm_status: { configured: true, model_name: 'deepseek-v4-flash' },
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ games: [] }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        agent_roster_size: 20,
        target_agent_games: 10,
        required_games: 17,
        min_scheduled_agent_games: 10,
        agent_memory_target_met_by_schedule: true,
        current_min_real_llm_games: 0,
        current_max_real_llm_games: 0,
        ready_agent_count: 0,
        pending_agent_count: 20,
        total_remaining_agent_games: 200,
        command: 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10',
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        reports: [{
          report_id: 'offline_batch_001',
          use_real_llm: false,
          model_name: 'FakeLLM',
          game_count: 2,
          success_count: 2,
          max_days: 1,
          max_workers: 1,
          demo_standard: false,
          cost_metrics: { total_tokens: 0, estimated_cost: 0, avg_llm_latency: 0 },
        }],
        real_count: 0,
        real_demo_count: 0,
        offline_count: 1,
        llm_status: { configured: true, model_name: 'deepseek-v4-flash' },
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ games: [] }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        agent_roster_size: 20,
        target_agent_games: 10,
        required_games: 17,
        min_scheduled_agent_games: 10,
        agent_memory_target_met_by_schedule: true,
        current_min_real_llm_games: 0,
        current_max_real_llm_games: 0,
        ready_agent_count: 0,
        pending_agent_count: 20,
        total_remaining_agent_games: 200,
        command: 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10',
      }),
    });

  render(<ReportsPage />);

  await screen.findByText(/尚未找到符合 max_days=10/);
  fireEvent.click(screen.getByRole('checkbox', { name: '显示离线/FakeLLM 报告' }));

  expect(await screen.findByRole('heading', { name: 'offline_batch_001' })).toBeInTheDocument();
  expect(screen.getAllByText('正在查看离线/历史报告').length).toBeGreaterThan(0);
  expect(screen.queryByText('标准 Demo 证据已就绪')).not.toBeInTheDocument();
});

test('ReportsPage 展示基准报告的 private_info_leak 样本', async () => {
  jest.spyOn(global, 'fetch')
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        reports: [{
          report_id: 'batch_real_leaky',
          use_real_llm: true,
          model_name: 'deepseek-v4-flash',
          game_count: 17,
          success_count: 17,
          max_days: 10,
          max_workers: 1,
          demo_standard: true,
          info_leak_check_passed: false,
          governance_metrics: {
            private_info_leak_count: 1,
            private_info_leak_examples: [{
              game_id: 'game_leak_001',
              player_id: 'player_6',
              role: 'werewolf',
              day: 2,
              phase: 'speech',
              detail: '公开夜刀意图',
              evidence: '我建议今晚刀player_6，因为他的发言太谨慎。',
            }],
          },
          cost_metrics: { total_tokens: 300000, llm_call_count: 100, estimated_cost: 1.2, avg_llm_latency: 900 },
          agent_quality: { fallback_rate: 0.01 },
          event_metrics: { discussion_count: 20 },
          generated_at: '2026-06-04T10:00:00',
        }],
        real_count: 1,
        real_demo_count: 1,
        offline_count: 0,
        llm_status: { configured: true, model_name: 'deepseek-v4-flash' },
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ games: [] }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        configured: true,
        agent_roster_size: 20,
        target_agent_games: 10,
        required_games: 17,
        min_scheduled_agent_games: 10,
        agent_memory_target_met_by_schedule: true,
        current_min_real_llm_games: 10,
        current_max_real_llm_games: 11,
        ready_agent_count: 20,
        pending_agent_count: 0,
        total_remaining_agent_games: 0,
        command: 'cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10',
      }),
    });

  render(<ReportsPage />);

  expect(await screen.findByRole('heading', { name: 'batch_real_leaky' })).toBeInTheDocument();
  expect(screen.getByText('Private Info Leak Evidence')).toBeInTheDocument();
  expect(screen.getByText('game_leak_001')).toBeInTheDocument();
  expect(screen.getByText('player_6 · werewolf')).toBeInTheDocument();
  expect(screen.getByText('公开夜刀意图')).toBeInTheDocument();
  expect(screen.getByText('我建议今晚刀player_6，因为他的发言太谨慎。')).toBeInTheDocument();
  expect(screen.getByText('信息隔离：需复核 (1)')).toBeInTheDocument();
  expect(screen.getByText('private_info_leak_count=1')).toBeInTheDocument();
});
