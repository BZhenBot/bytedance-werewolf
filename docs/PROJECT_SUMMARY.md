# 狼人杀 Multi-Agent Arena — 项目阶段性总结

> 评估日期：2026-05-26
> 评估视角：项目负责人 / 技术评审 / 答辩准备
> 代码基线：cleanup/real-llm-ui-feedback 分支

---

# 1. 项目一句话总结

本项目是一个**基于 LLM 的多智能体狼人杀博弈系统**，核心创新在于通过统一的 Harness 架构 + 角色特定 Prompt/Policy 驱动 12 个 AI Agent 完成隐藏身份推理游戏。项目已具备完整的"游戏引擎 → Agent 决策 → 日志复盘 → 批量评测 → 前端观战"闭环，可支撑多智能体博弈研究、LLM 推理能力评测和论文答辩。

---

# 2. 当前项目定位

**当前定位：多智能体研究实验平台（偏技术 Demo 向可运行原型过渡阶段）**

判断依据：

| 维度 | 现状 | 评级 |
|------|------|------|
| 游戏引擎 | 完整实现昼夜流程、角色技能、投票、胜负判断 | 成熟 |
| Agent 系统 | Harness 架构完整，但决策核心仍是规则驱动，LLM 真推理占比有限 | 可用但不稳定 |
| Memory 系统 | 双层架构（局内+跨局）已实现，但 `self_lessons`/`role_lessons` 未真正注入 prompt | 有框架但未闭环 |
| 日志与评测 | 日志完整，复盘报告生成正常，批量对局支持 50/100 局 | 成熟 |
| 前端 | 完整的工程调试面板，但不适合普通用户体验 | 工程可用 |
| 测试 | 277 个测试用例，覆盖核心模块 | 充分 |
| 文档 | README + AGENTS + CLAUDE + api-contract 四位一体 | 充分 |

**结论**：作为"研究实验平台"已基本合格，但距离"小型游戏产品雏形"还差前端游戏化改造和 Agent 推理质量提升。

---

# 3. 已完成能力总结

## 3.1 后端游戏引擎

**完整度：90%**

- **游戏创建与推进**：`GameEngine`（`backend/src/game/game_engine.py`）支持 9 人/12 人局，`PhaseManager`（`backend/src/game/phase_manager.py`）管理完整昼夜流转：NIGHT（狼人→预言家→女巫→守卫→结算）→ DAY → SPEECH → VOTE → JUDGEMENT → HUNTER_SHOOT → GAME_OVER
- **角色行动**：6 个角色技能均已实现。狼人采用投票制击杀（多数决+领袖平局决胜），预言家查验返回精确角色，女巫可同时持有解药和毒药（可配置是否可见刀口），守卫不能连续两晚守护同一目标，猎人被投票出局后可开枪
- **胜负判断**：支持屠边模式（神职全灭或平民全灭→狼赢）和狼人 parity 模式（存活狼≥存活好人→狼赢）
- **状态管理**：`GameState` 为纯 Python 类，含完整运行时状态（存活/死亡玩家、药品状态、查验结果、投票记录、事件历史等）
- **API**：FastAPI 应用约 1800 行（`backend/src/api/app.py`），提供 25+ REST 端点，覆盖游戏 CRUD、阶段推进、AI 行动、手动行动、复盘生成、战报查询
- **WebSocket**：`/ws/games/{game_id}` 支持实时双向通信，三种视角（public/player/debug）的动态订阅切换

## 3.2 Agent 系统

**完整度：75%**

**Harness 架构**（`backend/src/agents/harness/`）是项目的核心创新，包含 16 个组件：

```
Observation → MemoryRetrieval → ReasoningPipeline → RolePolicy.plan()
  → LLM Call → ActionParser → ActionValidator → ReflectionEngine.build_trace()
  → MemoryUpdate
```

| 组件 | 文件 | 职责 |
|------|------|------|
| `AgentObservation` | `schemas.py:43-95` | 结构化输入，含 public_state / private_state / identity_state / long_term_memory |
| `ObservationBuilder` | `observation_builder.py` | 从 GameState 构造 Observation，执行信息隔离 |
| `ReasoningPipeline` | `reasoning_pipeline.py` | 三层推理：确定性分析→角色特定分析→LLM推理(预留) |
| `RolePolicy` (6子类) | `role_policy.py` | 程序化角色策略，生成 ActionPlan |
| `ActionParser` | `action_parser.py:25-790` | 多层 JSON 解析+规范化+校验+确定性修复 |
| `ActionValidator` | `action_validator.py` | 本地硬校验（11条规则，含隐私泄露检测） |
| `ReflectionEngine` | `reflection_engine.py` | 记录完整 DecisionTrace（含 observation_hash 审计指纹） |
| `FallbackPolicy` | `fallback_policy.py` | 统一的 fallback action 生成器 |
| `ReviewEngine` | `review_engine.py` | 赛后问题检测（7类问题） |
| `PatchSuggester` | `patch_suggester.py` | 赛后改进建议生成 |
| `CrossGameReviewer` | `cross_game_review.py` | 跨局趋势分析 |

**信息隔离机制**：三层实现
1. `InformationControl`（`communication/information_control.py`）— 消息级过滤
2. `ObservationBuilder._build_private_state()` — 按角色构造不同 private_state
3. `InformationFilter`（`communication/information_filter.py`）— 旧版兼容路径

