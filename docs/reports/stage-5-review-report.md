# Stage 5 Report: 复盘报告 API 与数据统计修复

## 1. 本轮目标

为复盘报告系统添加契约 API 端点，修复统计数据分析逻辑，使 GameReviewer 从游戏日志中计算真实指标而非返回硬编码值。

## 2. 阶段开始前状态

- 无复盘报告 API 端点（只能通过脚本 `scripts/generate_review.py` 离线生成）
- `_analyze_team_performance` 返回硬编码数据（0, 0.0, 0.5），不反映真实游戏状况
- 前端无法通过 API 获取或生成复盘报告

## 3. 本阶段修改

| 文件 | 类型 | 说明 |
|------|------|------|
| backend/src/api/app.py | 修改 | 新增 `POST /api/games/{id}/review` 和 `GET /api/games/{id}/review` 端点 |
| backend/src/evaluation/reviewer.py | 修改 | `_analyze_team_performance` 从游戏日志计算真实 kill/投票 数据 |
| backend/tests/test_api_contract.py | 扩展 | 新增 `TestGameReview` 类（4 个契约测试） |

## 4. API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/games/{id}/review | 生成复盘报告，保存 JSON + Markdown 到 reports/ |
| GET | /api/games/{id}/review | 获取已有复盘报告（返回 null 如果未生成） |

## 5. 数据统计修复

`_analyze_team_performance` 从硬编码改为真实计算：

- **狼人击杀**：遍历 `night_end` 事件，统计 `eliminated` 中的数量
- **投票淘汰**：遍历 `vote_end` 事件，区分狼人被淘汰 vs 好人被淘汰
- **击杀成功率**：`wolf_kills / wolf_attempts`
- **投票准确率**：`wolf_eliminated / total_eliminated`

## 6. 测试结果

```bash
# 后端测试
# 结果: 260 passed, 1 skipped, 0 failed
```

新增的 4 个测试：
- `test_generate_review_returns_summary` — POST 返回游戏摘要
- `test_get_review_before_generation` — 未生成时返回 null
- `test_get_review_after_generation` — 生成后可获取完整 review JSON
- `test_review_non_existent_game` — 不存在的游戏返回 error

## 7. 复盘报告结构

```json
{
  "game_id": "...",
  "game_summary": { "winner": "...", "total_players": 12, ... },
  "key_events": [...],
  "turning_points": [...],
  "improvement_suggestions": [...],
  "role_assignments": {...}
}
```

保存文件：
- `reports/review_{game_id}.json`
- `reports/review_{game_id}.md`

## 8. 风险与限制

| 风险 | 等级 | 说明 | 缓解 |
|------|------|------|------|
| 路径使用相对路径 | 低 | `reports/` 和 `logs/` 为相对工作目录 | TestClient 启动时 CWD 一致，无影响 |
| POST 端点内联统计 | 低 | 未复用 GameReviewer 的完整分析逻辑 | 简单场景下可接受，后续可重构统一 |

## 9. Codex Review 结论

### Round 1: 3 个问题发现（2 P1 + 1 P2）

| 问题 | 优先级 | 修复方式 | 状态 |
|------|--------|----------|------|
| AI 调用 player_id 参数绑定不匹配（body vs query） | P1 | ENDPOINTS 接受 playerId 拼接到 URL query | 已修复 |
| Auto-night wolf 讨论 `game_logger.game_logs` 崩溃 | P1 | 改用 `game_logger._log()` 方法 | 已修复 |
| /events 遗漏 engine.state.history 事件 | P2 | 合并两个事件源，去重排序 | 已修复 |

### Round 2: 2 个新问题发现（1 P1 + 1 P2）

| 问题 | 优先级 | 修复方式 | 状态 |
|------|--------|----------|------|
| role_assignment 事件 public 可见泄露角色信息 | P1 | 标记为 debug 可见性，移除 payload 中 role | 已修复 |
| engine history 去重键 `_` 导致多事件丢失 | P2 | 去重键使用 type+round+phase+player 组合 | 已修复 |

**最终**: 260 passed, 1 skipped，前端编译成功，0 阻塞问题。

## 10. 额外修复（Codex 驱动）

除 Stage 5 目标外，Codex 审查还发现并修复了以下跨阶段问题：

| 文件 | 修复 | 来源 |
|------|------|------|
| frontend/src/api.js | `aiAct/aiSpeak/aiVote` 端点接受 playerId 参数 | Stage 4 遗留 |
| frontend/src/hooks/useGameState.js | AI 调用不再在 body 中发送 player_id | Stage 4 遗留 |
| backend/src/api/app.py:716 | `game_logger.game_logs` → `game_logger._log()` | Stage 3 遗留 |
| backend/src/api/app.py:956 | engine history 去重键增强 | Stage 3 遗留 |
| backend/src/api/app.py:863 | role_assignment 降为 debug 可见性 | Stage 3 遗留 |

## 11. 下一步建议

5 阶段迭代开发流程全部完成。建议进行端到端集成验证：
- 启动前后端，走通完整游戏流程
- 验证复盘报告可从前端 UI 查看
- 运行 `npm run build` 确认前端无编译错误
