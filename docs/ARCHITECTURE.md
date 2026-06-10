# 🏗️ 系统架构详解

本文档详细描述狼人杀 Multi-Agent Arena 的系统架构设计，可作为论文/报告中的系统设计章节基础。

---

## 🎯 为什么不是硬编码角色 Agent？

### 硬编码架构的问题

如果采用硬编码角色 Agent（`WerewolfAgent`、`SeerAgent`、`VillagerAgent` 等），会存在以下问题：

1. **代码重复**: 每个角色 Agent 都有大量重复代码
2. **难以扩展**: 新增角色需要创建新的 Agent 类
3. **难以调优**: 不同角色的策略调优需要修改多处代码
4. **难以观测**: 不同 Agent 的日志格式不统一，难以统一分析
5. **耦合度高**: Agent 与游戏逻辑耦合严重

---

### Harness 架构的优势

本项目采用 **Harness 架构**，核心思想是：**统一的 PlayerAgent + 角色特定的 Prompt**，而非硬编码角色 Agent。

优势包括：

1. **统一的推理接口**: 所有角色使用相同的 `PlayerAgent` 类
2. **可扩展性强**: 新增角色只需添加新的 Prompt 配置
3. **模块化设计**: 各组件解耦（PromptBuilder、ActionParser、LLM 等）
4. **可观测性好**: 统一的日志格式，便于分析
5. **Prompt 驱动**: 角色行为由 Prompt 控制，调优更灵活

---

## 📊 系统架构总览

```mermaid
graph TB
    subgraph Frontend["前端层 (React)"]
        GH[GameHeader<br/>游戏头部]
        PP[PlayerPanel<br/>玩家面板]
        GET[GameEventTimeline<br/>事件时间线]
        LSP[LLMStatsPanel<br/>LLM统计]
        App[App.js<br/>主应用]
    end

    subgraph APILayer["API 层 (FastAPI)"]
        REST[REST API<br/>游戏控制]
        WS[WebSocket Server<br/>多视角推送]
    end

    subgraph GameEngine["GameEngine 核心层"]
        GM[GameEngine<br/>游戏引擎]
        PM[Phase Manager<br/>阶段管理]
        RM[Role Manager<br/>角色管理]
        RE[Rule Engine<br/>规则引擎]
    end

    subgraph InfoControl["信息控制层"]
        IF[Information Filter<br/>信息过滤]
        IC[Information Control<br/>信息控制]
    end

    subgraph AgentSystem["Agent 系统层"]
        PA[PlayerAgent<br/>统一玩家智能体]
        PB[PromptBuilder<br/>提示词构建]
        AP[ActionParser<br/>动作解析]
        LLM[LLM Integration<br/>真实/Fake LLM]
    end

    subgraph LoggingReview["日志与复盘层"]
        GL[GameLogger<br/>游戏日志]
        GR[GameReviewer<br/>复盘生成]
        ME[Metrics<br/>指标统计]
    end

    App -->|REST API| REST
    App -->|WebSocket| WS
    REST --> GM
    WS --> IF
    GM --> PM
    GM --> RM
    GM --> RE
    GM --> IF
    IF --> IC
    GM --> PA
    PA --> PB
    PA --> AP
    PA --> LLM
    GM --> GL
    GL --> GR
    GL --> ME
    GR -->|JSON/Markdown| Reports
    GL -->|JSON| Logs
```

---

## 🧱 核心组件详解

### 1. GameEngine（游戏引擎）

**位置**: `src/game/game_engine.py`

**职责**:
- 游戏主循环控制
- 协调各个组件
- 状态管理

**核心流程**:
```
初始化游戏
  ├─ 分配角色
  └─ 初始化玩家
游戏主循环
  ├─ 夜晚阶段
  │   ├─ 狼人行动
  │   ├─ 预言家查验
  │   ├─ 女巫行动
  │   └─ 守卫守护
  ├─ 白天阶段
  │   ├─ 宣布死亡
  │   ├─ 玩家发言
  │   └─ 投票阶段
  └─ 判断胜负
```

---

### 2. Phase Manager（阶段管理）

**位置**: `src/game/phase_manager.py`

**职责**:
- 管理游戏阶段流转
- 阶段时序控制
- 当前阶段状态维护

