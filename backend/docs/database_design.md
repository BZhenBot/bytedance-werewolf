# 数据库设计

## 数据库选型
默认使用 SQLite，连接串为 `sqlite:///data/werewolf_arena.db`，可通过 `DATABASE_URL` 覆盖。数据库初始化入口：`backend/src/db/init_db.py`，运行命令为 `cd backend && python3 -m src.db.init_db`。

## 表结构说明

### `games`
保存每局对局 metadata：`game_id`、`status`、`player_count`、`winner`、`win_reason`、`current_day`、`current_phase`、`started_at`、`ended_at`、`config_json`、`summary_json`。

### `game_events`
保存完整事件时间线：`event_index`、`day`、`phase`、`event_type`、`actor_id`、`target_id`、`visibility`、`content`、`payload_json`。

### `agent_memories`
保存长期记忆：`agent_id`、`memory_type`、`source_role`、`content`、`confidence`、`importance`、`usage_count`、`last_used_at`、`metadata_json`。

### `agent_memory_usage`
保存 memory 使用记录：`game_id`、`agent_id`、`memory_id`、`decision_event_id`、`usage_type`、`score`、`created_at`。

## 数据流
`GameEngine` 继续调用 `GameLogger` 写结构化日志；`GameLogger._log` 统一同步写入 `game_events`，并在创建、阶段变化和结束时更新 `games`。

## 游戏事件如何入库
`backend/src/logs/game_logger.py` 使用 `backend/src/db/repositories.py` 中的 `GameEventRepository` 写入事件。事件类型会标准化，例如 `game_start -> game_created`、`public_speech -> speech`、`game_end -> game_over`。

投票与猎人相关事件：

- `vote`：每次投票都会入库；弃票使用 `target_id=null`，`payload_json.is_abstain=true`。
- `vote_result`：投票结算入库，包含 `vote_counts`、`abstain_count`、`eliminated`、`result_type`、`top_candidates`。
- `vote_tie`：平票或无有效票时入库，用于 History 和批量报告统计。
- `hunter_shoot`：猎人被投票放逐后开枪或不开枪入库；不开枪时 `target_id=null`，`payload_json.is_pass=true`。

当前规则边界：只有猎人被投票放逐会进入 `hunter_shoot` 阶段；夜间死亡、女巫毒杀或其他非投票死亡暂不触发猎人开枪。

## Memory 如何入库
`backend/src/agents/harness/persistent_memory.py` 中的 `PersistentMemoryStore` 优先从数据库读取；旧 JSON 不存在于数据库时会被导入。重复内容由 `AgentMemoryRepository.upsert_memory` 去重和合并。

## Memory 如何注入 prompt
`backend/src/agents/harness/memory_retriever.py` 检索 self_lesson、role_lesson、opponent_style，并记录 `retrieved`。`AgentHarness._build_long_term_memory_context` 将最多 3 条各类记忆注入 prompt，并记录 `injected_to_prompt`。

## History API
- `GET /api/history/games`
- `GET /api/history/games/{game_id}`
- `GET /api/history/games/{game_id}/events`
- `GET /api/history/games/{game_id}/decisions`

## Memory API
- `GET /api/memory/agents`
- `GET /api/memory/agents/{agent_id}`
- `GET /api/memory/agents/{agent_id}/usage`

## 信息隔离策略
数据库保存完整事件，但 API 默认 public 过滤：只返回 `visibility=public`。player 视角返回 public 加当前 player 可见事件。debug 视角返回完整事件，用于开发和答辩。

投票、弃票、公开投票结果和猎人开枪结果是 public 事件；夜间行动、狼人刀人票型、角色分配、Agent debug reasoning 等保持 debug/private 可见性，不进入 public 时间线。

## 后续扩展方向
- 引入 Alembic 管理 schema 迁移。
- 增加 `recipients_json` 以表达复杂 player 视角 ACL。
- 使用向量检索增强 Memory 合并与召回。
- 将批量评测报告直接从数据库聚合生成。
