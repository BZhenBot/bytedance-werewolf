# shared/api-contract.md

前后端接口共享契约。此文件是前后端协同开发的唯一真相源（Single Source of Truth）。

---

## 一、数据结构

### GameState

完整的对局状态，通过 `GET /api/games/{game_id}` 返回。

| 字段 | 类型 | 说明 |
|------|------|------|
| game_id | string | 对局唯一标识 |
| phase | string | 当前阶段：night / day / speech / vote / hunter_shoot / judgement / game_over |
| subphase | string\|null | 夜晚子阶段：werewolf_action / seer_action / witch_action / guard_action / night_resolve / null |
| day | integer | 当前天数（从 1 开始） |
| round | integer | 当前轮次 |
| status | string | 对局状态：waiting / running / finished |
| winner | string\|null | 获胜方：werewolf / villager / null（未结束） |
| votes | object | 公开投票流向，格式 `{ voter_player_id: target_player_id }`；弃票记录为 `abstain` |
| vote_results | object | 公开票数聚合，格式 `{ target_player_id: count }` |
| abstain_count | integer | 当前弃票数；不计入任何玩家得票 |
| players | PlayerState[] | 玩家列表 |
| recent_events | GameEvent[] | 最近事件列表 |
| debug | DebugInfo\|null | 调试信息（仅在 debug 模式下返回） |

### PlayerState

单个玩家状态。

| 字段 | 类型 | 说明 |
|------|------|------|
| player_id | string | 玩家唯一标识 |
| name | string | 玩家名称 |
| seat | integer | 座位号 |
| role | string\|null | 角色（仅 debug 模式返回，public 模式下为 null） |
| alive | boolean | 是否存活 |
| is_ai | boolean | 是否为 AI 玩家 |
| status | string | 状态：active / eliminated / spectating |
| public_claim | string\|null | 公开声称的角色（玩家发言中声称的身份） |

**信息隔离规则**：
- `public` 模式：`role` 字段必须为 `null`
- `player` 模式：仅当前玩家的 `role` 可见
- `debug` 模式：所有角色可见

### PublicGameState

普通观众主界面使用的公开状态，通过 `GET /api/games/{game_id}/public-state` 返回。前端游戏桌 UI 应优先消费此结构，而不是 debug/raw 状态。

| 字段 | 类型 | 说明 |
|------|------|------|
| game_id | string | 对局唯一标识 |
| status | string | 对局状态：running / finished |
| phase | string | 当前阶段；猎人被投票放逐后可进入 `hunter_shoot` |
| subphase | string\|null | 夜晚子阶段 |
| day | integer | 当前天数 |
| day_count | integer | 当前天数，兼容旧前端字段 |
| round | integer | 当前轮次 |
| speed | integer | 播放倍速，默认 1 |
| is_paused | boolean | 是否暂停 |
| players | PublicPlayerState[] | 公开玩家列表，固定 12 人局时包含 12 项 |
| alive_players | string[] | 存活玩家 ID |
| eliminated_players | string[] | 已出局玩家 ID |
| current_speaker | string\|null | 当前发言玩家 |
| current_actor | string\|null | 兼容旧前端字段，通常等于 current_speaker |
| current_action | string\|null | 当前公开动作描述 |
| key_event | string\|null | 最近关键公开事件 |
| public_events | GameEvent[] | 公开事件 |
| speech_log | object[] | 当前发言日的公开发言流 |
| current_speech_day | integer | 当前发言流聚焦的天数，用于避免主屏显示旧日发言 |
| votes | object | 公开投票流向，格式 `{ voter_player_id: target_player_id }`；弃票记录为 `abstain` |
| vote_results | object | 公开票数聚合，格式 `{ target_player_id: count }` |
| vote_result | object\|null | 当前投票聚合，空时为 null |
| abstain_count | integer | 当前弃票数；不计入任何玩家得票 |
| pending_hunter_shooter | string\|null | `hunter_shoot` 阶段待开枪猎人；public 仅用于展示阶段动作，不暴露隐藏身份 |
| revealed_deaths | object[] | 已公开死亡玩家与公开身份 |
| game_over | boolean | 游戏是否结束 |
| winner | string\|null | 获胜方 |
| summary | object\|null | 局后战报，未生成时为 null |
| debug | null | 普通公开状态永远为 null |

### GameSummary

