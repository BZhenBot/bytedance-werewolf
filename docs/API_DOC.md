# AI狼人杀多智能体系统 - API文档

## 1. 概述

本API提供狼人杀游戏的完整操作接口，包括游戏管理、玩家操作、AI操作和实时通信。

### 1.1 基础URL

- 开发环境: `http://localhost:8000`
- 生产环境: `http://your-domain.com`

### 1.2 认证

当前版本不要求认证，所有接口均可直接访问。

### 1.3 错误响应

```json
{
  "error": "错误描述"
}
```

---

## 2. 游戏管理

### 2.1 开始新游戏

**POST** `/api/games/start`

开始一局新的狼人杀游戏

**请求参数**:

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| player_count | int | 否 | 12 | 玩家数量（支持12人局） |

**成功响应** (200):

```json
{
  "game_id": "abc123",
  "player_ids": ["player_1", "player_2", ...],
  "phase": "night",
  "message": "游戏已开始"
}
```

### 2.2 获取游戏列表

**GET** `/api/games`

获取当前所有活跃游戏

**成功响应** (200):

```json
{
  "games": [
    {
      "game_id": "abc123",
      "phase": "day",
      "alive_count": 10,
      "total_count": 12
    }
  ]
}
```

### 2.3 获取游戏状态

**GET** `/api/games/{game_id}`

获取指定游戏的详细状态

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**成功响应** (200):

```json
{
  "game_id": "abc123",
  "phase": "day",
  "day_count": 2,
  "alive_players": ["player_1", "player_2", ...],
  "eliminated_players": ["player_3"],
  "vote_results": {"player_1": 3, "player_2": 2},
  "public_info": {...}
}
```

### 2.4 结束游戏

**DELETE** `/api/games/{game_id}`

结束指定游戏并清理资源

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**成功响应** (200):

```json
{
  "success": true,
  "message": "游戏已结束"
}
```

---

## 3. 游戏操作

### 3.1 推进阶段

**POST** `/api/games/{game_id}/advance`

推进游戏到下一个阶段

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**成功响应** (200):

```json
{
  "success": true,
  "phase": "day",
  "eliminated": ["player_5"],
  "message": "夜晚结束，出局玩家: player_5"
}
```

### 3.2 夜晚行动

**POST** `/api/games/{game_id}/night/action`

执行夜晚行动（狼人刀杀、预言家查验等）

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**请求参数**:

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| player_id | string | 是 | 执行行动的玩家ID |
| action | string | 是 | 行动类型（kill/check/heal/poison/guard） |
| target_id | string | 否 | 目标玩家ID |

**成功响应** (200):

```json
{
  "success": true,
  "message": "狼人选择刀杀 player_5",
  "action": "kill",
  "target": "player_5",
  "player": "player_1"
}
```

### 3.3 投票

**POST** `/api/games/{game_id}/vote`

进行投票

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**请求参数**:

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| voter_id | string | 是 | 投票者ID |
| target_id | string | 是 | 投票目标ID |

**成功响应** (200):

```json
{
  "success": true,
  "message": "player_1 投票给 player_5"
}
```

---

## 4. AI操作

### 4.1 AI夜晚行动

**POST** `/api/games/{game_id}/ai/act`

让AI执行夜晚行动

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**请求参数**:

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| player_id | string | 是 | AI玩家ID |

**成功响应** (200):

```json
{
  "success": true,
  "player_id": "player_1",
  "action": "kill",
  "target": "player_5"
}
```

### 4.2 AI发言

**POST** `/api/games/{game_id}/ai/speak`

让AI进行发言

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**请求参数**:

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| player_id | string | 是 | AI玩家ID |

**成功响应** (200):

```json
{
  "success": true,
  "player_id": "player_1",
  "speech": "我是平民，昨晚没有任何信息..."
}
```

### 4.3 AI投票

**POST** `/api/games/{game_id}/ai/vote`

让AI进行投票

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**请求参数**:

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| player_id | string | 是 | AI玩家ID |

