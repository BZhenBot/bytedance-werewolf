import { useState } from 'react';

const winnerLabel = (winner) => {
  if (winner === 'werewolf') return '狼人阵营';
  if (winner === 'good') return '好人阵营';
  return '未分出胜负';
};

const playerLabel = (entry) => {
  if (!entry) return '-';
  return entry.name || entry.player_id || '-';
};

export const GameSummaryPanel = ({ gameState }) => {
  const [copied, setCopied] = useState(false);
  const summary = gameState?.summary;
  const gameOver = !!(gameState?.game_over || gameState?.phase === 'game_over' || gameState?.winner);

  const copyShareText = async () => {
    if (!summary?.share_text) return;
    try {
      await navigator.clipboard.writeText(summary.share_text);
    } catch {
      const textarea = document.createElement('textarea');
      textarea.value = summary.share_text;
      textarea.setAttribute('readonly', '');
      textarea.style.position = 'fixed';
      textarea.style.opacity = '0';
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  };

  if (!summary) {
    return (
      <div data-testid="summary-panel" className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>📜</span> 局后战报
        </h2>
        <div className="mt-5 text-center py-8">
          <div className="text-4xl mb-3">🏁</div>
          <p className="text-sm text-gray-300">
            {gameOver ? '战报正在等待公开状态同步' : '对局结束后生成战报'}
          </p>
          <p className="mt-2 text-xs text-gray-500">
            将展示胜方、MVP、关键转折和可复制复盘文本。
          </p>
        </div>
      </div>
    );
  }

  const cards = [
    ['胜方', winnerLabel(summary.winner), 'text-yellow-200'],
    ['MVP', playerLabel(summary.mvp), 'text-green-200'],
    ['背锅侠', playerLabel(summary.scapegoat), 'text-red-200'],
    ['最佳发言', playerLabel(summary.best_speech), 'text-cyan-200'],
  ];

  return (
    <div data-testid="summary-panel" className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>📜</span> 局后战报
        </h2>
        <button
          type="button"
          onClick={copyShareText}
          className="px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-500 text-xs font-bold text-white"
        >
          {copied ? '已复制' : '复制复盘'}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-2">
        {cards.map(([label, value, colorClass]) => (
          <div key={label} className="rounded-lg border border-gray-700 bg-gray-900/70 p-3">
            <div className="text-xs text-gray-500">{label}</div>
            <div className={`mt-1 text-sm font-bold ${colorClass}`}>{value}</div>
          </div>
        ))}
      </div>

      <div className="mt-4 rounded-lg border border-gray-700 bg-gray-900/60 p-3">
        <h3 className="text-sm font-bold text-gray-200">一句话复盘</h3>
        <p className="mt-2 text-sm leading-relaxed text-gray-300">
          {summary.timeline_summary}
        </p>
      </div>

      {summary.best_speech?.content && (
        <div className="mt-4 rounded-lg border border-cyan-500/20 bg-cyan-500/10 p-3">
          <h3 className="text-sm font-bold text-cyan-100">最佳发言</h3>
          <p className="mt-2 text-sm leading-relaxed text-cyan-50/90">
            {summary.best_speech.content}
          </p>
        </div>
      )}

      <div className="mt-4">
        <h3 className="text-sm font-bold text-gray-200 mb-2">关键转折</h3>
        <div className="space-y-2">
          {(summary.key_turning_points || []).slice(0, 5).map((point, index) => (
            <div key={`${point}-${index}`} className="flex gap-2 rounded-lg bg-gray-900/60 border border-gray-700 p-2">
              <span className="text-xs text-gray-500 mt-0.5">{index + 1}</span>
              <span className="text-sm text-gray-300 leading-relaxed">{point}</span>
            </div>
          ))}
        </div>
      </div>

      {summary.decisive_vote && (
        <div className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/10 p-3">
          <h3 className="text-sm font-bold text-amber-100">神之一票</h3>
          <p className="mt-2 text-sm text-amber-50/90">
            {summary.decisive_vote.voter_name} 投向 {summary.decisive_vote.target_name}
          </p>
        </div>
      )}
    </div>
  );
};

export default GameSummaryPanel;
