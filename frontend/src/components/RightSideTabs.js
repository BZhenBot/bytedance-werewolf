import { useState } from 'react';
import { ControlPanel } from './ControlPanel';
import { AgentReasoningPanel } from './AgentReasoningPanel';
import { VoteStatsPanel } from './VoteStatsPanel';
import { DebugLogPanel } from './DebugLogPanel';
import PredictionPanel from './PredictionPanel';
import GameSummaryPanel from './GameSummaryPanel';

const tabMeta = {
  control: { label: '操作', desc: '推进对局与阶段动作' },
  prediction: { label: '预测', desc: '观众侧结果预测' },
  summary: { label: '战报', desc: '局后复盘摘要' },
  reasoning: { label: '推理', desc: '上帝视角 Agent 摘要' },
  voting: { label: '投票', desc: '票型与领先目标' },
  debug: { label: '调试', desc: '系统事件与原始状态' },
};

export const RightSideTabs = ({ 
  gameState, 
  isAutoPlaying,
  viewMode,
  debugMode,
  events,
  onStartGame, 
  onAdvancePhase, 
  onAiAct, 
  onAiSpeak, 
  onAiVote,
  onAiActAll,
  onAiSpeakAll,
  onAiVoteAll,
  onAbstainAll,
  onAutoPlay,
  onResetGame,
  onRestartGame,
  onSpeedChange,
  manualRun
}) => {
  const [activeTab, setActiveTab] = useState('control');
  const canShowSummary = !!(gameState?.game_over || gameState?.summary);

  const tabs = [
    { id: 'control', label: '操作' },
    { id: 'prediction', label: '预测' },
    { id: 'reasoning', label: '推理' },
    { id: 'voting', label: '投票' }
  ];

  if (canShowSummary) {
    tabs.splice(2, 0, { id: 'summary', label: '战报' });
  }

  if (debugMode) {
    tabs.push({ id: 'debug', label: '调试' });
  }

  const activeMeta = tabMeta[activeTab] || {};

  return (
    <div className="arena-glass overflow-hidden rounded-3xl">
      <div className="border-b border-white/10 bg-black/20 px-4 py-4">
        <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Workspace</div>
        <div className="mt-1 flex items-center justify-between gap-3">
          <div>
            <h2 className="arena-title text-lg font-black text-white">{activeMeta.label || '工作台'}</h2>
            <p className="text-xs text-gray-400">{activeMeta.desc || '查看当前对局的辅助面板。'}</p>
          </div>
          <div className="rounded-full border border-emerald-400/20 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-200">
            Day {gameState?.day_count || gameState?.day || 1}
          </div>
        </div>
      </div>

      <div className="border-b border-white/10 bg-gray-950/20 px-3 py-2">
        <div className="flex flex-wrap gap-2">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`rounded-2xl px-3 py-2 text-sm font-semibold transition-colors ${
                activeTab === tab.id
                  ? 'bg-[var(--arena-gold)] text-gray-950 shadow-lg shadow-black/25'
                  : 'text-gray-400 hover:bg-white/10 hover:text-white'
              }`}
            >
              <span>{tab.label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="p-4">
        {activeTab === 'control' && (
          <ControlPanel
            gameState={gameState}
            isAutoPlaying={isAutoPlaying}
            onStartGame={onStartGame}
            onAdvancePhase={onAdvancePhase}
            onAiAct={onAiAct}
            onAiSpeak={onAiSpeak}
            onAiVote={onAiVote}
            onAiActAll={onAiActAll}
            onAiSpeakAll={onAiSpeakAll}
            onAiVoteAll={onAiVoteAll}
            onAbstainAll={onAbstainAll}
            onAutoPlay={onAutoPlay}
            onResetGame={onResetGame}
            onRestartGame={onRestartGame}
            onSpeedChange={onSpeedChange}
            manualRun={manualRun}
          />
        )}

        {activeTab === 'reasoning' && (
          <AgentReasoningPanel 
            gameState={gameState} 
            viewMode={viewMode} 
          />
        )}

        {activeTab === 'prediction' && (
          <PredictionPanel gameState={gameState} />
        )}

        {activeTab === 'summary' && canShowSummary && (
          <GameSummaryPanel gameState={gameState} />
        )}

        {activeTab === 'voting' && (
          <VoteStatsPanel gameState={gameState} />
        )}

        {activeTab === 'debug' && (
          <DebugLogPanel 
            events={events} 
            gameState={gameState} 
          />
        )}
      </div>
    </div>
  );
};

export default RightSideTabs;
