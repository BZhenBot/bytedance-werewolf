# Stage 3 Report: Events / Debug API 完善

## 1. 本轮目标

将 `GET /api/games/{id}/events` 返回格式标准化为契约 GameEvent 结构；确认 `GET /api/games/{id}/debug` 与 DebugInfo 契约对齐。

## 2. 阶段开始前状态

- events/debug 两个路由均已实现（Stage 1 验证）
- events 返回原始日志条目（字段名不标准：`event_type`/`timestamp` vs `type`/`created_at`）
- debug 返回字段基本匹配 DebugInfo 契约

## 3. 本阶段修改

| 文件 | 类型 | 说明 |
|------|------|------|
| backend/src/api/app.py | 修改 | 新增 `_normalize_event()` 将原始日志转换为契约 GameEvent 格式；更新 events 路由 |
| backend/tests/test_api_contract.py | 修改 | 新增 6 个测试（events 标准化格式、visibility filter、limit、debug 契约字段） |

## 4. API 变化

| 接口 | 变更 | 说明 |
|------|------|------|
| GET /api/games/{id}/events | 行为修改 | 返回格式从原始日志改为标准 GameEvent（event_id、type、visibility、payload、created_at 等） |
| GET /api/games/{id}/debug | 无变化 | 已对齐契约，无修改 |

## 5. GameEvent 标准化规则

原始日志条目通过 `_normalize_event()` 转换为：

- `event_id`: `{game_id}_event_{index}`
- `type`: 从 `type` 或 `event_type` 字段提取
- `visibility`: 根据事件类型推导（speech/vote → public，night_action → private，fallback → debug）
- `payload`: 标准字段之外的所有字段打包进 payload
- `created_at`: 从 `timestamp` 字段提取

## 6. 测试结果

```bash
# 全量测试
# 结果: 256 passed, 1 skipped, 0 failed in 7.59s

# 新增测试 (6 passed)
# GET /api/games/{id}/events — 标准化格式、visibility filter、limit、不存在游戏
# GET /api/games/{id}/debug — 契约字段、不存在游戏
```

## 7. 手动验收

1. `POST /api/games` → 201, game created
2. `POST /api/games/{id}/step` ×4 → events generated
3. `GET /api/games/{id}/events` → returns normalized GameEvent[] with event_id/type/visibility/payload/created_at
4. `GET /api/games/{id}/events?visibility=public` → only public events
5. `GET /api/games/{id}/debug` → returns fallback_count/memory_write_count/agent_action_count/warnings/last_agent_action

## 8. 风险与限制

| 风险 | 等级 | 说明 | 缓解 |
|------|------|------|------|
| visibility 推导不完整 | 低 | 部分事件类型未映射到 visibility | 无对应事件类型生成，暂不暴露 |
| 旧 events 格式不兼容 | 低 | 前端如直接访问原始字段可能受影响 | 前端当前使用 WebSocket events，非 REST events |

## 9. Codex Review 结论

- 第一轮 Codex Review: Changes requested（6 个问题: 2 阻塞 + 1 高优 + 2 中优 + 1 低优）
  1. **阻塞**: `type` 未映射到契约枚举（如 `game_start` → `game_created`）
  2. **阻塞**: `raw.payload` 被丢弃
  3. **高优**: `actor_id` 未覆盖 `speaker_id`/`voter_id`/`actor`/`shooter_id`/`hunter`
  4. **中优**: `created_at` 可能返回 float 而非 ISO string
  5. **中优**: 测试仅验证字段存在，未验证契约语义
  6. **低优**: debug 返回额外 `game_id`（保留，其他接口也返回）

### Round 1 修复

| 问题 | 修复方式 | 状态 |
|------|----------|------|
| type 映射 | 新增 `_INTERNAL_TO_CONTRACT_TYPE` 映射表，未知类型 fallback 为 `system` | 已修复 |
| payload 丢弃 | `payload` 从 standard_keys 移除；合并 `raw.payload` + 非标准字段 | 已修复 |
| actor_id 覆盖 | `_ACTOR_KEY_CANDIDATES` 按优先级查找 8 种可能的 actor 字段名 | 已修复 |
| created_at 格式 | float/int 时间戳自动转换为 `datetime.fromtimestamp().isoformat()` | 已修复 |
| 测试语义 | 断言 `type` 属于契约枚举、`visibility` 属于枚举、`created_at` 为 str | 已修复 |
| debug game_id | 保留不变（envelope 字段，不影响契约兼容） | 无需修复 |

已达到 max 2 rounds 限制，等待用户确认。
