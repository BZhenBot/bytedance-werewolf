# 技术评审报告：狼人杀多智能体长期记忆 Demo

> 评审范围：`01_product_spec.md` / `02_tech_stack.md` / `03_task_breakdown.md`
>
> 评审角色：Tech Lead
>
> 评审日期：2026-05-12

---

## 高优先级问题

### H1. LLM 调用费用低估约 10-20 倍

**来源**: `01_product_spec.md` 第 11 节 · 风险等级: **高**

Spec 估算 $0.03-$0.05/局、50 局 $1.5-$2.5。重新核算:

- 6 人局约 2-3 轮结束，每轮 ~15 次 LLM 调用（夜晚 3 + 白天发言 6 + 投票 6）
- 每局实际约 30-45 次调用，而非 spec 假定的"10-15 轮"
- 按 Claude Sonnet 4 价格: 每次 ~$0.0135 → 每局 ~$0.40-$0.60
- 加上记忆更新（300 次）+ 画像生成（~36 次）
- **50 局实际费用约 $25-$35**

**建议修复**: 在 `01_product_spec.md` 中更正费用估算，或主动降本:

- 投票/发言等简单决策改用 Haiku（$0.25/M in, $1.25/M out）
- 白天发言复用同一个 response 中的多个决策点（减少调用次数）

---

### H2. 缺失 LLM Mock 策略，测试不可行

**来源**: `02_tech_stack.md` 第 7 节 · 风险等级: **高**

测试分层写了单元/集成/E2E，但所有 P0 任务验收条件都要求"可运行"，3 个文档均未定义 **如何在不调用真实 LLM API 的情况下测试**。没有 Mock 策略意味着：

- CI 无法运行测试（没有 API Key 时会全挂）
- 开发者本地调试每次都要消耗真实费用
- 边界条件测试（超时、格式错误）难以触发

**建议修复**: 在 `02_tech_stack.md` 第 7 节补充 Mock 策略:

```python
# tests/conftest.py 需要定义:
# 1. MockLLMClient — 返回预设响应，可模拟超时/格式错误
# 2. FakeAgentManager — 使用规则决策而非 LLM，用于引擎测试
# 3. 集成测试装饰器 — 标记哪些测试需要真实 API Key
```

P0-1 的任务中也应增加 `tests/mock_llm.py` 和 `tests/conftest.py` 的具体实现要求。

---

### H3. 50 局编排的暂停/恢复机制未说明实现方案

**来源**: `03_task_breakdown.md` P0-5 · 风险等级: **高**

P0-5 要求"支持暂停和恢复"，但 `02_tech_stack.md` 说使用 **FastAPI 后台任务（asyncio）**。asyncio 的 `asyncio.create_task` 不支持真正暂停/恢复——只能通过 `asyncio.Event` 加检查点实现，这意味着：

- 只能在每局之间暂停，不能在局中暂停
- 如果进程重启，内存中的任务状态全部丢失
- `POST /api/schedule/pause` 需要任务定期检查一个 flag

**建议修复**:

- 在 `02_tech_stack.md` 第 8 节（关键设计决策）中注明暂停粒度：**"支持在每局结束后暂停，不支撑局中暂停"**
- 进度持久化：每局结束后写 `schedule_progress.json`，重启时可从中断处继续
- 如果前端要求"立即暂停"，需要用 `asyncio.Event` 在每轮执行前插入检查点

---

## 中优先级问题

### M1. 目录结构与实际实现不一致 —— `role_agents.py`

**来源**: `02_tech_stack.md` 3.2 vs `03_task_breakdown.md` P0-3 · 风险等级: **中**

`02_tech_stack.md` 的目录结构包含 `agents/role_agents.py`，暗示不同角色有不同的 Agent 类实现。但 `03_task_breakdown.md` P0-3 只设计了 `base_agent.py` + `prompts.py`，角色差异通过 Prompt 区分而非独立类。

这本身不是错误，但存在两个问题：

1. 新人看到目录结构会去找 `role_agents.py`，找不到
2. 如果未来需要不同角色有不同的决策逻辑（如狼人需要夜间协作），用纯 Prompt 驱动可能不够稳定

**建议修复**: 统一做法——如果保持纯 Prompt 方案，删除目录结构中的 `role_agents.py`，在 `base_agent.py` 上加 `role` 属性；如果预留扩展，保留文件但加一行注释 `# 预留：未来可拆分为独立角色 Agent 类`。

---

### M2. WebSocket 事件缺少进度类事件

**来源**: `02_tech_stack.md` 3.5 事件表 vs `03_task_breakdown.md` P2-1 前端 · 风险等级: **中**

前端 P2-1 需要"进度条"和"控制面板"，WebSocket 事件表里有 `game_start/game_end/profile_update`，但**缺少以下事件**：

| 前端需要 | 缺失的事件类型 |
|---------|--------------|
| 50 局整体进度 | `schedule_progress` — { current: 12, total: 50, status: "running" } |
| 暂停/恢复状态变更 | `schedule_paused` / `schedule_resumed` |
| Token 消耗统计 | `token_usage` — { total_tokens, cost_estimate } |
| 错误通知 | `schedule_error` — { game_id, error_type, message } |

