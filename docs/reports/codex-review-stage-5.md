# Codex Review Result: Stage 5 — Round 1

**审查结论：3 个问题（2 P1 阻塞 + 1 P2 非阻塞），需要修复。**

## P1 阻塞问题

1. **[P1] AI 调用参数绑定不匹配** (frontend/src/hooks/useGameState.js:82-85)
   - 前端在 JSON body 中发送 `player_id`，但后端声明为 query 参数
   - 修复：`ENDPOINTS.aiAct/aiSpeak/aiVote` 接受 `playerId` 并拼接到 URL query string

2. **[P1] Auto-night 狼人讨论日志崩溃** (backend/src/api/app.py:716)
   - `game_logger.game_logs[game_id]` 不存在，GameLogger 属性是 `.logs`
   - 修复：改用 `game_logger._log(game_id, discussion_event)`

## P2 非阻塞问题

3. **[P2] Events 端点遗漏交互事件** (backend/src/api/app.py:944)
   - `/events` 只从 GameLogger 读取，但 `ai_action`/`ai_speak` 等只记录到 `engine.state.history`
   - 修复：合并 `engine.state.history` 和 GameLogger 事件，去重排序

## 修复状态

| 问题 | 修复方式 | 状态 |
|------|----------|------|
| P1 - player_id query param | ENDPOINTS 接受 playerId 参数 | 已修复 |
| P1 - GameLogger crash | 使用 `_log()` 方法 | 已修复 |
| P2 - Engine history missing | 合并两个事件源 | 已修复 |

测试结果：260 passed, 1 skipped；前端编译成功。

---

# Codex Review Result: Stage 5 — Round 2

**审查结论：2 个新问题发现（1 P1 + 1 P2），已全部修复。**

## P1 阻塞问题

1. **[P1] role_assignment 事件泄露角色** (backend/src/api/app.py:863)
   - `role_assignment` 映射为 `system` → 默认 `public` 可见，payload 含 `role` 字段
   - 修复：改为独立 `role_assignment` 类型，标记为 `debug` 可见性

## P2 非阻塞问题

2. **[P2] History 去重键丢失事件** (backend/src/api/app.py:956-959)
   - engine history 事件无 `event_type`/`timestamp`，去重键为 `_`
   - 修复：使用 `type + round_number + phase + player_id` 组合键

## 修复状态

| 问题 | 修复方式 | 状态 |
|------|----------|------|
| P1 - 角色泄露 | role_assignment → debug 可见性 | 已修复 |
| P2 - 去重丢失 | 组合键去重 | 已修复 |

最终测试：260 passed, 1 skipped，0 阻塞问题。