**ActionResolution 溯源（P0-1）**：每个 Action 携带完整来源追踪：
- `action_source`: llm_raw / parser_normalized / manual_json_recovery / deterministic_repair / llm_repair / policy_default / fallback
- `original_action` + `final_action` + `modified_fields` + `repair_reason`

## 3.3 Memory 系统

**完整度：60%（框架完整，关键链路未闭合）**

双层记忆架构：

| 层级 | 数据结构 | 作用域 | 持久化 |
|------|----------|--------|--------|
| 局内 MemoryState | `schemas.py:123-150`，含 confirmed_facts / suspicion_evidence / vote_history / verified_facts / contradictions / private_facts / self_reflections | 单局 | 内存（局终丢弃） |
| 跨局 PersistentMemory | `persistent_memory.py:117-161`，含 self_lessons / role_lessons / opponent_style_memory / recent_game_summaries / metrics_history | 跨局 | `data/memory/{agent_id}_memory.json` |

**已实现的能力**：
- `MemoryUpdater`：从公开事件中提取身份声明（正则匹配中文狼人杀术语）、投票记录、怀疑证据（16+种中文怀疑模式）、验证事实
- `MemoryRetriever`：行动前检索最多 8 条长期记忆，五维评分（角色匹配 0.35 + 阶段匹配 0.20 + 问题匹配 0.25 + 时效 0.10 + 置信度 0.10）
- `MemoryConsolidator`：局后将复盘问题提炼为可泛化经验教训，提取对手风格观察（攻击性/跟风性/声明倾向/投票独立性/议程发起性/一致性）
- `AgentProfile`（`agent_profile.py`）：长期风格画像，保守更新（max_delta=0.05, min_games=3）

**关键问题（详见第7节）**：
- `self_lessons` 和 `role_lessons` 已被 MemoryRetriever 检索并放入 AgentObservation，但**未在 `_build_enhanced_user_prompt` 或 `_build_memory_context` 中被格式化为 prompt 文本**，等于检索了但没注入 LLM
- 跨局记忆存在噪声：多个 lesson 内容完全相同
- 双重持久化路径（`data/memory/` vs `backend/data/memory/`）

## 3.4 日志与评测

**完整度：85%**

**日志系统**（`backend/src/logs/game_logger.py`）：
- 每局 4 个日志文件：`{game_id}.json`（事件日志）、`_summary.json`（摘要）、`_llm_full.json`（完整 LLM 日志）、`_llm_output.json`（精简 LLM 日志）
- 30+ 种事件类型，结构化 JSON 行格式
- 日志目录已有 1000+ 个日志文件

**复盘系统**（`backend/src/evaluation/reviewer.py`）：
- `GameReviewer` 自动生成 JSON + Markdown 格式复盘报告
- 包含：游戏概览、关键事件、玩家分析、投票统计、团队表现、转折点、改进建议、LLM 统计

**指标系统**（`backend/src/evaluation/metrics.py`）：
- 单局指标：winner, total_days, fallback_rate, invalid_action_rate, token 消耗, 估算费用
- 批量指标：villager_win_rate, werewolf_win_rate, avg_days, avg_fallback_rate, total_cost
- P0-8 ActionResolution 统计：按 action_source 分类统计

**批量对局**（`backend/scripts/run_batch_games.py`）：
- 支持 `--num-games 50/100` 的大规模实验
- ThreadPoolExecutor 并行执行
- 自动聚合统计和跨局分析
- 示例命令：`python run_batch_games.py --num-games 50 --max-workers 4 --use-real-llm --confirm-real-llm-cost-and-writes`

## 3.5 前端观战 UI

**完整度：70%（工程面板成熟，游戏界面缺失）**

20 个独立 React 组件，核心能力：

| 组件 | 能力 |
|------|------|
| `GameTable` | 12 人圆形座位布局（三角函数计算等分位置） |
| `PlayerCard` | 角色图标、阵营标签、人设标签、置信度条、最高票火焰标记 |
| `SpeechFeed` | 当前天发言流，夜晚显示"闭眼"占位 |
| `PhaseProgress` | 8 格阶段进度条，完成/当前/待定三色区分 |
| `GameEventTimeline` | 20+ 种事件类型，按 visibility 过滤 |
| `VoteStatsPanel` | 投票流向可视化（Px→Py）+ 百分比条 |
| `AgentReasoningPanel` | AI 推理摘要（仅 debug 视角），置信度排序 |
| `LLMStatsPanel` | Token 统计、延迟、费用估算、代表性发言 |
| `ControlPanel` | 手动控制 + 自动播放 + 倍速（1x/2x/4x/8x） |
| `GameSummaryPanel` | 局后战报：胜方、MVP、背锅侠、最佳发言、关键转折 |

**三种视角切换**：public（观众）/ player（指定玩家）/ debug（上帝视角），通过 REST API + WebSocket 同步切换

**评价**：UI 更接近**工程调试控制台**（深灰/黑配色、仪表盘布局、调试面板），而非面向普通玩家的游戏界面。游戏桌的圆形布局是唯一有游戏感的元素。

## 3.6 测试与工程化

**完整度：80%**

