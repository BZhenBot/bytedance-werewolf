# 狼人杀多智能体记忆系统

6 个 AI Agent 连续进行 50 局狼人杀游戏，每局后更新长期记忆，生成玩家画像。支持启发式 Agent 和 LLM Agent，提供实时 WebSocket 直播的实验 Dashboard。

## 系统架构

```mermaid
graph TD
    subgraph 前端["Frontend (Next.js)"]
        Dashboard[Dashboard 页面]
        Games[对局列表]
        Agents[Agent 画像]
        Memory[记忆查看]
        Reports[报告页面]
        Experiments[实验运行]
    end

    subgraph 后端["Backend (FastAPI)"]
        REST[REST API]
        WS[WebSocket Server]
        Engine[游戏引擎]
        AgentMgr[Agent 管理器]
        MemoryStore[记忆存储]
        Eval[评估系统]
    end

    subgraph Agents["Agent 层"]
        Heuristic[HeuristicAgent<br/>规则驱动]
        LLMAgent[LLMAgent<br/>大模型驱动]
    end

    subgraph Storage["存储层"]
        JSON[JSON 文件存储]
        ChromaDB[ChromaDB 向量库]
    end

    Experiments -->|POST /api/experiments/run| REST
    Dashboard -->|GET /api/dashboard| REST
    WS <-->|实时事件流| Experiments
    WS <-->|实时事件流| Dashboard

    Engine --> AgentMgr
    AgentMgr --> Heuristic
    AgentMgr --> LLMAgent
    AgentMgr --> MemoryStore
    MemoryStore --> JSON
    MemoryStore --> ChromaDB
    Engine --> Eval

    REST --> Engine
    REST --> MemoryStore
    REST --> Eval
```

## 核心设计思路

### 1. 游戏引擎：无状态规则引擎

`GameEngine` 仅强制执行狼人杀规则，**不做任何决策**。所有动作（刀杀、查验、投票、发言）由外部 Agent 注入。引擎和 Agent 完全解耦，更换 Agent 类型不影响引擎逻辑。

**游戏流程**：夜晚（狼人 → 预言家 → 女巫 → 结算）→ 白天（发言 → 投票 → 淘汰），循环直到一方胜利。支持平局重投、平安日等边界规则。

### 2. Agent 架构：统一接口 + 两级实现

所有 Agent 继承 `BaseAgent`，共享 `BeliefState`（信念状态）和决策接口：

```
BaseAgent
├── HeuristicAgent   （规则驱动，零 LLM 调用）
└── LLMAgent         （LLM 驱动，通过 LLMClient 协议）
    ├── OpenAIClient  （OpenAI / DeepSeek / 通义千问）
    └── MockLLMClient （测试用，模板回复）
```

**统一决策接口**：`choose_kill_target`、`choose_vote`、`choose_speech`、`choose_seer_check`、`choose_antidote`、`choose_poison_target`。LLM Agent 调用失败时自动降级到启发式回退。

### 3. 记忆系统：三层结构

| 层级                     | 存储            | 内容                                                        |
| ------------------------ | --------------- | ----------------------------------------------------------- |
| **PlayerProfile**  | JSON            | 每名 Agent 的跨局统计（胜率、按角色的投票准确率、存活轮次） |
| **PatternMemory**  | JSON + ChromaDB | 行为模式提取（如"首夜预言家被刀概率高"），附带置信度        |
| **SelfReflection** | JSON + ChromaDB | 每局后的规则生成中文反思（策略建议、投票分析）              |

记忆在每局结束后更新（前 N 局冷启动不记录），ChromaDB 提供语义搜索能力。

### 4. 信念状态：Agent 内部世界模型

每个 Agent 维护一个 `BeliefState`，跟踪：

- **怀疑/信任分数**（0.0–1.0，每个玩家）
- **已确认角色**（如狼队友、预言家查验结果）
- **公开声称**（谁声称了什么角色）
- **投票观察**和**夜间死亡记录**

信念状态在每次 Agent 决策前更新，并通过 WebSocket 实时推送到前端可视化。

### 5. 实验框架：批量运行与可复现

`run_experiment()` 批量运行 N 局游戏，特点：

- **确定性种子**：基础种子 × 1000 + 局号，确保完全可复现
- **冷启动阶段**：前 M 局不更新记忆，建立基线
- **取消机制**：`threading.Event` 实现优雅停止
- **事件回调**：每步操作通过 WebSocket 广播，支持实时直播

## Agent 设计思路

### 信息边界

Agent 仅知道其角色应知的信息：