局后战报对象。当前实现为启发式生成，不依赖 LLM。

| 字段 | 类型 | 说明 |
|------|------|------|
| winner | string\|null | 获胜方：werewolf / good / null |
| key_turning_points | string[] | 关键转折点 |
| mvp | object\|null | MVP 玩家与理由 |
| scapegoat | object\|null | 背锅侠玩家与理由 |
| best_speech | object\|null | 最佳发言 |
| decisive_vote | object\|null | 关键投票 |
| role_performance | object[] | 玩家角色表现摘要 |
| timeline_summary | string | 一句话复盘 |
| share_text | string | 可复制复盘文本 |

### PublicPlayerState

| 字段 | 类型 | 说明 |
|------|------|------|
| id | string | 玩家 ID |
| player_id | string | 兼容旧前端字段，等于 id |
| seat | integer | 座位号 |
| name | string | 座位名，如 P1 |
| display_name | string | AI 玩家昵称 |
| avatar_key | string | 头像键 |
| title | string | 称号 |
| personality | string | 人格标签 |
| speech_style | string | 发言风格 |
| short_bio | string | 简短人设说明 |
| is_alive | boolean | 是否存活 |
| alive | boolean | 兼容旧前端字段，等于 is_alive |
| role_revealed | boolean | 身份是否已公开 |
| public_role | string\|null | 公开身份；未公开时为 null |
| role | string\|null | 兼容旧前端字段；未公开时为 null |
| status_tags | string[] | 公开状态标签 |
| suspicion_level | number\|null | 观众态可见怀疑度，暂无时为 null |
| vote_target | string\|null | 当前公开投票目标 |
| is_current_speaker | boolean | 是否正在发言 |
| is_ai | boolean | 是否 AI 玩家 |
| status | string | active / eliminated |
| public_claim | string\|null | 公开跳身份声明，暂无时为 null |

**PublicGameState 信息隔离规则**：
- 未出局且游戏未结束的玩家：`role` 和 `public_role` 必须为 `null`。
- 已出局玩家可以公开 `public_role`。
- 不返回 `true_state`、`wolf_team`、`seer_results`、女巫药品状态、夜间刀口、守卫目标、狼人夜间票型等私密字段。
- Debug/raw 状态只能通过 debug 视角或 debug 接口显式获取，不作为普通观战主数据源。

### GameEvent

游戏事件。

| 字段 | 类型 | 说明 |
|------|------|------|
| event_id | string | 事件唯一标识 |
| game_id | string | 所属对局 |
| turn | integer | 轮次 |
| day | integer | 天数 |
| phase | string | 发生阶段 |
| type | string | 事件类型（见下方枚举） |
| actor_id | string\|null | 触发者 ID |
| visibility | string | 可见性：public / private / debug |
| payload | object | 事件负载（根据 type 不同而变化） |
| created_at | string | ISO 时间戳 |

**event type 枚举**：

| type | 说明 |
|------|------|
| game_created | 游戏创建 |
| phase_changed | 阶段变化 |
| speech | 公开发言 |
| vote | 投票 |
| vote_result | 投票结算，包含 `vote_counts`、`abstain_count`、`eliminated`、`result_type` |
| vote_tie | 平票或无有效票提示 |
| hunter_shoot | 猎人被投票放逐后开枪或放弃开枪 |
| night_action | 夜晚行动 |
| night_end | 夜晚结算完成；public 仅包含死亡结果，debug/god 视角可包含 `night_actions` |
| day_opening | 白天开场摘要，用于说明昨夜结果与当天讨论起点 |
| vote_rally | 归票摘要，用于投票前收束当天讨论焦点 |
| wolf_discussion_message | 狼人夜聊单条意见（仅狼人私有或 debug/god 可见） |
| death | 玩家死亡 |
| memory_write | Agent Memory 写入 |
| fallback | Agent 降级/回退事件 |
| system | 系统事件 |

**visibility 枚举**：

| visibility | 说明 |
|------|------|
| public | 所有观众可见 |
| private | 仅特定玩家可见 |
| debug | 仅调试模式可见 |

### DebugInfo

调试信息（仅 debug 视角）。

| 字段 | 类型 | 说明 |
|------|------|------|
| fallback_count | integer | Fallback 事件总数 |
| memory_write_count | integer | Memory 写入次数 |
| agent_action_count | integer | Agent 行动次数 |
| warnings | string[] | 警告信息列表 |
| last_agent_action | object\|null | 最近一次 Agent 行动详情 |