- **测试**：277 个测试函数（README 中声明 81 个，已过时），覆盖 game_engine、phase_manager、role_manager、action_parser、player_agent、harness（130 个）、API contract（32 个）、message_bus、e2e 等。使用 Python unittest + pytest runner
- **测试全部使用 FakeLLM**（不调用真实 API），确保可重复性
- **前端无测试文件**（`@testing-library/react` 已安装但未使用）
- **代码结构**：清晰分层（agents/ game/ communication/ evaluation/ evolution/ api/ logs/），每个模块职责单一
- **配置**：后端 `.env` + 前端 `.env.example`，环境变量管理规范
- **启动**：`make dev` 一键启动（前后端分离，需两个终端），Docker Compose 三服务部署
- **文档**：README.md + AGENTS.md（Agent 行为硬规则）+ CLAUDE.md（Claude Code 指南）+ shared/api-contract.md（前后端接口契约）+ backend/docs/ 补充文档

---

# 4. 当前项目亮点

1. **统一的 Harness Agent 架构**（非 6 个独立 Agent）：通过 `AgentHarness` 编排 Observation → Memory → Reasoning → Policy → LLM → Parse → Validate 的完整流水线，所有角色共用同一架构，差异仅体现在 RolePolicy 和 Prompt。这是项目最核心的架构创新。

2. **多层信息隔离机制**：InformationControl（消息级）→ ObservationBuilder（角色 private_state 构造）→ InformationFilter（旧版兼容），确保狼人只能看到队友、预言家只能看到查验结果、女巫药品状态不被泄露。前端三种视角（public/player/debug）与后端信息隔离完全对齐。

3. **ActionResolution 全链路溯源（P0-1）**：每个 Action 携带 `action_source`（7 种来源）、`original_action`、`final_action`、`modified_fields`、`repair_reason`，完整记录从 LLM 原始输出到最终执行的所有修改，为论文中的"Agent 行为可信度分析"提供了直接的数据支撑。

4. **程序化 RolePolicy 与中文狼人杀术语深度适配**：6 个角色策略类（`role_policy.py`）各自实现了符合角色特性的决策逻辑（狼人按分数排序刀人目标、预言家查验优先级链、女巫毒药证据阈值≥3、村民 8 层投票优先级+议程操控检测）。MemoryUpdater 中的中文怀疑模式正则（悍跳、对跳、金水、查杀、表水、归票、抗推等 24+ 种模式）体现了对游戏领域的深入理解。

5. **双层 Memory 系统（含对手风格建模）**：局内 MemoryState（结构化怀疑/信任证据）+ 跨局 PersistentMemory（self_lessons / role_lessons / opponent_style_memory）。对手风格建模提取 5 个行为维度（攻击性/跟风性/声明倾向/投票独立性/议程发起性），且带有 `do_not_use_as_identity_evidence` 保护标志。

6. **完整的日志→复盘→评测闭环**：1000+ 局日志积累，自动生成 JSON + Markdown 复盘报告，单局指标+批量统计+P0-8 ActionResolution 分类统计，直接支撑论文中的定量分析。

7. **批量实验能力**：`run_batch_games.py` 支持 `--num-games 50/100` + `--max-workers N` 的并行大规模实验，自动聚合胜率、fallback_rate、token 消耗、费用估算等指标。

---

# 5. 当前主要问题

## 问题 1（严重）：Agent 决策核心仍是规则驱动，LLM 真推理占比有限

- **问题描述**：`ReasoningPipeline` 的第 1 层（确定性分析）和第 2 层（角色特定分析）完全是硬编码规则。LLM 只在最后的"发言内容生成"环节被调用，核心决策（刀谁、验谁、投谁）实际上由 `RolePolicy.plan()` 的程序化逻辑决定，而非 LLM 推理。
- **影响范围**：所有 Agent 的核心决策质量。论文中若声称"LLM 驱动的多智能体博弈"，实际代码支撑不足。
- **可能原因**：LLM 输出不稳定→fallback 率高→用规则兜底→规则越来越重→LLM 退化
- **修复建议**：
  1. 将 `RolePolicy.plan()` 的输出从"决定 action"改为"提供候选建议"，最终决策回归 LLM
  2. 仅在 LLM 输出不合法时使用规则修复，而非默认用规则替代
  3. 对比实验：规则 vs LLM vs 混合模式下的胜率和行为差异

## 问题 2（严重）：跨局 Memory 的 self_lessons/role_lessons 未注入 LLM Prompt

- **问题描述**：`MemoryRetriever.retrieve()` 成功检索了 self_lessons 和 role_lessons 并放入 `AgentObservation.long_term_memory`，但 `_build_enhanced_user_prompt` 和 `_build_memory_context` 中**未将它们格式化为 prompt 文本**。仅 opponent_style_notes 在 system prompt 中添加了一条通用警告。
- **影响范围**：整个跨局记忆系统形同虚设——记忆被存储、检索，但 Agent 看不到。
- **可能原因**：开发进度问题，功能未完成
- **修复建议**：在 `_build_memory_context` 中添加 `self_lessons` 和 `role_lessons` 的自然语言格式化逻辑，注入 user prompt

## 问题 3（中等）：Memory 噪声和重复

