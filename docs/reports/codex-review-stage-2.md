结论：Changes requested

**Blocking Issues**

1. `/step` 仍未返回契约定义的 `GameState`  
   契约要求 `GameState` 包含 `game_id / phase / day / round / status / winner / players / recent_events / debug`，见 [shared/api-contract.md](/Users/canghai/workspace/study/bytesdance-werewolf/shared/api-contract.md:9)。  
   当前实现直接基于 `engine.get_visible_state()` 返回旧可见状态结构，并补充 `day_count / subphase / vote_results`，见 [backend/src/api/app.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/api/app.py:409)。实际底层结构是 `alive_players / dead_players / public_history`，见 [information_filter.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/src/communication/information_filter.py:737)。这不是文档中的 `GameState`。

2. 测试把非契约字段当成契约锁定  
   `test_step_advances_phase` 断言 `alive_players` 和 `public_history`，但这两个字段不在 `shared/api-contract.md` 的 `GameState` 中，见 [test_api_contract.py](/Users/canghai/workspace/study/bytesdance-werewolf/backend/tests/test_api_contract.py:45)。  
   应改为断言契约字段，尤其是 `players`、`status`、`round`、`recent_events`、`debug`，并验证 public 模式下 `players[*].role is None`。

3. 迁移表状态不准确  
   迁移表写明 `POST /api/games/{id}/step` “返回 GameState”，见 [shared/api-contract.md](/Users/canghai/workspace/study/bytesdance-werewolf/shared/api-contract.md:227)，但实现返回旧 visible state。该表当前会误导前端按标准契约接入。

**回归核对**

- 新接口 `POST /api/games`：状态码 `201` 已实现；返回结构与当前创建接口示例一致。
- 新接口 `POST /api/games/{id}/step`：路由已实现，但返回结构未与契约 `GameState` 对齐。
- 旧接口兼容：`/api/games/start` 和 `/api/games/{id}/advance` 仍保留，新增测试覆盖了基本成功路径。
- 契约文档迁移表：不通过，`/step` 完成状态描述过早。
- 测试覆盖：新增 8 个测试可通过，但对 `/step` 的断言覆盖的是旧结构，不足以证明契约统一。
- 阻塞问题：有，主要是标准 `GameState` 序列化尚未真正落地。

**验证结果**

已执行：

```bash
cd backend && python3 -m pytest "tests/test_api_contract.py" -v
```

结果：`8 passed`。  
从仓库根目录执行同一测试会因 `src` 导入路径失败，这与项目既定测试命令 `cd backend` 一致，不作为本轮阻塞项。
