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

### 后端启动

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
python scripts/run_single_game.py --max-days 3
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
python scripts/run_single_game.py --use-real-llm --max-days 3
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
python scripts/run_single_game.py --max-days 3

# 真实 LLM 模式
python scripts/run_single_game.py --use-real-llm --max-days 3
```

### 批量游戏运行

```bash
# FakeLLM 批量
python scripts/run_batch_games.py --num-games 5 --max-days 5

# 真实 LLM 批量
python scripts/run_batch_games.py --use-real-llm --num-games 3 --max-days 3
```

### 复盘报告生成

```bash
# 为最新游戏生成复盘
python scripts/generate_review.py --latest

# 或指定游戏 ID
python scripts/generate_review.py --game-id <game-id>
```

复盘报告会生成在 `backend/reports/` 目录下，包含 JSON 和 Markdown 两种格式。

### 测试命令

```bash
# 运行所有测试
cd backend
python -m pytest tests/ -v
```

---

## 📁 项目结构

```
bytesdance-werewolf/
├── backend/
│   ├── src/
│   │   ├── agents/         # 智能体实现
│   │   │   ├── player_agent.py      # 统一玩家智能体
│   │   │   ├── prompt_builder.py    # 提示词构建
│   │   │   ├── action_parser.py     # 动作解析
│   │   │   └── llm_integration.py   # LLM 集成
│   │   ├── api/            # API 和 WebSocket
│   │   │   └── app.py              # FastAPI 应用
│   │   ├── communication/  # 通信和信息控制
│   │   │   ├── information_filter.py # 信息过滤
│   │   │   └── message_bus.py      # 消息总线
│   │   ├── game/           # 游戏核心
│   │   │   ├── game_engine.py      # 游戏引擎
│   │   │   ├── phase_manager.py    # 阶段管理
│   │   │   ├── role_manager.py     # 角色管理
│   │   │   └── models.py           # 数据模型
│   │   ├── evaluation/     # 评估和复盘
│   │   │   ├── reviewer.py         # 复盘生成
│   │   │   └── metrics.py          # 指标统计
│   │   └── logs/           # 日志系统
│   │       └── game_logger.py      # 游戏日志
│   ├── prompts/            # Prompt 配置
│   │   ├── role_prompts.yaml       # 角色提示词
│   │   └── prompt_version.json     # Prompt 版本
│   ├── tests/              # 测试用例 (81个)
│   ├── scripts/            # 实用脚本
│   ├── logs/               # 游戏日志输出
│   ├── reports/            # 报告输出
│   ├── requirements.txt
│   ├── .env.example
│   └── .gitignore
├── frontend/
│   ├── src/
│   │   ├── components/     # React 组件
│   │   │   ├── GameHeader.js
│   │   │   ├── PlayerPanel.js
│   │   │   ├── GameEventTimeline.js
│   │   │   ├── LLMStatsPanel.js
│   │   │   └── ...
│   │   ├── hooks/          # 自定义 Hooks
│   │   │   └── useGameState.js
│   │   └── App.js
│   ├── build/              # 构建输出
│   ├── package.json
│   └── ...
├── docs/                   # 文档
│   ├── README.md          # 本文档
│   ├── DEMO_GUIDE.md      # 演示指南
│   ├── ARCHITECTURE.md    # 架构详解
│   ├── ACCEPTANCE_CHECKLIST.md # 验收清单
│   ├── REAL_LLM_SETUP.md  # 真实 LLM 配置
│   └── ...
├── logs/                   # 根目录日志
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
| 后端测试 | ✅ 81/81 通过 | 所有测试用例通过 |
| FakeLLM 单局 | ✅ 完成 | 成功运行，无 Fallback |
| FakeLLM 批量 | ✅ 完成 | 5 局游戏全部成功 |
| 真实 LLM 单局 | ✅ 完成 | DeepSeek API 集成验证 |
| LLM Token 统计 | ✅ 完成 | 完整的 Token 和费用统计 |
| 复盘报告 | ✅ 完成 | JSON + Markdown 格式 |
| 前端构建 | ✅ 通过 | `npm run build` 成功 |
| 安全审计 | ✅ 通过 | 无 API Key 泄露 |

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
- 更多角色扩展（白痴、猎人等）
- WebSocket 实时游戏平台

---

## 📝 许可证

本项目仅供学习和研究使用。

---

## 🤝 致谢

感谢所有为项目做出贡献的开发者！
