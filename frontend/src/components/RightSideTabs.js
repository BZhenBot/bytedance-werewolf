import { useState } from 'react';
import { ControlPanel } from './ControlPanel';
import { AgentReasoningPanel } from './AgentReasoningPanel';
import { VoteStatsPanel } from './VoteStatsPanel';
import { DebugLogPanel } from './DebugLogPanel';
import PredictionPanel from './PredictionPanel';
import GameSummaryPanel from './GameSummaryPanel';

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
    { id: 'control', label: '操作', icon: '🎛️' },
    { id: 'prediction', label: '预测', icon: '🎯' },
    { id: 'reasoning', label: '推理', icon: '🧠' },
    { id: 'voting', label: '投票', icon: '📊' }
  ];

  if (canShowSummary) {
    tabs.splice(2, 0, { id: 'summary', label: '战报', icon: '📜' });
  }

  if (debugMode) {
    tabs.push({ id: 'debug', label: '调试', icon: '🔧' });
  }

  return (
    <div className="bg-gray-800/80 rounded-2xl border border-gray-700 overflow-hidden">
      <div className="flex border-b border-gray-700">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`
              flex-1 px-4 py-3 text-sm font-medium transition-all duration-300
              flex items-center justify-center gap-2
              ${activeTab === tab.id
                ? 'bg-gray-700/50 text-white border-b-2 border-blue-500'
                : 'text-gray-400 hover:text-white hover:bg-gray-700/30'
              }
            `}
          >
            <span>{tab.icon}</span>
            <span>{tab.label}</span>
          </button>
        ))}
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
