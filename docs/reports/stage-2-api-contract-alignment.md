# Stage 2 Report: API 契约统一

## 1. 本轮目标

实现标准契约接口 `POST /api/games` 和 `POST /api/games/{id}/step`，使后端路由与 `shared/api-contract.md` 完全对齐，同时保持旧接口向后兼容。

## 2. 阶段开始前状态

- 契约定义 4 个核心接口，其中 events/debug 已实现，但 create/step 使用替代路由（`/start`、`/advance`）
- 前端通过 `useGameState.js` 调用旧接口路径
- 迁移表标记 create(P1) 和 step(P2) 为未完成

## 3. 本阶段修改

| 文件 | 类型 | 说明 |
|------|------|------|
| backend/src/api/app.py | 修改 | 新增 `POST /api/games`（201）和 `POST /api/games/{id}/step`（200）契约接口 |
| shared/api-contract.md | 修改 | 更新 create/step 接口说明为"已实现"；迁移表全部标记完成 |
| backend/tests/test_api_contract.py | 新增 | 8 个测试用例覆盖新接口和旧接口兼容性 |

## 4. API 变化

| 接口 | 变更 | 说明 |
|------|------|------|
| POST /api/games | 新增 | 标准契约创建对局，返回 201 + `{game_id, phase, day, players}` |
| POST /api/games/{id}/step | 新增 | 标准契约推进一步，复用 advance_phase 逻辑 |
| POST /api/games/start | 保留 | 旧接口保持兼容，返回格式不变 |
| POST /api/games/{id}/advance | 保留 | 旧接口保持兼容，`/step` 直接委托给它 |

## 5. 前端影响

无。前端仍使用旧接口路径，Stage 4 将统一更新。

## 6. 后端影响

- `app.py`: 新增 2 个路由函数，`step_phase` 是 `advance_phase` 的薄包装

## 7. 测试结果

```bash
# 全量测试
# 结果: 250 passed, 1 skipped, 0 failed in 7.62s

# 新增契约测试 (8 passed)
# POST /api/games (201) — 有效 player_count、默认值、无效 player_count (400)
# POST /api/games/{id}/step — 正常推进、不存在的游戏
# 旧接口兼容 — /start、/advance 仍可正常调用
```

## 8. 手动验收

1. `POST /api/games` with `{"player_count":12}` → 201, returns game_id
2. `POST /api/games` with `{"player_count":6}` → 400, "不支持的人数"
3. `POST /api/games/{id}/step` → 200, phase advances
4. `POST /api/games/start` → 200, old endpoint still works
5. `POST /api/games/{id}/advance` → 200, old endpoint still works

## 9. 迁移表（最终状态）

| 契约接口 | 实际接口 | 状态 |
|------|------|------|
| POST /api/games | POST /api/games | 已实现 |
| POST /api/games/{id}/step | POST /api/games/{id}/step | 已实现 |
| GET /api/games/{id}/events | GET /api/games/{id}/events | 已实现 |
| GET /api/games/{id}/debug | GET /api/games/{id}/debug | 已实现 |

## 10. 风险与限制

| 风险 | 等级 | 说明 | 缓解 |
|------|------|------|------|
| 前端未切换新接口 | 低 | 仍使用 `/start`、`/advance` | Stage 4 统一 |
| httpx 版本降级 | 低 | 为兼容 starlette TestClient 降至 0.27.x | 不影响生产 |

## 11. 未完成项

- 前端切换到新契约接口 → Stage 4
- 前端 API client 集中管理 → Stage 4

## 12. Codex Review 结论

- 第一轮 Codex Review: Changes requested（3 Blocking Issues）
  1. `/step` 返回旧 `advance` 结构而非 `GameState`
  2. 测试锁定了旧响应结构
  3. 契约示例 `player_count: 6` 与实际不符，`mode`/`roles` 未说明

- 第二轮 Codex Review: Changes requested（3 Blocking Issues）
  1. `/step` 仍返回 `visible_state` 而非契约 `GameState`（字段不匹配：`alive_players` vs `players` 等）
  2. 测试断言非契约字段（`alive_players`、`public_history`）
  3. 迁移表写"返回 GameState"但实际未对齐

### 修复汇总

| 问题 | 修复方式 | 状态 |
|------|----------|------|
| /step 返回结构 | 新增 `_build_game_state()` 构建完整契约 GameState（players 数组、recent_events、status、round、debug 等） | 已修复 |
| 测试断言 | 测试验证 `game_id`、`phase`、`day`、`round`、`status`、`winner`、`players`、`recent_events`、`debug`；public 模式 role=null | 已修复 |
| 契约示例 | 修正 `player_count: 12`，添加 `roles`/`mode` 限制说明；迁移表标注实际状态 | 已修复 |

已达到 max 2 rounds auto-fix 上限，等待用户确认。
