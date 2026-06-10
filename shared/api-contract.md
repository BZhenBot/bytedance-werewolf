# shared/api-contract.md

前后端接口共享契约。此文件是前后端协同开发的唯一真相源（Single Source of Truth）。

---

## 一、数据结构

### GameState

完整的对局状态，通过 `GET /api/games/{game_id}` 返回。

| 字段 | 类型 | 说明 |
|------|------|------|
| game_id | string | 对局唯一标识 |
| phase | string | 当前阶段：night / day / speech / discussion / vote / hunter_shoot / judgement / game_over |
| subphase | string\|null | 夜晚子阶段：werewolf_action / seer_action / witch_action / guard_action / night_resolve / null |
| day | integer | 当前天数（从 1 开始） |
| round | integer | 当前轮次 |
| status | string | 对局状态：waiting / running / finished |
| winner | string\|null | 获胜方：werewolf / villager / null（未结束） |
| votes | object | 公开投票流向，格式 `{ voter_player_id: target_player_id }`；弃票记录为 `abstain` |
| vote_results | object | 公开票数聚合，格式 `{ target_player_id: count }` |
| abstain_count | integer | 当前弃票数；不计入任何玩家得票 |
| pending_human_action | object\|null | 若当前轮到 Human 席位行动，返回待提交动作描述（玩家、阶段、可选动作、合法目标） |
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
| player_type | string | `ai` 或 `human` |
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
| current_actor | string\|null | 兼容旧前端字段；若存在 `pending_human_action`，通常指向该 Human 玩家 |
| discussion_topics | object[] | `discussion` 阶段由首轮发言提炼出的 topic 列表（`speaker/target/topic/intent`） |
| discussion_participants | object[] | `discussion` 阶段的微回合顺序（challenge/defense/rebuttal），每项含 `player_id/target/topic/intent/discussion_type/turn_id/status` |
| discussion_max_messages | integer | 自由讨论总消息上限（默认 8） |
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
| pending_human_action | object\|null | Human 席位待行动描述（`player_id/phase/subphase/allowed_actions/legal_targets/day_count`，discussion 额外含 `discussion_target/discussion_type/discussion_intent/discussion_topic/discussion_turn_id`） |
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
| player_type | string | `ai` 或 `human` |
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
  "roles": ["werewolf", "seer", "witch", "villager", "villager", "villager"],
  "agent_ids": ["agent_linzhou_001", "agent_xuran_002"],
  "human_player_ids": ["player_1"],
  "role_assignment_mode": "random",
  "allow_duplicates": false
}
```

**Response** (201):

```json
{
  "game_id": "game_001",
  "phase": "night",
  "day": 1,
  "players": [],
  "agent_ids": ["agent_linzhou_001", "agent_xuran_002"],
  "player_types": {
    "player_1": "human",
    "player_2": "ai"
  },
  "human_player_ids": ["player_1"],
  "agent_selection_warnings": []
}
```

**说明**：当前仅支持 `player_count: 9` 或 `12`；`mode` 字段预留（目前仅 ai_only 模式）；`roles` 字段被接收但当前使用默认角色分配（自定义 roles 功能待实现）。`agent_ids` 为空时由后端从 Agent 库自动补齐；数量不足会补齐并在 `agent_selection_warnings` 说明；数量超出、重复或不存在时返回 400。`human_player_ids` 可选，未传时默认全 AI。旧接口 `/api/games/start` 保留兼容并支持同样请求体。

### 1a. Agent 库

```
GET /api/agents
GET /api/agents/{agent_id}
```

`GET /api/agents` 返回可参赛 Agent 列表：

```json
{
  "agents": [
    {
      "agent_id": "agent_linzhou_001",
      "name": "林舟",
      "avatar": "🧭",
      "persona": "冷静分析位",
      "description": "重视票型和逻辑。",
      "speech_style": "先结论后证据",
      "strategy_tags": ["analysis"],
      "default_profile": {},
      "enabled": true
    }
  ]
}
```

`seat/player_id/agent_id/role` 关系：`seat` 和 `player_id` 只在本局有效；`agent_id` 是跨局身份，profile 与长期 memory 跟随 `agent_id`；`role` 每局由规则随机或配置分配，不与 `agent_id` 固定绑定。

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

### 3e. Human 席位提交行动

```
POST /api/games/{game_id}/human/action
```

**Request Body**：

```json
{
  "player_id": "player_1",
  "action_type": "vote",
  "target_id": "player_3",
  "message": "我先投给 P3",
  "discussion_type": "challenge",
  "intent": "question",
  "topic": "P3 在主发言中未给出明确投票意图",
  "discussion_turn_id": "day1_topic1_challenge_1"
}
```

**Response** (200)：

```json
{
  "success": true,
  "game_id": "game_001",
  "phase": "vote",
  "player_id": "player_1",
  "action": "vote",
  "target": "player_3",
  "pending_human_action": null
}
```

**说明**：仅 `player_type=human` 可调用。后端会按当前阶段校验合法动作：
- `night`：狼人 `kill/pass`，预言家 `check/pass`，女巫 `heal/poison/pass`，守卫 `guard/pass`
- `speech`：`speak/pass`
- `discussion`：`discuss/speak/pass`（推荐 `discuss`，并携带 `intent/topic/discussion_turn_id`）
- `vote`：`vote/pass`
- `hunter_shoot`：`shoot/pass`

### 4. 获取事件流

```
GET /api/games/{game_id}/events
```

**Query Parameters**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| visibility | string | 否 | 过滤可见性：public / private / debug；默认 public |
| limit | integer | 否 | 返回条数限制，默认 50 |

**Response** (200):

```json
{
  "game_id": "game_001",
  "events": [ /* GameEvent[] */ ]
}
```

**当前状态**：已实现 — 见 `backend/src/api/app.py` 中的 `get_game_events` 路由。

**信息隔离**：未显式传入 `visibility=debug` 时，该接口只返回 public-safe 事件；`memory_write`、`fallback`、`role_assignment`、`night_action` 等审计/私有事件不会进入默认事件流，非 debug 视角会递归移除 `role`、`private_state`、`night_actions` 等敏感 payload 字段。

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
  "event_type": "state_update | game_start | phase_change | night_action | speech | discussion | vote | game_end | initial_state | wolf_discussion",
  "game_id": "game_001",
  "data": { /* 根据 event_type 不同的负载 */ },
  "timestamp": 1716934800.123
}
```