- **问题描述**：在 `agent_alpha_001_memory.json` 中，几乎所有 `self_lessons` 都是相同内容（`"[werewolf] 投票前检查证据..."`），仅 lesson_id 不同。去重机制（Jaccard 相似度阈值 0.5）未能捕获。
- **影响范围**：长期记忆退化，检索质量下降
- **可能原因**：Fallback 行为产生大量相似 lesson；去重阈值设置不合理
- **修复建议**：提高去重敏感度；对 "LLM 输出为空" 等 fail 模式的 lesson 不写入长期记忆；增加 lesson 多样性检查

## 问题 4（中等）：双重持久化路径

- **问题描述**：Memory 文件同时存在于 `data/memory/` 和 `backend/data/memory/`，内容不同，时间戳不同
- **影响范围**：数据一致性，调试困难
- **可能原因**：不同脚本使用不同的相对路径解析
- **修复建议**：统一使用绝对路径或基于项目根目录的路径解析

## 问题 5（中等）：前端无测试

- **问题描述**：前端 20 个组件，0 个测试文件
- **影响范围**：前端重构风险高，视角切换/WebSocket 等核心逻辑无保障
- **可能原因**：开发优先级在后端
- **修复建议**：至少覆盖 useGameState hook（WebSocket 连接、视角切换、状态更新）和关键组件（ControlPanel、GameTable）的渲染测试

## 问题 6（低）：README 测试数量过时

- **问题描述**：README 声明 81 个测试，实际约 277 个
- **影响**：对外展示不准确
- **修复**：更新为实际数字

---

# 6. Agent 设计专项分析

## 6.1 当前 Agent 的认知输入

`AgentObservation`（`schemas.py:43-95`）包含：

| 字段 | 内容 | 来源 |
|------|------|------|
| `public_state` | confirmed_facts, public_claims, vote_history, recent_messages, phase_summaries | 公开事件 |
| `private_state` | role_facts, private_memory, known_teammates(狼), seer_results(预言家), witch_state(女巫), guard_state(守卫), hunter_state(猎人) | 角色私有信息 |
| `identity_state` | agent_id, profile, generation | 跨局身份系统 |
| `long_term_memory` | self_lessons, role_lessons, opponent_style_notes | MemoryRetriever |

## 6.2 能否区分公开/私有/历史信息

**能。** 三者在 Observation 中是独立字段：
- 公开信息：`public_state` — 所有玩家可见
- 私有信息：`private_state` — 按角色严格隔离构造（`ObservationBuilder._build_private_state` 第 121-158 行）
- 历史记忆：`long_term_memory` — 跨局检索

但 **private_state 中的 private_memory 字段与 long_term_memory 的概念边界模糊**：前者是"本局内的私有记忆"，后者是"跨局的长期记忆"。当前代码中两者共存但未明确区分。

## 6.3 角色目标函数是否明确

**部分明确。** `RolePolicy` 中每个角色有隐含的目标函数：

| 角色 | 隐含目标 | 明确程度 |
|------|----------|----------|
| 狼人 | 刀杀关键神职/好人，避免暴露队友 | 中等（`_score_kill_targets` 有打分逻辑） |
| 预言家 | 查验焦点/可疑目标，适时起跳 | 较高（查验优先级链+起跳条件判断） |
| 女巫 | 保护关键角色，毒药慎用 | 中等（证据≥3 才用毒） |
| 守卫 | 保护已验证好人/预言家/自己 | 较高（守护优先级明确） |
| 猎人 | 带走最可疑的目标，无证据不开枪 | 较高 |
| 村民 | 找出狼人，避免被误导 | 较高（8 层投票优先级+议程操控检测） |

但目标函数没有显式化为可量化的形式（如期望胜率最大化），也未在 prompt 中明确传达给 LLM。

## 6.4 角色策略差异

**有明显差异（程序化层面）。** 参见 `role_policy.py` 中各子类的 `_plan_*` 方法。但 LLM 层面的策略差异不够明显——system prompt 高度压缩（每个角色仅 3 条规则），LLM 主要用于发言措辞而非战略推理。

## 6.5 Agent 是否会建模其他玩家

**会，基于证据。**
- `suspicion_evidence`：谁怀疑谁，带原始文本来源
- `role_hypotheses`：对每个玩家的角色假设
- `opponent_style_memory`：跨局对手行为风格（攻击性/跟风性/声明倾向/投票独立性/议程发起性/一致性）
- `ReasoningPipeline._villager_analysis` 中的议程操控检测

但"心理建模"（推测其他玩家的信念和意图）尚未实现——当前更像是"证据归类"而非"心智理论"。

## 6.6 Agent 是否有稳定人格或历史风格

**有风格画像系统，但未充分使用。**
- `AgentProfile`（`agent_profile.py`）维护 speech_style / aggression / risk_tolerance / claim_tendency / vote_independence / cooperation 等维度
- 通过 `to_policy_params()` 供 RolePolicy 使用
- 但更新保守（max_delta=0.05, min_games=3），短期变化不敏感

## 6.7 Agent 输出是否结构化、可验证、可追踪

**是。** Action 模型（`models.py:77-105`）包含完整的 ActionResolution 元数据，`ReflectionEngine.build_trace()` 记录的 DecisionTrace 包含 observation_hash（SHA-256 审计指纹），可完整追溯每个决策的输入→分析→计划→执行→修复全链路。

