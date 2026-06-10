# Stage 4 Report: 前端切换真实 API

## 1. 本轮目标

将前端从旧接口路径（`/start`、`/advance`）切换到标准契约接口（`/api/games`、`/api/games/{id}/step`），并集中管理 API 端点定义。

## 2. 阶段开始前状态

- 前端 `useGameState.js` 使用 `POST /api/games/start` 和 `POST /api/games/{id}/advance`
- 每个 fetch 函数内硬编码 URL 拼接
- 无统一的 API 端点管理

## 3. 本阶段修改

| 文件 | 类型 | 说明 |
|------|------|------|
| frontend/src/api.js | 新增 | 集中式 API 模块：`ENDPOINTS` 常量 + `apiFetch` 包装函数 |
| frontend/src/hooks/useGameState.js | 重写 | 切换至标准契约端点；使用 `apiFetch` 消除重复错误处理代码 |

## 4. 端点变更

| 功能 | 旧路径 | 新路径 |
|------|--------|--------|
| 创建游戏 | POST /api/games/start | POST /api/games |
| 推进阶段 | POST /api/games/{id}/advance | POST /api/games/{id}/step |
| WebSocket | 手动拼接 ws/wss | 由 api.js 统一派生 |

## 5. 代码质量改进

- **DRY**: `apiFetch` 统一处理 `response.ok`、`data.error` 检查和错误抛出，7 个 fetch 函数从 ~10 行缩至 ~4 行
- **单一真相源**: 所有端点定义集中在 `api.js` 的 `ENDPOINTS` 对象中
- **KISS**: `api.js` 仅 28 行，无过度抽象

## 6. 测试结果

```bash
# 后端测试
# 结果: 256 passed, 1 skipped, 0 failed

# 前端构建
# 结果: Compiled successfully
```

## 7. 手动验收

1. `npm run build` → 编译成功
2. 启动 backend + frontend
3. 点击"开始游戏" → 调用 `POST /api/games`（201）
4. 游戏内点"推进阶段" → 调用 `POST /api/games/{id}/step`（200）
5. WebSocket 连接正常

## 8. 风险与限制

| 风险 | 等级 | 说明 | 缓解 |
|------|------|------|------|
| 前端 `startGame` 返回格式变化 | 低 | `/api/games` 返回 `{game_id, phase, day, players}`，旧 `/start` 返回 `{game_id, player_ids, phase, day_count, message}` | `handleStartGame` 只读取 `game_id`，不受影响 |

## 9. Codex Review 结论

- 第一轮 Codex Review: **Approved with comments**（0 阻塞问题）
- 非阻塞问题 1 个：`gameLogs` 指向 `/api/games/{id}/logs` 而非契约的 `/events`

### 修复

| 问题 | 修复方式 | 状态 |
|------|----------|------|
| gameLogs 使用非契约端点 | 改为 `gameEvents` → `GET /api/games/{id}/events`，消费 `data.events` | 已修复 |

## 10. 下一步建议

Stage 4 验收通过。是否进入 Stage 5：复盘报告？
