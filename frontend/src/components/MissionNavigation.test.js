import { fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import MissionNavigation from './MissionNavigation';

test('MissionNavigation 展示企业级导航入口与当前页状态', () => {
  render(<MissionNavigation activeTab="memory" onTabChange={jest.fn()} />);

  expect(screen.getByRole('navigation', { name: 'Mission navigation' })).toBeInTheDocument();
  expect(screen.getByText('Live Ops')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /Live · 开局 \/ 观战 \/ 人机协同/ })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /History/ })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /Memory · 跨局策略与覆盖缺口/ })).toHaveAttribute('aria-current', 'page');
  expect(screen.getByRole('button', { name: /Reports · 真实 LLM 证据与门禁/ })).toBeInTheDocument();
  expect(screen.getByText('跨局策略与覆盖缺口')).toBeInTheDocument();
  expect(screen.getByText('真实 LLM 证据与门禁')).toBeInTheDocument();
  expect(screen.getByText(/Current Section/)).toBeInTheDocument();
});

test('MissionNavigation 点击入口时请求切换 tab', () => {
  const onTabChange = jest.fn();
  render(<MissionNavigation activeTab="live" onTabChange={onTabChange} />);

  fireEvent.click(screen.getByRole('button', { name: /Reports · 真实 LLM 证据与门禁/ }));

  expect(onTabChange).toHaveBeenCalledWith('reports');
});
