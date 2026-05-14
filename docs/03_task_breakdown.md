# 任务拆解：狼人杀多智能体长期记忆 Demo

## 优先级标识

| 标识 | 含义 |
|------|------|
| **P0** | 核心路径，不可跳过 |
| **P1** | 重要功能，无 P0 即可开始 |
| **P2** | 增强功能，后续迭代 |

## 任务依赖关系图

```
P0-1 (项目骨架: 数据模型 + 配置 + 持久化层)
  ├─→ P0-2 (游戏引擎集成)
  │     ├─→ P0-2.5 (WebSocket 基础设施)
  │     │     ├─→ P0-3 (Agent 基础系统)
  │     │     │     ├─→ P0-4 (记忆系统)
  │     │     │     │     ├─→ P0-5 (50 局游戏编排 + API)
  │     │     │     │     │     └─→ P0-6 (画像引擎)
  │     │     │     │     └─→ P1-2 (向量检索增强)
  │     │     │     └─→ P1-1 (角色策略增强)
  │     │     └─→ P1-3 (游戏日志/可观测)
  │     └─→ P2-1 (前端)
```

---

## P0 任务 — 核心路径

### P0-1：项目骨架与数据模型

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | 02_tech_stack.md 中的项目目录结构 |
| **Output** | 完整的后端项目脚手架 |
| **耗时估计** | 1-2 个会话 |

**具体工作：**

1. 创建 `backend/` 目录及所有子模块空目录
2. 创建 `requirements.txt`（FastAPI, uvicorn, pydantic, chromadb, httpx, python-dotenv, aiosqlite）
3. 实现配置管理 `config/settings.py`
   - 从 `.env` 加载所有配置项
   - 提供类型安全的 Settings 类（基于 Pydantic BaseSettings）
   - 定义默认值，支持环境变量覆盖
4. 定义核心数据模型：
   - `models/game.py` — Game, Round, PlayerState, GameResult
   - `models/agent.py` — AgentConfig, AgentDecision
   - `models/memory.py` — MemoryEntry, MemoryQuery
   - `models/profile.py` — PlayerProfile, PhaseProfile
   - `models/events.py` — 所有 WebSocket 事件模型
5. 实现数据持久化层 `storage/`
   - `storage/base.py` — 仓储基类
   - `storage/game_repo.py` — 游戏记录读写（SQLite/JSON）
   - `storage/profile_repo.py` — 画像数据读写（JSON）
6. 创建 `main.py`（FastAPI 应用骨架，/health 端点）
7. 创建 `data/` 目录结构
8. 配置 pytest 测试框架，编写项目级别 conftest.py

**验收条件：**
- [x] `uvicorn backend.main:app` 启动成功
- [x] `GET /health` 返回 200
- [x] 所有 Pydantic 模型可实例化，无校验错误
- [x] `settings.py` 正确加载 `.env` 文件中的配置项
- [x] `GameRepo` 可写入和读取一条游戏记录
- [x] `pytest` 可发现并执行测试

---

### P0-2：游戏引擎集成

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-1 的数据模型 |
| **Output** | 可执行的狼人杀游戏引擎 |
| **耗时估计** | 1-2 个会话 |

**具体工作：**

1. 调研并选择一个合适的开源 Python 狼人杀引擎（或确认需要自研）
2. 如果无合适引擎，自行实现精简版引擎，覆盖：
   - 角色分配（2 狼、1 预言家、1 女巫、2 村民）
   - 夜晚阶段：狼人刀人 → 预言家验人 → 女巫操作
   - 白天阶段：发言 → 投票 → 放逐
   - 胜利条件：狼人全部出局（好人胜）或 好人数量 ≤ 狼人数量（狼人胜）
3. 实现 `game_engine/adapter.py` — 统一接口封装
4. 实现 `game_engine/orchestrator.py` — 游戏流程编排，提供 step-by-step 模式（支持外部输入决策）
5. 编写单元测试

**自研引擎核心接口（如果选择自研）：**

```python
class GameEngine:
    def create_game(self, player_ids: list[str], roles: dict[str, str]) -> str: ...
    def get_available_actions(self, game_id: str, player_id: str) -> list[Action]: ...
    def submit_action(self, game_id: str, player_id: str, action: Action) -> GameState: ...
    def get_game_state(self, game_id: str) -> GameState: ...
    def is_game_over(self, game_id: str) -> bool: ...
```