**阶段列表**:
- `night_start` - 夜晚开始
- `werewolf_action` - 狼人行动
- `seer_action` - 预言家行动
- `witch_action` - 女巫行动
- `guard_action` - 守卫行动
- `night_end` - 夜晚结束
- `day_start` - 白天开始
- `announce_death` - 宣布死亡
- `speech` - 发言阶段
- `vote` - 投票阶段
- `judgement` - 处决阶段
- `day_end` - 白天结束

---

### 3. Role Manager（角色管理）

**位置**: `src/game/role_manager.py`

**职责**:
- 角色分配
- 角色状态管理
- 角色能力查询

**支持的角色**:
- `villager` - 村民
- `werewolf` - 狼人
- `seer` - 预言家
- `witch` - 女巫（解药/毒药）
- `guard` - 守卫
- `hunter` - 猎人（可选扩展）
- `idiot` - 白痴（可选扩展）

---

### 4. Rule Engine（规则引擎）

**位置**: `src/game/...`

**职责**:
- 验证动作合法性
- 执行游戏规则
- 胜负条件判断

**规则示例**:
- 狼人每晚只能杀一个人
- 女巫的解药和毒药每局只能用一次
- 守卫不能连续两晚守护同一个人
- 预言家每晚可以查验一个人的身份
- 投票得票最多的人被处决

---

## 🔒 信息隔离机制

### 为什么需要信息隔离？

在狼人杀游戏中，**不同玩家看到的信息是不同的**：

- **狼人**: 知道队友是谁
- **预言家**: 知道查验过的人的身份
- **普通玩家**: 只知道公开信息

如果不做信息隔离，会导致：
- 信息泄露
- 游戏不公平
- Agent 可以"作弊"

---

### Information Filter（信息过滤）

**位置**: `src/communication/information_filter.py`

**职责**:
- 根据视角生成对应的可见状态
- 隐藏不应该看到的信息
- 确保信息隔离

**三种视角**:

1. **公众视角 (public)**:
   - 隐藏所有玩家的角色身份
   - 只显示公开信息
   - 适合观众观看

2. **玩家视角 (player)**:
   - 只显示该玩家能看到的信息
   - 显示该玩家自己的角色
   - 隐藏其他玩家的角色

3. **调试视角 (debug)**:
   - 上帝视角，显示所有信息
   - 显示所有玩家的角色身份
   - 仅供开发和调试使用

---

### Observation（观察对象）

**位置**: `src/communication/information_control.py`

为每个玩家构建的观察对象，包含：

- `public_history` - 公开历史事件
- `current_phase` - 当前阶段
- `alive_players` - 存活玩家列表
- `my_role` - 自己的角色（玩家视角才有）
- `my_id` - 自己的 ID
- `legal_actions` - 合法动作列表
- `my_witch_info` - 女巫的药瓶状态（如果是女巫）
- `my_guard_info` - 守卫的守护记录（如果是守卫）
- `my_seer_info` - 预言家的查验记录（如果是预言家）
- `my_wolf_info` - 狼人的队友信息（如果是狼人）

---

## 🤖 Agent 系统

### PlayerAgent（统一玩家智能体）

**位置**: `src/agents/player_agent.py`

**核心职责**:
- 接收 Observation
- 构建 Prompt
- 调用 LLM
- 解析 Action
- 返回结果

**核心流程**:
```
PlayerAgent.act(observation)
  ├─ 1. PromptBuilder.build(observation, role)
  │   └─ 构建角色特定的 Prompt
  ├─ 2. LLMIntegration.chat(prompt)
  │   └─ 调用真实 LLM 或 FakeLLM
  ├─ 3. ActionParser.parse(response, legal_actions)
  │   ├─ 解析 LLM 输出
  │   ├─ 验证动作合法性
  │   └─ 处理 Fallback
  └─ 返回 Action
```

---

### PromptBuilder（提示词构建）

**位置**: `src/agents/prompt_builder.py`

**职责**:
- 根据角色构建特定的 Prompt
- 注入 Observation 信息
- 格式化输出要求