## 6.8 当前 Agent 最大的问题

**LLM 退化：核心决策由规则主导，LLM 被降级为"发言措辞工具"。** 这导致：
- Agent 策略可预测（规则固定）
- 各局行为趋同
- 论文中无法声称"LLM 涌现出策略行为"
- 真正的实验价值（观察 LLM 在信息不完整环境中的推理）被削弱

## 推荐 Agent 架构

```
┌─────────────────────────────────────────────────────┐
│ Observation 层                                       │
│  ├─ PublicState (所有人可见)                         │
│  ├─ PrivateState (角色私有，严格隔离)                │
│  └─ MemoryContext (检索到的长期记忆，已注入prompt)    │
├─────────────────────────────────────────────────────┤
│ Belief / Suspicion 层                                │
│  ├─ 对每个玩家的角色假设 (P(role | evidence))        │
│  ├─ 对每个玩家的信任度 (0-1)                         │
│  └─ 世界状态信念 (药品、狼数等)                      │
├─────────────────────────────────────────────────────┤
│ Memory 层                                            │
│  ├─ 局内 Working Memory (本轮关键信息)               │
│  ├─ 局内 Episodic Memory (已发生事件)                │
│  └─ 跨局 Semantic Memory (经验教训、对手画像)        │
├─────────────────────────────────────────────────────┤
│ Strategy 层                                          │
│  ├─ 角色目标函数 (显式、可量化)                      │
│  ├─ 可选策略集 (保守/激进/欺骗/配合)                 │
│  └─ 策略选择 (基于 Belief + Memory)                  │
├─────────────────────────────────────────────────────┤
│ Action Proposal 层                                   │
│  ├─ LLM 生成候选 Action (主导)                       │
│  └─ 候选评分与排序                                   │
├─────────────────────────────────────────────────────┤
│ Action Validation 层                                 │
│  ├─ 合法性校验 (硬规则，不可绕过)                    │
│  ├─ 信息泄露检测                                     │
│  └─ 修复策略 (仅在非法时触发)                        │
├─────────────────────────────────────────────────────┤
│ Reflection 层                                        │
│  ├─ 决策追踪 (DecisionTrace)                         │
│  ├─ 结果评估 (行动效果 vs 预期)                      │
│  └─ 经验提炼 → Memory 层                             │
└─────────────────────────────────────────────────────┘
```

---

# 7. Memory 系统专项分析

## 当前层级判断

**介于"局内短期 memory"和"跨局长期 memory"之间，更偏向"日志型 memory + 结构化索引"。**

## 7.1 数据结构是否清晰

**是。** `MemoryState` 和 `PersistentMemory` 都是定义清晰的 dataclass，字段语义明确。`Evidence` 数据类包含 day/phase/actor/raw_text/event_id/confidence 等完整上下文。

## 7.2 是否区分事实、推断、情绪、策略

**部分区分。**
- 事实：`confirmed_facts`、`verified_facts`、`private_facts`
- 推断：`suspicion_evidence`、`trust_evidence`、`role_hypotheses`
- 矛盾：`contradictions`
- 情绪：未记录
- 策略：`self_reflections` 中隐含有策略信息，但未显式标注

## 7.3 Memory 是否会过长

**有容量限制，但缺少内容压缩。**
- MemoryState 各字段有上限（self_reflections≤50, vote_history≤200, private_facts≤50 等）
- PersistentMemory 各字段有上限（self_lessons≤20, game_summaries≤10 等）
- 但没有语义压缩/摘要机制——旧内容直接丢弃而非压缩保留

## 7.4 Memory 是否有摘要机制

**局内有摘要（`_build_memory_context` 按天分组、限制数量），跨局无摘要（靠容量上限硬截断）。**

## 7.5 Memory 是否会污染隐藏身份信息

**有保护措施，但不完善。**
- `_contains_role_identity()` 过滤含"本局是狼人"等标记的 lesson
- `do_not_use_as_identity_evidence` 标志
- System prompt 警告"对手风格不能作为身份判断依据"
- 但 `_record_private_facts` 写入的私有事实（查验结果、狼队友）如果通过 self_reflections 间接泄露到跨局记忆，保护可能不足

## 7.6 Memory 是否真正进入 Agent Prompt

**局内 memory 进入 prompt（通过 `_build_memory_context` 格式化为自然语言段落），但跨局 memory 的 self_lessons 和 role_lessons 未进入 prompt。** 这是当前最关键的断点。

## 7.7 Memory 是否能用于 50 局批量实验

**技术上可以。** `PersistentMemoryStore` 支持多 agent 并发读写（每个 agent 独立文件），`run_batch_games.py` 有 `--enable-persistent-memory` 标志。但由于 self_lessons/role_lessons 未注入 prompt，实际效果存疑。

## 下一阶段 Memory 优化方案

