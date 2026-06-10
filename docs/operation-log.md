# 操作日志

本日志用于记录本仓库企业级狼人杀项目收口过程中的关键操作、验证证据、风险和 Git 上传边界。

## 2026-06-04

### 答辩收尾与验收口径对齐
- 后端 `/api/reports` 新增 `excellence_status`，统一暴露 `ci` 与 `acceptance` 两套真实门禁摘要。
- Live 首页 `ExcellenceScorecard` 与 Reports 首页摘要改为直接消费同一份 `excellence_status`，不再把当前状态包装为 `100/100`。
- `shared/api-contract.md` 已补 `generated_at_raw` 和 `excellence_status` 返回结构，前后端契约与展示口径对齐。

### 前端测试与运行态修复
- 修复 `ExcellenceScorecard.test.js`、`ReportsPage.test.js` 的过期断言。
- 修复 `MemoryPage.test.js` 的异步收尾方式，清掉 `AggregateError` 与 `act(...)` console 噪声。
- 定位到 `MemoryPage` 在 React 18 开发态 `StrictMode` 下的真实浏览器 bug：`unmountedRef` 在双挂载后永久为 `true`，导致接口成功但状态不更新；已修复为 mount 时复位、unmount 时清理。

### 全量验证
- 后端全量测试：`cd backend && python3 -m pytest tests/ -v`，结果 `365 passed, 1 skipped`
- 前端全量测试：`cd frontend && npm test -- --watchAll=false`，结果 `22 suites / 59 tests passed`
- 前端构建：`cd frontend && npm run build`，`Compiled successfully`
- CI 门禁：`python3 scripts/check_excellence.py --mode ci`，`100/100 outstanding`
- Acceptance 门禁：`python3 scripts/check_excellence.py --mode acceptance`，`95/100 outstanding`，仍失败 2 项：
  - `real_llm_demo_artifact`
  - `real_llm_memory_artifact`

### 浏览器只读 smoke
- 使用 in-app Browser 复查 `Live / Memory / History / Reports` 四页桌面路径。
- 结论：
  - `Live`：`8 维卓越验收看板`、`Acceptance 验收`、`2 项阻塞` 均可见
  - `Memory`：`20 Agent 覆盖矩阵`、`真实 LLM preflight 已就绪`、`20/20` 可见
  - `History`：`public` 视角默认工作，真实局列表与回放入口正常
  - `Reports`：`batch_20260603_165249`、`Acceptance 未通过`、`未通过 · 95.00/95.00` 可见
- 浏览器控制台：无业务 `error/warn`

### 文档收尾
- 新增：`docs/defense-runbook.md`
- 重写：`docs/DEMO_GUIDE.md`
- 重写：`docs/project-presentation-plan.md`
- 这些文档已统一为“证据链 walkthrough”口径，不再默认要求现场新开真实对局。

### 当前剩余唯一阻塞
- 当前主报告 `batch_20260603_165249` 仍缺 `real_llm_runtime.ready_for_real_llm / api_key_configured / fail_fast_enforced`
- 当前主报告仍有 `private_info_leak_count=3`
- 因此外部 API 成本与写入风险确认前，答辩可展示但不能宣称 acceptance 已闭环

## 2026-06-03

### 企业级前端与验收链路
- 前端从 demo 形态升级为企业级评测控制台，覆盖 Live Game、History、Agent Memory、Reports / Evaluation 四个主工作区。
- 关键组件包括 Mission Navigation、Excellence Scorecard、Reports Page、Memory Coverage Matrix、Debug Audit Console、Audit Timeline、Speech Intelligence、Director Console、Prediction Desk、Vote War Room、Postgame Report、LLM Ops Console、Phase Command Rail。
- Mock 模式仍要求显式 `REACT_APP_USE_MOCK=true`，并在 UI 中展示标识；默认路径不静默使用 mock 数据。
- Reports 页面默认展示真实 LLM 标准证据，不把离线/FakeLLM 报告冒充为标准 Demo。

### 真实 LLM memory 覆盖
- 已执行真实 LLM 覆盖命令：`cd backend && python3 scripts/run_batch_games.py --use-real-llm --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10`。
- 批量结果：17/17 成功，0 失败；模型 `deepseek-v4-flash`。
- 覆盖结果：20 个 preset agent 均达到 10-11 局真实 LLM 入场覆盖。
- Token 与费用：`total_tokens=3897251`，估算费用 `¥1.549198`。
- Memory 结果：`lessons_created=1889`，`memory_usage_count=11658`。
- 行为质量：`fallback_count=15`，`invalid_action_count=15`，`fallback_rate=0.79%`。
- 风险：治理报告显示 `info_leak_check_passed=false`，`private_info_leak_count=3`，后续仍需把 private/debug 信息隔离作为 P0/P1 风险持续追踪。

