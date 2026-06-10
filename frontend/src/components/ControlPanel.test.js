import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { ControlPanel } from './ControlPanel';

const baseGameState = {
  phase: 'day',
  subphase: 'day_discussion',
  alive_players: ['player_1', 'player_2', 'player_3'],
  speed: 2,
  is_paused: false,
};

const handlers = {
  onStartGame: jest.fn(),
  onAdvancePhase: jest.fn(),
  onAiAct: jest.fn(),
  onAiSpeak: jest.fn(),
  onAiVote: jest.fn(),
  onAutoPlay: jest.fn(),
  onResetGame: jest.fn(),
  onRestartGame: jest.fn(),
  onSpeedChange: jest.fn(),
};

test('ControlPanel 无游戏时展示成品级指挥台和创建建议', () => {
  render(<ControlPanel {...handlers} gameState={null} isAutoPlaying={false} />);

  expect(screen.getByText('Director Console')).toBeInTheDocument();
  expect(screen.getByText('对局指挥台')).toBeInTheDocument();
  expect(screen.getByText('创建 12 人局')).toBeInTheDocument();
  expect(screen.getByText('Safety Rails')).toBeInTheDocument();
  expect(screen.getByText('真实 LLM 批量 memory 与 git 上传需独立确认。')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: '开始游戏' })).toBeEnabled();
});

test('ControlPanel 白天讨论态推荐自由讨论并展示公开证据护栏', () => {
  render(<ControlPanel {...handlers} gameState={baseGameState} isAutoPlaying={false} />);

  expect(screen.getByText('展开自由讨论')).toBeInTheDocument();
  expect(screen.getByText('Day Ops')).toBeInTheDocument();
  expect(screen.getByText('推动追问、防守和反驳，形成可审计讨论链。')).toBeInTheDocument();
  expect(screen.getByText('发言质量')).toBeInTheDocument();
  expect(screen.getByText('3')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: '自由讨论' })).toBeEnabled();
});

test('ControlPanel 夜晚阶段展示私有信息隔离并启用夜晚行动', () => {
  render(
    <ControlPanel
      {...handlers}
      gameState={{ ...baseGameState, phase: 'night', subphase: 'werewolf_action', speed: 1 }}
      isAutoPlaying={false}
    />
  );

  expect(screen.getByText('执行夜晚行动')).toBeInTheDocument();
  expect(screen.getByText('Night Ops')).toBeInTheDocument();
  expect(screen.getByText('Private')).toBeInTheDocument();
  expect(screen.getByText('身份隔离')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: '夜晚行动' })).toBeEnabled();
  expect(screen.getByRole('button', { name: '全员发言' })).toBeDisabled();
});

test('ControlPanel 运行中禁用推进并展示 Busy 状态', () => {
  render(
    <ControlPanel
      {...handlers}
      gameState={baseGameState}
      isAutoPlaying={false}
      manualRun={{ active: true, label: '执行全员发言' }}
    />
  );

  expect(screen.getByText('Busy')).toBeInTheDocument();
  expect(screen.getAllByText('Running')).toHaveLength(1);
  expect(screen.getAllByText('执行全员发言')).toHaveLength(2);
  expect(screen.getByRole('button', { name: '推进阶段' })).toBeDisabled();
  expect(screen.queryByRole('button', { name: '自动运行' })).not.toBeInTheDocument();
});