---

## 二、REST API 接口

### 1. 创建对局

```
POST /api/games
```

**Request Body**：

```json
{
  "player_count": 12,
  "mode": "ai_only",
  "roles": ["werewolf", "seer", "witch", "villager", "villager", "villager"]
}
```

**Response** (201):

```json
{
  "game_id": "game_001",
  "phase": "night",
  "day": 1,
  "players": []
}
```

**说明**：当前仅支持 `player_count: 9` 或 `12`；`mode` 字段预留（目前仅 ai_only 模式）；`roles` 字段被接收但当前使用默认角色分配（自定义 roles 功能待实现）。旧接口 `/api/games/start` 保留兼容。

### 2. 获取对局状态

```
GET /api/games/{game_id}
```

**Query Parameters**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| view_mode | string | 否 | 视角模式：public（默认）/ player / debug |
| viewer_id | string | 否 | 当 view_mode=player 时指定玩家 ID |

**Response** (200)：返回 `GameState` 对象。

### 2a. 获取公开观战状态

```
GET /api/games/{game_id}/public-state
```

**Response** (200)：返回 `PublicGameState` 对象。

**说明**：普通前端游戏桌和观众互动 UI 应使用此接口；该接口不接受 `view_mode`，不会返回隐藏身份、夜间私密行动或 debug/raw 状态。

### 3. 推进一步

```
POST /api/games/{game_id}/step
```

推进游戏一个阶段（night → day/speech → vote → hunter_shoot（仅投票放逐猎人时）→ judgement → next night）。

**Response** (200)：返回更新后的 `GameState`。

**说明**：已实现。旧接口 `/api/games/{game_id}/advance` 保留兼容，新代码建议使用标准契约接口 `/step`。

### 3a. 暂停对局

```
POST /api/games/{game_id}/pause
```

**Response** (200)：返回更新后的 `PublicGameState`，其中 `is_paused: true`。

### 3b. 继续对局

```
POST /api/games/{game_id}/resume
```

**Response** (200)：返回更新后的 `PublicGameState`，其中 `is_paused: false`。

### 3c. 设置倍速

```
POST /api/games/{game_id}/speed
```

**Request Body**：

```json
{ "speed": 4 }
```

**Response** (200)：返回更新后的 `PublicGameState`。

**说明**：`speed` 仅支持 `1 / 2 / 4 / 8`。

### 3d. 重新开局

```
POST /api/games/{game_id}/restart
```

**Response** (200)：返回新对局的 `PublicGameState`。新对局保留原人数，默认 `speed: 1`、`is_paused: false`。

### 4. 获取事件流

```
GET /api/games/{game_id}/events
```

**Query Parameters**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| visibility | string | 否 | 过滤可见性：public / private / debug |
| limit | integer | 否 | 返回条数限制，默认 50 |

**Response** (200):

```json
{
  "game_id": "game_001",
  "events": [ /* GameEvent[] */ ]
}
```

**当前状态**：已实现 — 见 `backend/src/api/app.py` 中的 `get_game_events` 路由。

### 5. 获取 Debug 信息

```
GET /api/games/{game_id}/debug
```

**Response** (200)：返回 `DebugInfo` 对象。

**当前状态**：已实现 — 见 `backend/src/api/app.py` 中的 `get_game_debug` 路由。

### 6. 获取局后战报

```
GET /api/games/{game_id}/summary
```

**Response** (200):

```json
{
  "game_id": "game_001",
  "summary": {
    "winner": "good",
    "key_turning_points": ["投票阶段淘汰了 P1 林舟"],
    "mvp": { "player_id": "player_5", "name": "P5 沈星", "reason": "..." },
    "scapegoat": null,
    "best_speech": null,
    "decisive_vote": null,
    "role_performance": [],
    "timeline_summary": "本局进行到第 2 天，好人阵营。",
    "share_text": "AI狼人杀复盘..."
  }
}
```

**说明**：普通 `PublicGameState.summary` 仅在 `game_over: true` 或已经能判定胜方时返回；未结束时为 `null`。

---

## 三、WebSocket 接口

### 连接

```
ws://localhost:8000/ws/games/{game_id}
```

### 客户端 → 服务端消息

```json
{ "action": "subscribe", "view_mode": "public", "viewer_id": null }
{ "action": "get_state" }
```

