import { fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import LLMStatsPanel from './LLMStatsPanel';

const llmStats = {
  model_used: 'deepseek-v4-flash',
  llm_call_count: 24,
  total_tokens: 38640,
  total_prompt_tokens: 29120,
  total_completion_tokens: 9520,
  average_latency_ms: 1640,
  estimated_cost: 0.4286,
  fallback_count: 0,
  representative_speeches: [
    { message: 'P5 以查验结果建立公共事实锚点。' },
    { message: 'P1 反打预言家身份但缺少可验证信息。' },
  ],
  key_vote_explanations: [
    { reason: 'P7 合并查杀与反应时间形成决定性归票。' },
  ],
};

test('LLMStatsPanel 在非 debug 模式不展示', () => {
  const { container } = render(<LLMStatsPanel llmStats={llmStats} viewMode="public" />);

  expect(container).toBeEmptyDOMElement();
});

test('LLMStatsPanel 展示企业级 LLM 运维入口和审计状态', () => {
  render(<LLMStatsPanel llmStats={llmStats} viewMode="debug" />);

  expect(screen.getByText('LLM Ops Console')).toBeInTheDocument();
  expect(screen.getByText('24 次调用')).toBeInTheDocument();
  expect(screen.getByText('证据充分')).toBeInTheDocument();
  expect(screen.getByText(/成本、延迟、证据样本与 fallback/)).toBeInTheDocument();
});

test('LLMStatsPanel 展开后展示成本延迟 token mix 和证据样本', () => {
  render(<LLMStatsPanel llmStats={llmStats} viewMode="debug" />);

  fireEvent.click(screen.getByRole('button', { name: /LLM Ops Console/ }));

  expect(screen.getByText('deepseek-v4-flash')).toBeInTheDocument();
  expect(screen.getByText('38,640')).toBeInTheDocument();
  expect(screen.getByText('1,640 ms')).toBeInTheDocument();
  expect(screen.getByText('¥0.4286')).toBeInTheDocument();
  expect(screen.getByText('Token Mix')).toBeInTheDocument();
  expect(screen.getByText('29,120')).toBeInTheDocument();
  expect(screen.getByText('9,520')).toBeInTheDocument();
  expect(screen.getByText('Representative Speeches')).toBeInTheDocument();
  expect(screen.getByText('P5 以查验结果建立公共事实锚点。')).toBeInTheDocument();
  expect(screen.getByText('Key Vote Explanations')).toBeInTheDocument();
  expect(screen.getByText('P7 合并查杀与反应时间形成决定性归票。')).toBeInTheDocument();
});

test('LLMStatsPanel 有 fallback 时提示人工复核', () => {
  render(<LLMStatsPanel llmStats={{ ...llmStats, fallback_count: 2 }} viewMode="debug" />);

  expect(screen.getByText('需复核')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /LLM Ops Console/ }));
  expect(screen.getByText('2 次 fallback 需要追踪原因')).toBeInTheDocument();
});
