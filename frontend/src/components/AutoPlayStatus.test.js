import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import AutoPlayStatus, { RunStatusBanner } from './AutoPlayStatus';

test('AutoPlayStatus 展示企业级自动运行状态', () => {
  render(
    <AutoPlayStatus
      isAutoPlaying
      currentStep={{ action: 'speak', playerId: 'player_7' }}
      llmCalls={4}
      phase="discussion"
    />
  );

  expect(screen.getByText('自动运行中')).toBeInTheDocument();
  expect(screen.getByText('SPK · P7 · 发言中')).toBeInTheDocument();
  expect(screen.getByText(/自由讨论/)).toBeInTheDocument();
  expect(screen.getByText(/LLM 调用 4 次/)).toBeInTheDocument();
  expect(screen.getByLabelText('运行中')).toBeInTheDocument();
});

test('AutoPlayStatus 未自动运行时不渲染', () => {
  const { container } = render(<AutoPlayStatus isAutoPlaying={false} />);

  expect(container).toBeEmptyDOMElement();
});

test('RunStatusBanner 展示手动真实 LLM 运行进度', () => {
  render(
    <RunStatusBanner
      run={{
        active: true,
        type: 'vote',
        label: '执行全员投票',
        playerId: 'player_3',
        completed: 2,
        total: 12,
      }}
    />
  );

  expect(screen.getByText('执行全员投票')).toBeInTheDocument();
  expect(screen.getByText('VTE · P3 · 投票中 · 2/12')).toBeInTheDocument();
  expect(screen.getByText('真实 LLM 响应可能需要几十秒，请保持页面开启')).toBeInTheDocument();
});

test('RunStatusBanner 展示失败态和人工复核提示', () => {
  render(<RunStatusBanner run={{ error: 'LLM timeout' }} />);

  expect(screen.getByText('操作失败')).toBeInTheDocument();
  expect(screen.getByText('LLM timeout')).toBeInTheDocument();
  expect(screen.getByText('需要人工复核')).toBeInTheDocument();
});
