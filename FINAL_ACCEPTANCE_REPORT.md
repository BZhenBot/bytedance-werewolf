# Final Acceptance Report

- 验收时间：2026-05-26
- 结论：核心交付链路可用；真实 LLM API 已验证到 `SPEECH -> DISCUSSION -> VOTE` 主链路。
- 本轮新增验收重点：Agent 库选人、`seat/player_id/agent_id/role/memory` 边界、History assignment 记录与 public/debug 信息隔离。

## 实际验证结果
- `cd backend && python3 -m src.db.init_db`：成功，SQLite 表可初始化，并 seed `agent_definitions`。
- `cd backend && python3 -m pytest -q`：`301 passed, 1 skipped`。
- `cd backend && python3 scripts/run_single_game.py --use-fake-llm --max-days 2`：成功，Game ID `b9dc5241`，写入 DB/logs，结局 `draw`。
- `cd backend && python3 scripts/run_batch_games.py --num-games 1 --max-workers 1 --max-days 2`：成功，1/1 局完成，生成 `reports/batch_20260526_192921_metrics.json` 与 `reports/batch_20260526_192921_report.md`。
- `cd frontend && npm test -- --watchAll=false`：`4 passed, 5 tests passed`。
- `cd frontend && npm run build`：`Compiled successfully`，主包 `72.65 kB gzip`。

## 数据库检查
- `games`：1013
- `game_events`：117162
- `agent_definitions`：12
- `game_agent_assignments`：744
- `agent_memories`：521
- `agent_memory_usage`：67396
- 关键事件计数：`discussion=51`、`vote=4493`、`vote_result=367`、`hunter_shoot=196`

## API 检查
- `POST /api/games` 带 `agent_ids`：201，返回 9 个最终参赛 `agent_ids`。
- `GET /api/agents`：200
- `GET /api/agents/{agent_id}`：200
- `GET /api/history/games`：200
- `GET /api/history/games/{game_id}`：200
- `GET /api/history/games/{game_id}/events?visibility=public`：200
- `GET /api/history/games/{game_id}/decisions`：200
- `GET /api/memory/agents`：200
- `GET /api/memory/agents/{agent_id}`：200
- `GET /api/memory/agents/{agent_id}/usage`：200
- public game state：`agent_id=None`、`role=None`。
- History public assignment：不包含 `assigned_role`；History debug assignment：包含 `assigned_role`。

## 已修复项
- 新增 `backend/src/agents/registry/default_agents.json` 与 `backend/src/agents/registry/agent_registry.py`，支持 `GET /api/agents` 和 `GET /api/agents/{agent_id}`。
- 开局接口支持 `agent_ids`、`allow_duplicates`、`role_assignment_mode`；数量不足自动补齐，超出/重复/不存在返回 400。
- 新增 `agent_definitions` 与 `game_agent_assignments` 表；History detail 返回本局 Agent 绑定，public 不返回真实角色，debug 返回 `assigned_role`。
- `AgentHarness` 长期 memory 读写改为使用跨局 `agent_id`，不再把本局 `player_id` 当 memory key。
- 前端 `frontend/src/components/AgentSelector.js` 支持开局选择 Agent 并提交 `agent_ids`。
- `RolePolicy` 支持 `discussion` 与 `speech` 同样产出发言建议。
- `run_single_game.py` 增加真实 `DISCUSSION` 阶段执行。
- `run_batch_games.py` 增加 `discussion_count` 报告指标。
- History 事件归一化支持 `discussion`、`vote_result`、`hunter_shoot`。
- 前端 Live Game 自动播放和发言流支持 `discussion`。
- 测试补充 `discussion` 事件落库与 public 视角过滤。

## 当前限制
- 本轮按任务要求使用 FakeLLM 跑完整单局/批量验收；真实 LLM 完整批量仍建议比赛前单独抽样验证成本与耗时。
- 当前 Agent 库来自 JSON seed；未引入 Alembic，新增表通过轻量 `init_db` / 运行时 `create_all` 创建。
