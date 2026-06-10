import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import GameSummaryPanel from './GameSummaryPanel';

test('GameSummaryPanel 无摘要时展示等待战报空态', () => {
  render(<GameSummaryPanel gameState={{ phase: 'game_over', game_over: true }} />);

  expect(screen.getByText('Postgame Report')).toBeInTheDocument();
  expect(screen.getByText('战报正在等待公开状态同步')).toBeInTheDocument();
  expect(screen.getByText(/胜方、MVP、关键转折/)).toBeInTheDocument();
});

test('GameSummaryPanel 展示成品级局后战报结构', () => {
  render(
    <GameSummaryPanel
      gameState={{
        summary: {
          winner: 'good',
          mvp: { name: 'P5 预言家' },
          scapegoat: { player_id: 'player_1' },
          best_speech: { name: 'P7 猎人', content: '我会带走最可疑的位置。' },
          timeline_summary: '好人阵营依靠查验与猎人开枪建立优势。',
          key_turning_points: ['P5 首日给出查杀', 'P7 出局后带走狼人'],
          decisive_vote: { voter_name: 'P11', target_name: 'P1' },
          share_text: '好人阵营获胜。',
        },
      }}
    />
  );

  expect(screen.getByText('好人阵营获胜')).toBeInTheDocument();
  expect(screen.getByText('Executive Recap')).toBeInTheDocument();
  expect(screen.getByText('好人阵营依靠查验与猎人开枪建立优势。')).toBeInTheDocument();
  expect(screen.getByText('Best Speech')).toBeInTheDocument();
  expect(screen.getByText('P7 出局后带走狼人')).toBeInTheDocument();
  expect(screen.getByText('2 nodes')).toBeInTheDocument();
  expect(screen.getByText('Decisive Vote')).toBeInTheDocument();
  expect(screen.getByText('P11 投向 P1')).toBeInTheDocument();
});

test('GameSummaryPanel 可复制复盘文本', async () => {
  const writeText = jest.fn().mockResolvedValue(undefined);
  Object.assign(navigator, { clipboard: { writeText } });

  render(
    <GameSummaryPanel
      gameState={{
        summary: {
          winner: 'werewolf',
          timeline_summary: '狼人阵营通过深水伪装获胜。',
          share_text: '狼人阵营获胜。',
        },
      }}
    />
  );

  fireEvent.click(screen.getByRole('button', { name: '复制复盘' }));

  await waitFor(() => expect(writeText).toHaveBeenCalledWith('狼人阵营获胜。'));
  expect(await screen.findByRole('button', { name: '已复制' })).toBeInTheDocument();
});