| 模块 | 当前状态 | 优化方向 |
|------|----------|----------|
| In-game Memory | MemoryState 结构化存储 | 增加"关键事件摘要"字段，每回合自动更新 |
| Cross-game Memory | self_lessons/role_lessons 已存储但未注入 | **修复注入链路**，在 `_build_memory_context` 中格式化 |
| Player Profile | AgentProfile 保守更新 | 增加"本局行为摘要"到 profile 更新，加速风格收敛 |
| Role-specific Memory | role_lessons 已按角色分组 | 增加角色特定的策略模板库 |
| Reflection Summary | self_reflections 仅追加 | 增加局终反思摘要（LLM 生成），提炼为 lesson |
| Retrieval Policy | 五维评分检索 | 增加"时效衰减"权重、增加"行动类型相似度"维度 |
| Memory Compression | 容量上限硬截断 | 实现 LLM-based 语义压缩，保留关键信息而非丢弃 |
| Evaluation Metrics | 无 memory 专项指标 | 增加 memory_hit_rate、lesson_diversity、memory_contamination_rate |

---

# 8. 游戏性分析

## 当前距离"好玩"的差距

| 维度 | 现状 | 缺口 |
|------|------|------|
| 节奏 | 阶段推进清晰，但无时间压力 | 缺少"昼夜交替"的仪式感和悬念 |
| 局势理解 | debug 视角可看懂，public 视角信息不足 | 公众视角缺少身份推测的可视化 |
| 发言戏剧性 | LLM 生成中文发言，但偏模板化 | 缺少个性化风格、情绪表达、戏剧冲突 |
| 悬念/反转 | 翻牌时有揭示，但缺乏铺垫 | 缺少"前一天预言家起跳→第二天翻牌是狼"的反转叙事 |
| 投票压力 | 有投票流向图，但无紧张感 | 缺少倒计时、票数实时变动动画、平票悬念 |
| 局后总结 | GameSummaryPanel 有基础战报 | 缺少叙事性复盘（故事化而非数据化） |
| Web 游戏 | 圆形座位+发言流有基础 | UI 整体是工程面板风格，缺少游戏氛围 |

## 5 个最值得优先加入的游戏性功能

1. **故事化局后复盘**：基于事件时间线，LLM 生成一篇"本局故事"（谁在什么时候做了什么，如何反转，关键决策点），而非仅数据罗列
2. **发言个性化**：12 个预设玩家（林舟/许燃/南栀等）已有中文名和人设标签，应让发言风格真正符合人设（林舟冷静分析 vs 许燃强势带队 vs 唐洛搅局试探）
3. **公众视角增强**：在 public 视角下展示"身份猜测云"（基于发言和投票的可视化推测），让观众参与推理
4. **阶段动画**：昼夜切换时加入过渡动画（屏幕变暗/变亮）、投票时票数实时跳动、翻牌时的揭示动画
5. **观众预测系统**：已有 `PredictionPanel` 的基础实现（猜狼人、猜胜方、猜死亡），将其升级为积分系统，增加参与感

---

# 9. 下一阶段路线图

## Phase 1：后端 Agent 与 Memory 稳定化（1-2 周）

**目标**：Agent 行为可信、可追踪、可复盘；Memory 真正影响决策

| 关键任务 | 验收标准 | 风险点 |
|----------|----------|--------|
| 修复 self_lessons/role_lessons 注入链路 | 跨局记忆出现在 LLM prompt 中，日志可验证 | 注入后 prompt 过长，需控制长度 |
| Agent 决策重心回归 LLM | RolePolicy.plan() 改为"建议"模式，LLM 做最终选择 | fallback 率可能上升，需平衡 |
| Memory 噪声清理 | 去重阈值调整，重复 lesson 合并 | 可能误合并不相似的 lesson |
| fallback 率显式化与降低 | fallback_rate < 20%，每次 fallback 记录 root cause | LLM 输出不稳定是根因，短期难以根治 |
| 统一持久化路径 | 所有 memory 文件写入同一目录 | 需检查所有引用路径 |

## Phase 2：批量对局与评测体系（2-3 周）

**目标**：支持 50/100 局自动实验，输出统计报告支撑论文

| 关键任务 | 验收标准 | 风险点 |
|----------|----------|--------|
| 50 局 × 3 组对比实验（纯规则/纯LLM/混合） | 三组胜率、fallback_rate、action_source 分布对比报告 | LLM API 费用和耗时 |
| 评测指标体系完善 | 增加 action_accuracy（行动是否合理）、memory_utilization（记忆是否被使用）、speech_diversity（发言多样性） | 部分指标需要人工标注基线 |
| 跨局趋势分析 | 同一 agent 在 50 局中的行为变化曲线 | 需要 agent_id 稳定分配 |
| 论文级统计报告自动生成 | Markdown/LaTeX 格式的实验报告 | 报告模板设计 |

## Phase 3：游戏性与前端观战增强（2-3 周）

**目标**：从技术 Demo 变成可展示、可体验的产品雏形

| 关键任务 | 验收标准 | 风险点 |
|----------|----------|--------|
| 公众视角可视化增强 | 身份推测云、嫌疑度热力图 | 信息隔离规则不能破坏 |
| 发言个性化 | 每个预设玩家的发言风格与人设一致 | 需要 prompt 工程调试 |
| 故事化局后复盘 | LLM 生成叙事性复盘 | LLM 可能产生幻觉（编造未发生的事件） |
| UI 游戏化改造 | 非 debug 模式下隐藏调试面板，增加游戏氛围 | 前后端接口可能需要调整 |
| 观众预测+积分系统 | 多局累计积分、排行榜 | localStorage 持久化可靠性 |

