# 比赛交付报告

## 项目简介
AI 狼人杀 Multi-Agent Arena 是一个基于 FastAPI、React 和多 Agent Harness 的狼人杀比赛系统。当前交付重点是把实时对局、Agent 决策、长期记忆、历史回放和批量评测串成可演示闭环。

## 核心亮点
- `backend/src/db/` 新增 SQLite 持久化层，默认写入 `data/werewolf_arena.db`。
- `backend/src/agents/registry/` 提供 Agent 库，开局可选择参赛 Agent，角色仍由规则随机分配。
- `backend/src/logs/game_logger.py` 将结构化 JSON 日志同步写入 `game_events`。
- `backend/src/agents/harness/agent_harness.py` 记录 `agent_decision/action_repair/action_fallback`，并把长期记忆注入 prompt。
- `frontend/src/components/history/HistoryPage.js` 和 `frontend/src/components/memory/MemoryPage.js` 提供答辩演示入口。

## 技术架构
- 后端：FastAPI + GameEngine + AgentHarness + SQLAlchemy + SQLite。
- 前端：React 18 + tab 导航 + 实时观战/历史/记忆页面。
- 评测：`backend/scripts/run_batch_games.py` 生成 JSON 与 Markdown 报告。

## 数据库持久化能力
已实现表：`games`、`game_events`、`agent_definitions`、`game_agent_assignments`、`agent_memories`、`agent_memory_usage`，定义在 `backend/src/db/models.py`。初始化命令为 `cd backend && python3 -m src.db.init_db`。

## Agent 库与身份边界
`backend/src/agents/registry/default_agents.json` 维护可参赛 Agent。开局时 `seat/player_id` 与 `agent_id` 绑定并写入 `game_agent_assignments`；`role` 仍由 `RoleManager` 随机分配，不随 Agent 固定。`AgentHarness` 的长期记忆读写使用跨局 `agent_id`，避免把本局 `player_id` 或座位当作 memory key。

## 历史回放能力
History API 位于 `backend/src/api/app.py`：
- `/api/history/games`
- `/api/history/games/{game_id}`
- `/api/history/games/{game_id}/events`
- `/api/history/games/{game_id}/decisions`

## Agent Memory 管理能力
`backend/src/agents/harness/persistent_memory.py` 已支持 DB 优先读写，并保留 JSON 兼容。导入脚本：`backend/scripts/import_memory_json_to_db.py`。

## LLM 决策链路
`AgentHarness` 将 RolePolicy 改为 prompt 中的建议区域，LLM 合法 JSON 优先；失败时走 parser repair / fallback，并写入 `agent_decision`、`action_repair`、`action_fallback`。

## 投票与猎人规则
- `backend/src/game/game_engine.py` 支持投票弃票：`target=null`、`abstain`、`pass`、`弃票` 统一按弃票处理。
- 弃票写入 `vote` 事件，payload 包含 `is_abstain=true`，并进入 `vote_result.abstain_count`，但不计入任何玩家得票。
- 投票结算覆盖全部弃票、唯一最高票、平票、弃票与有效票混合、死亡玩家投票拦截、非法目标拦截。
- 猎人仅在被投票放逐后进入 `HUNTER_SHOOT` / `hunter_shoot` 阶段，可开枪带走一名合法存活玩家，也可 `pass` 不开枪。
- 当前规则不支持猎人夜间死亡或女巫毒杀后开枪，属于显式规则边界。

## 信息隔离机制
数据库保留完整数据；History API 默认 `public` 只返回 `visibility=public`。`debug` 视角才返回完整链路。前端 `GameTimelineViewer` 在 public 视角额外过滤 debug-only 事件。

## 批量评测能力
`backend/scripts/run_batch_games.py` 增加数据库与 memory 指标，生成：
- `reports/batch_{timestamp}_metrics.json`
- `reports/batch_{timestamp}_report.md`

报告额外包含 `event_metrics`：`vote_count`、`abstain_count`、`vote_result_count`、`vote_tie_count`、`hunter_shoot_count`。

## 前端演示入口
`frontend/src/App.js` 顶部新增：`Live Game`、`History`、`Agent Memory`、`Reports / Evaluation`。`frontend/src/components/AgentSelector.js` 在开局前展示 Agent 库并提交 `agent_ids`。

## 如何运行
```bash
cd backend
python3 -m src.db.init_db
uvicorn src.api.app:app --reload
```

```bash
cd frontend
npm start
```

## 如何初始化数据库
```bash
cd backend
python3 -m src.db.init_db
```

## 如何查看历史记录
运行一局后打开前端 `History` tab，或调用 `GET /api/history/games`。

## 如何运行批量评测
```bash
cd backend
python3 scripts/run_batch_games.py --num-games 10 --max-workers 2
```

## 测试情况
新增测试覆盖数据库初始化/事件过滤/Memory API/前端 public 过滤，以及投票弃票、平票、猎人被投票放逐后开枪/不开枪、事件入库。最终验收命令：`cd backend && python3 -m pytest -q`、`cd frontend && npm test -- --watchAll=false && npm run build`。

## 当前限制
- 当前未引入 Alembic；使用 `backend/src/db/init_db.py` 轻量建表。
- player 视角事件过滤以 `actor_id == player_id` 为基础，复杂接收人 ACL 可继续扩展 `recipients` 字段。
- Memory 高相似合并使用轻量文本相似度，未引入向量数据库。
- 成本估算目前保留字段，FakeLLM 模式下为 0。

## 后续方向
- 引入 Alembic 迁移。
- 为 `game_events` 增加 recipients ACL 字段。
- 增强 memory citation 检测，自动识别 reasoning 中显式引用的 memory。
- 增加基于数据库的战报聚合与可视化图表。

## 自由讨论阶段
- 已接入 `SPEECH -> DISCUSSION -> VOTE`。
- 讨论内容会进入事件流与后续投票提示。