**验收条件：**
- [x] 可执行完整 6 人局（AI 决策模拟），直到分出胜负
- [x] 所有角色技能正确触发
- [x] 胜负判定准确
- [x] 游戏状态机（STATE_NIGHT → STATE_DAY → STATE_VOTE → ...）正确流转
- [x] 单元测试覆盖核心流程

---

### P0-2.5：WebSocket 基础设施

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-1 数据模型 |
| **Output** | 可广播游戏事件的 WebSocket 服务 |
| **耗时估计** | 0.5 个会话 |

**具体工作：**

1. 实现 `ws/connection_manager.py` — 连接管理器
   - 客户端连接注册/注销
   - 连接健康检查（心跳）
   - 断线自动清理
2. 实现 `ws/broadcast.py` — 消息广播
   - 单事件广播到所有已连接客户端
   - 支持按事件类型过滤
3. 实现 `ws/events.py` — 事件类型定义（复用 models/events.py）
4. 在 FastAPI 应用中注册 WebSocket 端点

**验收条件：**
- [x] 客户端可连接 `ws://host/ws/game` 并收到事件
- [x] 多个客户端同时连接正常
- [x] 客户端断开后自动清理，不报错
- [x] 心跳机制正常工作

---

### P0-3：Agent 基础系统

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-1 数据模型，P0-2 引擎接口 |
| **Output** | 可接入引擎的 6 Agent 系统 |
| **耗时估计** | 2-3 个会话 |

**具体工作：**

1. 实现 `agents/base_agent.py` — Agent 基类
   - 游戏信息处理
   - LLM Prompt 构建
   - 决策解析
2. 实现 `agents/llm_client.py` — 异步 LLM API 客户端
   - 支持 API Key 配置
   - 超时和重试（超时 30s，格式错误重试 1 次）
   - 降级策略：超时/重试失败后返回默认决策
   - Token 用量统计
   - 支持 Anthropic / OpenAI 切换
3. 实现 `agents/prompts.py` — 各角色系统 Prompt
   - 通用游戏规则 Prompt
   - 狼人 Prompt（含夜间互通逻辑）
   - 预言家 Prompt
   - 女巫 Prompt
   - 村民 Prompt
4. 实现 `agents/manager.py` — Agent 管理器
   - 6 个 Agent 的创建和生命周期
   - 游戏事件分发到对应 Agent
   - 决策收集与汇总
   - 并发控制（调用 LLM 时的并发限制）
5. 编写集成测试（Agent + 引擎联调）

**LLM 调用策略：**
- 白天发言阶段：按顺序串行调用（发言有先后依赖关系）
- 投票阶段：并行调用（独立决策）
- 夜晚阶段：按角色顺序调用

**验收条件：**
- [x] 6 个 Agent 可独立接入 LLM API
- [x] Agent 管理器正确分发角色信息，无信息泄漏（非狼不知狼队友，非预言家不知验人结果）
- [x] Agent 管理器能协调多 Agent 的调用顺序
- [x] LLM 调用超时或返回格式错误时，Agent 不崩溃，使用默认决策继续运行
- [x] 可完整运行 1 局（Agent 驱动引擎）

---

### P0-4：记忆系统

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-1 数据模型，P0-3 Agent 接口 |
| **Output** | 完整的记忆读写系统 |
| **耗时估计** | 1-2 个会话 |

**具体工作：**

1. 实现 `memory/vector_store.py` — Chroma 封装
   - 初始化/连接
   - 文档添加
   - 相似度检索
   - 按条件过滤
2. 实现 `memory/schemas.py` — 记忆数据结构
   ```python
   class MemoryEntry(BaseModel):
       agent_id: str
       game_id: int
       category: str  # "result" | "impression" | "strategy" | "style"
       content: str
       embedding: list[float]  # auto-generated
       importance: float  # 1-10
       timestamp: datetime
   ```
3. 实现 `memory/summarizer.py` — 记忆总结
   - 单局关键事件提取（调用 LLM）
   - 记忆压缩和优先级排序
4. 实现 `memory/memory_manager.py` — 读写管理
   - 每局后批量写入（接收 Agent 轨迹 → 生成记忆 → 存储）
   - 记忆检索（游戏前加载相关记忆到 Agent Prompt）
   - 记忆老化/覆盖策略（控制向量库大小）

**记忆分类详细定义：**

