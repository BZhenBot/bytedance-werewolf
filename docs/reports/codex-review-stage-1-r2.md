**审查结论：Changes requested**

发现 1 个仍未关闭的 Blocking Issue。

**Blocking**
- [frontend/src/App.js](/Users/canghai/workspace/study/bytesdance-werewolf/frontend/src/App.js:163): Error Banner 只渲染在 `gameState?.game_id || useMockData` 分支内，初始页分支没有渲染错误。  
  这意味着最关键的失败路径仍然不可见：用户在初始页点击“开始游戏”，如果后端不可用或 `POST /api/games/start` 返回错误，[useGameState.js](/Users/canghai/workspace/study/bytesdance-werewolf/frontend/src/hooks/useGameState.js:78) 会设置 `error`，但因为 `gameState` 仍为 `null` 且 `useMockData=false`，页面进入 [App.js](/Users/canghai/workspace/study/bytesdance-werewolf/frontend/src/App.js:274) 的初始页分支，红色 Banner 不会显示。第一轮第 4 项“前端 API 错误被吞掉”因此只对已进入游戏页后的错误生效，未覆盖创建游戏失败/后端不可用。

**5 项回归核对**
- 阶段报告与 diff：已基本对齐。
- API 契约矛盾：`events/debug` 状态与迁移表已修正。
- `player_count` 静默回退：已改为 400，核心行为已修复。
- 前端 API 错误：未完全修复，见 Blocking。
- WebSocket 硬编码：已从 `REACT_APP_API_BASE_URL` 派生。

**次要问题**
- [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:131): `actual_roles = body.roles` 赋值后未使用；同时注释写“JSON body 优先于 query param”，实际代码是 query param 覆盖 body。建议清理，避免后续误读。

未运行测试；本轮基于指定文件 diff 与源码审查。