**建议修复**: 在 `02_tech_stack.md` 3.5 事件表中增加上述 4 个事件类型。

---

### M3. `importance` 字段无赋值机制

**来源**: `03_task_breakdown.md` P0-4 MemoryEntry · 风险等级: **中**

记忆数据结构包含 `importance: float`（1-10），且分类表格中预定义了重要性评分。但**谁给每条记忆打分？**

- 如果硬编码按分类赋值（所有 game_result = 10），那 `importance` 就不是一个 float 字段而是分类的派生属性
- 如果由 LLM 动态评分，实现复杂且不可靠（LLM 的数值评分一致性差）
- 如果作为字段存在但不使用，属于 dead code

**建议修复**: 在 P0-4 中明确 `importance` 的赋值策略，推荐方案——**规则赋值 + 按分类衰减**:

```python
BASE_IMPORTANCE = {
    "game_result": 10,
    "strategy_insight": 8,
    "player_impression": 7,
    "key_event": 6,
    "speech_pattern": 4,
}
# 时间衰减：每局减 0.1，最低 1
effective_importance = base * (1 - 0.1 * age_in_games)
```

或者直接去掉 `importance`，用时间戳 + 分类做衰减逻辑。

---

### M4. 6 人局 50 局的游戏多样性不足

**来源**: `01_product_spec.md` 第 2 节 · 风险等级: **中**

6 人标准局（2狼/1预言/1女巫/2村民）的决策空间有限。50 局游戏中，角色分配是随机的，但：

- 某些角色组合下，游戏在 2 轮内结束是常态
- Agent 可能只有少数几局扮演预言家/女巫（~8-9 局），统计意义不足
- "学习曲线"的评价需要足够的同角色样本量

**建议修复**: 在 `01_product_spec.md` 第 5 节注明："由于 50 局中各角色出现频率不均，画像中的角色专项分析仅供参考，不保证统计显著性"。

---

## 低优先级问题

### L1. `models/events.py` 与 `ws/events.py` 重复

**来源**: `02_tech_stack.md` 3.1 vs 3.5 · 风险等级: **低**

目录结构显示 `models/events.py` 和 `ws/events.py` 两个文件，`03_task_breakdown.md` P0-1 在第 4 项要求 `models/events.py`，P0-2.5 第 3 项要求 `ws/events.py` "复用 models/events.py"。这是同一组事件模型在两个位置存在。

**建议修复**: 删除 `ws/events.py`，只在 `models/events.py` 定义，WebSocket 模块直接 import。

---

### L2. Pydantic v1/v2 版本未统一

**来源**: `02_tech_stack.md` 2.2 · 风险等级: **低**

技术选型表用 Pydantic 2+，但 P0-1 第 3 项描述写的是 `BaseSettings`。Pydantic v2 中 `BaseSettings` 从 `pydantic-settings` 包导入（不再是 `pydantic` 内联），且字段定义语法有变化（`Field(...)` vs 旧式 `...`）。不统一可能导致新人困惑。

**建议修复**: 在 `02_tech_stack.md` 第 2.2 节加一行说明：

> 使用 Pydantic v2，`BaseSettings` 需从 `pydantic-settings` 单独安装和导入。

---

### L3. 前端 API 端点缺少分页参数

**来源**: `02_tech_stack.md` 5.1 · 风险等级: **低**

`GET /api/game/history` 没有定义分页参数。50 局游戏记录返回全部数据，前端可能需要一次性渲染，对大 JSON 的传输和解析有影响。

**建议修复**: 在 `02_tech_stack.md` 5.1 的 API 表中补充：

```
GET /api/game/history?page=1&page_size=10  →  { games: [...], total: 50, page: 1 }
```

---

### L4. 测试无覆盖率目标

**来源**: `02_tech_stack.md` 7.1 · 风险等级: **低**

`pytest-cov` 在测试工具列表中，但没有最低覆盖率要求。AI Agent 项目中 LLM Prompt 和决策解析是出错高发区，0% 覆盖率也能通过 CI。

**建议修复**: 在 `02_tech_stack.md` 第 7.1 节增加：

> 目标覆盖率：核心路径（引擎 + Agent + 记忆）>= 80%，整体 >= 60%。

---

## 总结

| 等级 | 数量 | 核心建议 |
|------|------|---------|
| **高** | 3 | 修正费用估算、补充 LLM Mock 策略、明确暂停方案 |
| **中** | 4 | 统一目录结构、补充进度事件、明确 importance 机制、标注统计局限性 |
| **低** | 4 | 去除模型重复定义、注明 Pydantic 版本变化、API 加分页、加覆盖率目标 |

三个文档整体质量不错，角色分离清楚、MVP 范围控制合理。最大的风险是 **LLM 费用和测试方案**——这两个会直接影响项目是否能跑完 50 局和能否在 CI 中验证。建议优先修复 H1（费用）和 H2（Mock 策略），H3（暂停方案）可以简化为"仅支持局间暂停"以降低实现复杂度。
