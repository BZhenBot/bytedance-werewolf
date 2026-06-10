# Codex Review Report

## 1. Review Target

- Stage: Stage 1 端到端联调验收
- Report file: [docs/reports/stage-1-integration-validation.md](/Users/canghai/workspace/study/bytesdance-werewolf/docs/reports/stage-1-integration-validation.md:1)
- Diff scope: 当前工作区 tracked diff + 关键 untracked 文件。涉及 `README.md`、`CLAUDE.md`、`Makefile`、`shared/api-contract.md`、前后端源码、测试、脚本、CI/PR 模板等；不是报告声称的单文件契约更新。

## 2. Overall Verdict

Changes requested

## 3. Blocking Issues

| 问题 | 文件 | 影响 | 建议修复 |
|---|---|---|---|
| 阶段报告与实际 diff 严重不一致，报告称“仅更新 shared/api-contract.md / 前后端无修改”，但当前 diff 包含大规模后端 Agent、API、前端、测试、脚本改动 | [docs/reports/stage-1-integration-validation.md](/Users/canghai/workspace/study/bytesdance-werewolf/docs/reports/stage-1-integration-validation.md:15) | 阶段报告不可作为验收依据，无法证明 Stage 1 只做联调验证 | 更新报告，列出真实变更范围、风险、测试覆盖；或拆分/回退超出 Stage 1 的大规模 Agent 透明性改动 |
| API 契约自相矛盾：events/debug 段落标记“已实现”，迁移表仍写“未实现”；debug 段落重复且指向错误函数 | [shared/api-contract.md](/Users/canghai/workspace/study/bytesdance-werewolf/shared/api-contract.md:178) | 违反“API 契约唯一真相源”，Stage 2 基线不可信 | 修正迁移表，删除重复 debug 段落，确保实现状态、路由名、函数名一致 |
| `/api/games/start` 对不支持 player_count 静默回退到 12 人，未返回 warning/error，也未记录 fallback 事件 | [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:135) | silent fallback；用户请求 6 人局会得到 12 人局，前端/测试可能误判成功 | 改为 4xx 明确拒绝，或响应中返回显式 warning/fallback_reason，并记录事件 |
| 前端 API 错误仍被吞掉，仅 `console.error`，UI 无错误状态；Stage 1 重点项“是否有错误被前端吞掉”未通过 | [frontend/src/hooks/useGameState.js](/Users/canghai/workspace/study/bytesdance-werewolf/frontend/src/hooks/useGameState.js:16) | 后端失败、非 2xx、业务 error 不会反馈给用户，联调问题容易被掩盖 | 增加 `error` state，检查 `response.ok`，在 UI 展示失败信息；操作函数失败时返回结构化错误 |
| WebSocket 仍硬编码 `ws://localhost:8000`，没有跟随 `REACT_APP_API_BASE_URL` | [frontend/src/hooks/useGameState.js](/Users/canghai/workspace/study/bytesdance-werewolf/frontend/src/hooks/useGameState.js:128) | README/env 声称可配置 API 地址，但 WS 在非 localhost 或 Docker/代理环境失效 | 从 API_BASE 派生 ws/wss URL，写入前端 env 文档并测试 |

## 4. Non-blocking Issues

| 问题 | 文件 | 影响 | 建议修复 |
|---|---|---|---|
| `roles` body 字段被读取为 `actual_roles` 后未使用 | [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:131) | API 行为与请求体含义不一致，容易造成误解 | 删除未实现字段或完整支持自定义角色并更新契约 |
| Debug API 返回 `last_agent_action` 直接来自 `engine.state.history`，缺少明确序列化/过滤边界 | [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:774) | debug 端点可接受，但契约需明确仅 debug 可用；后续若复用到 public 有泄露风险 | 给 debug 路由补测试，确认 public state 不包含该字段 |
| `action_resolution_event` 日志写入异常被 `pass` 静默吞掉 | [backend/src/agents/harness/agent_harness.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/agents/harness/agent_harness.py:848) | 可观测性失败不可见，和 fallback 透明性目标冲突 | 至少写 warning 到 logger，避免完全静默 |
| Mock 环境变量已显式，但 README/AGENTS 中仍提到 `VITE_USE_MOCK`，实际 CRA 使用 `REACT_APP_USE_MOCK` | [AGENTS.md](/Users/canghai/workspace/study/bytesdance-werewolf/AGENTS.md:34) | 规范与实现不一致 | 统一为 CRA 当前变量，或说明 Vite 迁移前使用 `REACT_APP_*` |

## 5. API Contract Issues

当前契约不能接受为 Stage 1 产物：`events/debug` 实现状态前后冲突，debug 段落重复，`POST /api/games` 与 `/step` 仍是契约接口但未实现。若 Stage 1 只验收旧接口可用，需要在报告中明确“未达标准契约，仅验证现有旧接口闭环”。

## 6. Frontend Issues

Mock Mode 已改为显式 `REACT_APP_USE_MOCK=true` 并有 UI 标记，这是正向改动。但错误处理仍停留在 console，且 WebSocket 不使用可配置后端地址。前端不能证明“错误没有被吞掉”。

## 7. Backend Issues

后端测试通过，但 API 层引入了静默 player_count 回退。`events/debug` 返回 `{error: ...}` 而非 HTTP 404，也与契约中的正常错误语义不清晰。大规模 ActionParser/Harness 改动明显超出 Stage 1“联调验收”范围。

## 8. Memory / Fallback Risks

Agent fallback 增加了元数据和测试，但 API player_count fallback 没有进入统一 fallback 记录体系。`action_resolution_event` 写日志失败被静默吞掉，削弱透明性。

## 9. Privacy / Visibility Risks

当前自动测试覆盖 public/player/debug 基础视角，未发现直接 public 角色泄露。但新增 `events` 只按 `visibility` 字段过滤，默认缺失 visibility 当 public 处理；如果历史事件缺字段且含私有 payload，会有泄露风险。建议补充针对 private/debug event 的 API 过滤测试。

## 10. Test Gaps

我实际运行了：

```bash
cd backend && python3 -m pytest tests/ -v
# 242 passed, 1 skipped, 3 warnings

cd frontend && npm run build
# Compiled with warnings，4 个 eslint warning
```

缺口：没有前端交互自动化验证，没有 API events/debug 端点的契约级测试，没有 player_count 非法输入测试，没有前端错误展示测试。

## 11. Documentation Gaps

阶段报告不真实，必须重写。README 与 `.env.example` 基本一致，但 WebSocket 配置事实未覆盖。`shared/api-contract.md` 必须修正自相矛盾内容。

## 12. Suggested Patches

- 修正 `shared/api-contract.md`：删除重复 debug 段落，把迁移表中 events/debug 改为已实现。
- `start_game` 对不支持人数返回 `HTTPException(status_code=400, detail=...)`，不要静默改 12。
- `useGameState` 增加 `error`/`setError`，所有 fetch 检查 `response.ok` 和 `data.error`。
- 从 `REACT_APP_API_BASE_URL` 派生 WebSocket URL。
- 重写 Stage 1 报告，真实列出 diff scope、测试命令、未验证项和超范围改动。

## 13. Next-stage Recommendation

必须修复 blocking 后再进入下一阶段
