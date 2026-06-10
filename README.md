# 🐺 狼人杀 Multi-Agent Arena

一个基于多智能体协作和对抗的完整狼人杀游戏系统。

---

## 📋 项目简介

本项目是一个完整的 AI 狼人杀游戏系统，具有以下特性：

- **LLM-first Multi-Agent Harness**: 采用统一的 Harness 架构而非硬编码角色 Agent
- **Observation 信息隔离**: 严格的信息过滤机制，确保不同视角看到不同的游戏状态
- **PlayerAgent 统一调度**: 所有角色使用相同的智能体框架
- **ActionParser 结构化行动**: 解析 LLM 输出为有效的游戏动作
- **RuleEngine 裁决**: 验证动作合法性并执行游戏规则
- **LLM 日志与复盘**: 完整记录 LLM 输入输出，自动生成复盘报告
- **前端观战**: 支持三种视角（公众/玩家/调试）实时观看游戏

---

## 🏗️ 核心创新点

### 1. Harness 架构而非硬编码角色 Agent

本项目采用统一的 PlayerAgent 框架，而非为狼人、预言家、村民等每个角色硬编码独立 Agent。这种设计的优势：

- 统一的推理接口：所有角色使用相同的决策框架
- 可扩展性：易于添加新角色或修改现有角色行为
- 模块化：各组件解耦，便于独立开发和测试
- 可观测性：统一的日志和追踪机制

### 2. 信息隔离机制

通过 InformationFilter 实现严格的信息隔离：

- **公众视角 (public)**: 无隐藏信息，适合观众观看
- **玩家视角 (player)**: 只能看到特定玩家看到的信息
- **调试视角 (debug)**: 上帝视角，查看所有隐藏信息，包括角色身份

### 3. LLM 完整集成

- 支持 OpenAI、DeepSeek 等多种 LLM
- FakeLLM 降级模式，无需 API Key 即可演示
- Token 计数和费用估算
- LLM 调用历史记录和统计

---

## 📊 系统架构

```mermaid
graph TB
    subgraph Frontend["前端 (React)"]
        GH[GameHeader<br/>游戏头部]
        PP[PlayerPanel<br/>玩家面板]
        GET[GameEventTimeline<br/>事件时间线]
        LSP[LLMStatsPanel<br/>LLM统计面板]
    end

    subgraph APILayer["API 层"]
        WS[WebSocket Server<br/>多视角推送]
        REST[REST API<br/>游戏控制]
    end

    subgraph GameEngine["GameEngine 核心"]
        PM[Phase Manager<br/>阶段管理]
        RM[Role Manager<br/>角色管理]
        IF[Information Filter<br/>信息过滤]
        RE[Rule Engine<br/>规则引擎]
    end

    subgraph AgentSystem["Agent 系统"]
        PA[PlayerAgent<br/>统一玩家智能体]
        PB[PromptBuilder<br/>提示词构建]
        AP[ActionParser<br/>动作解析]
        LLM[LLM Integration<br/>真实/Fake LLM]
    end

    subgraph LoggingReview["日志与复盘"]
        GL[GameLogger<br/>游戏日志]
        GR[GameReviewer<br/>复盘生成]
        ME[Metrics<br/>指标统计]
    end

    Frontend -->|WebSocket/REST| APILayer
    APILayer -->|GameState|GameEngine
    GameEngine -->|Observation|AgentSystem
    AgentSystem -->|Actions|GameEngine
    GameEngine -->|Game Events|LoggingReview
```

---

## 🚀 快速开始

### 前置要求

- Python 3.9+
- Node.js 16+
- npm 或 yarn

### 一键安装 & 启动

```bash
# 安装所有依赖
make install

# 启动后端（终端 1）
make backend

# 启动前端（终端 2）
make frontend
```

### 后端启动（手动）

```bash
cd backend

# 安装依赖
pip install -r requirements.txt

# 复制环境变量配置
cp .env.example .env
# 编辑 .env 配置你的 LLM API Key（可选）
```

### FakeLLM 演示（无需配置）

无需任何 API Key 配置，直接使用模拟的 LLM 响应：

```bash
# 运行单局游戏
python3 scripts/run_single_game.py --max-days 3
```

### 真实 LLM 配置

如需接入真实的 LLM，编辑 `.env` 文件：

```bash
# 通用配置（推荐）
LLM_API_KEY=your-api-key
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat

# 或使用 OpenAI 配置
OPENAI_API_KEY=your-openai-key

# 或使用 DeepSeek 配置
DEEPSEEK_API_KEY=your-deepseek-key
```

### 运行真实 LLM 游戏

```bash
# 使用真实 LLM 运行单局游戏
python3 scripts/run_single_game.py --use-real-llm --max-days 10
```

### 前端启动

