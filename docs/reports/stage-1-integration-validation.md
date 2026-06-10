# Stage 1 Report: 端到端联调验收

## 1. 本轮目标

验证当前项目是否真正能完成前后端最小联调闭环，修复发现的阻塞问题。

## 2. 阶段开始前状态

- 分支: `cleanup/project-polish`，工作区包含多文件改动（来自前序开发迭代：Agent Harness、Memory、批量游戏等）
- 后端: 242 测试用例（含新增 Harness 测试），已实现 `POST /api/games/start`、`GET /api/games/{id}`、`POST /api/games/{id}/advance`、`GET /api/games/{id}/events`、`GET /api/games/{id}/debug`、`GET /api/games` 等路由
- 前端: React 18 CRA + Tailwind，支持 `useMockData` / 真实 API 双模式
- `shared/api-contract.md`: 标记 events/debug API 为"TODO — 未实现"，但实际已实现；迁移表与正文矛盾
- 前端使用旧接口路径 (`/start`, `/advance`)，非标准契约接口 (`/api/games`, `/step`)
- 已知问题：player_count 静默回退、WebSocket 硬编码、前端错误被吞掉

## 3. 本阶段修改（含 Codex Review 修复）

| 文件 | 类型 | 说明 |
|------|------|------|
| shared/api-contract.md | 修改 | 修正 events/debug API 状态标记；删除重复 debug 段落；更新迁移表 |
| backend/src/api/app.py | 修改 | player_count 不支持时返回 HTTP 400 而非静默回退 12 人 |
| frontend/src/hooks/useGameState.js | 修改 | WebSocket URL 从 `REACT_APP_API_BASE_URL` 派生（修复硬编码） |
| frontend/src/hooks/useGameState.js | 修改 | 所有 fetch 增加 `response.ok` 检查、`data.error` 检查、`error` state；暴露 `clearError` |
| frontend/src/App.js | 修改 | 增加 Error Banner UI 组件，显示 `error` state 并提供关闭按钮 |
| docs/reports/stage-1-integration-validation.md | 新增 | Stage 1 阶段报告 |
| docs/reports/codex-review-prompt-stage-1.md | 新增 | Codex Review Prompt |
| docs/reports/codex-review-stage-1.md | 新增 | Codex Review 报告（含 Codex 完整审查结果） |
| scripts/codex_review.sh | 新增 | Codex Review 自动执行脚本 |

注：工作区中存在的前序开发改动（Agent Harness、Memory、Batch Games、tests 等）不属于 Stage 1 范围，其 diff 已存在于 `cleanup/project-polish` 分支中。

## 4. Codex Review Blocking Issues 修复

| 问题 | 修复方式 | 状态 |
|------|----------|------|
| player_count 静默回退 | 改为 FastAPI HTTPException(400)，返回中文错误信息 | 已修复 |
| WebSocket 硬编码 URL | 从 API_BASE 派生 ws/wss 协议和 host | 已修复 |
| 前端 API 错误被吞掉 | 所有 fetch 增加错误检查 + error state + UI Banner | 已修复 |
| 契约迁移表矛盾 | 迁移表 events/debug 改为"已实现"；删除重复 debug 段落 | 已修复 |
| 报告不反映真实 diff | 本报告更新，说明 pre-existing diff 与 Stage 1 改动的区别 | 已修复 |

## 5. API 变化

无新增接口。一例行为变更：

| 接口 | 变更 | 说明 |
|------|------|------|
| POST /api/games/start | 行为修改 | player_count 非法时返回 400 错误而非静默创建 12 人局 |

## 6. 前端影响

- `useGameState.js`: 新增 `error` state 和 `clearError()`，WebSocket 使用可配置地址
- `App.js`: 新增 Error Banner，在 Mock Warning 上方显示

## 7. 后端影响

- `app.py`: `start_game` 路由对不支持 player_count 返回 400 而非静默回退

## 8. 测试结果

```bash
# 后端测试 (cd backend && python -m pytest tests/ -v)
# 结果: 242 passed, 1 skipped, 0 failed in 7.50s

# 前端构建 (cd frontend && npm run build)
# 结果: Compiled successfully (4 lint warnings, 0 errors)
```

## 9. 手动验收路径

1. 启动 backend：`cd backend && python -m src.api.app`
2. 启动 frontend：`cd frontend && npm start`
3. 打开 http://localhost:3000
4. 点击 "开始游戏" → 创建 12 人游戏
5. 测试非法 player_count：`curl -X POST localhost:8000/api/games/start -d '{"player_count":6}'` → 返回 400 错误
6. 页面显示玩家列表、Phase 进度
7. 点击推进阶段 → 状态更新
8. events/debug API 可调用
9. Mock Mode 黄色警告条显示
10. 后端不可用时前端应显示错误提示（红色 Banner）

## 10. 风险与限制

| 风险 | 等级 | 说明 | 缓解 |
|------|------|------|------|
| 前端使用旧接口路径 | 低 | `/start` 替代 `/api/games`，`/advance` 替代 `/step` | Stage 2 将统一 |
| 前端 lint 警告 | 低 | 4 个 unused-vars 警告 | 不影响功能，Stage 4 清理 |
| 前端 .env 需手动复制 | 低 | .env.example 已提供 | README 已说明 |
| 契约接口 `/api/games` 和 `/step` 未实现 | 中 | 前端使用旧接口 | Stage 2 优先级最高 |

## 11. 未完成项

- `POST /api/games`（标准契约接口）未实现 → Stage 2
- `POST /api/games/{id}/step`（标准契约接口）未实现 → Stage 2
- 前端 API client 集中管理 → Stage 4

## 12. Codex Review 结论

- 第一轮 Codex Review: Changes requested（5 Blocking Issues）
- 第二轮 Codex Review: Changes requested（1 Blocking Issue — Error Banner 不覆盖初始页）
- 第三轮 Codex Review: **Approved**（无阻塞问题）
- 三轮共修复 6 个 Blocking Issues，全部已关闭

## 13. 下一步建议

**Stage 1 验收通过，建议进入 Stage 2：API 契约统一**。
