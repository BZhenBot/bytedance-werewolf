**审查结论：有 1 个非阻塞问题，未发现阻塞问题。**

**非阻塞问题**

- [frontend/src/api.js](/Users/canghai/workspace/study/bytesdance-werewolf/frontend/src/api.js:6)：`gameLogs` 仍指向 `/api/games/{game_id}/logs`，该端点不在 `shared/api-contract.md` 的标准契约事件流中；契约定义的是 `GET /api/games/{game_id}/events`。后端当前保留了 `/logs`，所以不阻塞运行，但这违背“前端切换真实契约 API / API 契约是唯一真相源”的方向。建议改为 `gameEvents` 或将 `fetchGameLogs` 切到 `/events`，并按返回字段 `events` 消费。

**核对结果**

- 旧前端端点 `/api/games/start`、`/api/games/{id}/advance` 已从 `frontend/src` 清除。
- 创建游戏已切到 `POST /api/games`，推进阶段已切到 `POST /api/games/{id}/step`，与契约一致。
- `startGame` 返回格式变化目前不影响 `App.js`，调用方只读取 `result.game_id`，随后重新 `fetchGameState`。
- `apiFetch` 对 `response.ok`、FastAPI `detail`、业务层 `{ error }` 都有处理，当前端点可用。小瑕疵是 `detail` 若为 FastAPI validation array，错误文本可能不友好，但不是阻塞问题。
- WebSocket 路径仍符合契约，且通过 `API_BASE` 派生，未发现直接回归。

**测试说明**

本轮是静态审查，未重新运行后端测试或前端构建；报告中已有 `256 passed, 1 skipped` 和前端构建成功记录。
