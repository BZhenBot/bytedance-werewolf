# 狼人杀前端 visible_state 适配清单

日期：2026-05-22

---

## 1. 当前前端依赖的旧字段

### 1.1 游戏状态接口返回的旧字段

| 字段名 | 说明 | 新接口替代 |
|--------|------|------------|
| `players` | 完整玩家信息（包含角色） | 使用 visible_state 中的对应字段 |
| `votes` | 完整投票信息 | 仅在 debug 模式下可见 |
| `role_assignments` | 完整角色分配 | 移除 |

### 1.2 WebSocket 事件中的旧字段

| 事件类型 | 旧字段 | 新字段 |
|----------|--------|--------|
| `initial_state` | `players` (含 role) | 使用 get_visible_state() 结构 |
| `game_start` | `role_assignments` | 移除 |

---

## 2. 新 visible_state 应提供的字段

### 2.1 public 视角字段

```json
{
  "game_id": "string",
  "phase": "string",
  "subphase": "string | null",
  "day_count": "number",
  "alive_players": ["string"],
  "eliminated_players": ["string"],
  "vote_results": "object",
  "players": {
    "player_id": {
      "player_id": "string",
      "alive": "boolean"
    }
  },
  "public_events": ["object"],
  "view_mode": "public"
}
```

### 2.2 player 视角字段（viewer_id 指定）

```json
{
  "game_id": "string",
  "phase": "string",
  "subphase": "string | null",
  "day_count": "number",
  "alive_players": ["string"],
  "eliminated_players": ["string"],
  "vote_results": "object",
  "players": {
    "player_id": {
      "player_id": "string",
      "alive": "boolean",
      "role": "string" // 仅自己的角色可见
    }
  },
  "view_mode": "player",
  "viewer_id": "string",
  "viewer_role": "string",
  "private_events": ["object"],
  "available_actions": ["string"],
  "legal_targets": ["string"]
}
```

### 2.3 debug 视角字段（完整信息）

```json
{
  "game_id": "string",
  "phase": "string",
  "subphase": "string | null",
  "day_count": "number",
  "alive_players": ["string"],
  "eliminated_players": ["string"],
  "votes": "object",
  "vote_results": "object",
  "players": {
    "player_id": {
      "player_id": "string",
      "alive": "boolean",
      "role": "string",
      "team": "string",
      "reasoning_summary": "string",
      "confidence": "number"
    }
  },
  "view_mode": "debug",
  "all_events": ["object"]
}
```

---

## 3. public/player/debug 三种视角展示策略

### 3.1 public 视角（观众模式）
- 不显示任何玩家角色
- 仅显示公开发言和公开事件
- 不显示任何玩家的思考过程

### 3.2 player 视角（玩家第一人称）
- 仅显示自己的角色
- 显示自己的私有事件（如预言家查验结果）
- 显示自己的可用行动和合法目标
- 不显示其他玩家的身份

### 3.3 debug 视角（上帝模式）
- 显示所有玩家的完整信息
- 显示所有玩家的思考过程
- 显示完整投票记录
- 仅用于调试和测试

---

## 4. WebSocket 事件字段建议

| 事件类型 | 建议字段 |
|----------|----------|
| `game_start` | `game_id`, `player_ids`, `phase`, `day_count` |
| `phase_change` | `game_id`, `phase`, `subphase`, `day_count` |
| `night_end` | `game_id`, `eliminated`, `phase`, `day_count` |
| `vote` | `game_id`, `voter`, `target`, `vote_results` |
| `vote_end` | `game_id`, `eliminated`, `phase` |
| `speech` | `game_id`, `player_id`, `content`, `day` |
| `game_end` | `game_id`, `winner`, `phase` |
| `state_update` | 完整 visible_state |

---

## 5. 需要修改的组件

| 组件路径 | 修改内容 |
|----------|----------|
| `src/components/PlayerCard.js` | 适配新的 visible_state.players 结构，根据 view_mode 显示角色 |
| `src/components/PlayerPanel.js` | 适配新数据结构 |
| `src/components/GameHeader.js` | 使用 visible_state.phase/day_count |
| `src/components/PhaseProgress.js` | 使用 visible_state.phase/subphase |
| `src/components/GameEventTimeline.js` | 使用 visible_state.public_events/all_events |
| `src/components/SpeechFeed.js` | 使用 visible_state 中的发言记录 |
| `src/components/VoteStatsPanel.js` | 根据 view_mode 显示投票信息 |
| `src/components/DebugLogPanel.js` | 仅在 debug 模式下显示 |
| `src/components/AgentReasoningPanel.js` | 仅在 debug 模式下显示 |
| `src/components/ControlPanel.js` | 添加 view_mode 切换功能 |
| `src/hooks/useGameState.js` | 重构以支持新的 API 和 WebSocket 事件 |
| `src/App.js` | 添加 view_mode 状态管理和传递 |

---

## 6. 最小改造路径

1. **阶段 1**：修改 hooks/useGameState.js 以支持新的 visible_state
2. **阶段 2**：修改 PlayerCard 和相关组件以适配新数据结构
3. **阶段 3**：添加 view_mode 切换功能
4. **阶段 4**：测试并完善 debug 视角

---

## 7. 风险点

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 旧接口依赖未完全移除 | 信息泄露 | 尽快完成迁移并废弃旧接口 |
| 不同 view_mode 的显示逻辑复杂 | 显示错误 | 充分测试各视角场景 |
| WebSocket 事件格式变更 | 前端接收不到更新 | 前后端同步发布 |
