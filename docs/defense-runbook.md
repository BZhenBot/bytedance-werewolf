# 答辩 Runbook

> 日期：2026-06-04
> 主展示形态：桌面浏览器 / 投屏
> 主链路：`Live -> Memory -> History -> Reports`
> 目标：以“预置证据 walkthrough”为主，不依赖现场新开真实对局。

## 1. 当前基线

- 后端测试：`365 passed, 1 skipped`
- 前端测试：`59 passed`
- 前端构建：通过
- `python3 scripts/check_excellence.py --mode ci`：`100/100`
- `python3 scripts/check_excellence.py --mode acceptance`：`95/100`，失败 2 项
- 当前主报告 ID：`batch_20260603_165249`
- 当前主报告状态：`17/17 success`、`0 failure`、`max_days=10`、`max_workers=1`，但仍缺 `real_llm_runtime` 证明且 `private_info_leak_count=3`

## 2. 启动顺序

1. 后端
```bash
cd backend
python3 -m src.api.app
```
2. 前端
```bash
cd frontend
npm start
```
3. 浏览器打开 `http://localhost:3000`
4. 演示前只做只读确认：页面加载、导航可点、四个主页面无空白页

## 3. 演示顺序

### 3.1 Live

要讲什么：
- 这是企业级首屏，不是单纯游戏首页。
- 首屏聚合了真实 LLM 状态、8 维验收看板和主工作区入口。

要点指标：
- `CI 门禁` 与 `Acceptance 验收` 已分开显示
- 当前 `acceptance` 明确显示 `95/100 · 2 项阻塞`
- Real LLM 模型名应显示为 `deepseek-v4-flash`

现场动作：
- 只展示首屏状态、导航、Agent roster
- 不启动新对局
- 不切到需要真实 API 的执行按钮路径

建议话术：
- `这里先看工程门禁和真实验收门禁的分离。CI 代表代码质量通过，Acceptance 代表答辩证据是否闭环；当前系统不会把未闭环状态包装成 100 分。`

### 3.2 Memory

要讲什么：
- 这里不是“记忆列表”，而是“真实 LLM memory 覆盖治理台”。
- 重点展示 20 Agent 覆盖矩阵、17 局调度命令和不自动执行的安全边界。

要点指标：
- `target_agent_games=10`
- `required_games=17`
- `max_days=10`
- `max_workers=1`
- 页面显式写明 `不自动执行`

现场动作：
- 展示 `20 Agent 覆盖矩阵`
- 展示复制命令按钮，但不要现场执行命令
- 展示空态 / usage 审计说明即可

建议话术：
- `这页证明系统已经把真实 LLM memory 的补齐路径固化成 runbook，现场不会误触发真实 API 调用。`

### 3.3 History

要讲什么：
- 展示 History 的 public/debug 审计差异，说明信息隔离不是口头承诺。
- public 视角不看私密决策，debug 视角才看完整链路。

要点指标：
- `public -> debug` 切换可用
- public 默认不展示决策链
- debug 才展示 agent 决策与私有事件

现场动作：
- 先停在 public
- 再切到 debug，展示决策链和事件差异
- 不深入单条长日志，避免讲述失焦

建议话术：
- `这里展示的是同一局数据在不同可见性下的差异，普通观众看不到 private/debug 信息，debug 才能完整复盘。`

### 3.4 Reports

要讲什么：
- Reports 是答辩证据总台，统一展示主报告、runtime attestation、memory audit 和 acceptance 摘要。
- 当前系统会直接暴露失败原因，而不是隐藏风险。

要点指标：
- 主报告：`batch_20260603_165249`
- `game_count=17`
- `success_count=17`
- `failure_count=0`
- `Acceptance 验收` 当前未通过
- 失败原因：
  - `real_llm_runtime.*` 缺失
  - `info_leak_check_passed=false (3 leaks)`

现场动作：
- 展示顶部 `Acceptance 验收`
- 展示 `Real LLM Runtime Attestation`
- 展示 `Memory Truth Audit`
- 展示失败原因文案，不要回避

建议话术：
- `这页是我们对评审最重要的自证：系统不是只展示成功数字，而是把未完成的 runtime 证明和信息隔离风险直接暴露出来。`

## 4. 现场禁止点击的高风险动作

- 不点击任何可能触发真实 LLM 新执行的入口
- 不在现场运行：
```bash
cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10
```
- 不切换到 mock 模式
- 不现场清库、删日志、删 memory
- 不临时改 `.env` 或 API Key

## 5. 兜底说法

### 5.1 被问“为什么不现场开真实对局”

- `答辩主路径是证据链 walkthrough，不是现场压测。真实 LLM 对局会产生外部 API 调用、费用和新写入，因此我们把它设计成明确确认后的离线批跑，而不是现场即兴触发。`

### 5.2 被问“为什么 acceptance 还没完全通过”

- `当前剩余问题不是页面崩溃，而是验收口径一致性。系统已经把两项阻塞明确暴露：主报告缺 runtime attestation，以及 review 结果里还有 3 条信息隔离样本待收口。`

### 5.3 被问“CI 100 分为什么还不能算完成”

- `CI 证明工程质量，Acceptance 证明真实答辩证据。两者不是一回事，所以我们在前端和 API 都把它们拆开展示。`

### 5.4 被问“下一步怎么闭环”

- `补齐 real_llm_runtime 字段写入链`
- `确认 3 条 leak 是误报还是实泄露，并补回归测试`
- `在确认外部 API 成本后，重新跑一份新的 real-LLM 基准报告并让 acceptance 归零失败项`

## 6. 演示前 1 分钟检查

1. 首页能打开 `Live / Memory / History / Reports`
2. `History` 的 `public -> debug` 切换正常
3. `Reports` 顶部显示 `Acceptance` 状态而不是旧版“已就绪”文案
4. `Memory` 页面显示 `20 Agent 覆盖矩阵` 和 `不自动执行`
5. 浏览器控制台无业务错误

## 7. 当前已知风险

- `acceptance` 当前仍失败 2 项，不能口头宣称“真实验收已完成”
- `DEP0176` 为 Node / CRA 依赖层弃用告警，不影响功能展示
- `batch_20260603_165249` 仍是当前默认主报告，后续若补跑真实 batch，需要同步更新主报告 ID 与截图
