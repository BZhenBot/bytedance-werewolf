# Final Acceptance Report

- 验收时间：2026-05-26
- 结论：核心交付链路可用；真实 LLM API 已验证到 `SPEECH -> DISCUSSION -> VOTE` 主链路。

## 实际验证结果
- `cd backend && python3 -m pytest -q`：`291 passed, 1 skipped`
- `cd backend && python3 -m src.db.init_db`：成功，SQLite 表可初始化
- `cd frontend && npm test -- --watchAll=false`：`3 passed`
- `cd frontend && npm run build`：`Compiled successfully`
- `cd backend && python3 scripts/run_single_game.py --use-real-llm --max-days 2`：真实调用 `deepseek-v4-flash`，已进入 `DISCUSSION` 并继续到 `VOTE`
- `cd backend && python3 scripts/run_batch_games.py --num-games 1 --max-workers 1 --max-days 2 --use-real-llm`：已启动真实 API 调用；完整跑完耗时较长，本次未等待完成

## 数据库检查
- `games`：713
- `game_events`：79600
- `agent_memories`：488
- `agent_memory_usage`：44586
- 关键事件计数：`discussion=17`、`vote=2930`、`vote_result=191`、`hunter_shoot=132`

## API 检查
- `GET /api/history/games`：200
- `GET /api/history/games/{game_id}`：200
- `GET /api/history/games/{game_id}/events?visibility=public`：200
- `GET /api/history/games/{game_id}/decisions`：200
- `GET /api/memory/agents`：200
- `GET /api/memory/agents/{agent_id}`：200
- `GET /api/memory/agents/{agent_id}/usage`：200
- `public_has_private=False`

## 已修复项
- `RolePolicy` 支持 `discussion` 与 `speech` 同样产出发言建议。
- `run_single_game.py` 增加真实 `DISCUSSION` 阶段执行。
- `run_batch_games.py` 增加 `discussion_count` 报告指标。
- History 事件归一化支持 `discussion`、`vote_result`、`hunter_shoot`。
- 前端 Live Game 自动播放和发言流支持 `discussion`。
- 测试补充 `discussion` 事件落库与 public 视角过滤。

## 当前限制
- 真实 LLM 完整批量验收耗时明显高于 FakeLLM；建议比赛前离线单独跑完整批量。
- 本地真实 LLM 单局验证被控制在关键链路范围，避免持续消耗 API 成本。
