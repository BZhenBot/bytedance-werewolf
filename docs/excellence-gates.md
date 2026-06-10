# 卓越项目持续检验指标

本项目的“卓越项目”定义不依赖单次主观观感，而是通过同一套可执行门禁持续约束 Codex、CI 和人工验收。

## 使用方式

CI / 日常开发模式不调用真实 LLM：

```bash
python3 scripts/check_excellence.py --mode ci
```

答辩验收模式要求真实 LLM 报告证据：

```bash
python3 scripts/check_excellence.py --mode acceptance
```

配套 Makefile：

```bash
make excellence
make excellence-acceptance
```

## 评分等级

| 等级 | 分数 |
|---|---:|
| baseline | 75 |
| enterprise | 85 |
| excellent | 90 |
| outstanding | 95 |

CI 默认要求 `>= 90` 且无失败检查；验收默认要求 `>= 95` 且无失败检查。

## 指标维度

| 维度 | 权重 | 检验重点 |
|---|---:|---|
| 交付与工程门禁 | 10 | AGENTS 规则、PR 模板、CI、Makefile |
| 前后端契约一致性 | 15 | `shared/api-contract.md` 与后端/前端端点同步 |
| 真实 LLM 证据链 | 15 | Real LLM 状态、报告、首屏证据、禁止静默 Fake fallback |
| 企业级交互体验 | 15 | 游戏桌、Agent 选择、发言流、预测、局后战报 |
| 信息隔离与可观测安全 | 15 | public/player/debug 视角裁剪、History 敏感字段过滤 |
| Memory / Fallback 可观测性 | 15 | memory usage、fallback metadata、Debug 决策链 |
| 评测报告与可复现证据 | 10 | batch metrics、leaderboard、报告页和测试覆盖 |
| 企业级八维评分总览 | 5 | 将项目证据映射到业务价值、架构、质量、安全、运维、交付、治理、演进 |

## 企业级八维定义

| 企业级维度 | 本项目持续检验证据 |
|---|---|
| 业务价值明确 | 真实 LLM 完成局、评审报告、leaderboard、首屏证据链 |
| 架构足够稳健 | 统一 PlayerAgent Harness、RolePolicy、LLMClient 抽象、API 契约 |
| 质量可被证明 | 后端测试、前端测试、构建、CI excellence gate |
| 安全与合规内建 | 密钥不入库、真实 LLM 调用需确认、信息隔离、fallback 显式记录 |
| 可运维、可观测 | 调用次数、token、费用、延迟、fallback、invalid action、memory usage |
| 交付可预测 | 固定 Demo 命令、固定验收流程、Makefile、CI |
| 治理机制成熟 | API 契约、Memory/Fallback 元数据、debug 决策链、报告归档 |
| 可持续演进 | 历史报告趋势、跨局记忆、agent pool、FakeLLM/RealLLM 数据隔离 |

## 前端卓越看板

Live 首页包含 `Enterprise Excellence Gate` 看板，直接把真实 LLM 状态、标准报告数量、History 真实局、Memory preflight 和固定 17 局 memory 覆盖命令汇总为 8 维成熟度。

当前未运行真实验收 batch 时，业务价值和持续演进应保持“待验收”：前者等待 `max_days=10` 的真实 LLM 标准 Demo 报告，后者等待 20 个 preset Agent 达到每 Agent 10 局真实 memory 覆盖。该看板本身已纳入 CI excellence gate，防止后续前端回退成只展示零散指标。

Memory 页面包含 `20 Agent 覆盖矩阵`，按 preset_20 展示每个 Agent 的当前真实 LLM memory 覆盖、计划入场局数和剩余缺口。该矩阵也纳入 CI excellence gate，确保每 Agent 10 局目标在前端始终可见。

## Codex 工作要求

每次要求“提升到卓越项目”时，Codex 应执行：

1. `python3 scripts/check_excellence.py --mode ci`
2. 针对失败项修复代码、契约、测试或文档。
3. 跑后端测试：`cd backend && python3 -m pytest tests/ -q`
4. 跑前端测试：`cd frontend && npm test -- --watchAll=false`
5. 跑前端构建：`cd frontend && npm run build`
6. 如准备答辩，再在用户确认费用和数据外传风险后运行真实 LLM Demo batch，并执行 `python3 scripts/check_excellence.py --mode acceptance`。

## 真实 LLM 验收边界

默认 CI 不调用真实模型。真实 LLM 对局会把 prompt、公开/私有观察信息、角色状态发送到外部 API，并产生费用，必须单独确认后执行。

推荐最小答辩 batch：

```bash
cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --num-games 3 --max-workers 1 --max-days 10
```

验收模式会要求最新真实 LLM 报告包含 `use_real_llm=true`、`game_count>=3`、`success_count>=3`、`failure_count=0`、`max_days=10`、`max_workers=1`、`total_tokens>0` 和 `avg_llm_latency>0`。门禁只看最新一份真实报告，不会因为更老的通过报告而放行。旧的 `max_days=3` 报告只可作为历史参考，不作为答辩主证据。

`preset_20` 批量运行使用 balanced 阵容轮转，3 局 Demo 会尽量覆盖 20 个 Agent；扩展到每个 Agent 10 局真实记忆时，使用固定命令：

```bash
cd backend && python3 scripts/run_batch_games.py \
  --use-real-llm \
  --confirm-real-llm-cost-and-writes \
  --agent-pool preset_20 \
  --target-agent-games 10 \
  --max-workers 1 \
  --max-days 10
```

该命令会自动把默认 `num_games` 提升到 17 局，使 20 个 preset Agent 在 12 人局 balanced 调度下每个 Agent 至少计划入场 10 局。执行前仍需人工确认费用和数据外传风险。