### 服务端 → 客户端消息

```json
{
  "event_type": "state_update | game_start | phase_change | night_action | vote | speech | game_end | initial_state | wolf_discussion",
  "game_id": "game_001",
  "data": { /* 根据 event_type 不同的负载 */ },
  "timestamp": 1716934800.123
}
```

常用事件 payload：

| event_type | payload 字段 |
|------|------|
| phase_change | `phase`、`subphase`、`previous_subphase`、`message` |
| vote | `voter`、`target`、`is_abstain`、`vote_results`、`abstain_count` |
| night_end | `eliminated`、`phase`、`day_count`、`message`；debug/god 可额外包含 `night_actions` |
| system/day_opening | `message`、`event_kind: "day_opening"`、`day_count`、`eliminated` |
| system/vote_rally | `message`、`event_kind: "vote_rally"`、`day_count` |

`night_actions` 调试负载字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| kill_target | string\|null | 狼人最终刀口 |
| heal_target | string\|null | 女巫解药目标 |
| healed_target | string\|null | 实际被解药救下的刀口，仅存在时返回 |
| poison_target | string\|null | 女巫毒药目标 |
| guard_target | string\|null | 守卫守护目标 |
| seer_target | string\|null | 预言家查验目标 |
| wolf_votes | object | 狼人夜间刀人投票，仅 debug/god 可见 |

---

## 四、迁移说明

当前后端实际接口与契约定义的差异：

| 契约接口 | 实际接口 | 差异 | 优先级 |
|------|------|------|------|
| POST /api/games | POST /api/games | 已实现，路由名一致 | 仅支持 9/12 人，roles/mode 待扩展 |
| POST /api/games/{id}/step | POST /api/games/{id}/step | 已实现，路由名一致，返回 GameState | - |
| GET /api/games/{id}/events | GET /api/games/{id}/events | 已实现，路由名一致 | - |
| GET /api/games/{id}/debug | GET /api/games/{id}/debug | 已实现，路由名一致 | - |

迁移策略：所有契约接口路由已实现。旧接口（`/start`、`/advance`）保留向后兼容。`roles`/`mode` 等高级参数待后续阶段支持。

---

## 五、History API（比赛交付新增）

### `GET /api/history/games`

查询参数：`limit`、`offset`、`status`、`winner`。

返回：

```json
{
  "games": [
    {
      "game_id": "abc123",
      "status": "finished",
      "player_count": 12,
      "winner": "good",
      "win_reason": "所有狼人已被消灭",
      "current_day": 3,
      "current_phase": "game_over",
      "started_at": "2026-05-26T10:00:00",
      "ended_at": "2026-05-26T10:05:00",
      "event_count": 120
    }
  ],
  "limit": 50,
  "offset": 0
}
```

### `GET /api/history/games/{game_id}`

返回数据库中的 game metadata、summary，以及当前进程仍保留时的 players 调试信息。

### `GET /api/history/games/{game_id}/events`

查询参数：`visibility=public|player|debug`、`player_id`、`phase`、`event_type`、`limit`、`offset`。

隔离规则：

- `public` 仅返回 `visibility=public` 事件。
- `player` 返回 public + 该 `player_id` 可见的 player/private 事件。
- `debug` 返回完整事件。

### `GET /api/history/games/{game_id}/decisions`

查询参数：`agent_id`、`phase`、`action_source`、`limit`、`offset`。

返回 `agent_decision` 事件，payload 包含 `policy_suggestion`、`llm_raw_output`、`final_action`、`action_source`、`repair_reason`、`fallback_used`、`memory_ids_used`。

## 六、Memory API（比赛交付新增）

### `GET /api/memory/agents`

返回 Agent 记忆统计：`agent_id`、`memory_count`、`last_updated_at`、`self_lesson_count`、`role_lesson_count`、`opponent_style_count`。

### `GET /api/memory/agents/{agent_id}`

查询参数：`memory_type`、`role`、`limit`、`offset`。

返回：`memory_id`、`memory_type`、`source_role`、`content`、`confidence`、`importance`、`usage_count`、`last_used_at`、`metadata`。

### `GET /api/memory/agents/{agent_id}/usage`

返回该 Agent 的 memory usage：`memory_id`、`game_id`、`decision_event_id`、`usage_type`、`score`、`created_at`。
