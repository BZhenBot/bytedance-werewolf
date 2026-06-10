# AI狼人杀多智能体系统 - 研究发现

## 1. 狼人杀规则研究

### 1.1 标准角色配置（12人局）
| 角色 | 数量 | 阵营 | 特殊能力 |
|------|------|------|----------|
| 狼人 | 4 | 狼人阵营 | 每晚刀杀一名玩家 |
| 预言家 | 1 | 好人阵营 | 每晚查验一名玩家身份 |
| 女巫 | 1 | 好人阵营 | 拥有解药和毒药各一瓶 |
| 猎人 | 1 | 好人阵营 | 被投票出局时可开枪带走一人 |
| 守卫 | 1 | 好人阵营 | 每晚守护一名玩家 |
| 平民 | 4 | 好人阵营 | 无特殊能力 |

### 1.2 游戏流程
```
夜晚阶段 → 白天阶段 → 投票阶段 → 夜晚阶段...
     ↓            ↓            ↓
狼人刀人    玩家发言      公投出局
预言家查验  自由讨论
女巫用药
守卫守护
```

### 1.3 胜负条件
- **好人胜利**：所有狼人出局
- **狼人胜利**：狼人数量 ≥ 好人数量

---

## 2. 多Agent系统设计要点

### 2.1 信息隔离原则
- **严格隔离**：不同阵营Agent不能直接通信
- **有限共享**：同阵营Agent可共享部分信息
- **视角差异**：每个角色有独特的信息获取渠道

### 2.2 Agent决策框架
```
观察(Observation) → 推理(Reasoning) → 决策(Decision) → 行动(Action)
```

### 2.3 通信协议设计
- 消息类型：公开消息、私聊消息、系统消息
- 消息格式：结构化JSON
- 消息路由：基于角色权限

---

## 3. LLM集成策略

### 3.1 角色Prompt设计
每个角色需要独特的系统提示词：
- 狼人：伪装身份、团队协作、策略刀人
- 预言家：逻辑分析、验人策略、发言技巧
- 女巫：用药策略、身份隐藏
- 猎人：威慑作用、开枪决策
- 平民：信息整合、投票判断

### 3.2 决策增强
- 规则引擎约束
- 历史经验参考
- 概率计算辅助

---

## 4. 自进化机制研究

### 4.1 进化循环
```
对局执行 → 数据记录 → 分析评估 → 策略优化 → 再对局
```

### 4.2 评估指标
| 指标 | 说明 | 计算方式 |
|------|------|----------|
| 胜率 | 阵营获胜概率 | 获胜局数/总局数 |
| 生存时间 | Agent存活轮数 | 存活回合数 |
| 信息利用率 | 关键信息使用程度 | 正确判断次数 |
| 发言影响力 | 发言对投票影响 | 拉票成功率 |

### 4.3 优化方法
- 强化学习奖励机制
- 策略模板迭代
- LLM Fine-tuning（可选）

---

## 5. 可观测性设计

### 5.1 日志结构
```json
{
  "timestamp": "2024-01-01 00:00:00",
  "phase": "night",
  "agent_id": "agent_001",
  "role": "werewolf",
  "action": "kill",
  "target": "agent_005",
  "reasoning": "逻辑推理过程...",
  "result": "success"
}
```

### 5.2 可视化需求
- 实时状态展示
- 决策树可视化
- 信息流向图
- 胜率统计图表

---

## 6. 技术实现难点

### 6.1 信息隔离挑战
- 确保Agent不能获取不该知道的信息
- 防止LLM"幻觉"泄露信息
- 动态权限管理

### 6.2 策略多样性
- 避免所有Agent使用相同策略
- 引入随机性和个性
- 支持策略定制

### 6.3 性能优化
- LLM调用成本控制
- 对局速度优化
- 资源管理

---

## 7. 参考资源

1. **狼人杀规则详解**：标准12人局规则文档
2. **多Agent系统**：相关论文和框架
3. **LLM Agent**：GPT-4、Claude等Agent应用
4. **博弈论**：不完全信息博弈理论