| 角色   | 已知信息                        |
| ------ | ------------------------------- |
| 狼人   | 自己的角色、狼队友身份          |
| 预言家 | 查验结果历史                    |
| 女巫   | 解药/毒药使用状态，夜间死亡情况 |
| 村民   | 无特殊信息，仅公开事件          |

### 提示词工程

LLM Agent 使用中文系统提示词，包含：

1. **角色身份**：告知角色、阵营、游戏规则（6 人局）
2. **阵营目标**：狼人需伪装，好人需推理
3. **决策指导**：各角色的策略建议
4. **输出格式**：XML 标签结构化输出（`<target>`、`<antidope>`、`<poison_target>`），发言为自由文本

**结构化解析 + 降级容错**：

```
LLM 回复 → 解析 XML 标签 → 验证合法性 → 若失败 → Heuristic 回退
```

### 启发式 Agent 策略

| 角色             | 策略                                                 |
| ---------------- | ---------------------------------------------------- |
| **狼人**   | 击杀优先级：预言家 > 女巫 > 村民；投票分散伪装       |
| **预言家** | 优先查验未查过的存活玩家，投票带票已确认的狼人       |
| **女巫**   | 首夜自救 100%，之后 30% 使用解药；毒药投给最可疑目标 |
| **村民**   | 基于怀疑分数投票，发言使用 15 种中文模板按轮次变化   |

### 信念更新机制

每次动作前执行：

1. `update_belief()` — 同步游戏状态（淘汰、死亡）
2. `perceive_events()` — 处理新事件：更新怀疑分数、记录公开声称、追踪投票模式
3. `_emit_belief()` — 通过 WebSocket 推送内部状态

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 18+（仅前端）
- LLM API Key（DeepSeek / 通义千问 / OpenAI，三选一）

### 后端安装与运行

```bash
cd backend
pip install -r requirements.txt

# 配置 LLM API
cp .env.example .env
# 编辑 .env，填入 API Key 和模型配置

# 启动后端（端口 8000）
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 前端安装与运行

```bash
cd frontend
npm install

# 配置 API 地址（可选，默认 localhost:8000）
cp .env.example .env.local

# 启动开发服务器（端口 3000）
npm run dev
```

### 运行实验

```bash
# CLI 方式：直接运行 50 局
python scripts/run_50_games.py --num-games 50 --agent-type heuristic --cold-start-games 10

# API 方式：通过 Dashboard 或 API 启动
curl -X POST http://localhost:8000/api/experiments/run \
  -H "Content-Type: application/json" \
  -d '{"total_games": 50, "agent_type": "heuristic", "cold_start_games": 10}'
```

### 使用 Mock 数据（无需后端）

```bash
cd frontend
echo "NEXT_PUBLIC_USE_MOCK=true" >> .env.local
npm run dev
```

## 配置说明

### 后端环境变量 (`backend/.env`)

| 变量             | 说明             | 默认值                        |
| ---------------- | ---------------- | ----------------------------- |
| `LLM_API_KEY`  | LLM API 密钥     | 必填                          |
| `LLM_BASE_URL` | LLM API 基础 URL | `https://api.openai.com/v1` |
| `LLM_MODEL`    | 模型名称         | `gpt-4o-mini`               |
| `OUTPUTS_DIR`  | 输出目录         | `../outputs`                |

### 前端环境变量 (`frontend/.env.local`)

| 变量                     | 说明                | 默认值                    |
| ------------------------ | ------------------- | ------------------------- |
| `NEXT_PUBLIC_API_BASE` | 后端 REST API 地址  | `http://localhost:8000` |
| `NEXT_PUBLIC_WS_BASE`  | 后端 WebSocket 地址 | `ws://localhost:8000`   |
| `NEXT_PUBLIC_USE_MOCK` | 使用 Mock 数据      | `false`                 |

## API 文档

### 实验

| 方法     | 路径                         | 说明             |
| -------- | ---------------------------- | ---------------- |
| `POST` | `/api/experiments/run`     | 启动实验         |
| `GET`  | `/api/experiments/running` | 查询运行中的实验 |
| `POST` | `/api/experiments/stop`    | 停止实验         |
| `WS`   | `/ws/experiments/{id}`     | 实时事件流       |

### 游戏

| 方法    | 路径                       | 说明                   |
| ------- | -------------------------- | ---------------------- |
| `GET` | `/api/games`             | 对局列表（?limit=100） |
| `GET` | `/api/games/{id}`        | 对局详情（含完整事件） |
| `GET` | `/api/games/{id}/events` | 对局事件列表           |

### Agent

| 方法    | 路径                         | 说明                     |
| ------- | ---------------------------- | ------------------------ |
| `GET` | `/api/agents`              | Agent 列表（含统计数据） |
| `GET` | `/api/agents/{id}/profile` | Agent 完整画像           |