**Prompt 结构**:
```
角色设定（system prompt）
  ├─ 你是一个{role}
  ├─ 你的目标是{goal}
  └─ 你的能力是{abilities}

游戏状态
  ├─ 当前阶段：{phase}
  ├─ 存活玩家：{alive_players}
  └─ 历史事件：{history}

你的信息
  ├─ 你的 ID：{my_id}
  └─ 你的角色：{my_role}

输出要求
  ├─ 严格按照 JSON 格式
  ├─ 必须包含字段：reasoning, action, target（如需要）, speech
  └─ 不要包含 Markdown 代码块标记

示例
  └─ {example}
```

**角色 Prompt 配置**: `prompts/role_prompts.yaml`

---

### ActionParser（动作解析）

**位置**: `src/agents/action_parser.py`

**职责**:
- 解析 LLM 输出为结构化 Action
- 验证动作合法性
- 处理 Fallback 情况
- 记录失败信息

**输出格式要求**:
```json
{
  "reasoning": "你的推理过程...",
  "action": "kill|vote|check|save|poison|guard|speech|skip",
  "target": 1,
  "speech": "你的公开演讲内容..."
}
```

**Fallback 策略**:
1. 尝试提取 JSON
2. 如果失败，尝试用正则提取关键字段
3. 如果还是失败，选择随机合法动作
4. 记录 Fallback 原因

---

### LLM Integration（LLM 集成）

**位置**: `src/agents/llm_integration.py`

**职责**:
- 统一的 LLM 调用接口
- 支持真实 LLM（OpenAI/DeepSeek）
- 支持 FakeLLM（模拟响应）
- Token 计数
- 费用估算
- 延迟统计
- 日志记录

**真实 LLM 支持**:
- OpenAI API
- DeepSeek API
- 通用 LLM API（通过环境变量配置）

**FakeLLM**:
- 预定义的模拟响应
- 无需 API Key
- 适合演示和测试

**统计信息**:
```python
{
  "total_prompt_tokens": 12500,
  "total_completion_tokens": 3200,
  "total_tokens": 15700,
  "estimated_cost": 0.00471,
  "llm_call_count": 45,
  "average_latency_ms": 1234.5,
  "average_tokens_per_action": 348.9
}
```

---

## 📝 日志系统

### GameLogger（游戏日志）

**位置**: `src/logs/game_logger.py`

**职责**:
- 记录游戏过程的每个事件
- 输出 JSON 格式的完整日志
- 输出摘要日志

**日志内容**:
- 游戏开始/结束
- 阶段转换
- 玩家发言
- 投票结果
- 死亡事件
- 夜间行动
- LLM 输入输出

**日志文件**:
- `{game_id}.json` - 完整游戏日志
- `{game_id}_summary.json` - 游戏摘要
- `{game_id}_llm_output.json` - LLM 输出统计
- `{game_id}_llm_full.json` - LLM 完整日志（可选）

---

## 📊 复盘系统

### GameReviewer（复盘生成）

**位置**: `src/evaluation/reviewer.py`

**职责**:
- 从游戏日志生成复盘报告
- 提取关键事件
- 统计投票数据
- 识别转折点
- 生成改进建议

**输出格式**:
- JSON 格式（便于程序处理）
- Markdown 格式（便于阅读）

**报告内容**:
1. **游戏概览**:
   - 游戏 ID
   - 游戏时长（天数）
   - 获胜方
   - 存活玩家

2. **关键事件**:
   - 重要的死亡事件
   - 关键投票
   - 转折点

3. **玩家分析**:
   - 每个玩家的行动
   - 发言记录
   - 投票记录

4. **投票统计**:
   - 每轮投票详情
   - 得票统计

5. **LLM 统计**:
   - Token 使用量
   - 费用估算
   - 延迟统计
   - Fallback 次数
   - 代表性发言

6. **改进建议**:
   - Prompt 调优建议
   - 策略改进方向

---

### Metrics（指标统计）

**位置**: `src/evaluation/metrics.py`

**职责**:
- 计算单局游戏指标
- 聚合多局游戏统计
- 生成对比报告

**统计指标**:
- `game_count` - 游戏局数
- `win_rate` - 胜率（狼人/好人）
- `average_days` - 平均游戏天数
- `fallback_rate` - Fallback 率
- `valid_json_rate` - 有效 JSON 率
- `average_latency_ms` - 平均延迟
- `total_tokens` - 总 Token 数
- `estimated_cost` - 估算费用