**成功响应** (200):

```json
{
  "success": true,
  "message": "player_1 投票给 player_5"
}
```

---

## 5. 日志与分析

### 5.1 获取游戏日志

**GET** `/api/games/{game_id}/logs`

获取游戏的完整日志记录

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |

**成功响应** (200):

```json
{
  "game_id": "abc123",
  "logs": [
    {
      "timestamp": "2024-01-01T00:00:00",
      "event_type": "game_start",
      "game_id": "abc123",
      "player_ids": ["player_1", ...],
      "role_assignments": {...}
    }
  ]
}
```

---

## 6. WebSocket实时通信

### 6.1 连接游戏

**WebSocket** `/ws/games/{game_id}`

连接到游戏的实时状态推送

**连接方式**:

```javascript
const ws = new WebSocket(`ws://localhost:8000/ws/games/${game_id}`);

ws.onopen = () => {
  ws.send(JSON.stringify({ action: 'subscribe' }));
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(data);
};
```

**事件类型**:

| 事件 | 描述 | 数据内容 |
|------|------|----------|
| initial_state | 初始状态 | 游戏当前状态 |
| subscribed | 订阅成功 | 确认消息 |
| game_start | 游戏开始 | 玩家列表 |
| night_action | 夜晚行动 | 行动类型、目标 |
| vote | 投票 | 投票者、目标 |
| phase_change | 阶段变化 | 当前阶段 |
| night_end | 夜晚结束 | 出局玩家 |
| vote_end | 投票结束 | 出局玩家 |
| speech | 发言 | 发言者、内容 |
| game_end | 游戏结束 | 获胜方 |

**消息格式**:

```json
{
  "event_type": "night_action",
  "game_id": "abc123",
  "data": {
    "action": "kill",
    "target": "player_5",
    "player": "player_1"
  },
  "timestamp": 1704067200
}
```

---

## 7. 玩家信息

### 7.1 获取玩家信息

**GET** `/api/games/{game_id}/player/{player_id}`

获取指定玩家的信息

**路径参数**:

| 参数 | 类型 | 描述 |
|------|------|------|
| game_id | string | 游戏ID |
| player_id | string | 玩家ID |

**成功响应** (200):

```json
{
  "player_id": "player_1",
  "info": {
    "player_id": "player_1",
    "role": "werewolf",
    "alive": true,
    "team": "werewolf"
  },
  "partial_info": {
    "player_id": "player_1",
    "own_role": "werewolf",
    "alive_players": [...],
    "eliminated_players": [...],
    "phase": "night",
    "round_number": 1,
    "werewolf_team": ["player_1", "player_2", ...]
  }
}
```

---

## 8. 错误码

| 错误码 | 描述 |
|--------|------|
| 400 | 请求参数错误 |
| 404 | 游戏不存在 |
| 405 | 方法不允许 |
| 500 | 服务器内部错误 |

---

## 附录

### A. 角色列表

| 角色 | 值 | 阵营 |
|------|------|------|
| 狼人 | werewolf | 狼人阵营 |
| 预言家 | seer | 好人阵营 |
| 女巫 | witch | 好人阵营 |
| 猎人 | hunter | 好人阵营 |
| 守卫 | guard | 好人阵营 |
| 平民 | villager | 好人阵营 |

### B. 游戏阶段

| 阶段 | 值 | 描述 |
|------|------|------|
| 夜晚 | night | 夜晚行动阶段 |
| 白天 | day | 白天讨论阶段 |
| 投票 | vote | 投票阶段 |
| 裁决 | judgement | 裁决阶段 |
| 结束 | game_over | 游戏结束 |

### C. 行动类型

| 行动 | 值 | 适用角色 |
|------|------|----------|
| 刀杀 | kill | 狼人 |
| 查验 | check | 预言家 |
| 解药 | heal | 女巫 |
| 毒药 | poison | 女巫 |
| 守护 | guard | 守卫 |