### 记忆

| 方法    | 路径            | 说明                                              |
| ------- | --------------- | ------------------------------------------------- |
| `GET` | `/api/memory` | 记忆概览（支持 ?agent_id=&category=&q= 过滤搜索） |

### 报告

| 方法    | 路径                     | 说明          |
| ------- | ------------------------ | ------------- |
| `GET` | `/api/reports/final`   | 最终报告 JSON |
| `GET` | `/api/metrics/summary` | 全局指标摘要  |

### WebSocket 事件类型

| 事件                    | 说明           |
| ----------------------- | -------------- |
| `phase_change`        | 阶段切换       |
| `wolf_kill`           | 狼人刀杀       |
| `seer_check`          | 预言家查验     |
| `witch_act`           | 女巫行动       |
| `speech`              | 玩家发言       |
| `vote`                | 玩家投票       |
| `player_eliminated`   | 玩家淘汰       |
| `belief_update`       | Agent 信念更新 |
| `game_completed`      | 单局完成       |
| `experiment_complete` | 实验完成       |

## 项目结构

```
wolf/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口，路由注册
│   │   └── api/                  # REST API 端点
│   │       ├── experiments.py    # 实验启动/停止/状态
│   │       ├── dashboard.py      # Dashboard 聚合数据
│   │       ├── games.py          # 对局查询
│   │       ├── agents.py         # Agent 画像
│   │       ├── memory.py         # 记忆查询
│   │       ├── metrics.py        # 全局指标
│   │       ├── reports.py        # 报告生成
│   │       └── schemas.py        # Pydantic 模型
│   ├── agents/                   # Agent 实现
│   │   ├── base_agent.py         # BaseAgent + BeliefState
│   │   ├── heuristic_agent.py    # 启发式 Agent
│   │   └── llm_agent.py          # LLM Agent
│   ├── game/                     # 游戏引擎
│   │   ├── engine.py             # GameEngine（规则执行）
│   │   ├── models.py             # 数据模型（Role, GameState 等）
│   │   └── actions.py            # 动作定义
│   ├── llm/                      # LLM 集成
│   │   ├── client.py             # LLMClient 协议 + MockLLMClient
│   │   ├── openai_client.py      # OpenAI 兼容客户端
│   │   └── prompts.py            # 中文提示词系统
│   ├── memory/                   # 记忆系统
│   │   ├── store.py              # MemoryStore（画像/模式/反思）
│   │   ├── models.py             # 记忆数据模型
│   │   └── chroma_store.py       # ChromaDB 向量存储
│   ├── evaluation/               # 评估系统（11 项指标）
│   ├── experiments/              # 实验运行器
│   │   └── runner.py             # run_experiment() 批量运行
│   └── ws/                       # WebSocket
│       ├── manager.py            # ConnectionManager
│       └── handlers.py           # WebSocket 端点
├── frontend/
│   └── src/
│       ├── app/                   # Next.js 页面
│       │   ├── page.tsx           # Dashboard
│       │   ├── experiments/       # 实验运行页
│       │   ├── games/             # 对局列表 + 详情
│       │   ├── agents/            # Agent 列表 + 画像
│       │   ├── memory/            # 记忆查看
│       │   └── reports/           # 报告页面
│       ├── contexts/              # React Context
│       │   └── experiment-context.tsx  # 实验共享状态
│       ├── hooks/                 # 自定义 Hooks
│       │   ├── use-data.ts        # React Query 数据获取
│       │   └── use-websocket.ts   # WebSocket 连接
│       └── lib/                   # 类型、API 客户端、Mock 数据
├── tests/                         # pytest 测试（284 项）
├── scripts/                       # 运行脚本
├── docs/                          # 项目文档（13 篇）
└── outputs/                       # 运行时输出（Git 忽略）
```

## 参考文献

本项目参考了以下多智能体和狼人杀 AI 领域的研究：

1. *Enhance Reasoning for LLMs in the Game Werewolf* — 提升 LLM 在狼人杀中的推理能力
2. *Generative Agents: Interactive Simulacra of Human Behavior* — 生成式 Agent 的行为模拟
3. *Language Agents with RL for Strategic Play in Werewolf* — 强化学习驱动的语言 Agent 策略
4. *MemoryAgentBench* — 记忆增强 Agent 的评估基准
5. *MultiAgentBench* — 多智能体协作评估
6. *Werewolf Arena* — 狼人杀 Agent 竞技场
7. *The Traitors: Deception and Trust in Multi-Agent Language Models* — 多 Agent 中的欺骗与信任

## License

MIT License - 详见 [LICENSE](LICENSE) 文件
