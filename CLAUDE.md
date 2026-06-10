# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

狼人杀 Multi-Agent Arena — 基于多智能体的狼人杀游戏系统，核心通过统一的 PlayerAgent（Harness 架构）+ 角色特定的 Prompt 驱动行为，而非为每个角色硬编码独立 Agent。Python 后端 (FastAPI) + React 前端 + WebSocket 实时通信。

## 常用命令

```bash
# 后端测试（使用 unittest，非 pytest）
cd backend && python -m pytest tests/ -v

# 运行单个测试文件
cd backend && python -m pytest tests/test_game_engine.py -v

# FakeLLM 单局游戏（无需 API Key）
cd backend && python scripts/run_single_game.py --max-days 3

# 真实 LLM 单局游戏
cd backend && python scripts/run_single_game.py --use-real-llm --max-days 10

# 真实 LLM 标准 Demo batch
cd backend && python scripts/run_batch_games.py --use-real-llm --agent-pool preset_20 --num-games 3 --max-workers 1 --max-days 10

# FakeLLM 批量游戏
cd backend && python scripts/run_batch_games.py --num-games 5 --max-days 5

# 生成复盘报告
cd backend && python scripts/generate_review.py --latest

# 启动 API 服务器
cd backend && python -m src.api.app

# 前端构建
cd frontend && npm run build

# 前端开发模式
cd frontend && npm start

# Docker 部署
docker-compose up -d
```

## 核心架构

### 双轨 Agent 架构

项目同时存在两条 Agent 路径，通过 `GameEngine` 的 `use_unified_player_agent` 和 `use_legacy_agent` 标志控制：

1. **Harness 路径（主路径）**: `PlayerAgent` (`src/agents/player_agent.py`) — 统一的 Agent 类，所有角色共用，通过 `PromptBuilder` 动态生成角色 Prompt，LLM 返回后由 `ActionParser` 解析为结构化 `Action`。这是项目的核心创新点。

2. **Legacy 路径（保留兼容）**: 6 个独立角色 Agent 类 (`werewolf/seer/witch/hunter/guard/villager_agent.py`)，继承 `BaseAgent`，包含硬编码的决策逻辑。`PlayerAgent` 内部可以将 Legacy Agent 作为 fallback。

### 数据模型 (Pydantic)

核心模型定义在 `src/game/models.py`：
- `GameState` — 纯 Python 类（非 Pydantic），管理所有运行时状态
- `Observation` — Pydantic BaseModel，是 Agent 获取信息的**唯一入口**，包含 `public_history`、`private_history`、`role_specific_info`、`available_actions`、`legal_targets`、`output_schema` 等字段
- `Action` — Agent 的返回结构，包含 `action_type`、`target`、`public_message`、`raw_output`、`is_fallback` 等
- `LLMIOEntry` — LLM 调用日志记录，记录每次 prompt/response 的完整信息

### 游戏流程

```
GameEngine.initialize_game() → 分配角色，创建 PlayerAgent
  → 游戏主循环 (advance_phase)
    → Night phases: werewolf → seer → witch → guard → night_resolve
    → Day phases: announce_death → speech → vote → judgement
    → check_game_end()
```

`PhaseManager` 控制阶段流转，`RoleManager` 负责角色分配和查询。`InformationFilter` 根据视角（public/player/debug）过滤 `GameState` 生成 `Observation`。

### 信息隔离

`src/communication/information_filter.py` 实现三种视角：
- `public` — 观众视角，隐藏所有角色身份
- `player` — 玩家视角，只含该玩家能获取的信息
- `debug` — 上帝视角，显示所有信息

`InformationControl` (`src/communication/information_control.py`) 定义每个角色允许获取的信息规则。

### LLM 集成

`src/agents/llm_integration.py` 提供统一的 LLM 调用接口，支持 OpenAI、DeepSeek 和通用 API。通过环境变量配置（`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`）。无 API Key 时自动降级为 FakeLLM（预定义模拟响应）。

### 前端架构

React 18 + Tailwind CSS，核心组件：`GameHeader`、`PlayerPanel`、`GameEventTimeline`、`VoteStatsPanel`、`LLMStatsPanel`。通过 `useGameState` hook 管理 WebSocket 连接，支持实时视角切换。

### Prompt 管理

`backend/prompts/role_prompts.yaml` — 角色提示词配置，`backend/prompts/prompt_version.json` — 版本追踪。`PromptBuilder` 类级加载（懒初始化），根据 `Observation` 动态构建完整 prompt。

### 日志与复盘

`GameLogger` 记录 JSON 格式的完整游戏日志到 `logs/` 目录（含 `_llm_output.json` 和 `_llm_full.json`）。`GameReviewer` 从日志生成 JSON + Markdown 复盘报告到 `reports/` 目录。`Metrics` 聚合多局统计（胜率、fallback 率、token 消耗等）。

## 测试

81 个测试用例，使用 Python `unittest` 框架（通过 pytest runner 运行）。测试覆盖：game_engine、phase_manager、role_manager、action_parser、player_agent、message_bus、harness（observation + e2e）、API visibility。

## 环境变量

复制 `backend/.env.example` 为 `backend/.env`，核心变量：
- `LLM_API_KEY` — 通用 LLM API Key
- `LLM_BASE_URL` — API 地址（如 `https://api.deepseek.com/v1`）
- `LLM_MODEL` — 模型名（如 `deepseek-chat`）
- 不配置则自动使用 FakeLLM 模式

## 工作流程约束

### 任务开始前

1. 阅读顺序：`AGENTS.md` → `shared/api-contract.md` → 相关源码 → 相关测试
2. 修改代码前必须先制定小计划（口头简述即可，复杂任务使用 plan 模式）
3. 不允许大规模重写已有项目
4. 优先做适配层，不直接推翻现有结构

### 修改 API 时必须同步更新

- 后端 schema / route
- `shared/api-contract.md`
- 前端 TypeScript 类型（或 JS 中的接口注释）
- 相关测试

### 完成任务后必须输出

- 修改文件清单
- 测试结果
- 启动方式
- 验收步骤
- 剩余风险

## 协同开发快捷命令

```bash
# 本地开发（推荐）
make install     # 安装所有依赖
make dev         # 同时启动前后端（需两个终端或 tmux）
make backend     # 仅启动后端
make frontend    # 仅启动前端
make test        # 运行后端测试
make build       # 前端构建

# Docker 部署（可选）
docker-compose up -d
```

## 项目约束

- `AGENTS.md` 定义了所有 agent 必须遵守的硬规则
- `shared/api-contract.md` 是前后端接口的唯一真相源
- 环境变量密钥严禁提交，`.env` 已在 `.gitignore` 中
- 所有 fallback 行为必须显式记录
- Mock 模式必须通过环境变量显式开启（`REACT_APP_USE_MOCK=true`），UI 中标记
