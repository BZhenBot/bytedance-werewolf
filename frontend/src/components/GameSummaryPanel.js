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

const winnerTone = (winner) => {
  if (winner === 'werewolf') return 'border-red-400/25 bg-red-500/10 text-red-100';
  if (winner === 'good') return 'border-cyan-400/25 bg-cyan-500/10 text-cyan-100';
  return 'border-gray-500/25 bg-gray-700/35 text-gray-100';
};

const BriefCard = ({ label, value, tone }) => (
  <div className="arena-sheen rounded-2xl border border-white/10 bg-gray-950/55 p-3">
    <div className="text-xs uppercase tracking-[0.16em] text-gray-500">{label}</div>
    <div className={`mt-2 text-sm font-black ${tone}`}>{value}</div>
  </div>
);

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
      <div data-testid="summary-panel" className="arena-glass rounded-3xl p-4">
        <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Postgame Report</div>
        <h2 className="arena-title mt-1 text-lg font-black text-white">局后战报</h2>
        <div className="mt-5 rounded-2xl border border-dashed border-white/10 bg-gray-950/35 py-8 text-center">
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
  const turningPoints = (summary.key_turning_points || []).slice(0, 5);

  return (
    <div data-testid="summary-panel" className="arena-glass rounded-3xl p-4">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Postgame Report</div>
          <h2 className="arena-title mt-1 text-lg font-black text-white">局后战报</h2>
          <p className="mt-1 text-xs text-gray-400">复盘胜方、关键人物、转折节点和可分享文本。</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${winnerTone(summary.winner)}`}>
            {winnerLabel(summary.winner)}获胜
          </span>
          <button
            type="button"
            onClick={copyShareText}
            disabled={!summary.share_text}
            className="rounded-xl border border-white/10 bg-white/[0.06] px-3 py-1.5 text-xs font-semibold text-gray-200 transition hover:bg-white/[0.11] disabled:cursor-not-allowed disabled:opacity-40"
          >
            {copied ? '已复制' : '复制复盘'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        {cards.map(([label, value, colorClass]) => (
          <BriefCard key={label} label={label} value={value} tone={colorClass} />
        ))}
      </div>

      <div className="mt-4 rounded-2xl border border-cyan-400/20 bg-cyan-500/10 p-3">
        <div className="text-xs font-semibold uppercase tracking-[0.18em] text-cyan-200">Executive Recap</div>
        <h3 className="mt-1 text-sm font-black text-white">一句话复盘</h3>
        <p className="mt-2 text-sm leading-relaxed text-gray-300">
          {summary.timeline_summary || '暂无复盘摘要。'}
        </p>
      </div>

      {summary.best_speech?.content && (
        <div className="mt-4 rounded-2xl border border-emerald-400/20 bg-emerald-500/10 p-3">
          <div className="text-xs font-semibold uppercase tracking-[0.18em] text-emerald-200">Best Speech</div>
          <h3 className="mt-1 text-sm font-black text-emerald-100">最佳发言</h3>
          <p className="mt-2 text-sm leading-relaxed text-cyan-50/90">
            {summary.best_speech.content}
          </p>
        </div>
      )}

      <div className="mt-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h3 className="text-sm font-black text-gray-200">关键转折</h3>
          <span className="rounded-full border border-white/10 bg-white/[0.06] px-2 py-0.5 text-xs text-gray-400">{turningPoints.length} nodes</span>
        </div>
        <div className="space-y-2">
          {turningPoints.map((point, index) => (
            <div key={`${point}-${index}`} className="flex gap-3 rounded-2xl border border-white/10 bg-gray-950/45 p-3">
              <span className="flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full border border-amber-400/25 bg-amber-500/10 text-xs font-black text-amber-200">{index + 1}</span>
              <span className="text-sm leading-relaxed text-gray-300">{point}</span>
            </div>
          ))}
          {turningPoints.length === 0 && (
            <div className="rounded-2xl border border-dashed border-white/10 bg-gray-950/35 p-3 text-sm text-gray-500">
              暂无关键转折记录。
            </div>
          )}
        </div>
      </div>

      {summary.decisive_vote && (
        <div className="mt-4 rounded-2xl border border-amber-500/20 bg-amber-500/10 p-3">
          <div className="text-xs font-semibold uppercase tracking-[0.18em] text-amber-200">Decisive Vote</div>
          <h3 className="mt-1 text-sm font-black text-amber-100">神之一票</h3>
          <p className="mt-2 text-sm text-amber-50/90">
            {summary.decisive_vote.voter_name} 投向 {summary.decisive_vote.target_name}
          </p>
        </div>
      )}
    </div>
  );
};

export default GameSummaryPanel;
