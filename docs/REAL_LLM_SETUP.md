# 真实 LLM 配置指南

本项目支持接入多种真实的 LLM 服务，包括 OpenAI、DeepSeek 等。

## 快速开始

### 1. 复制环境变量配置文件

```bash
cd backend
cp .env.example .env
```

### 2. 配置 API Key

编辑 `.env` 文件，填入你的 API Key。

#### 方式一：使用通用配置（推荐）

```env
LLM_API_KEY=your_api_key_here
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
```

#### 方式二：使用 OpenAI

```env
OPENAI_API_KEY=your_openai_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4-turbo
```

#### 方式三：使用 DeepSeek

```env
DEEPSEEK_API_KEY=your_deepseek_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

### 3. 运行使用真实 LLM 的游戏

```bash
# 使用真实 LLM 运行单局游戏（标准上限10天，适合答辩证据）
python scripts/run_single_game.py --use-real-llm --max-days 10

# 运行标准真实 LLM Demo batch（会调用外部 API 并产生费用）
python scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --num-games 3 --max-workers 1 --max-days 10
```

## 使用 FakeLLM 模式（无需配置）

如果未配置 API Key，项目会自动使用 FakeLLM 模式，无需网络连接，适合快速演示和开发测试：

```bash
# FakeLLM 模式会自动使用
python scripts/run_single_game.py --max-days 3
```

## 配置优先级

配置项按以下优先级顺序使用：
1. 代码中传入的参数
2. 通用配置（LLM_*）
3. OpenAI 配置（OPENAI_*）
4. DeepSeek 配置（DEEPSEEK_*）

## 安全说明

- API Key 不会被记录到任何日志文件中
- 不要将 `.env` 文件提交到版本控制系统
- 项目已包含 `.gitignore` 规则，会自动忽略 `.env` 文件

## 支持的 LLM 服务

任何兼容 OpenAI Chat Completions API 的服务都可以使用，包括：
- OpenAI (GPT-4, GPT-3.5)
- DeepSeek
- Claude (通过兼容 API)
- 其他开源模型的 API 服务

## 验证配置

配置完成后，可以运行以下命令验证：

```bash
cd backend
python -c "
from src.agents.llm_integration import llm_client
print('API Key 配置:', '已配置' if llm_client.api_key else '未配置')
print('Model:', llm_client.model)
print('Base URL:', llm_client.base_url)
"
```