---

# 10. 可直接交给 Codex/Claude Code 的任务清单

## Task 1：修复跨局 Memory 的 Prompt 注入链路

**目标**：让 self_lessons 和 role_lessons 真正进入 LLM prompt
**修改范围**：`backend/src/agents/harness/agent_harness.py` 的 `_build_memory_context` 方法（约第 439-558 行）
**具体要求**：
1. 在 `_build_memory_context` 中添加对 `obs.long_term_memory` 中 `self_lessons` 和 `role_lessons` 的格式化
2. 格式示例：`"你从过去对局中学到的经验：\n- [lesson_content]\n- ..."`
3. 控制总长度：self_lessons 最多 3 条，role_lessons 最多 3 条，每条截断至 120 字
4. 在 `_build_enhanced_system_prompt` 中已有的 opponent_style_notes 警告基础上，添加"以下经验仅供参考，不保证适用于本局"
**验收标准**：运行一局游戏，在 LLM 日志中可看到 self_lessons/role_lessons 出现在 user prompt 中
**注意事项**：注意区分当前角色和 lesson 的 source_role，优先展示匹配当前角色的 role_lessons

## Task 2：强化 LLM 在核心决策中的角色

**目标**：将 RolePolicy 从"决策者"降级为"建议者"，让 LLM 做最终决策
**修改范围**：`backend/src/agents/harness/agent_harness.py` 的 `run_turn` 方法 + `role_policy.py` 的 `plan` 方法
**具体要求**：
1. `RolePolicy.plan()` 的返回值增加 `is_suggestion: bool = True` 字段
2. 在 prompt 中向 LLM 展示 policy 建议："系统建议：{action_type} → {target}，理由：{reasoning}。你可以选择采纳或提出更好的方案。"
3. 只有当 LLM 输出不合法时，才回退到 policy 建议作为执行方案
4. 记录 `action_source = "llm_overridden_policy"` 当 LLM 选择了与 policy 不同的方案
**验收标准**：运行 10 局游戏，统计 `action_source` 分布，LLM 主导决策的比例 > 60%
**注意事项**：可能导致 fallback 率上升，需要同步观察和调优 prompt

## Task 3：Memory Lesson 去重与噪声清理

**目标**：消除重复 lesson，减少记忆噪声
**修改范围**：`backend/src/agents/harness/persistent_memory.py` 的 `add_self_lesson` 和 `add_role_lesson` 方法
**具体要求**：
1. 提高 Jaccard 去重敏感度（阈值从 0.5 降至 0.3）
2. 新增规则：lesson content 完全相同（字符级比较）时直接拒绝写入
3. 新增规则：lesson content 包含 `"[fallback]"` 且长度 < 50 字时拒绝写入（这些是 fail 模式，不是经验）
4. 在 `_merge_similar_lessons` 时，保留最早的 `created_at` 和最新的 `last_used_at`
**验收标准**：运行 5 局游戏后，同一 agent 的 self_lessons 中没有完全重复的内容
**注意事项**：去重太激进可能丢失有价值的微调经验

## Task 4：Fallback 根因分类与统计

**目标**：让每次 fallback 都有明确的根因分类，支撑论文定量分析
**修改范围**：`backend/src/agents/action_parser.py` 的 `parse` 方法 + `backend/src/evaluation/metrics.py`
**具体要求**：
1. 在 Action 的 `repair_reason` 字段中使用标准化枚举值：`llm_empty_output` / `json_incomplete` / `json_parse_error` / `invalid_action_type` / `illegal_target` / `missing_required_field` / `validation_failed`
2. 在 `GameMetrics.calculate_game_metrics` 中按根因分类统计 fallback 次数
3. 在 `run_batch_games.py` 的批量汇总中增加 `fallback_root_cause_distribution`
**验收标准**：运行一局游戏，每个 fallback action 都有明确的根因标签；批量报告中可看到根因分布饼图数据
**注意事项**：与已有 `action_source` 字段配合，不冲突

## Task 5：批量对局自动评测报告

**目标**：批量对局结束后自动生成论文级统计报告
**修改范围**：`backend/scripts/run_batch_games.py` 或新建 `backend/scripts/generate_eval_report.py`
**具体要求**：
1. 报告包含：实验组描述、总局数、双方胜率、平均天数、平均行动数
2. Agent 质量指标：fallback_rate（按根因分类）、action_source 分布（llm_raw / parser_normalized / repair / fallback 占比）、发言平均长度和多样性
3. Token 与费用：总 token、平均每局 token、总费用、平均延迟
4. Memory 指标：memory_hit_rate（有多少次行动使用了长期记忆）、lesson_diversity
5. 输出格式：JSON（机器可读）+ Markdown（人类可读）
**验收标准**：运行 `python run_batch_games.py --num-games 50` 后自动生成 `reports/batch_{timestamp}_eval_report.md`
**注意事项**：确保在无真实 LLM 时也能生成（用 FakeLLM 的指标）

## Task 6：局后故事化复盘生成

