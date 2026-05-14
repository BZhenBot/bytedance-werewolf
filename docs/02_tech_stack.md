# 技术架构设计：狼人杀多智能体长期记忆 Demo

## 1. 系统架构概览

```
┌─────────────────────────────────────────────────────────────────┐
│                         前端 (Next.js)                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                              │
│  │ 游戏实时  │  │ 历史回放  │  │ 画像展示  │                              │
│  │ 看板      │  │ 页面     │  │ 页面     │                              │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘                              │
│       └──────────────┴─────────────┴─────────────────────────────────── │
│                        ▲  WebSocket / REST                      │
├────────────────────────┼────────────────────────────────────────┤
│                  后端 (FastAPI)                                  │
│  ┌──────────┐  ┌──────┴──────┐  ┌──────────┐  ┌──────────┐   │
│  │ 游戏引擎  │  │ Agent 管理器 │  │ 记忆系统  │  │ 画像引擎  │   │
│  │ 集成层    │  │            │  │          │  │          │   │
│  └────┬─────┘  └──────┬─────┘  └────┬─────┘  └────┬─────┘   │
│       │               │             │             │          │
│  ┌────┴─────┐    ┌────┴─────┐  ┌────┴─────┐  ┌────┴─────┐   │
│  │ 开源引擎  │    │ LLM API  │  │ 向量数据库 │  │ 分析模块  │   │
│  │ (Python)  │    │ Gateway  │  │(Chroma)  │  │          │   │
│  └──────────┘    └──────────┘  └──────────┘  └──────────┘   │
│                                                               │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │                   数据存储层                              │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐  │  │
│  │  │ 游戏记录  │  │ Agent    │  │ 画像 / 对话记录       │  │  │
│  │  │ (SQLite)  │  │ 记忆向量  │  │ (JSON)               │  │  │
│  │  └──────────┘  └──────────┘  └──────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## 2. 技术选型

### 2.1 前端

| 技术 | 版本 | 用途 |
|------|------|------|
| React | 18+ | UI 框架 |
| TypeScript | 5+ | 类型安全 |
| Next.js | 14+ | 全栈 SSR 框架 |
| Tailwind CSS | 3+ | 样式 |
| shadcn/ui | latest | 组件库 |
| Recharts | 2+ | 数据可视化（画像图表） |
| WebSocket API | 原生 | 实时游戏推送 |

### 2.2 后端

| 技术 | 版本 | 用途 |
|------|------|------|
| Python | 3.11+ | 主语言 |
| FastAPI | 0.110+ | Web 框架 |
| Pydantic | 2+ | 数据校验 |
| Uvicorn | - | ASGI 服务器 |
| httpx | - | LLM API 客户端（异步） |
| celery / asyncio | - | 任务队列（可选） |

### 2.3 开源狼人杀引擎

**候选方案：**

| 引擎 | 语言 | 说明 |
|------|------|------|
| [werewolf-python](https://github.com/topics/werewolf-python) | Python | 优先选择 Python 原生实现 |
| [pywerewolf](https://github.com/TAGI-IA/pywerewolf) | Python | 另一可选 Python 实现 |
| 自定义封装 | Python | 如无合适引擎，自行实现核心逻辑 |

选择标准：
- Python 实现，可直接集成
- 支持标准 6 人配置
- 可扩展（支持接入 AI 决策而非真实玩家）

### 2.4 向量数据库

| 技术 | 说明 |
|------|------|
| **Chroma** | 轻量、嵌入式、Python 原生、MVP 首选 |
| Qdrant | 可选升级路径，需独立服务 |

MVP 阶段使用 Chroma（嵌入式模式，无需独立部署）。

**Embedding 模型：** 使用 Chroma 内置的 `all-MiniLM-L6-v2`（SentenceTransformers），本地运行，无需调用外部 Embedding API。首次启动自动下载模型文件（~80MB）。

### 2.5 LLM API

| 提供商 | 说明 |
|--------|------|
| Anthropic Claude API | 主选，支持长上下文、适合多 Agent 场景 |
| OpenAI API | 备选 |

### 2.6 环境变量管理

使用 `.env` 文件配置，通过 `python-dotenv` 加载：

```env
# LLM API
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-xxx
OPENAI_API_KEY=sk-xxx
LLM_MODEL=claude-sonnet-4-20250514
LLM_MAX_TOKENS=1024
LLM_TEMPERATURE=0.8
LLM_TIMEOUT=30

# 游戏配置
GAME_TOTAL_ROUNDS=50
GAME_PLAYER_COUNT=6

# 记忆系统
MEMORY_COLLECTION_NAME=werewolf_memories
MEMORY_TOP_K=5

# 路径
DATA_DIR=./data
CHROMA_DIR=./data/chroma

# 服务器
HOST=0.0.0.0
PORT=8000