| 类别 | 内容 | 重要性评分 |
|------|------|-----------|
| `game_result` | 本局胜负、角色、存活轮次 | 10 |
| `player_impression` | 对其他玩家的行为印象 | 7 |
| `strategy_insight` | 学到的策略经验 | 8 |
| `key_event` | 关键转折事件 | 6 |
| `speech_pattern` | 语言风格记录 | 4 |

**验收条件：**
- [x] 1 局结束后可生成 6 份记忆数据
- [x] 向量检索按语义相似度正确返回 Top-3 相关记忆
- [x] 支持按 Agent、分类、时间范围过滤检索
- [x] 记忆压缩后，同一 Agent 最近 3 局的胜率推断准确（与原始记录比对一致）

---

### P0-5：50 局游戏编排

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-2 引擎，P0-3 Agent 系统，P0-4 记忆系统 |
| **Output** | 可连续执行 50 局的编排器 |
| **耗时估计** | 1 个会话 |

**具体工作：**

1. 实现 REST API 路由层 `api/`
   - `api/game.py` — 游戏相关端点（启动、状态、历史、详情）
   - `api/agents.py` — Agent 列表和画像查询
   - `api/schedule.py` — 编排控制端点
   - `api/memory.py` — 记忆查询端点
2. 实现游戏编排器 `game_engine/scheduler.py`
   - 管理 50 局循环
   - 每局结束后触发记忆更新
   - 每 10 局触发阶段画像生成
   - 错误恢复（某局失败可重试/跳过）
   - 持久化进度（崩溃后可恢复）
3. 实现进度管理
   - 记录当前已完成的局数
   - 记录每局结果摘要
   - 生成运行统计（平均耗时、Token 消耗等）
4. 添加 API 端点控制执行
   - `POST /api/schedule/start` — 启动 50 局
   - `GET /api/schedule/status` — 当前进度
   - `POST /api/schedule/pause` — 暂停
   - `POST /api/schedule/resume` — 恢复

**验收条件：**
- [x] 可连续执行 50 局不间断
- [x] 每局后记忆正确更新
- [x] 每 10 局生成阶段画像
- [x] 支持暂停和恢复
- [x] 50 局后生成 6 份最终画像

---

### P0-6：画像引擎

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-4 记忆数据 |
| **Output** | 6 个玩家的完整画像 |
| **耗时估计** | 1 个会话 |

**具体工作：**

1. 实现 `profiling/metrics.py` — 统计指标
   - 总胜率、各角色胜率
   - 存活轮次统计
   - 投票准确率（跟随狼人/反对狼人的投票比例）
   - 发言长度和频率统计
2. 实现 `profiling/generator.py` — 画像生成
   - 读取 Agent 全部记忆（向量检索）
   - 调用 LLM 综合分析行为模式
   - 生成结构化画像输出
3. 实现 `profiling/templates.py` — 画像输出格式

**画像输出结构：**

```json
{
  "agent_id": "wolf_1",
  "total_games": 50,
  "overall_win_rate": 0.48,
  "role_stats": {
    "werewolf": {"games": 18, "wins": 10, "win_rate": 0.56},
    "seer": {"games": 8, "wins": 3, "win_rate": 0.38},
    "witch": {"games": 8, "wins": 4, "win_rate": 0.50},
    "villager": {"games": 16, "wins": 7, "win_rate": 0.44}
  },
  "behavioral_profile": {
    "aggression": 0.7,
    "deception": 0.8,
    "cooperation": 0.3,
    "logic": 0.6,
    "intuition": 0.5
  },
  "notable_patterns": [
    "擅长首夜刀预言家",
    "狼人局发言倾向于附和他人"
  ],
  "improvement_curve": [
    {"phase": 1, "win_rate": 0.3},
    {"phase": 2, "win_rate": 0.4},
    {"phase": 3, "win_rate": 0.5},
    {"phase": 4, "win_rate": 0.6},
    {"phase": 5, "win_rate": 0.6}
  ],
  "phase_profiles": [...]
}
```

**验收条件：**
- [x] 正确读取 Chroma 中的记忆数据
- [x] 胜率、角色分布等统计数据与游戏记录比对一致（抽查 3 局）
- [x] 阶段性画像和最终画像格式一致
- [x] notable_patterns 中的陈述与游戏记录无矛盾（人工抽查）

---

## P1 任务 — 重要功能

### P1-1：角色策略增强

| 字段 | 内容 |
|------|------|
| **Owner** | AI 工程师 |
| **Input** | P0-3 Agent 系统 |
| **Output** | 更拟人化的角色行为 |
| **耗时估计** | 1-2 个会话 |

