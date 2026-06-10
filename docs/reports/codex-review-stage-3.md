**审查结论：不建议通过，存在契约阻塞问题。**

**Findings**

1. **阻塞：`type` 没有标准化到契约枚举。**  
   [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:839) 只是透传 `type/event_type`，但契约只允许 `game_created / phase_changed / speech / vote / night_action / death / memory_write / fallback / system`。真实日志会产生 `game_start`、`phase_change`、`role_assignment`、`public_speech`、`player_eliminated`、`death_event`、`phase_start`、`phase_resolution` 等类型，其中不少会直接返回给 `/events`，与 [shared/api-contract.md](/Users/canghai/workspace/study/bytesdance-werewolf/shared/api-contract.md:62) 不一致。  
   典型例子：`GameLogger.log_game_start()` 写入 `game_start`，`log_role_assignment()` 写入 `role_assignment`，但这些不会被映射为契约类型。

2. **阻塞：已有 `payload` 字段被丢弃。**  
   [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:854) 把 `payload` 放进 `standard_keys` 后排除，但返回时没有合并 `raw["payload"]`。而 `GameLogger.log_event()` 会把业务内容放在 `payload` 字段里，见 [backend/src/logs/game_logger.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/logs/game_logger.py:390)。这会导致 harness/debug 类事件归一化后 `payload` 变成空对象或缺失核心数据，虽然字段存在，但语义不符合 GameEvent。

3. **高：`actor_id` 覆盖不完整，主要公开事件会丢触发者。**  
   [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:866) 只读取 `player_id/actor_id`。但真实日志里发言使用 `speaker_id`，投票使用 `voter_id`，夜晚日志可能使用 `actor`，猎人事件使用 `shooter_id/hunter`。例如 `public_speech` 归一化后 actor 会是 `null`，这不符合 `actor_id` 作为触发者 ID 的契约语义。

4. **中：`created_at` 不保证 ISO string。**  
   契约要求 ISO 时间戳，见 [shared/api-contract.md](/Users/canghai/workspace/study/bytesdance-werewolf/shared/api-contract.md:60)。但 `_normalize_event()` 直接返回 `raw["timestamp"]`，见 [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:869)。部分事件如 `wolf_discussion` 使用 `datetime.now().timestamp()` 浮点秒，最终会返回 number，不是 ISO string。

5. **中：测试只验证字段存在，未验证契约语义。**  
   [backend/tests/test_api_contract.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/tests/test_api_contract.py:102) 只断言字段名存在，没有断言 `type` 属于契约枚举、`visibility` 属于枚举、`created_at` 为字符串/ISO、`payload` 保留原始 payload、`actor_id` 从 `speaker_id/voter_id` 映射。当前测试无法捕获上面几个回归。

6. **低/需确认：`DebugInfo` 返回了契约外字段 `game_id`。**  
   DebugInfo 契约字段只有 `fallback_count/memory_write_count/agent_action_count/warnings/last_agent_action`，见 [shared/api-contract.md](/Users/canghai/workspace/study/bytesdance-werewolf/shared/api-contract.md:84)。实现返回额外 `game_id`，见 [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:942)。如果契约按严格对象执行，这不对齐；如果允许 envelope/扩展字段，需要在契约中明确。

**建议修复方向**

- 在 `_normalize_event()` 中建立显式映射：`game_start -> game_created`、`phase_change/phase_start -> phase_changed`、`public_speech -> speech`、`player_eliminated/death_event -> death`，未知内部事件映射为 `system` 或 `debug` 可见事件。
- `payload` 应优先保留并合并 `raw.get("payload", {})`，再补充非标准字段。
- `actor_id` 映射补齐 `speaker_id/voter_id/actor/shooter_id/hunter`。
- `created_at` 统一转换为 ISO 字符串。
- 测试增加针对真实日志样本的断言，而不是只看字段存在。

本次我没有运行测试，只做了静态审查和契约对照。