# 限流
LLM_MAX_CONCURRENT=3
LLM_RATE_PER_MINUTE=30
```

## 3. 核心模块设计

### 3.1 游戏引擎集成层 (`game_engine/`)

```
game_engine/
├── __init__.py
├── adapter.py          # 开源引擎适配器
├── models.py           # 游戏数据模型
├── events.py           # 事件定义
└── orchestrator.py     # 游戏流程编排
```

职责：
- 封装开源引擎，暴露统一接口
- 将引擎输出转换为内部事件
- 管理游戏生命周期（创建、执行、结束）

### 3.2 Agent 管理器 (`agents/`)

```
agents/
├── __init__.py
├── base_agent.py        # Agent 基类
├── role_agents.py       # 各角色 Agent 实现
├── manager.py           # Agent 管理器（6 个 Agent 编排）
├── llm_client.py        # LLM API 客户端
└── prompts.py           # 系统 Prompt 模板
```

职责：
- 管理 6 个 Agent 的生命周期
- 调用 LLM API（每个 Agent 独立调用）
- 根据角色生成不同策略 Prompt
- 管理讨论环节的发言顺序

**LLM 调用策略：**

```
每轮决策流程：
1. 游戏引擎产生新状态 → Agent 管理器
2. 管理器提取相关信息 → 构建每个 Agent 的 Prompt
3. 并行/串行调用 LLM API（6 个请求）
4. 收集决策结果 → 返回游戏引擎
5. 引擎推进到下一状态
```

**限流与错误处理：**

```python
# 并发控制配置
LLM_MAX_CONCURRENT = 3     # 最多 3 个并发请求
LLM_RATE_PER_MINUTE = 30   # 每分钟上限
LLM_TIMEOUT = 30           # 单次请求超时(秒)
LLM_RETRY_COUNT = 1        # 格式错误重试次数

# 降级策略
- 超时 → 使用默认决策（随机投票/弃权）
- 格式错误 → 重试 1 次，失败则跳过该轮决策
- 连续失败 → 跳过该 Agent 操作，记录日志
```

### 3.3 记忆系统 (`memory/`)

```
memory/
├── __init__.py
├── vector_store.py      # 向量数据库封装
├── memory_manager.py    # 记忆读写管理
├── schemas.py           # 记忆数据结构
└── summarizer.py        # 记忆总结/压缩
```

**记忆数据结构：**

```python
class MemoryEntry(BaseModel):
    agent_id: str
    game_id: int
    round: int
    category: str  # "result" | "impression" | "strategy" | "style"
    content: str
    embedding: list[float]
    timestamp: datetime
    metadata: dict
```

**记忆更新流程（每局后批量）：**

```
1. 游戏结束 → 收集该局全部 Agent 的轨迹数据
2. 对每个 Agent，提取该局关键信息
3. 调用 LLM 总结关键事件和经验
4. 向量化存储到 Chroma
5. 更新 Agent 对其他玩家的印象评分
```

### 3.4 画像引擎 (`profiling/`)

```
profiling/
├── __init__.py
├── generator.py         # 画像生成器
├── metrics.py           # 统计指标计算
└── templates.py         # 画像模板
```

**画像生成时机：**
- 阶段性：每 10 局触发一次
- 最终：50 局结束后触发

**画像生成流程：**

```
1. 读取该 Agent 全部记忆（向量检索）
2. 统计共现模式、胜率、行为分布
3. 调用 LLM 综合分析和生成画像
4. 结构化输出画像 JSON
```

### 3.5 WebSocket 实时推送 (`ws/`)

```
ws/
├── __init__.py
├── connection_manager.py  # 连接管理
├── broadcast.py           # 消息广播
└── events.py              # 事件类型定义
```

**推送事件类型：**

| 事件 | 说明 | 频率 |
|------|------|------|
| `game_start` | 新局开始 | 每局 1 次 |
| `night_phase` | 夜晚阶段更新 | 每晚 1 次 |
| `day_phase` | 白天阶段更新 | 每白天 1 次 |
| `speech` | Agent 发言 | 每人每次 |
| `vote` | 投票结果 | 每天 1 次 |
| `elimination` | 放逐/死亡 | 按事件 |
| `round_result` | 回合结果 | 每轮 1 次 |
| `game_end` | 游戏结束 | 每局 1 次 |
| `profile_update` | 画像更新 | 每 10 局 |
| `final_profile` | 最终画像 | 50 局后 |

## 4. 数据流

### 4.1 单局游戏数据流

```
┌──────────┐    1. 初始状态     ┌──────────┐
│ 游戏引擎  │ ────────────────→  │ Agent 管理│
│ (开源引擎) │                   │ 器       │
│          │ ←──────────────── │          │
│          │   2. 决策 / 发言    │          │
└────┬─────┘                   └────┬─────┘
     │                              │
     │ 3. 事件推送                    │ 4. 记忆写入
     ▼                              ▼
