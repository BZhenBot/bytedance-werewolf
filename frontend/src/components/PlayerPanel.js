import { PlayerCard, getRoleName, getTeamName } from './PlayerCard';

export const PlayerPanel = ({
  gameState,
  viewMode,
  selectedPlayer,
  onPlayerSelect,
  currentActor
}) => {
  const { players = {}, alive_players = [], eliminated_players = [], vote_results = {} } = gameState || {};

  const isPrivileged = viewMode === 'god' || viewMode === 'debug';

  const playerList = Object.values(players).sort((a, b) => {
    const numA = parseInt(a.player_id?.replace('player_', '') || 0);
    const numB = parseInt(b.player_id?.replace('player_', '') || 0);
    return numA - numB;
  });

  const aliveSet = new Set(alive_players);
  const eliminatedSet = new Set(eliminated_players);

  const wolfTeam = playerList.filter(p => p.role === 'werewolf');
  const goodTeam = playerList.filter(p => p.role !== 'werewolf');
  const totalCount = playerList.length;

  const getVoteCount = (playerId) => vote_results[playerId] || 0;

  const maxVotes = Math.max(...Object.values(vote_results), 0);

  const isHighestVote = (playerId) => {
    return maxVotes > 0 && vote_results[playerId] === maxVotes;
  };

  const selectedRoleRevealed = selectedPlayer
    ? isPrivileged || selectedPlayer.role_revealed || eliminatedSet.has(selectedPlayer.player_id)
    : false;

  const renderPlayerCard = (player) => {
    const isAlive = aliveSet.has(player.player_id);
    const roleRevealed = isPrivileged || eliminatedSet.has(player.player_id);
    const isCurrentActor = currentActor === player.player_id;
    const voteCount = getVoteCount(player.player_id);
    const highestVote = isHighestVote(player.player_id);
    
    return (
      <PlayerCard
        key={player.player_id}
        player={player}
        isAlive={isAlive}
        roleRevealed={roleRevealed}
        isHighlighted={selectedPlayer?.player_id === player.player_id}
        isCurrentActor={isCurrentActor}
        voteCount={voteCount}
        isHighestVote={highestVote}
        onClick={() => onPlayerSelect(player)}
      />
    );
  };

  return (
    <div className="bg-gray-800/80 rounded-2xl p-4 border border-gray-700">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <span>👥</span> 玩家列表
        </h2>
        {isPrivileged ? (
          <div className="flex items-center gap-4 text-sm">
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-red-500"></span>
              <span className="text-gray-400">狼: {wolfTeam.length}</span>
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-blue-500"></span>
              <span className="text-gray-400">好: {goodTeam.length}</span>
            </span>
          </div>
        ) : (
          <span className="text-sm text-gray-400">{totalCount} 名玩家</span>
        )}
      </div>

      <div className="space-y-4">
        {isPrivileged ? (
          <>
            <div>
              <h3 className="text-sm font-medium text-red-400 mb-3 flex items-center gap-2">
                <span>🐺</span> 狼人阵营 ({wolfTeam.length})
              </h3>
              <div className="grid grid-cols-1 gap-2">
                {wolfTeam.map(renderPlayerCard)}
              </div>
            </div>
            <div className="border-t border-gray-700 pt-4">
              <h3 className="text-sm font-medium text-blue-400 mb-3 flex items-center gap-2">
                <span>🔮</span> 好人阵营 ({goodTeam.length})
              </h3>
              <div className="grid grid-cols-1 gap-2">
                {goodTeam.map(renderPlayerCard)}
              </div>
            </div>
          </>
        ) : (
          <div className="grid grid-cols-1 gap-2">
            {playerList.map(renderPlayerCard)}
          </div>
        )}
      </div>

      {selectedPlayer && (
        <div className="mt-4 p-4 bg-gray-700/50 rounded-xl border border-gray-600">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-bold text-white">玩家详情</h3>
            <button 
              onClick={() => onPlayerSelect(null)}
              className="text-gray-400 hover:text-white text-sm"
            >
              ✕
            </button>
          </div>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between items-center">
              <span className="text-gray-400">编号:</span>
              <span className="text-white font-medium">P{selectedPlayer.player_id?.replace('player_', '')}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-gray-400">身份:</span>
              <span className={selectedPlayer.role === 'werewolf' ? 'text-red-400' : 'text-blue-400'}>
                {selectedRoleRevealed ? getRoleName(selectedPlayer.public_role || selectedPlayer.role) : '隐藏'}
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-gray-400">阵营:</span>
              <span className={selectedPlayer.role === 'werewolf' ? 'text-red-400' : 'text-blue-400'}>
                {selectedRoleRevealed ? getTeamName(selectedPlayer.public_role || selectedPlayer.role) : '隐藏'}
              </span>
            </div>
            {selectedPlayer.display_name && (
              <div className="flex justify-between items-center">
                <span className="text-gray-400">昵称:</span>
                <span className="text-white">{selectedPlayer.display_name}</span>
              </div>
            )}
            {selectedPlayer.title && (
              <div className="flex justify-between items-center">
                <span className="text-gray-400">称号:</span>
                <span className="text-cyan-200">{selectedPlayer.title}</span>
              </div>
            )}
            {selectedPlayer.personality && (
              <div>
                <span className="text-gray-400">人格:</span>
                <p className="mt-1 text-gray-200 leading-relaxed">{selectedPlayer.personality}</p>
              </div>
            )}
            {selectedPlayer.speech_style && (
              <div>
                <span className="text-gray-400">发言风格:</span>
                <p className="mt-1 text-gray-200 leading-relaxed">{selectedPlayer.speech_style}</p>
              </div>
            )}
            {selectedPlayer.short_bio && (
              <div>
                <span className="text-gray-400">简介:</span>
                <p className="mt-1 text-gray-300 leading-relaxed">{selectedPlayer.short_bio}</p>
              </div>
            )}
            <div className="flex justify-between items-center">
              <span className="text-gray-400">状态:</span>
              <span className={aliveSet.has(selectedPlayer.player_id) ? 'text-green-400' : 'text-gray-400'}>
                {aliveSet.has(selectedPlayer.player_id) ? '存活' : '已淘汰'}
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-gray-400">被投票:</span>
              <span className="text-red-400">
                {getVoteCount(selectedPlayer.player_id)} 票
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default PlayerPanel;