```bash
cd frontend

# 安装依赖
npm install

# 构建生产版本
npm run build

# 或使用开发模式
npm start
```

---

## 📚 使用指南

### 单局游戏运行

```bash
cd backend

# FakeLLM 模式（默认）
python3 scripts/run_single_game.py --max-days 3

# 真实 LLM 模式
python3 scripts/run_single_game.py --use-real-llm --max-days 10
```

### 批量游戏运行

```bash
# FakeLLM 批量
python3 scripts/run_batch_games.py --num-games 5 --max-days 5

# 真实 LLM 批量
python3 scripts/run_batch_games.py --use-real-llm --agent-pool preset_20 --num-games 3 --max-workers 1 --max-days 10
```

### 复盘报告生成

```bash
# 为最新游戏生成复盘
python3 scripts/generate_review.py --latest

# 或指定游戏 ID
python3 scripts/generate_review.py --game-id <game-id>
```

复盘报告会生成在 `backend/reports/` 目录下，包含 JSON 和 Markdown 两种格式。

### 测试命令

```bash
# 运行所有测试
cd backend
python3 -m pytest tests/ -v
```

---

## 📁 项目结构

```
bytesdance-werewolf/
├── AGENTS.md                  # 所有 coding agent 行为规范（硬规则）
├── CLAUDE.md                  # Claude Code 工作指南
├── Makefile                   # 本地开发快捷命令
├── shared/
│   └── api-contract.md        # 前后端 API 共享契约（唯一真相源）
├── .github/
│   ├── workflows/ci.yml       # CI 自动检查（测试+构建）
│   └── pull_request_template.md
├── backend/
│   ├── src/
│   │   ├── agents/            # 智能体实现
│   │   │   ├── player_agent.py      # 统一玩家智能体
│   │   │   ├── prompt_builder.py    # 提示词构建
│   │   │   ├── action_parser.py     # 动作解析
│   │   │   └── llm_integration.py   # LLM 集成
│   │   ├── api/               # API 和 WebSocket
│   │   │   └── app.py              # FastAPI 应用
│   │   ├── communication/     # 通信和信息控制
│   │   │   ├── information_filter.py # 信息过滤
│   │   │   └── message_bus.py      # 消息总线
│   │   ├── game/              # 游戏核心
│   │   │   ├── game_engine.py      # 游戏引擎
│   │   │   ├── phase_manager.py    # 阶段管理
│   │   │   ├── role_manager.py     # 角色管理
│   │   │   └── models.py           # 数据模型
│   │   ├── evaluation/        # 评估和复盘
│   │   │   ├── reviewer.py         # 复盘生成
│   │   │   └── metrics.py          # 指标统计
│   │   └── logs/              # 日志系统
│   │       └── game_logger.py      # 游戏日志
│   ├── prompts/               # Prompt 配置
│   ├── tests/                 # 后端测试用例
│   ├── scripts/               # 实用脚本
│   ├── requirements.txt
│   ├── .env.example
│   └── .gitignore
├── frontend/
│   ├── src/
│   │   ├── components/        # React 组件
│   │   ├── hooks/             # 自定义 Hooks
│   │   │   └── useGameState.js
│   │   └── App.js
│   ├── package.json
│   ├── .env.example
│   └── ...
├── docs/                      # 文档
├── docker-compose.yml         # Docker 部署（可选）
└── README.md
```

---

## 🔒 安全说明

### API Key 安全

- **请勿提交 `.env` 文件**: 项目包含 `.gitignore` 规则，防止提交包含敏感信息的配置文件
- **API Key 不被记录**: LLM 集成代码确保 API Key 不会被记录到日志文件中
- **环境变量优先级**: 支持通用配置 `LLM_API_KEY`，也支持特定提供商配置

### 信息隔离安全

- 敏感信息如角色身份在不同视角下会被正确隐藏
- 公众视角和玩家视角不会泄露隐藏信息
- 调试视角仅供开发和调试使用

---

## ✅ 当前已验证结果

| 项目 | 状态 | 说明 |
|------|------|------|
| 后端测试 | ✅ 290 passed, 1 skipped | `cd backend && python3 -m pytest -q` |
| FakeLLM 单局 | ✅ 完成 | `python3 scripts/run_single_game.py --use-fake-llm --max-days 2` |
| FakeLLM 批量 | ✅ 完成 | `python3 scripts/run_batch_games.py --num-games 1 --max-workers 1 --max-days 2` |
| 真实 LLM 批量 | ✅ 通过 | `python3 scripts/run_batch_games.py --use-real-llm --num-games 1 --max-workers 1 --max-days 2`，样本 `482fe406` |
| 真实 LLM 单局 | ✅ 通过 | `python3 scripts/run_single_game.py --use-real-llm --max-days 2`，样本 `7fa8622e` |
| LLM Token 统计 | ✅ 完成 | 完整的 Token 和费用统计 |
| 复盘报告 | ✅ 完成 | JSON + Markdown 格式 |
| 前端测试/构建 | ✅ 通过 | `npm test -- --watchAll=false`、`npm run build` |
| 信息隔离 | ✅ 通过 | public History API 不返回 private/debug 事件 |

