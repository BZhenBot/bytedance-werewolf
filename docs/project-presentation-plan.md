# 狼人杀 Multi-Agent Arena 答辩汇报提纲

> 更新日期：2026-06-04
> 主策略：证据链 walkthrough，而不是现场压测真实 LLM。

## 1. 汇报定位

- 场景：正式答辩评审
- 时长：10-15 分钟
- 核心观点：这是一个可运行、可观战、可复盘、可评测、可治理的多智能体博弈系统
- 主展示链路：`Live -> Memory -> History -> Reports`

## 2. 一句话开场

> 这个项目不是做一个狼人杀小游戏，而是把狼人杀作为多智能体不完全信息博弈场，用来验证 LLM Agent 在协作、欺骗、记忆和安全隔离下的行为能力。

## 3. 当前可直接引用的数据

### 工程质量
- 后端测试：`365 passed, 1 skipped`
- 前端测试：`59 passed`
- 前端构建：通过
- `CI` 门禁：`100/100`

### 真实证据
- 当前主报告：`batch_20260603_165249`
- 模型：`deepseek-v4-flash`
- `game_count=17`
- `success_count=17`
- `failure_count=0`
- `max_days=10`
- `max_workers=1`
- `target_agent_games=10`

### 当前已知风险
- `acceptance`：`95/100`，失败 2 项
- `real_llm_runtime` 证明缺失
- `private_info_leak_count=3`
- `DEP0176` 为 Node / CRA 依赖层告警，不是业务故障

## 4. 讲述主线

### 4.1 为什么做
- 狼人杀天然包含身份不完全信息、阵营对抗、语言博弈和投票推理
- 它比静态 benchmark 更适合观察 Agent 的协作、欺骗识别、记忆利用和安全边界

### 4.2 做了什么
- 后端：游戏引擎、统一 Harness、信息隔离、fallback、memory、报告生成
- 前端：Live、History、Memory、Reports 四个工作区
- 工程：API 契约、测试、构建、CI excellence gate

### 4.3 怎么证明它不是“只会跑通 demo”
- `CI` 证明代码质量与契约一致性
- `Reports` 证明真实 batch、token、费用、fallback 和 memory 覆盖
- `History` 证明 public/debug 信息隔离边界
- `Memory` 证明真实 LLM 覆盖调度与人工确认边界

## 5. 推荐页序和每页重点

### Live
- 重点：首屏统一展示工程门禁与真实验收门禁
- 一句话：`系统不会把 acceptance 未通过伪装成 100 分。`

### Memory
- 重点：`20 Agent 覆盖矩阵`、`17 局计划`、`不自动执行`
- 一句话：`真实 LLM 批跑被固化成可审计 runbook，而不是危险按钮。`

### History
- 重点：public/debug 可见性切换
- 一句话：`同一局数据在不同视角下严格裁剪，private/debug 不进入 public。`

### Reports
- 重点：主报告、runtime attestation、memory audit、acceptance 状态
- 一句话：`系统会直接暴露答辩证据缺口，而不是只展示漂亮数字。`

## 6. 评委可能追问与回答方向

### 为什么不现场开真实对局？
- 真实 LLM 运行会触发外部 API、费用和本地写入，答辩主路径选择只读证据 walkthrough 更稳妥。

### CI 已经 100 分，为什么还不算完全完成？
- CI 只证明工程质量；Acceptance 证明真实答辩证据。两者被明确拆分。

### 当前最关键的剩余问题是什么？
- 补 `real_llm_runtime` 写入链
- 收口 3 条 leak 样本，确认是真泄露还是 review 误报
- 经人工确认后重跑真实 batch，生成新的 acceptance 基准报告

## 7. 结尾建议

> 当前系统已经具备完整的工程闭环和可展示证据链，下一步重点不是继续堆功能，而是把真实 LLM 运行证明和信息隔离验收彻底收口，让 acceptance 与展示口径完全一致。
