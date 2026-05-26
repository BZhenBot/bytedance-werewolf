// Shared role definitions: colors, labels, icons, descriptions
export const ROLES = {
  werewolf: {
    label: '狼人',
    icon: '🐺',
    bg: '#2d1515',
    text: '#e57373',
    border: '#c62828',
    desc: '每晚刀杀一名玩家',
    isWolf: true,
  },
  seer: {
    label: '预言家',
    icon: '🔮',
    bg: '#1a1a3d',
    text: '#b39ddb',
    border: '#5e35b1',
    desc: '每晚查验一名玩家身份',
    isWolf: false,
  },
  witch: {
    label: '女巫',
    icon: '🧙‍♀️',
    bg: '#2d1f2d',
    text: '#ce93d8',
    border: '#8e24aa',
    desc: '拥有解药和毒药各一瓶',
    isWolf: false,
  },
  hunter: {
    label: '猎人',
    icon: '🏹',
    bg: '#2d1a1a',
    text: '#ef9a9a',
    border: '#d32f2f',
    desc: '被投票出局时可开枪带走一人',
    isWolf: false,
  },
  guard: {
    label: '守卫',
    icon: '🛡️',
    bg: '#1a2d1a',
    text: '#a5d6a7',
    border: '#388e3c',
    desc: '每晚守护一名玩家',
    isWolf: false,
  },
  villager: {
    label: '平民',
    icon: '👤',
    bg: '#1f2937',
    text: '#9ca3af',
    border: '#6b7280',
    desc: '无特殊能力',
    isWolf: false,
  },
};

export const getRoleLabel = (role) => ROLES[role]?.label || '未知';
export const getRoleIcon = (role) => ROLES[role]?.icon || '❓';
export const getTeamLabel = (role) => (ROLES[role]?.isWolf ? '狼人阵营' : '好人阵营');
export const isWolfRole = (role) => ROLES[role]?.isWolf || false;

// Phase display labels
export const PHASE_LABELS = {
  night: '🌙 夜晚阶段',
  day: '☀️ 白天发言',
  speech: '💬 发言阶段',
  discussion: '🗣️ 自由讨论',
  vote: '🗳️ 投票阶段',
  hunter_shoot: '🔫 猎人开枪',
  judgement: '⚖️ 裁决阶段',
  game_over: '🏆 游戏结束',
};

export const getPhaseLabel = (phase) => PHASE_LABELS[phase] || '准备中';

// Timestamp formatter (unix seconds → HH:MM:SS)
export const formatTime = (timestamp) => {
  if (!timestamp || isNaN(timestamp)) return '--:--:--';
  const date = new Date(timestamp * 1000);
  if (isNaN(date.getTime())) return '--:--:--';
  return [
    date.getHours().toString().padStart(2, '0'),
    date.getMinutes().toString().padStart(2, '0'),
    date.getSeconds().toString().padStart(2, '0'),
  ].join(':');
};