┌──────────┐                  ┌──────────┐
│  WS 推送  │                  │ 记忆系统  │
│ (前端)    │                  │ (向量库)  │
└──────────┘                  └──────────┘
```

### 4.2 50 局全局数据流

```
循环 50 次:
  ┌─────────────┐
  │ 执行单局游戏  │ ─→ 记录游戏数据 → SQLite/JSON
  └──────┬──────┘
         │ 每局结束
         ▼
  ┌─────────────┐
  │ 批量更新记忆  │ ─→ 6 Agent 记忆 → Chroma
  └──────┬──────┘
         │ 每 10 局
         ▼
  ┌─────────────┐
  │ 生成阶段画像  │ ─→ 画像 JSON → 前端展示
  └─────────────┘

50 局后:
  ┌─────────────┐
  │ 生成最终画像  │ ─→ 6 份完整画像 → 前端展示
  └─────────────┘
```

## 5. API 设计

### 5.1 REST API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/game/start` | 启动新一轮游戏 |
| GET  | `/api/game/status` | 当前游戏状态 |
| GET  | `/api/game/history` | 历史对局列表 |
| GET  | `/api/game/{id}` | 单局详细记录 |
| GET  | `/api/agents` | Agent 列表 |
| GET  | `/api/agents/{id}/profile` | Agent 画像 |
| GET  | `/api/agents/{id}/profile/{phase}` | 阶段性画像 |
| GET  | `/api/memory/{agent_id}` | Agent 记忆概览 |

### 5.2 WebSocket API

| 端点 | 说明 |
|------|------|
| `ws://host/ws/game` | 游戏实时事件流 |
| `ws://host/ws/game/{id}` | 历史对局回放流 |

## 6. 项目目录结构

```
wolf/
├── frontend/               # Next.js 前端
│   ├── src/
│   │   ├── app/           # 页面路由
│   │   ├── components/    # 组件
│   │   ├── hooks/         # 自定义 hooks
│   │   └── lib/           # 工具函数
│   └── package.json
├── backend/                # FastAPI 后端
│   ├── game_engine/       # 游戏引擎
│   ├── agents/            # Agent 系统
│   ├── memory/            # 记忆系统
│   ├── profiling/         # 画像引擎
│   ├── ws/                # WebSocket
│   ├── api/               # REST API 路由
│   ├── models/            # 数据模型
│   ├── storage/           # 数据持久化层(SQLite/JSON 读写)
│   ├── config/            # 配置管理
│   └── main.py            # 入口
├── data/                   # 数据存储目录
│   ├── games/             # 游戏记录
│   ├── profiles/          # 画像数据
│   └── chroma/            # 向量数据库持久化
├── tests/                  # 测试
│   ├── unit/              # 单元测试
│   └── integration/       # 集成测试
└── docs/                   # 文档
```

## 7. 测试策略

### 7.1 测试框架

| 工具 | 用途 |
|------|------|
| pytest | 单元测试 + 集成测试 |
| pytest-asyncio | 异步测试 |
| pytest-cov | 覆盖率报告 |
| httpx | API 测试客户端 |

### 7.2 测试分层

| 层级 | 目标 | 运行频率 |
|------|------|----------|
| 单元测试 | 每个函数/类的独立行为验证 | 每次提交 |
| 集成测试 | 跨模块协作（引擎+Agent、Agent+记忆） | 每次提交 |
| 端到端测试 | 完整 1 局游戏流程 | 每日/每次构建 |

### 7.3 关键测试覆盖点

- 引擎状态机全路径覆盖
- Agent 决策格式解析（含异常格式）
- 记忆向量化、检索、过滤
- 画像统计数据准确性
- API 请求响应格式

## 8. 关键设计决策

| 决策 | 选择 | 理由 |
|------|------|------|
| 引擎集成方式 | 适配器模式 | 隔离引擎实现，便于切换 |
| Agent 调用方式 | 每 Agent 独立调用 API | 真实多智能体行为，但注意并发控制 |
| 记忆更新时机 | 每局后批量更新 | 减少 LLM 调用次数，性价比高 |
| 向量数据库 | Chroma 嵌入式 | MVP 无需独立服务 |
| Embedding 模型 | all-MiniLM-L6-v2（本地） | 零外部依赖，启动即用 |
| 前端通信 | WebSocket + REST | 实时性 + 历史查询兼顾 |
| 游戏数据持久化 | SQLite | 轻量，50 局数据量级适合 |
| 50 局执行方式 | FastAPI 后台任务（asyncio） | 无需 Celery/Redis，降低运维复杂度 |
| 配置管理 | .env + python-dotenv | 简单，12-Factor App 标准做法 |