---

## 🔗 前后端联调

### 快速启动

```bash
# 方式1：使用 Makefile（需要两个终端）
# 终端 1
make backend

# 终端 2
make frontend

# 方式2：手动启动
# 终端 1
cd backend && python3 -m src.api.app

# 终端 2
cd frontend && npm start
```

### 联调说明

- 后端运行在 `http://localhost:8000`，提供 REST API + WebSocket
- 前端运行在 `http://localhost:3000`，通过 `REACT_APP_API_BASE_URL` 环境变量连接后端
- 前端默认连接真实后端（`REACT_APP_USE_MOCK=false`）
- Mock 模式需显式开启（`REACT_APP_USE_MOCK=true`），UI 中会显示黄色警告条

### 环境变量

**后端**：复制 `backend/.env.example` 为 `backend/.env`
**前端**：复制 `frontend/.env.example` 为 `frontend/.env`

前端核心变量：
- `REACT_APP_API_BASE_URL` — 后端地址，默认 `http://localhost:8000`
- `REACT_APP_USE_MOCK` — Mock 模式开关，默认 `false`

---

## 📋 API 契约

前后端接口契约定义在：**[shared/api-contract.md](shared/api-contract.md)**

此文件是前后端协同开发的**唯一真相源**，定义了：
- 数据结构（`GameState`、`PlayerState`、`GameEvent`、`DebugInfo`）
- REST API 接口（创建对局、获取状态、推进阶段、事件流、Debug）
- WebSocket 通信协议
- 信息隔离规则

⚠️ **重要**：任何 API 变更必须同步更新此文件。

---

## 🌿 分支与 PR 流程

### 分支规则

- `main` 分支保护，**禁止直接提交**
- 所有变更通过 feature/fix 分支 + PR 合并
- 分支命名：`feature/<描述>`、`fix/<描述>`、`cleanup/<描述>`

### PR 流程

1. 创建分支 → 提交代码
2. 推送并创建 PR（使用 PR 模板）
3. CI 自动运行（后端测试 + 前端构建）
4. Code Review 通过后合并

### 提交前检查

```bash
# 后端测试
make test

# 前端构建
make build
```

---

## ✅ 最小验收路径

```text
1. 启动 backend：make backend（或 cd backend && python3 -m src.api.app）
2. 启动 frontend：make frontend（或 cd frontend && npm start）
3. 打开浏览器 http://localhost:3000
4. 点击 "开始游戏" 创建一局游戏
5. 页面显示玩家列表（右侧面板）
6. 点击推进阶段按钮
7. phase/day/round 状态更新
8. timeline 出现新事件
9. 切换到 debug 视角查看角色和统计信息
```

---

## 📖 更多文档

- [演示指南](docs/DEMO_GUIDE.md) - 完整的 5 分钟/10 分钟演示脚本
- [架构详解](docs/ARCHITECTURE.md) - 系统架构和设计原理
- [验收检查清单](docs/ACCEPTANCE_CHECKLIST.md) - 项目验收标准
- [真实 LLM 配置](docs/REAL_LLM_SETUP.md) - 真实 LLM 接入指南
- [API 文档](docs/API_DOC.md) - REST API 文档
- [开发指南](docs/DEVELOPMENT.md) - 开发者指南

---

## 🎯 后续扩展方向

### P0 - 近期优化

- Prompt 调优实验
- 多局真实 LLM 对比分析
- 前端 UI 体验优化

### P1 - 中期扩展

- Prompt A/B 测试框架
- 多模型对比（OpenAI vs DeepSeek vs ...）
- Leaderboard 系统

### P2 - 长期愿景

- 自进化机制（从复盘学习优化策略）
- 多人对战模式（人类 vs AI）
- 更多角色扩展（白痴等）
- WebSocket 实时游戏平台

---

## 📝 许可证

本项目仅供学习和研究使用。

---

## 🤝 致谢

感谢所有为项目做出贡献的开发者！

---

## 比赛交付级持久化闭环

### 数据库

项目默认使用 SQLite 保存对局全过程与 Agent Memory：

- 默认地址：`sqlite:///data/werewolf_arena.db`
- 默认文件：`data/werewolf_arena.db`
- 可通过环境变量覆盖：`DATABASE_URL`

初始化数据库：

```bash
cd backend
python3 -m src.db.init_db
```

核心表：