**目标**：基于事件日志，LLM 生成一篇叙事性"本局故事"
**修改范围**：`backend/src/evaluation/reviewer.py` 的 `generate_review` 方法
**具体要求**：
1. 新增 `generate_narrative_review(game_id)` 方法
2. 调用 LLM 将事件时间线转化为叙事文本，格式如："第一天夜晚，狼人团队锁定目标...天亮后，预言家林舟起跳，声称查验了..."
3. 标注关键转折点（预言家起跳、查杀、对跳、女巫开药、猎人开枪）
4. 叙事中不暴露隐藏身份（面向公众视角）
5. 输出为 Markdown，包含时间线标题
**验收标准**：生成的叙事复盘读起来像一个完整的狼人杀故事，非数据罗列
**注意事项**：需要 prompt 工程确保 LLM 不编造事件

## Task 7：前端公众视角可视化增强

**目标**：让公众视角的观众能更直观地理解局势
**修改范围**：`frontend/src/components/` 下新建组件 + `useGameState.js`
**具体要求**：
1. 新建 `SuspicionGraph.js`：基于公开的投票和发言，展示"谁在怀疑谁"的关系图（力导向图或桑基图）
2. 新建 `IdentityCloud.js`：展示当前公开的身份声明（谁跳了什么神职），用标签云形式
3. 在 public 视角下显示这两个组件
4. 不泄露任何私有信息（仅基于 public_state 数据）
**验收标准**：在 public 视角下能看到嫌疑关系图和身份声明云，切换 player 视角后内容相应变化
**注意事项**：确认 public-state API 返回的数据是否足够支撑这些可视化

## Task 8：发言风格个性化

**目标**：12 个预设玩家的发言风格与其人设一致
**修改范围**：`backend/src/agents/harness/agent_harness.py` 的 `_build_enhanced_system_prompt` 方法
**具体要求**：
1. 读取 player profile 中的 persona 信息（已在 API 中定义，如林舟="冷静分析型"、许燃="强势带队型"）
2. 在 system prompt 中添加风格指令："你的发言风格：{persona_description}。{style_instruction}"
3. 每种人设定义具体的风格指令：
   - 林舟：使用逻辑连接词，避免情绪化表达，引用具体证据
   - 许燃：使用短句、反问句，敢于带节奏，语言有煽动性
   - 唐洛：故意模糊表态，使用"可能""也许""不确定"等词
   - （其他人设类推）
4. AgentHarness 初始化时从 AgentProfile 或 seat_map 中获取 persona
**验收标准**：同一局游戏中，不同玩家的发言风格有明显差异，可被人眼区分
**注意事项**：风格指令不能覆盖角色策略规则（狼人仍要伪装、预言家仍要起跳）

---

# 附录：关键文件索引

| 类别 | 文件 | 行数 |
|------|------|------|
| 游戏引擎 | `backend/src/game/game_engine.py` | ~883 |
| 阶段管理 | `backend/src/game/phase_manager.py` | ~126 |
| 数据模型 | `backend/src/game/models.py` | ~127 |
| Harness 编排 | `backend/src/agents/harness/agent_harness.py` | ~900+ |
| Harness Schemas | `backend/src/agents/harness/schemas.py` | ~150 |
| 角色策略 | `backend/src/agents/harness/role_policy.py` | ~720 |
| 推理管道 | `backend/src/agents/harness/reasoning_pipeline.py` | ~350 |
| Action 解析 | `backend/src/agents/action_parser.py` | ~790 |
| Action 校验 | `backend/src/agents/harness/action_validator.py` | ~150 |
| 反思引擎 | `backend/src/agents/harness/reflection_engine.py` | ~135 |
| Fallback 策略 | `backend/src/agents/harness/fallback_policy.py` | ~127 |
| 记忆状态 | `backend/src/agents/harness/memory_state.py` | ~80 |
| 记忆更新 | `backend/src/agents/harness/memory_updater.py` | ~355 |
| 记忆检索 | `backend/src/agents/harness/memory_retriever.py` | ~250 |
| 记忆固化 | `backend/src/agents/harness/memory_consolidator.py` | ~350 |
| 持久记忆 | `backend/src/agents/harness/persistent_memory.py` | ~370 |
| Agent 画像 | `backend/src/agents/harness/agent_profile.py` | ~120 |
| 信息过滤 | `backend/src/communication/information_filter.py` | ~540 |
| 日志 | `backend/src/logs/game_logger.py` | ~430 |
| 复盘 | `backend/src/evaluation/reviewer.py` | ~490 |
| 指标 | `backend/src/evaluation/metrics.py` | ~180 |
| API 服务 | `backend/src/api/app.py` | ~1800 |
| 单局脚本 | `backend/scripts/run_single_game.py` | ~370 |
| 批量脚本 | `backend/scripts/run_batch_games.py` | ~180 |
| 前端主入口 | `frontend/src/App.js` | ~568 |
| 前端 Hook | `frontend/src/hooks/useGameState.js` | ~310 |
| 测试-Harness | `backend/tests/test_harness.py` | 130 用例 |
| 测试-API | `backend/tests/test_api_contract.py` | 32 用例 |

---

> **总体评分**：作为多智能体研究实验平台 **7/10**，作为游戏产品 **3/10**。
> **核心矛盾**：工程架构完善（Harness + 信息隔离 + 日志评测），但 Agent 推理深度不足（规则主导 + Memory 未闭环 + LLM 退化）。
> **最重要的一件事**：让 LLM 真正做决策，让 Memory 真正影响决策。
