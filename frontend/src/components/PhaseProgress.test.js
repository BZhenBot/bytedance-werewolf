import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { getPhaseProgressIndex, PhaseProgress } from './PhaseProgress';

test('PhaseProgress 展示企业级阶段指挥轨和夜晚执行节点', () => {
  render(<PhaseProgress phase="night" subphase="seer_action" />);

  expect(screen.getByText('Phase Command Rail')).toBeInTheDocument();
  expect(screen.getAllByText('预言家行动')).toHaveLength(2);
  expect(screen.getByText('10%')).toBeInTheDocument();
  expect(screen.getByText('1/10')).toBeInTheDocument();
  expect(screen.getByText('Night Ops')).toBeInTheDocument();
  expect(screen.getByText('SEE')).toBeInTheDocument();
  expect(screen.getByText('执行中')).toBeInTheDocument();
  expect(screen.getAllByText('女巫行动')).toHaveLength(2);
});

test('PhaseProgress 在投票阶段展示决策轨和下一节点', () => {
  render(<PhaseProgress phase="vote" />);

  expect(screen.getAllByText('投票阶段')).toHaveLength(2);
  expect(screen.getByText('70%')).toBeInTheDocument();
  expect(screen.getByText('7/10')).toBeInTheDocument();
  expect(screen.getByText('Decision')).toBeInTheDocument();
  expect(screen.getByText('VTE')).toBeInTheDocument();
  expect(screen.getAllByText('猎人开枪')).toHaveLength(2);
});

test('PhaseProgress 在游戏结束时完成所有节点', () => {
  render(<PhaseProgress phase="game_over" />);

  expect(screen.getByText('游戏结束')).toBeInTheDocument();
  expect(screen.getByText('100%')).toBeInTheDocument();
  expect(screen.getByText('10/10')).toBeInTheDocument();
  expect(screen.getByText('复盘与战报')).toBeInTheDocument();
  expect(screen.getByText('游戏结束，可进入 Postgame Report 复盘')).toBeInTheDocument();
});

test('getPhaseProgressIndex 保持阶段索引契约', () => {
  expect(getPhaseProgressIndex('night', 'werewolf_action')).toBe(0);
  expect(getPhaseProgressIndex('night', 'guard_action')).toBe(3);
  expect(getPhaseProgressIndex('day', 'day_discussion')).toBe(6);
  expect(getPhaseProgressIndex('vote')).toBe(7);
  expect(getPhaseProgressIndex('game_over')).toBe(10);
});