- `games`：每局游戏 metadata、状态、胜方、摘要。
- `game_events`：发言、投票、夜间行动、Agent 决策、repair/fallback、memory 事件。
- `agent_memories`：跨局长期记忆，替代仅依赖 JSON 文件的存储方式。
- `agent_memory_usage`：记录 memory 何时被检索、注入 prompt 或局后更新。

### 运行一局并保存历史

```bash
cd backend
python3 scripts/run_single_game.py --use-fake-llm
```

运行时 `GameLogger` 会同步写入 JSON 日志和 SQLite。数据库写入失败不会中断游戏，但会写入后端 warning 日志。

### 查看历史对局与 Memory

启动后端：

```bash
cd backend
uvicorn src.api.app:app --reload
```

启动前端：

```bash
cd frontend
npm start
```

前端顶部导航包含：

- `Live Game`：实时观战。
- `History`：历史对局列表、单局时间线、Agent 决策记录。
- `Agent Memory`：Agent 长期记忆与 usage timeline。
- `Reports / Evaluation`：批量评测入口说明。

### Agent 库与开局选择

- 后端 Agent 库定义在 `backend/src/agents/registry/default_agents.json`，运行时由 `backend/src/agents/registry/agent_registry.py` 提供 `GET /api/agents` 与 `GET /api/agents/{agent_id}`。
- 前端 `Live Game` 开局入口会展示 Agent 名称、persona、描述和策略标签；开始游戏时向 `POST /api/games` 传入 `agent_ids`。
- `seat` / `player_id` 只代表本局座位与玩家；`agent_id` 代表跨局智能体；`role` 仍由本局规则随机分配；长期 profile 与 memory 始终按 `agent_id` 读取和写入。
- History detail 的 `game_agent_assignments` 记录每局 `seat/player_id/agent_id/display_name` 绑定；public 视角不返回真实角色，debug 视角才返回 `assigned_role`。

### History API

- `GET /api/agents`
- `GET /api/agents/{agent_id}`
- `GET /api/history/games`
- `GET /api/history/games/{game_id}`
- `GET /api/history/games/{game_id}/events`
- `GET /api/history/games/{game_id}/decisions`

`events` 默认 `visibility=public`，不会返回 private/debug 事件；`visibility=debug` 用于答辩展示完整链路。

### 投票与猎人规则

- 投票阶段支持弃票：`target=null`、`target="abstain"`、`pass` 或 `弃票` 都会被规范化为弃票。
- 弃票写入 `vote` 事件，`payload.is_abstain=true`，并计入 `vote_result.abstain_count`；弃票不计入任何玩家得票。
- 投票结算支持全部弃票、唯一最高票、平票、弃票与有效票混合；死亡玩家不能投票，不能投给死亡或不存在玩家。
- 猎人仅在“被投票放逐”后进入 `hunter_shoot` 阶段，可选择射击一名存活玩家或不开枪。
- 当前项目规则不支持猎人夜间死亡或女巫毒杀后开枪；该限制保留为显式规则边界。
- 前端 `Live Game` 的投票面板提供“全员弃票”，History 时间线可读展示弃票、投票结算与猎人开枪/不开枪事件。

### Memory API

- `GET /api/memory/agents`
- `GET /api/memory/agents/{agent_id}`
- `GET /api/memory/agents/{agent_id}/usage`

旧 JSON memory 可导入数据库：

```bash
cd backend
python3 scripts/import_memory_json_to_db.py --memory-dir data/memory
```

### 批量评测

```bash
cd backend
python3 scripts/run_batch_games.py --agent-pool preset_20 --num-games 50 --max-workers 2 --max-days 5 --seed 20260530
```

批量运行会生成：

- `reports/batch_{timestamp}_metrics.json`
- `reports/batch_{timestamp}_report.md`

报告包含胜率、平均天数、fallback/repair/action_source 分布、memory usage、数据库记录数、token 统计，以及 `vote_count`、`abstain_count`、`vote_result_count`、`vote_tie_count`、`hunter_shoot_count`。

### 比赛演示流程

1. `cd backend && python3 -m src.db.init_db`
2. `cd backend && uvicorn src.api.app:app --reload`
3. `cd frontend && npm start`
4. 在 `Live Game` 创建并推进对局。
5. 切换到 `History` 查看时间线与决策链路。
6. 切换到 `Agent Memory` 查看长期记忆和 prompt 注入记录。
7. 运行 `python3 scripts/run_batch_games.py --agent-pool preset_20 --num-games 50 --max-workers 2 --max-days 5 --seed 20260530` 生成 20 预设 Agent 训练评测报告。


## 自由讨论阶段
- 白天发言后、投票前新增 `DISCUSSION` 阶段。
- 讨论事件会写入日志、数据库与 History 时间线。
- 真实 LLM 与 FakeLLM 都支持该阶段。