---

## 🌐 WebSocket 实时更新

### WebSocket Server（WebSocket 服务）

**位置**: `src/api/app.py`

**职责**:
- 接受前端 WebSocket 连接
- 订阅视角模式
- 实时推送游戏状态
- 推送游戏事件

**多视角推送**:
- 每个连接可以订阅不同的视角
- 后端根据视角过滤状态
- 实时推送给前端

**消息类型**:
- `game_state` - 完整游戏状态
- `game_event` - 单个游戏事件
- `llm_stats` - LLM 统计更新

---

## 🎨 前端架构

### 组件结构

```
App.js (主应用)
  ├─ GameHeader
  │   ├─ 游戏 ID
  │   ├─ 当前阶段
  │   ├─ 天数
  │   ├─ 存活玩家数
  │   └─ 视角切换器
  ├─ PlayerPanel
  │   └─ PlayerCard (多个)
  │       ├─ 玩家 ID
  │       ├─ 角色（仅调试视角可见）
  │       └─ 存活/死亡状态
  ├─ GameEventTimeline
  │   └─ 事件列表
  ├─ SpeechFeed
  │   └─ 演讲气泡
  ├─ VoteStatsPanel
  │   └─ 投票统计
  └─ LLMStatsPanel (仅调试视角可见)
      ├─ LLM 调用次数
      ├─ 总 Token 数
      ├─ 平均延迟
      └─ 估算费用
```

### useGameState Hook（自定义 Hook）

**职责**:
- 管理 WebSocket 连接
- 订阅视角
- 维护游戏状态
- 提供状态更新

---

## ⚠️ 当前限制

1. **真实 LLM 成本**:
   - 多局真实 LLM 游戏成本较高
   - 需要合理控制游戏规模

2. **Prompt 稳定性**:
   - LLM 输出可能不稳定
   - 需要 Fallback 机制

3. **游戏规模**:
   - 当前支持 6-10 人游戏
   - 更大规模需要优化

4. **角色扩展**:
   - 当前支持基础角色
   - 新增角色需要配置 Prompt

5. **前端实时性**:
   - WebSocket 重连机制可改进
   - 状态同步可优化

---

## 🚀 后续扩展方向

### P0 - 近期优化

1. **Prompt 调优实验**:
   - A/B 测试不同 Prompt
   - 收集效果数据
   - 迭代优化

2. **多模型对比**:
   - OpenAI vs DeepSeek vs Claude
   - 效果对比
   - 成本对比

3. **Leaderboard 系统**:
   - 记录不同 Prompt/模型的表现
   - 排行榜展示
   - 性能指标对比

### P1 - 中期扩展

1. **自进化机制**:
   - 从复盘日志中学习
   - 自动优化 Prompt
   - 策略迭代

2. **多人对战模式**:
   - 人类玩家 vs AI
   - AI vs AI 观战
   - 实时交互

3. **更多角色**:
   - 猎人
   - 白痴
   - 丘比特
   - 长老
   - 等等

### P2 - 长期愿景

1. **Web 平台**:
   - 在线游戏平台
   - 用户系统
   - 历史记录
   - 社区功能

2. **研究工具**:
   - Prompt 调优工作台
   - LLM 行为分析
   - 可视化调试

---

## 📚 代码参考

| 模块 | 文件位置 |
|------|---------|
| GameEngine | `src/game/game_engine.py` |
| PhaseManager | `src/game/phase_manager.py` |
| RoleManager | `src/game/role_manager.py` |
| InformationFilter | `src/communication/information_filter.py` |
| PlayerAgent | `src/agents/player_agent.py` |
| PromptBuilder | `src/agents/prompt_builder.py` |
| ActionParser | `src/agents/action_parser.py` |
| LLMIntegration | `src/agents/llm_integration.py` |
| GameLogger | `src/logs/game_logger.py` |
| GameReviewer | `src/evaluation/reviewer.py` |
| Metrics | `src/evaluation/metrics.py` |
| API Server | `src/api/app.py` |
| Role Prompts | `prompts/role_prompts.yaml` |