**具体工作：**

1. 狼人协作策略
   - 夜间统一目标选择
   - 白天配合演戏策略
2. 预言家策略
   - 验人优先级算法
   - 如何适时暴露身份
3. 女巫策略
   - 解药使用时机（首夜自救策略）
   - 毒药使用判断
4. 村民策略
   - 基于发言逻辑的投票推理
   - 平民带队能力

**验收条件：**
- [x] 狼人之间夜间选择同一目标（不出现夜间分票）
- [x] 狼人白天发言不自曝身份
- [x] 预言家查验结果在白天发言中可用于推理（不要求必须公开）
- [x] 村民不使用夜晚信息发言
- [x] 连续 5 局行为记录中无角色矛盾行为

---

### P1-2：向量检索增强

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-4 记忆系统 |
| **Output** | 优化的记忆检索策略 |
| **耗时估计** | 1 个会话 |

**具体工作：**

1. 实现混合检索（向量相似度 + 元数据过滤）
2. 记忆相关性排序和 Top-K 选择策略
3. 记忆上下文窗口管理（防止 Prompt 超长）
4. 记忆时效性加权（近期记忆权重更高）

**验收条件：**
- [x] 检索结果准确率提升
- [x] Agent Prompt 不会因加载记忆而超长
- [x] 近期记忆优先被加载

---

### P1-3：游戏日志与可观测性

| 字段 | 内容 |
|------|------|
| **Owner** | 后端工程师 |
| **Input** | P0-5 游戏编排 |
| **Output** | 完整的日志和监控 |
| **耗时估计** | 0.5 个会话 |

**具体工作：**

1. 结构化日志（JSON format）
   - 每步决策记录
   - LLM 调用日志（Prompt + Response）
   - Token 用量统计
2. 游戏回放数据生成
3. LLM 调用成本统计
4. 错误监控和告警

**验收条件：**
- [x] 可回溯每局的每一步决策
- [x] 有完整的 Token 消耗统计
- [x] 错误时可定位到具体 Agent 和步骤

---

## P2 任务 — 增强功能

### P2-1：前端完善

| 字段 | 内容 |
|------|------|
| **Owner** | 前端工程师 |
| **Input** | 后端 API |
| **Output** | 完整前端应用 |
| **耗时估计** | 2-3 个会话 |

**具体工作：**

1. Next.js 项目初始化
   - 配置 Tailwind + shadcn/ui
   - 配置 WebSocket 连接
2. 游戏实时看板
   - 当前局状态展示
   - Agent 发言气泡
   - 投票结果面板
   - 角色状态面板
3. 历史回放（逐局查看，不含时间轴控制）
   - 对局列表
   - 逐局详情查看（事件流水、发言记录）
   - 关键事件标记
4. 画像展示
   - 折线图：胜率趋势
   - 表格：各角色胜率统计
   - 行为模式文本展示
5. 控制面板
   - 启动/暂停 50 局
   - 进度条
   - 日志查看器

**验收条件：**
- [x] 可实时观看游戏进程
- [x] 可查看任意历史对局的详细记录
- [x] 6 个 Agent 画像正确展示（统计数据 + LLM 文本分析）
- [x] 可控制 50 局的启动和暂停

---

## 执行顺序建议

### 第一阶段：核心骨架（P0-1 → P0-2 → P0-2.5 → P0-3）

```
第 1-2 会话: P0-1 项目骨架 + 配置 + 持久化层
第 3 会话: P0-2 游戏引擎
第 4 会话: P0-2.5 WebSocket 基础设施
第 5-6 会话: P0-3 Agent 系统
```

### 第二阶段：记忆与编排（P0-4 → P0-5）

```
第 5-6 会话: P0-4 记忆系统
第 7 会话: P0-5 游戏编排
```

### 第三阶段：画像与增强（P0-6 → P1）

```
第 8 会话: P0-6 画像引擎
第 9-10 会话: P1-1 角色策略 + P1-2 检索增强 + P1-3 日志
```

### 第四阶段：前端（P2-1）

```
第 11-14 会话: P2-1 前端
```

## 依赖清单

| 依赖 | 任务 |
|------|------|
| 开源狼人杀引擎 | P0-2 |
| Anthropic/OpenAI API Key | P0-3 |
| ChromaDB | P0-4 |
| Node.js 18+ | P2-1 |