### API 与验收修复
- 修复 `/api/memory/real-llm-preflight` 覆盖统计：当 assignment 表为空时，回退读取 `games.config_json.agent_ids`，避免真实 batch 已完成但 API 显示 0 覆盖。
- 新增回归测试 `test_real_llm_memory_coverage_falls_back_to_game_config_agent_ids`。
- 后端全量测试验证：`python3 -m pytest tests/ -v`，结果 `334 passed, 1 skipped`。
- 卓越验收门禁验证：`python3 scripts/check_excellence.py --mode acceptance`，结果 `100/100 outstanding`。

### 浏览器验收
- 使用 in-app Browser 打开 `http://localhost:3000`，确认首页企业级控制台、导航、Roster Builder 正常渲染。
- Reports 页面异步加载完成后确认：
  - `Real LLM · deepseek-v4-flash`
  - 标准 Demo 报告 `batch_20260603_165249`
  - `game_count=17`，`success_count=17`，`max_days=10`，`max_workers=1`
  - `total_tokens=3897251`，费用 `¥1.5492`
  - Memory 覆盖 `20/20 agents`，当前最小真实局 `10/10`
  - 信息隔离状态显示“需复核”，没有粉饰治理风险。

### 定时 Git 上传策略
- 已创建 Codex 线程心跳自动化“狼人杀项目 Git 上传收口”，每小时回到当前线程检查工作区、补操作日志、准备精确上传清单。
- 自动化不会自动执行 `git commit` 或 `git push`。
- 后续上传必须遵守危险操作确认机制，并避免 `git add .`。
- 建议优先提交代码、测试、契约、验收门禁和小型报告；大型 SQLite DB、海量运行日志、API key 或环境变量不得提交。

### 待上传建议清单
- 核心后端：`backend/src/api/app.py`、`backend/scripts/run_batch_games.py`、`backend/src/db/*`、`backend/src/game/*`、`backend/src/agents/*` 中与契约、真实 LLM、memory、fallback、安全隔离相关的改动。
- 后端测试：`backend/tests/test_history_memory_api.py`、`backend/tests/test_batch_reporting.py`、`backend/tests/test_day_discussion_flow.py`、`backend/tests/test_excellence_gates.py` 及相关契约测试。
- 前端产品化：`frontend/src/components/*`、`frontend/src/components/history/*`、`frontend/src/components/memory/*`、`frontend/src/utils/*`、`frontend/src/App.js`、`frontend/src/index.css`、`frontend/tailwind.config.js`。
- 契约与文档：`shared/api-contract.md`、`docs/excellence-gates.md`、`docs/REAL_LLM_SETUP.md`、`docs/operation-log.md`、`README.md`、`DELIVERY_REPORT.md`、`FINAL_ACCEPTANCE_REPORT.md`、`progress.md`、`task_plan.md`、`findings.md`。
- 真实 LLM 证据：优先考虑 `backend/reports/batch_20260603_165249_metrics.json`、`backend/reports/batch_20260603_165249_report.md`、`backend/reports/batch_20260603_165249_leaderboard.json`；是否提交 `backend/logs/*`、`backend/data/memory/*`、`backend/data/werewolf_arena.db` 需要单独确认。

### Git 上传确认
- 用户已回复 `yes`，确认执行受控 `git stage`、`git commit`、`git push`。
- 上传策略：精确 stage，不使用 `git add .`。
- 排除项：`backend/data/werewolf_arena.db`、海量 `backend/logs/*`、根目录 `logs/*`、`.playwright-*` 运行缓存、环境变量和 API key。
- 强制纳入项：被 `.gitignore` 忽略但用于验收证明的 `backend/reports/batch_20260603_165249_metrics.json`、`backend/reports/batch_20260603_165249_report.md`、`backend/reports/batch_20260603_165249_leaderboard.json`。
- Memory 数据策略：纳入 preset_20 真实 LLM memory/profile JSON，作为“每个 agent 10 局真实 LLM memory”交付证据；保留旧测试/历史 memory 修改不主动 stage。