## 2026-05-26 交付改造初始发现
- 仓库已有 `backend/src/agents/harness`，包含 `agent_harness.py`、`role_policy.py`、`persistent_memory.py`、`memory_retriever.py`、`memory_consolidator.py` 等，可作为决策与记忆接入点。
- 仓库已有 `backend/src/logs/game_logger.py` 和大量 JSON 对局日志，适合集中同步写入 `game_events`，减少业务代码散落写库。
- 前端为 CRA，核心入口为 `frontend/src/App.js` 与 `frontend/src/api.js`。

## 2026-06-02 卓越检验指标发现
- 现有 CI 只覆盖后端测试和前端构建，尚未把前端测试与卓越评分作为门禁。
- `backend/src/evaluation/metrics.py` 与 `backend/scripts/run_batch_games.py` 已能生成 batch metrics，可作为验收模式的报告输入。
- 真实 LLM 展示链路已具备：`/api/llm/status`、`/api/reports`、`ReportsPage`、`LatestRealLLMEvidence`、History 真实局过滤。
- 当前 root `reports/` 没有真实 LLM 报告；`backend/reports/batch_20260526_144210_metrics.json` 存在真实 LLM 报告，`total_tokens=80302`，但不应作为 CI 默认依赖。
- 真实 LLM smoke 已实际调用 DeepSeek，至少成功到白天发言阶段，累计 token 至少 12176；因用户切回卓越指标任务，已中止以控制成本。

## 2026-06-03 企业级证据链发现
- `run_single_game.py` 原先通过 `GameLogger` 自动建库记录时只写入 `created_by=game_logger`，真实 LLM 配置没有可靠进入 SQLite；已通过 `GameRepository.update_game_config` 修复。
- `LatestRealLLMEvidence` 查询 `status=completed`，而数据库完成态为 `finished`；后端已兼容映射，前端 History 默认也使用该完成态查询。
- 只检查 `game_count>=3` 不足以证明 3 局真实对局都完成；acceptance 门禁和 Reports 标准判定已增加 `success_count>=3` 与 `failure_count=0`。
- Memory 默认列表原先会混入旧版非 preset_20 Agent，浏览器显示 `0/33`；最新代码默认只展示启用 registry 的 20 个 Agent，TestClient 验证返回 `total=20`。
- 当前运行中的 `localhost:8000` 后端进程没有加载最新 Memory 过滤代码，浏览器仍可能显示旧数据；需要重启后端后刷新页面。
- Playwright 验证截图：
  - `output/playwright/live-enterprise-after-fix.png`
  - `output/playwright/reports-enterprise-after-fix.png`
  - `output/playwright/history-enterprise-after-fix.png`
  - `output/playwright/memory-enterprise-after-fix.png`（该图来自旧后端进程，Memory 总数仍显示旧值）

## 2026-06-03 企业级交互与覆盖指标发现
- 每个 Agent 10 局真实 LLM memory 覆盖不应靠人工计算 `num_games=17`；已新增 `--target-agent-games 10`，由脚本根据 roster size、player count、target 自动提升局数并写入报告字段。
- Reports API 原先不会透出 memory 覆盖调度字段，前端无法展示该评审证据；已补充 `target_agent_games`、`min_scheduled_agent_games`、`agent_memory_target_met_by_schedule`。
- `PhaseProgress` 原阶段索引存在偏移：`vote`、`hunter_shoot`、`judgement` 会高亮到前一阶段；已在产品化重构时修正索引映射。
- 内置浏览器 `iab` 当前不可用，已按流程回退到 Playwright CLI；最终页面验证无控制台错误，截图保存在：
  - `output/playwright/enterprise-live-final.png`
  - `output/playwright/enterprise-reports-polished.png`
  - `output/playwright/enterprise-live-game-final-verified.png`

## 2026-06-03 Agent 阵容控制台发现
- 原 AgentSelector 在首屏显示大量 emoji 头像和纵向卡片，信息密度偏低；已改为 seat 摘要 + 候选池 + 策略覆盖的控制台结构。
- 搜索和策略筛选是实交互而非静态装饰；Playwright 验证搜索“压迫”后候选数量从 20/20 变为 2/20。
- 真实 LLM memory 覆盖仍未执行，因为 `--target-agent-games 10` 会触发外部生产 API 调用和费用；需要用户再次明确确认后才能运行。