常用事件 payload：

| event_type | payload 字段 |
|------|------|
| phase_change | `phase`、`subphase`、`previous_subphase`、`message` |
| discussion | `player_id`、`content`、`target`、`discussion_type`、`intent`、`topic`、`discussion_turn_id` |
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
| POST /api/games/{id}/human/action | POST /api/games/{id}/human/action | 已实现；仅 Human 席位可调用 | 最小人机混战闭环 |
| GET /api/games/{id}/events | GET /api/games/{id}/events | 已实现，路由名一致 | - |
| GET /api/games/{id}/debug | GET /api/games/{id}/debug | 已实现，路由名一致 | - |

迁移策略：所有契约接口路由已实现。旧接口（`/start`、`/advance`）保留向后兼容。`roles`/`mode` 等高级参数待后续阶段支持。

---

## 五、History API（比赛交付新增）

### `GET /api/history/games`

查询参数：`limit`、`offset`、`status`、`winner`、`include_test_data`、`real_llm_only`。

`status=completed` 会在后端兼容映射为内部完成态 `finished`，用于前端首屏和 History 默认查询最近真实 LLM 完成局。

默认行为：
- `include_test_data=false`：隐藏测试对局、异常测试局和测试 Agent 对局。
- `real_llm_only=false`：返回真实/FakeLLM 对局；前端 History 主视图默认传 `real_llm_only=true`，优先展示真实 LLM 对局。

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
      "event_count": 120,
      "config": {
        "use_real_llm": true,
        "model_name": "deepseek-v4-flash",
        "agent_ids": ["agent_linzhou_001"]
      }
    }
  ],
  "limit": 50,
  "offset": 0,
  "include_test_data": false,
  "real_llm_only": true
}
```

### `GET /api/history/games/{game_id}`

返回数据库中的 game metadata、summary，以及当前进程仍保留时的 players 调试信息。响应包含 `game_agent_assignments`，用于记录本局 `seat/player_id/agent_id/display_name` 绑定；仅 `visibility=debug` 时返回 `assigned_role`。

### `GET /api/history/games/{game_id}/events`

查询参数：`visibility=public|player|debug`、`player_id`、`phase`、`event_type`、`limit`、`offset`。

隔离规则：

- `public` 仅返回 `visibility=public` 事件。
- `player` 返回 public + 该 `player_id` 可见的 player/private 事件。
- `debug` 返回完整事件。

### `GET /api/history/games/{game_id}/decisions`

查询参数：`visibility=public|player|debug`、`agent_id`、`phase`、`action_source`、`limit`、`offset`。

返回 `agent_decision` 事件，payload 包含 `policy_suggestion`、`llm_raw_output`、`final_action`、`action_source`、`repair_reason`、`fallback_reason`、`fallback_used`、`memory_ids_used`。

信息隔离：默认 `visibility=public`，返回空决策集；只有显式 `visibility=debug` 时返回完整 Agent 决策链。前端 History 页必须随当前视角传入该参数，不能在 public/player 视角主动请求 debug 决策。

## 六、Memory API（比赛交付新增）

### `GET /api/memory/agents`

查询参数：`include_test_data`，默认 `false`。

返回 Agent 记忆统计，并附带“每个 Agent 10 局真实 LLM memory”覆盖度。默认只展示当前启用 Agent Registry（`preset_20`）中的 Agent，并隐藏 `agent_api_test_*`、`agent_memory_test_*` 等测试/历史遗留 Agent；勾选测试数据后才展示数据库里的完整列表。

```json
{
  "agents": [
    {
      "agent_id": "agent_linzhou_001",
      "memory_count": 12,
      "last_updated_at": "2026-06-02T20:00:00",
      "self_lesson_count": 4,
      "role_lesson_count": 6,
      "opponent_style_count": 2,
      "real_llm_game_count": 3,
      "target_real_llm_games": 10,
      "remaining_real_llm_games": 7,
      "real_llm_memory_ready": false
    }
  ],
  "include_test_data": false,
  "real_llm_memory_target_games": 10,
  "real_llm_memory_ready_count": 0,
  "real_llm_memory_total_agents": 20
}
```

### `GET /api/memory/real-llm-preflight`

只读接口，不触发真实 LLM 调用。用于在执行“每个 Agent 10 局真实 LLM memory”前展示固定计划、当前覆盖缺口和安全确认要求。

固定标准：`preset_20`、12 人局、`target_agent_games=10`、`max_days=10`、`max_workers=1`。在 20 个 Agent / 12 人局下，系统需要计划 `17` 局，才能保证每个 Agent 至少入场 10 局。

```json
{
  "configured": true,
  "use_real_llm": true,
  "agent_pool": "preset_20",
  "agent_roster_size": 20,
  "player_count": 12,
  "target_agent_games": 10,
  "required_games": 17,
  "max_days": 10,
  "max_workers": 1,
  "schedule_strategy": "balanced",
  "min_scheduled_agent_games": 10,
  "max_scheduled_agent_games": 11,
  "agent_memory_target_met_by_schedule": true,
  "current_min_real_llm_games": 0,
  "current_max_real_llm_games": 0,
  "ready_agent_count": 0,
  "pending_agent_count": 20,
  "total_remaining_agent_games": 200,
  "external_api_call_required": true,
  "safety_confirmation_required": true,
  "no_auto_execute": true,
  "command": "cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10",
  "llm_status": {
    "configured": true,
    "mode": "real",
    "model_name": "deepseek-v4-flash",
    "total_tokens": 0,
    "estimated_cost": 0
  },
  "agent_statuses": [
    {
      "agent_id": "agent_linzhou_001",
      "name": "林舟",
      "current_real_llm_games": 0,
      "target_real_llm_games": 10,
      "remaining_real_llm_games": 10,
      "scheduled_games": 10,
      "real_llm_memory_ready": false
    }
  ]
}
```

### `GET /api/memory/agents/{agent_id}`

查询参数：`memory_type`、`role`、`limit`、`offset`。

返回：`memory_id`、`memory_type`、`source_role`、`content`、`confidence`、`importance`、`usage_count`、`last_used_at`、`metadata`。

### `GET /api/memory/agents/{agent_id}/usage`

返回该 Agent 的 memory usage：`memory_id`、`game_id`、`decision_event_id`、`usage_type`、`score`、`created_at`。

## 七、LLM 与 Reports API（真实 LLM 展示新增）

### `GET /api/llm/status`

不触发外部 API 调用，仅返回当前运行时配置和累计统计。

```json
{
  "configured": true,
  "mode": "real",
  "model_name": "deepseek-v4-flash",
  "base_url": "https://api.deepseek.com",
  "llm_call_count": 12,
  "total_tokens": 34000,
  "estimated_cost": 0.0123,
  "average_latency_ms": 2500
}
```

### `GET /api/reports`

查询参数：`real_llm_only`、`demo_standard_only`、`limit`。

默认 `real_llm_only=true` 且 `demo_standard_only=true`，只返回 `backend/reports/batch_*_metrics.json` 中 `experiment_config.use_real_llm=true` 且符合标准 Demo 证据的报告：`game_count>=3`、`success_count>=3`、`failure_count=0`、`max_days=10`、`max_workers=1`。前端 Reports 页可切换显示 FakeLLM / Offline 报告。

返回中的 `reports` 会按 `generated_at` 倒序；当历史报告只保留紧凑时间戳（如 `20260603_165249`）时，后端会同时返回：
- `generated_at`：归一化后的 ISO 时间，供前端排序和展示。
- `generated_at_raw`：原始报告时间戳，供审计或回溯文件名。

返回：

```json
{
  "reports": [
    {
      "report_id": "batch_20260602_200138",
      "generated_at": "2026-06-02T20:01:38",
      "generated_at_raw": "20260602_200138",
      "use_real_llm": true,
      "model_name": "deepseek-v4-flash",
      "game_count": 3,
      "success_count": 3,
      "failure_count": 0,
      "completed_game_count": 3,
      "max_days": 10,
      "max_workers": 1,
      "target_agent_games": 0,
      "min_scheduled_agent_games": 1,
      "agent_memory_target_met_by_schedule": null,
      "demo_standard": true,
      "win_metrics": { "avg_days": 2.3 },
      "agent_quality": { "fallback_rate": 0.01 },
      "memory_metrics": { "memory_usage_count": 25 },
      "governance_metrics": {
        "reviewed_games": 3,
        "private_info_leak_count": 0,
        "info_leak_check_passed": true,
        "private_info_leak_examples": []
      },
      "real_llm_runtime": {
        "use_real_llm": true,
        "api_key_configured": true,
        "ready_for_real_llm": true,
        "model_name": "deepseek-v4-flash",
        "base_url": "https://api.deepseek.com",
        "fail_fast_enforced": true
      },
      "event_metrics": { "discussion_count": 9 },
      "cost_metrics": {
        "total_prompt_tokens": 80000,
        "total_completion_tokens": 40000,
        "total_tokens": 120000,
        "llm_call_count": 180,
        "estimated_cost": 0.08,
        "avg_llm_latency": 2300
      },
      "total_prompt_tokens": 80000,
      "total_completion_tokens": 40000,
      "total_tokens": 120000,
      "llm_call_count": 180,
      "estimated_cost": 0.08,
      "avg_llm_latency": 2300,
      "fallback_count": 1,
      "invalid_action_count": 0,
      "memory_usage_count": 25,
      "info_leak_check_passed": true,
      "has_markdown": true,
      "has_leaderboard": true,
      "top_agents": []
    }
  ],
  "real_llm_only": true,
  "demo_standard_only": true,
  "real_count": 1,
  "real_demo_count": 1,
  "offline_count": 10,
  "llm_status": { "configured": true, "mode": "real" },
  "excellence_status": {
    "generated_at": "2026-06-04T13:40:00",
    "ci": {
      "mode": "ci",
      "score": 100,
      "level": "outstanding",
      "minimum_score": 90,
      "passed": true,
      "failed_count": 0,
      "failed_checks": [],
      "summary": "通过",
      "headline": "ci 100.00/90.00 · 0 阻塞"
    },
    "acceptance": {
      "mode": "acceptance",
      "score": 95,
      "level": "outstanding",
      "minimum_score": 95,
      "passed": false,
      "failed_count": 2,
      "failed_checks": [
        {
          "check_id": "real_llm_demo_artifact",
          "detail": "latest real report runtime attestation missing"
        },
        {
          "check_id": "real_llm_memory_artifact",
          "detail": "info_leak_check_passed!=true (3 leaks)"
        }
      ],
      "summary": "未通过",
      "headline": "acceptance 95.00/95.00 · 2 项阻塞"
    }
  }
}
```

`governance_metrics.private_info_leak_examples` 在 `private_info_leak_count>0` 时返回最多若干条样本，每条包含：

| 字段 | 类型 | 说明 |
|------|------|------|
| game_id | string | 泄露样本所属对局 |
| review_path | string | 生成样本的 agent review 文件路径 |
| player_id | string | 触发样本的玩家 |
| role | string | 该玩家角色 |
| day | integer | 发生天数 |
| phase | string | 发生阶段 |
| detail | string | 命中的泄露规则或说明 |
| evidence | string | 对应 public_message 片段 |

前端 Reports 页必须把 `info_leak_check_passed=false` 显示为需复核，并在样本存在时展示样本证据。旧报告可能只有 `private_info_leak_count` 而没有 examples，此时只能展示计数。

`real_llm_runtime` 用于真实 LLM artifact 证据链，不包含密钥值，只表示生成报告时真实 LLM 预检是否通过：
- `api_key_configured=true` — 进程可读取 `LLM_API_KEY` / `OPENAI_API_KEY` / `DEEPSEEK_API_KEY` 之一。
- `ready_for_real_llm=true` — `use_real_llm=true` 且真实 LLM fail-fast 预检已通过。
- `fail_fast_enforced=true` — 缺少 API Key 时会拒绝运行，不允许静默降级为 FakeLLM。

`excellence_status` 是 `/api/reports` 的统一验收摘要来源，供 Live 首页与 Reports 首页共用，禁止前端自行拼装“验收通过”结论：
- `ci`：代码级门禁摘要，只反映测试、构建、静态规则和文档契约。
- `acceptance`：答辩证据门禁摘要，会直接复用 `scripts/check_excellence.py --mode acceptance` 的真实规则。
- `failed_checks[]`：每项至少包含 `check_id` 和 `detail`，前端应直接展示阻塞原因，不得将失败状态包装为 `100/100` 或“已就绪”。

用于扩展“每个 Agent 10 局真实 LLM memory”的固定命令：

```bash
cd backend && python3 scripts/run_batch_games.py \
  --use-real-llm \
  --confirm-real-llm-cost-and-writes \
  --agent-pool preset_20 \
  --target-agent-games 10 \
  --max-workers 1 \
  --max-days 10
```

该命令会自动把 `num_games` 从默认值提升到满足 20 个 preset Agent、12 人局、每个 Agent 至少入场 10 局的最小局数，即 17 局。真实 LLM 批量运行会调用外部 API 并产生费用，必须在人工确认后执行。
