import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import HistoryPage from './HistoryPage';
import { apiFetch } from '../../api';

jest.mock('../../api', () => {
  const API_BASE = 'http://localhost:8000';
  return {
    apiFetch: jest.fn(),
    ENDPOINTS: {
      historyGames: (params = '') => `${API_BASE}/api/history/games${params ? `?${params}` : ''}`,
      historyEvents: (gameId, params = '') => `${API_BASE}/api/history/games/${gameId}/events${params ? `?${params}` : ''}`,
      historyDecisions: (gameId, params = '') => `${API_BASE}/api/history/games/${gameId}/decisions${params ? `?${params}` : ''}`,
    },
  };
});

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockImplementation(async (url) => {
    if (url.includes('/api/history/games?')) {
      return {
        games: [{
          game_id: 'real_history_game_001',
          status: 'finished',
          winner: 'werewolf',
          ended_at: '2026-06-04T00:00:00Z',
          event_count: 12,
          config: {
            use_real_llm: true,
            model_name: 'deepseek-v4-flash',
            max_days: 10,
            max_workers: 1,
            agent_ids: ['agent_alpha_001'],
          },
        }],
      };
    }
    if (url.includes('/events?')) {
      return { events: [] };
    }
    if (url.includes('/decisions?')) {
      return { decisions: [] };
    }
    return {};
  });
});

test('HistoryPage 按当前 visibility 请求决策链', async () => {
  render(<HistoryPage />);

  expect(screen.getByText(/默认 History 只拉取 `public` 事件/)).toBeInTheDocument();
  expect(screen.getByText('public 视角')).toBeInTheDocument();

  await waitFor(() => {
    expect(apiFetch.mock.calls.some(([url]) => (
      url.includes('/decisions?') && url.includes('visibility=public')
    ))).toBe(true);
  });

  fireEvent.change(screen.getByDisplayValue('public'), { target: { value: 'debug' } });

  await waitFor(() => {
    expect(apiFetch.mock.calls.some(([url]) => (
      url.includes('/decisions?') && url.includes('visibility=debug')
    ))).toBe(true);
  });

  expect(screen.getByText('debug 视角')).toBeInTheDocument();
});