## 2026-06-03 真实 LLM memory acceptance 发现
- acceptance 门禁现在区分两类真实证据：3 局标准 Demo 报告和 17 局每 Agent 10 局 memory 覆盖报告；3 局 Demo 即使符合 `max_days=10` 也不能满足 memory 覆盖验收。
- 当前 `python3 scripts/check_excellence.py --mode acceptance` 得分为 95/100，但仍以退出码 1 失败；原因不是代码/契约失败，而是缺少人工确认后生成的真实 LLM 标准报告。
- `/api/memory/real-llm-preflight` 是只读安全预检：返回 17 局计划、20 个 preset Agent、每 Agent 10 局目标、`max_days=10`、`max_workers=1`，并显式标记不自动执行和需要安全确认。
- Playwright 首次页面快照可能早于异步 API 加载完成，出现短暂的“真实 LLM 未配置 / 候选 0/0”；稳定快照显示 `Real LLM 已配置 · deepseek-v4-flash` 和候选 `20/20`，无需代码修复。
- 最新页面验证无 console warning/error；截图保存在：
  - `output/playwright/enterprise-live-real-llm-max-days-10.png`
  - `output/playwright/enterprise-history-real-llm-empty.png`
  - `output/playwright/enterprise-reports-real-llm-readiness-max-days-10.png`
  - `output/playwright/enterprise-memory-real-llm-preflight-17games.png`

## 2026-06-03 Live 卓越看板发现
- 将 8 维指标直接放到 Live 首屏，比只在文档和 Reports 中展示更符合“企业级成品控制台”的评审体验；评委能一眼看到真实 LLM 证据缺口。
- 看板分数不能直接复用 CI excellence score。CI 可以 100/100，因为它验证代码和离线门禁；前端看板应反映当前演示证据状态，所以未运行真实 Demo / memory 覆盖时显示 75 分、6/8 达标。
- `持续演进` 不能仅凭 17 局调度计划显示达标，必须以 `ready_agent_count >= agent_roster_size` 为准；当前 0/20 Agent 正确显示待验收。
- `frontend_excellence_scorecard` 已加入 CI excellence gate，后续如果删除看板或移除 `--target-agent-games 10` 真实 memory 命令，`python3 scripts/check_excellence.py --mode ci` 会失败。
- Playwright 稳定截图：`output/playwright/enterprise-excellence-scorecard-6of8.png`。

## 2026-06-03 Memory 覆盖矩阵发现
- preflight 的 `agent_statuses` 已足够支撑 20 Agent 矩阵，不需要新增后端接口；前端可直接展示 `current_real_llm_games`、`target_real_llm_games`、`scheduled_games` 和 `real_llm_memory_ready`。
- 当前 balanced 17 局计划会让部分 Agent 计划 11 局、大多数 Agent 计划 10 局；矩阵比汇总数字更能说明“每 Agent 至少 10 局”的调度证据。
- 覆盖矩阵和 AgentMemoryList 需要表达不同层级：矩阵看整体覆盖缺口，列表看每个 Agent 的 memory 内容和 usage。两者同时存在不重复。
- `memory_coverage_matrix` 已加入 CI excellence gate；如果矩阵组件被移除，或不再展示 `scheduled_games` / 等待真实 batch 状态，CI 卓越门禁会失败。
- Playwright 稳定截图：`output/playwright/enterprise-memory-coverage-matrix.png`。

## 2026-06-03 真实 LLM memory 安全操作台发现
- Memory 页的 preflight 接口已经能提供固定命令、17 局计划和安全确认字段，不需要新增后端执行接口；前端只应提供“复制 runbook 命令”能力。
- 复制按钮必须保持单向安全边界：只写入剪贴板，不从浏览器执行 `run_batch_games.py`，也不触发任何真实 LLM API 调用。
- 剪贴板不可用是常见浏览器权限场景；页面应提示用户手动复制命令，而不是静默失败。
- `memory_ui_filter` 卓越门禁已扩展检查 `copyMemoryCommand`、`navigator.clipboard`、`复制命令` 和 `不自动执行`，防止后续退化为纯文本命令。
