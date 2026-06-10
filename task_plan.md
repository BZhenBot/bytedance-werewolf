# 比赛交付级改造执行计划

## 目标
在不重写现有 AI 狼人杀 Multi-Agent Arena 的前提下，补齐 SQLite 持久化、History/Memory API、决策链路可观测、前端历史与记忆入口、批量评测报告和交付文档。

## 约束
- 遵守 KISS / YAGNI / DRY / SOLID，优先接入现有 logger、harness、memory 和 API。
- 不直接提交 git，不直接推送，不操作 main 分支。
- API 变更必须同步更新 `shared/api-contract.md`。
- public/player/debug 视角必须严格过滤 private/debug 数据。
- 数据库写入失败不能中断对局。

## 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 架构盘点 | complete | 梳理现有 GameEngine、GameLogger、AgentHarness、Memory、API、前端结构 |
| 2. 数据库基础设施 | complete | 新增 `backend/src/db`，实现 SQLAlchemy models/repositories/init |
| 3. 事件与 History API | complete | 将结构化日志同步写入 games/game_events，并提供查询接口 |
| 4. 决策链路与 Memory DB | complete | 标准化 action_source，决策/repair/fallback 入库，Memory 检索注入与 usage 记录 |
| 5. 前端入口 | complete | 新增 History / Agent Memory 页面或 tab |
| 6. 批量报告与测试 | complete | 增强 batch metrics，补后端和前端最小测试 |
| 7. 文档与验收 | complete | README、DELIVERY_REPORT、database_design、契约更新，运行验证命令 |

## 当前策略
先交付可运行闭环：数据库表 + logger 同步 + History/Memory API + 前端入口 + 关键测试。对深度 LLM 行为链路做最小侵入接入，避免破坏现有 269+ 测试。

## 错误记录
| 时间 | 错误 | 处理 |
|---|---|---|
| 2026-05-26 | 初次文件列表命令 `sed` macOS 表达式错误 | 改用 `find` 和直接路径输出 |

## 2026-06-02 卓越项目持续检验计划

### 目标
建立可被 Codex、CI 和人工验收共同执行的“卓越项目”评分体系，持续约束项目向企业级狼人杀交互游戏演进，而不是只依赖主观观感。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 现有能力盘点 | complete | 已确认测试、CI、批量报告、真实 LLM 状态 API、History/Memory/Reports 入口可复用 |
| 2. 评分基线配置 | complete | 新增机器可读卓越门禁配置，覆盖真实 LLM、交互体验、信息隔离、Memory/Fallback、报告、CI |
| 3. 自动化检查脚本 | complete | 新增无需外部 API 的静态/报告评分器，支持 CI 模式与验收模式 |
| 4. CI 与文档 | complete | 接入 Makefile/CI，补充 Codex 使用说明与验收流程 |

### 安全边界
- 默认检查不得调用真实 LLM。
- 真实 LLM 报告只在验收模式强制要求。
- 真正运行真实 LLM 对局必须另行确认成本与数据外传风险。

### 验证
- `python3 scripts/check_excellence.py --mode ci`：100 / 100，outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：100 / 100，识别真实 LLM 报告 `backend/reports/batch_20260526_144210_metrics.json`。
- `cd backend && python3 -m pytest tests/ -q`：322 passed, 1 skipped。
- `cd frontend && npm test -- --watchAll=false`：7 suites / 11 tests passed。
- `cd frontend && npm run build`：Compiled successfully。

## 2026-06-03 企业级真实 LLM 证据链收紧

### 目标
把真实 LLM Demo 从“可展示报告”收紧为“可审计、可复现、可持续验收”的标准证据链：DB 记录真实运行配置、Reports 要求 3 局成功完成、Memory 默认围绕 preset_20 的 20 个 Agent。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. DB 配置持久化 | complete | `run_single_game` / `run_batch_games` 写入 `use_real_llm`、`model_name`、`max_days`、`max_workers`、`game_count`、agent selection |
| 2. 批量阵容调度 | complete | preset_20 改为 balanced 轮转；17 局可覆盖每 Agent 至少 10 局 |
| 3. 报告与门禁收紧 | complete | acceptance 要求 `success_count>=3`，Reports 标准判定要求 `failure_count=0` |
| 4. History/Memory 默认过滤 | complete | `completed` 映射内部 `finished`；Memory 默认只展示启用 registry 的 20 个 Agent |
| 5. 验证 | complete | 后端/前端测试、构建、CI 卓越门禁、Playwright 页面检查完成 |
| 6. Memory 覆盖目标命令 | complete | 新增 `--target-agent-games`，每 Agent 10 局目标自动推导 17 局并写入报告/API/契约 |
| 7. 企业控制台体验 | complete | Header、控制面板、运行态主链路和 Reports 展示收敛为真实 LLM 评审证据导向 |

### 安全边界
- 未运行真实 LLM 对局。
- `python3 scripts/check_excellence.py --mode acceptance` 只检查本地报告，不调用外部 API；当前因缺少新的 `max_days=10` 标准真实报告而失败，这是预期状态。

### 最新验证
- `python3 -m py_compile backend/scripts/run_batch_games.py`：通过。
- `cd backend && python3 -m pytest tests/ -q`：328 passed, 1 skipped。
- `cd frontend && npm test -- --watchAll=false`：7 suites / 12 tests passed。
- `cd frontend && npm run build`：Compiled successfully。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：97/100 outstanding，唯一失败为缺少人工运行的真实 LLM 标准 Demo 报告。

## 2026-06-03 企业级真实 LLM memory 覆盖验收门禁

### 目标
把标准 Demo 验收和每 Agent 10 局真实 LLM memory 覆盖验收拆成两类 acceptance-only 证据，确保答辩前能持续检验真实多 Agent 博弈证据，而 CI 仍不调用外部 API。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 门禁扩展 | complete | `real_llm_report` 检查支持 `target_agent_games`、`min_scheduled_agent_games` 和 `agent_memory_target_met_by_schedule` |
| 2. 配置更新 | complete | `quality/excellence_gates.json` 新增 `real_llm_memory_artifact` acceptance-only 检查 |
| 3. 测试覆盖 | complete | `backend/tests/test_excellence_gates.py` 覆盖 memory 覆盖报告通过和 3 局 Demo 不可冒充 memory 覆盖 |
| 4. 前端验收复查 | complete | Playwright 复查 Live / History / Reports / Memory 默认真实 LLM 证据状态 |

### 安全边界
- 未运行真实 LLM 对局。
- `python3 scripts/check_excellence.py --mode acceptance` 只读本地报告；当前失败项均为缺少人工真实 LLM 报告，符合预期。
- 补齐每 Agent 10 局 memory 的真实命令仍需危险操作确认：`cd backend && python3 scripts/run_batch_games.py --use-real-llm --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10`。

### 最新验证
- `cd backend && python3 -m pytest tests/test_excellence_gates.py -q`：7 passed。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，但退出码为 1；失败项为 `real_llm_demo_artifact` 和 `real_llm_memory_artifact`，原因是尚未人工运行 `max_days=10` 的真实 LLM 标准 Demo / memory 覆盖报告。
- `cd backend && python3 -m pytest tests/ -q`：333 passed, 1 skipped。
- `cd frontend && npm test -- --watchAll=false --runInBand`：9 suites / 16 tests passed。
- `cd frontend && npm run build`：Compiled successfully。
- Playwright 复查无 warning/error，截图：`output/playwright/enterprise-live-real-llm-max-days-10.png`、`output/playwright/enterprise-history-real-llm-empty.png`、`output/playwright/enterprise-reports-real-llm-readiness-max-days-10.png`、`output/playwright/enterprise-memory-real-llm-preflight-17games.png`。

## 2026-06-03 Live 首屏企业级卓越看板

### 目标
把分散在 Live、Reports、History、Memory 的真实 LLM 证据聚合到首屏 8 维卓越看板，使前端更接近成品级企业控制台，并把该看板纳入 CI excellence gate 持续检验。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 看板组件 | complete | 新增 `ExcellenceScorecard`，读取 LLM status、Reports、History、Memory preflight |
| 2. 首屏接入 | complete | Live 空态在状态指标后展示 8 维成熟度、标准报告数量和 17 局 memory 覆盖命令 |
| 3. 门禁覆盖 | complete | `quality/excellence_gates.json` 新增 `frontend_excellence_scorecard` 静态检查 |
| 4. 语义修正 | complete | 持续演进维度只有真实 memory 覆盖达标后才显示达标；当前 0/20 Agent 保持待验收 |

### 最新验证
- `cd frontend && npm test -- --watchAll=false --runInBand`：10 suites / 17 tests passed。
- `cd frontend && npm run build`：Compiled successfully。
- `cd backend && python3 -m pytest tests/test_excellence_gates.py -q`：7 passed。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding，包含 `frontend_excellence_scorecard`。
- Playwright 复查无 warning/error，Live 看板稳定态为 75 分、6/8 达标；业务价值和持续演进均为待验收。截图：`output/playwright/enterprise-excellence-scorecard-6of8.png`。

## 2026-06-03 Memory 20 Agent 覆盖矩阵

### 目标
把“每个 Agent 10 局真实 LLM memory”从命令和列表提升为可视化覆盖矩阵，帮助评审直接看到 preset_20 的真实 memory 覆盖缺口和 17 局计划分配。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 矩阵组件 | complete | 新增 `MemoryCoverageMatrix`，展示 20 Agent、当前覆盖、计划局数和剩余缺口 |
| 2. Memory 页接入 | complete | `MemoryPage` 读取 preflight `agent_statuses` 并在详情列表前展示矩阵 |
| 3. 测试覆盖 | complete | 新增 `MemoryCoverageMatrix.test.js`，MemoryPage 测试覆盖矩阵渲染 |
| 4. 门禁覆盖 | complete | `quality/excellence_gates.json` 新增 `memory_coverage_matrix` 检查 |

### 最新验证
- `cd frontend && npm test -- --watchAll=false --runInBand`：11 suites / 18 tests passed。
- `cd frontend && npm run build`：Compiled successfully。
- `cd backend && python3 -m pytest tests/test_excellence_gates.py -q`：7 passed。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding，包含 `memory_coverage_matrix`。
- Playwright 复查 Memory 页无 warning/error，矩阵稳定态为 0/20 达标、当前最小真实覆盖 0/10、计划最小入场 10/10。截图：`output/playwright/enterprise-memory-coverage-matrix.png`。

## 2026-06-03 真实 LLM memory 安全操作台

### 目标
把“每个 Agent 10 局真实 LLM memory”的补齐流程从纯命令文本提升为可操作但不自动执行的安全 runbook：用户可以复制固定命令，页面必须明确提示不会触发真实 LLM API 调用，真实执行仍需危险操作确认。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 当前 UI 复查 | complete | 确认 Memory 页已有 preflight、17 局计划和 20 Agent 覆盖矩阵，但命令区缺少复制反馈 |
| 2. 安全复制入口 | complete | `MemoryPage` 新增复制命令按钮、成功状态、剪贴板不可用失败提示，保持不自动执行 |
| 3. 测试与门禁 | in_progress | 已补 MemoryPage 聚焦测试和 `memory_ui_filter` 卓越门禁 token；待跑完整前端测试、构建和 CI 门禁 |
| 4. 浏览器复查 | pending | 完整验证后使用浏览器检查 Memory 页视觉和交互状态 |

## 2026-06-03 项目收尾与后续卓越化计划

### 目标
完成狼人杀 Multi-Agent Arena 的阶段性收尾记录，并为下一阶段继续冲刺企业级卓越项目建立明确路线：先保证当前交付可验证、可汇报、可上传，再围绕信息隔离、阵营平衡、LLM 稳定性、产品体验和工程发布闭环持续提升。

### 当前收尾状态
- 企业级主体闭环已完成：前端具备 Live Game、History、Agent Memory、Reports / Evaluation 四个工作区；后端具备 Game Engine、统一 Agent Harness、信息隔离、fallback、memory、评测报告与 API 契约。
- 真实 LLM 证据已完成：DeepSeek `deepseek-v4-flash` batch 结果为 17/17 成功、0 失败；20 个 preset agent 均达到 10-11 局真实 LLM memory 覆盖。
- 验收证据已完成：后端全量测试记录为 334 passed, 1 skipped；卓越验收门禁为 100/100 outstanding；Reports 页面可展示真实 LLM 对局证据、memory 覆盖、token、费用、fallback 和信息隔离风险。
- Git 收尾存在外部认证卡点：本地 commit `b499ef8 feat: enterprise werewolf arena with real llm memory evidence` 已创建；push 被 GitHub 拒绝，原因是当前 OAuth token 缺少 `workflow` scope，无法上传 `.github/workflows/ci.yml`。

### Git 收尾策略
- 首选方案：换用具备 GitHub `workflow` scope 的认证后，原样 push 当前分支 `cleanup/real-llm-ui-feedback`，保留 CI workflow 作为工程门禁证据。
- 备选方案：如短期无法换 token，可临时拆分提交并移除 workflow 后上传主体代码；但最终必须补回 CI workflow，不能把工程门禁永久降级。
- 排除项：不提交 SQLite DB、海量运行日志、`.playwright-*` 缓存、`output/` 运行截图目录、环境变量或 API key。
- 保留项：真实 LLM 三个报告文件、preset_20 memory/profile、前后端代码、测试、API 契约、卓越门禁、操作日志和文档。

### 后续卓越化路线
| 优先级 | 方向 | 计划 |
|---|---|---|
| P0 | 信息隔离治理 | 定位并修复 `private_info_leak_count=3` 的具体来源；增加 public/private/debug timeline 自动审计；补回归测试，确保 private/debug memory 不进入 public timeline。 |
| P1 | 阵营平衡与 Agent 策略 | 分析狼人 100% 胜率原因；优化预言家起跳、女巫毒药、守卫保护、平民票型复盘；增强好人阵营协作与反带节奏能力。 |
| P1 | LLM 输出稳定性 | 改进 JSON repair，处理中文引号、截断、不完整结构；fallback 保留原始 LLM 高质量意图；增加时间线一致性校验，避免死亡玩家仍被当作当日焦点。 |
| P2 | 产品体验增强 | Reports 增加 batch 趋势图；Memory 增加 Agent 成长曲线；History 增加关键事件书签和复盘导出；Live Game 增加导演模式和演示模式。 |
| P2 | 工程发布闭环 | PR 自动生成 excellence score、真实 LLM artifact 摘要和风险清单；定时自动化继续检查状态、补操作日志、准备上传清单；Git 上传保持人工确认，不自动 commit/push。 |

### 默认假设
- 汇报受众为正式评审、老师或项目评委。
- 汇报时间按 10-15 分钟控制。
- 后续仍保留 CI workflow，不为了绕过 token 限制永久移除工程门禁。
- 所有真实 LLM API 调用、Git commit 和 Git push 继续执行危险操作确认机制。

## 2026-06-04 P0 信息隔离与决策链治理

### 目标
把 History / Events / Decisions 的默认行为收紧为 public-safe，确保普通审计视角不会主动拉取或展示 debug 决策链；fallback 与 memory_write 的审计元数据在 debug 视角完整保留。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. Subagent 审计 | complete | 启动前端审美 subagent 与项目总管 subagent，均将决策链可见性边界列为 P0 风险 |
| 2. Events 默认隔离 | complete | `/api/games/{game_id}/events` 默认 `visibility=public`，过滤 `night_action`、`memory_write`、`fallback`、`role_assignment`，非 debug 递归脱敏 |
| 3. Decisions 显式 debug | complete | `/api/history/games/{game_id}/decisions` 默认 public/player 返回空集，只有 `visibility=debug` 返回完整 Agent 决策链 |
| 4. 前端请求对齐 | complete | History 页随当前 visibility 请求 decisions，public/player 不再主动请求 debug 决策 |
| 5. 回归测试与契约 | complete | 补 API、History、前端测试；同步 `shared/api-contract.md` |
| 6. 浏览器复查 | complete | Chrome 实测 History public 决策链 0 条；切 debug 后展示 300 条 timeline 与 200 条决策记录 |

### 最新验证
- `cd backend && python3 -m pytest tests/ -q`：336 passed, 1 skipped。
- `cd frontend && CI=true npm test -- --watch=false --runInBand`：22 suites / 57 tests passed。
- `cd frontend && npm run build`：Compiled successfully。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：100/100 outstanding，识别真实 LLM 报告 `backend/reports/batch_20260603_165249_metrics.json`。
- Chrome / Computer Use：`localhost:3000` History 页面 public/debug 切换复查通过。

### 后续风险
- acceptance 仍依赖本地真实 LLM 报告文件，报告新鲜度与生成来源尚未形成强校验。
- Reports 主报告仍依赖后端排序，后续应增加显式基准报告选择和对比视图。

## 2026-06-04 Reports 基准报告选择

### 目标
消除 Reports 页面“排序即主证据”的隐式行为，让评审和开发者明确选择当前基准报告；页面所有主指标、门禁、Primary Evidence Report 和 leaderboard 都以该选择为准。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 风险复查 | complete | 确认 `ReportsPage` 原先使用 `reports[0]` 作为隐式主报告，审计语义不够可控 |
| 2. 选择器实现 | complete | 新增 `selectedReportId`、Active Baseline 下拉框和报告卡片选择，默认保留首条有效报告 |
| 3. 测试覆盖 | complete | `ReportsPage.test.js` 覆盖默认展示、离线切换和显式基准报告切换 |
| 4. 浏览器复查 | complete | Chrome 实测标准报告默认选中；打开离线报告后可切换到 `batch_20260604_064651`，主指标与 Primary Evidence Report 同步更新 |

### 最新验证
- `cd frontend && CI=true npm test -- --watch=false --runInBand`：22 suites / 58 tests passed。
- `cd frontend && npm run build`：Compiled successfully。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：100/100 outstanding。

### 后续风险
- acceptance 报告新鲜度和生成来源仍未强校验，旧报告仍可能满足本地字段门禁。

## 2026-06-04 Acceptance 报告新鲜度门禁

### 目标
把真实 LLM acceptance 从“本地字段匹配”提升为“字段匹配 + 时间戳可解析 + 7 天内新鲜证据”，降低旧报告长期冒充当前验收证据的风险。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 报告结构复查 | complete | 确认标准真实报告 `batch_20260603_165249_metrics.json` 没有顶层 `generated_at`，但有 `experiment_config.timestamp` 与文件名时间戳 |
| 2. 脚本增强 | complete | `scripts/check_excellence.py` 支持从 `generated_at`、`timestamp`、`experiment_config.timestamp` 或文件名解析报告时间 |
| 3. 门禁配置 | complete | `real_llm_demo_artifact` 与 `real_llm_memory_artifact` 增加 `max_report_age_days=7` |
| 4. 回归测试 | complete | `backend/tests/test_excellence_gates.py` 覆盖新鲜报告通过和过期报告拒绝 |
| 5. 浏览器复查 | complete | Chrome 确认 Reports 页面仍可读取标准/离线报告并展示基准报告选择区 |

### 最新验证
- `python3 -m py_compile scripts/check_excellence.py`：通过。
- `cd backend && python3 -m pytest tests/test_excellence_gates.py -q`：9 passed。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：100/100 outstanding；真实 LLM artifact 输出包含 `timestamp=20260603_165249`。

### 后续风险
- 当前新鲜度窗口以本地当前时间和报告时间戳计算；如评审要求“本次答辩当天重新运行”，仍需人工确认后执行真实 LLM batch。

## 2026-06-04 Acceptance 信息泄露硬门禁

### 目标
把真实 LLM artifact 的信息隔离要求从 UI 提示提升为 acceptance 硬门禁：含 `private_info_leak` 的真实报告不得作为 Demo 或 memory 覆盖验收证据。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 矛盾定位 | complete | `batch_20260603_165249_metrics.json` 的 `governance_metrics.private_info_leak_count=3`，但旧 acceptance 仍给 100/100 |
| 2. 门禁收紧 | complete | `real_llm_report` 支持 `require_info_leak_check_passed`，acceptance 两个真实 LLM artifact 均要求通过 |
| 3. 执行前防线 | complete | `AgentHarness` 在最终执行前校验 `public_message`，检测到私有身份/队友泄露时改为 deterministic repair |
| 4. 回归测试 | complete | `test_excellence_gates.py` 覆盖信息泄露报告拒绝；`test_harness.py` 覆盖狼人公开发言泄露修复 |
| 5. 当前 artifact 复核 | complete | acceptance 现在正确失败，拒绝当前含 3 次泄露的真实 LLM 报告 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_harness.py tests/test_excellence_gates.py -q`：147 passed。
- `python3 -m py_compile scripts/check_excellence.py`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding，退出码 0。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，但退出码 1；失败项为 `real_llm_demo_artifact` 和 `real_llm_memory_artifact`，原因是 `batch_20260603_165249_metrics.json (info_leak_check_passed!=true (3 leaks))`。

### 后续风险
- 需要人工确认后重新运行真实 LLM batch，生成 `info_leak_check_passed=true` 的新 artifact，才能恢复 acceptance 绿色闭环。
- 当前修复会降低未来泄露概率，但旧 artifact 不应被篡改为通过。

## 2026-06-04 信息泄露检测误报收窄

### 目标
在保留真实泄露硬拦截的前提下，减少复盘规则把正常公开推理误判为 `private_info_leak` 的风险，避免下一份真实 LLM 报告因为误报无法通过 acceptance。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 泄露样本定位 | complete | 结构化解析 `backend/logs/*_agent_review.json`，确认样本中既有“今晚刀 player”类真泄露，也有“狼人可能假跳 / 狼队友抱团 / 抗推好人”类公开推理误报 |
| 2. Validator 收窄 | complete | `ActionValidator` 将狼人泄露模式收紧为第一人称、狼队内部视角、明确夜刀意图或具体队友自曝 |
| 3. Review 收窄 | complete | `ReviewEngine` 增加公开推理白名单，继续保留真泄露检测 |
| 4. 回归测试 | complete | `test_harness.py` 覆盖公开狼队分析不误报，以及公开夜刀意图仍被拒绝/复盘命中 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_harness.py -q`：144 passed。
- `cd backend && python3 -m pytest tests/test_harness.py tests/test_excellence_gates.py -q`：156 passed。
- `python3 -m py_compile backend/src/agents/harness/action_validator.py backend/src/agents/harness/review_engine.py scripts/check_excellence.py`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告 `batch_20260603_165249_metrics.json`，原因是旧 artifact 自带 `info_leak_check_passed=false (3 leaks)`。

### 后续风险
- 该轮修复只能提高下一次真实 LLM batch 通过率；旧真实报告不能被改写为通过。
- acceptance 要恢复绿色仍需人工确认后重新执行真实 LLM batch，并生成新的 `info_leak_check_passed=true` artifact。

## 2026-06-04 真实 LLM 报告泄露样本证据链

### 目标
把 batch 报告里的安全治理指标从单纯计数升级为可追溯证据：当 `private_info_leak_count>0` 时，报告必须能直接给出样本，方便定位具体 game / player / phase / evidence。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 聚合逻辑复查 | complete | 确认 `backend/scripts/run_batch_games.py` 原先只聚合 `private_info_leak_count` 和 `info_leak_check_passed`，没有保留泄露样本 |
| 2. 样本字段 | complete | `review_quality_summary` 新增 `private_info_leak_examples`，每条包含 game_id、review_path、player_id、role、day、phase、detail、evidence |
| 3. Markdown 报告 | complete | 批量报告“安全治理”章节在存在泄露时列出最多 10 条样本 |
| 4. 测试覆盖 | complete | `test_batch_reporting.py` 覆盖泄露样本提取、limit 约束、无泄露通过状态；并补 `init_db()`，保证单文件测试可独立运行 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_batch_reporting.py tests/test_excellence_gates.py -q`：18 passed。
- `python3 -m py_compile backend/scripts/run_batch_games.py scripts/check_excellence.py`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告 `batch_20260603_165249_metrics.json`，原因是旧 artifact 自带 `info_leak_check_passed=false (3 leaks)`。

### 后续风险
- 该增强只影响下一次 batch 的可诊断性；旧报告没有样本字段，不能作为新规则下的完整证据链。
- acceptance 绿色闭环仍依赖人工确认后执行新的真实 LLM batch。

## 2026-06-04 Reports 泄露样本可视化

### 目标
让 Reports 页面不仅显示 `private_info_leak_count`，还能够在新 batch 报告携带 `private_info_leak_examples` 时直接展示样本证据，形成“门禁失败 -> 前端可见 -> 样本可定位”的闭环。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. UI 复查 | complete | 确认 Reports 原先只显示“信息隔离：需复核”，没有展示具体泄露样本 |
| 2. 样本面板 | complete | 新增 `InfoLeakEvidencePanel`，展示最多 5 条 game / player / role / day / phase / detail / evidence |
| 3. 主指标同步 | complete | Workspace summary 与 Primary Evidence Report 均显示实际 `private_info_leak_count` |
| 4. 前端测试 | complete | `ReportsPage.test.js` 覆盖基准报告携带 `private_info_leak_examples` 时的样本展示 |
| 5. 浏览器复查 | complete | Chrome 确认旧真实报告仍正常显示 `private_info_leak_count=3` 的“需复核”状态；旧报告没有样本字段，因此不会展示样本面板 |

### 最新验证
- `cd frontend && CI=true npm test -- --watch=false --runInBand src/components/ReportsPage.test.js`：5 tests passed。
- `cd frontend && npm run build`：Compiled successfully。
- Chrome / Computer Use：`localhost:3000` Reports 页面显示真实报告 2、标准 Demo 1、Fallback 15、信息隔离 `需复核`，detail 为 `private_info_leak_count=3`。

### 后续风险
- 旧真实报告没有 `private_info_leak_examples`，只能显示计数；完整样本展示需要下一次 batch 生成新报告。
- acceptance 绿色闭环仍依赖人工确认后执行新的真实 LLM batch。

## 2026-06-04 Reports 治理字段契约同步

### 目标
确保后端 batch 报告、`GET /api/reports`、前端 Reports 页面和 `shared/api-contract.md` 对 `private_info_leak_examples` 的理解一致，避免证据链字段只存在于实现而缺失于契约。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 契约复查 | complete | 确认 `shared/api-contract.md` 的 Reports 示例缺少 `governance_metrics.private_info_leak_examples` |
| 2. 后端兼容 | complete | `_report_item_from_metrics` 现在会在顶层缺少 `info_leak_check_passed` 时从 `governance_metrics.info_leak_check_passed` 回退读取，避免误显示通过 |
| 3. 契约同步 | complete | Reports 契约示例新增 `governance_metrics`，并说明 `private_info_leak_examples` 的字段结构与旧报告兼容行为 |
| 4. 测试覆盖 | complete | `test_api_contract.py` 覆盖报告项透传 governance 样本，并验证 governance fallback 的 info leak 状态 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_api_contract.py tests/test_batch_reporting.py -q`：51 passed。
- `cd frontend && CI=true npm test -- --watch=false --runInBand src/components/ReportsPage.test.js`：5 passed。
- `python3 -m py_compile backend/src/api/app.py backend/scripts/run_batch_games.py scripts/check_excellence.py`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告 `batch_20260603_165249_metrics.json`，原因是 `info_leak_check_passed=false (3 leaks)`。

### 后续风险
- 契约已经覆盖新字段，但旧真实报告仍没有样本字段；完整 UI 样本展示需要下一次真实 LLM batch 生成新 artifact。
- acceptance 绿色闭环仍依赖人工确认后执行新的真实 LLM batch。

## 2026-06-04 运行产物忽略规则收口

### 目标
降低企业级交付时误提交浏览器自动化缓存、临时输出和 SQLite 临时文件的风险，同时保留 `reports/` 与 `backend/reports/` 作为可复核证据目录。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 工作区复查 | complete | 确认 `.playwright-cli/`、`output/` 为未跟踪运行产物；`backend/data/werewolf_arena.db` 与 memory JSON 已被 Git 跟踪，因此 `.gitignore` 不会自动隐藏其修改 |
| 2. 忽略规则 | complete | `.gitignore` 新增 `.playwright-cli/`、`output/`、`*.sqlite`、`*.sqlite3`、`*.db-journal`、`*.db-wal`、`*.db-shm` |
| 3. 证据目录校验 | complete | `git check-ignore` 确认新增规则没有忽略 `reports/batch_*_metrics.json` 或 `backend/reports/batch_*_metrics.json` |

### 最新验证
- `git status --short`：`.playwright-cli/` 与 `output/` 不再作为未跟踪目录出现。
- `git check-ignore -v .playwright-cli/... output`：命中 `.gitignore` 新规则。
- `git check-ignore -v backend/reports/batch_20260603_165249_metrics.json reports/batch_20260526_153413_metrics.json || true`：未命中忽略规则，证据报告仍可被 Git 管理。

### 后续风险
- 已跟踪的 `backend/data/werewolf_arena.db` 和 `backend/data/memory/*.json` 仍会显示修改；是否从版本库移除或保留为样例数据，需要单独决策，不能在未确认时自动 untrack。

## 2026-06-04 泄露样本证据链门禁固化

### 目标
把 `private_info_leak_examples` 从实现细节提升为 CI excellence gate 检查项，防止后续改动删除报告样本、测试或前端展示而不被发现。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 门禁复查 | complete | 确认 `quality/excellence_gates.json` 原先只检查 `info_leak_check_passed`，未检查泄露样本字段 |
| 2. 契约门禁 | complete | `llm_reports_contract` 增加 `private_info_leak_examples` token |
| 3. 报告门禁 | complete | `batch_metrics` 增加 `private_info_leak_examples` token，`batch_reporting_tests` 增加对应测试 token |
| 4. 前端门禁 | complete | 新增 `frontend_reports_leak_examples`，检查 `ReportsPage.js` 的 `InfoLeakEvidencePanel` 与样本字段 |

### 最新验证
- `python3 -m json.tool quality/excellence_gates.json >/dev/null`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding，`evaluation_reporting` 为 5/5。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告 `batch_20260603_165249_metrics.json`。
- `cd backend && python3 -m pytest tests/test_batch_reporting.py tests/test_api_contract.py -q`：51 passed。

### 后续风险
- 门禁已覆盖样本字段的存在性，但 acceptance 绿色仍依赖新的真实 LLM 零泄露 artifact。

## 2026-06-04 真实 LLM Batch Dry-Run 预检

### 目标
在正式执行真实 LLM batch 前提供无副作用预检能力，让执行人可以确认 Agent 覆盖、目标局数、并发、模型计划和危险操作提示，而不会调用外部 API 或写入 DB / memory / report。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 计划函数 | complete | 新增 `_build_batch_dry_run_plan`，复用 roster 解析、目标局数计算、balanced selection 和 scheduled count |
| 2. CLI 接入 | complete | `scripts/run_batch_games.py --dry-run` 在创建目录与调用 `run_single_game` 前输出 JSON 并退出 |
| 3. 副作用收口 | complete | `run_single_game` 与 `get_agent_registry` 改为惰性导入，dry-run stdout 保持机器可读 JSON，初始化诊断重定向到 stderr |
| 4. 测试覆盖 | complete | `test_batch_reporting.py` 覆盖函数级计划和 CLI 不创建输出目录 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_batch_reporting.py -q`：8 passed。
- `python3 -m py_compile backend/scripts/run_batch_games.py`：通过。

### 后续风险
- dry-run 只验证计划，不代表 acceptance 通过；当前 acceptance 仍会拒绝旧真实报告 `batch_20260603_165249_metrics.json`，因为其 `private_info_leak_count=3`。
- 真正生成企业级验收 artifact 仍需要人工确认后运行真实 LLM batch；该操作会调用外部 API、产生成本并写入运行产物。

## 2026-06-04 真实 LLM Fail-Fast 预检

### 目标
收紧 `--use-real-llm` 的语义：正式真实 LLM 游戏不得在 API Key 缺失时静默降级为 FakeLLM，避免生成看似真实但实际离线的验收证据。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 风险定位 | complete | 确认 `LLMClient.chat()` 在无 API Key 时仍会返回 mock response；这对默认测试模式可接受，但对 `use_real_llm=True` 不可接受 |
| 2. 硬预检 | complete | 新增 `require_real_llm_configured`，缺少 `LLM_API_KEY` / `OPENAI_API_KEY` / `DEEPSEEK_API_KEY` 时抛出 `LLMAPIError` |
| 3. 入口接入 | complete | `run_single_game` 与 `run_batch_games` 在 `use_real_llm=True` 时均先执行硬预检，再进入游戏循环 |
| 4. Dry-run 增强 | complete | dry-run 输出 `api_key_configured` 与 `ready_for_real_llm`，用于真实 batch 前确认 |
| 5. 测试覆盖 | complete | `test_llm_integration.py` 覆盖预检函数；`test_batch_reporting.py` 覆盖 batch 入口缺 Key fail-fast |

### 最新验证
- `cd backend && python3 -m pytest tests/test_llm_integration.py tests/test_batch_reporting.py -q`：12 passed。
- `python3 -m py_compile backend/src/agents/llm_integration.py backend/scripts/run_single_game.py backend/scripts/run_batch_games.py`：通过。
- `cd backend && python3 scripts/run_batch_games.py --dry-run --use-real-llm --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10`：预检显示 `api_key_configured=true`、`ready_for_real_llm=true`，计划执行 17 局，20 个 Agent 最少覆盖 10 局。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告 `batch_20260603_165249_metrics.json`，原因是 `info_leak_check_passed=false (3 leaks)`。

### 后续风险
- 当前已具备真实 LLM 执行前条件检查，但 acceptance 绿色仍依赖新的真实 LLM 零泄露 batch artifact。
- 真实 LLM batch 会调用外部 API、产生成本并写入运行产物，仍需人工明确确认后执行。

## 2026-06-04 真实 LLM Artifact Runtime 证明

### 目标
把真实 LLM 运行前预检从执行期保护升级为报告证据链：新的 batch artifact 必须记录 `real_llm_runtime`，acceptance 不再只相信 `use_real_llm=true`，还要求报告证明生成时 API Key 可读、预检通过、fail-fast 已启用。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. Artifact 字段 | complete | `run_batch_games.py` 在 `batch_summary` 与 metrics JSON 中写入 `real_llm_runtime`，包含 `api_key_configured`、`ready_for_real_llm`、`model_name`、`base_url`、`fail_fast_enforced` |
| 2. Markdown 证据 | complete | 批量 Markdown 报告顶部显示真实 LLM 预检状态和模型 |
| 3. API 透传 | complete | `/api/reports` 的 report item 透传 `real_llm_runtime` |
| 4. 契约同步 | complete | `shared/api-contract.md` 新增 `real_llm_runtime` 示例和字段语义说明 |
| 5. Acceptance 门禁 | complete | `real_llm_report` 支持 `require_real_llm_runtime_ready`；Demo 与 Memory artifact 均启用 |
| 6. 测试覆盖 | complete | 补充 excellence gate、batch reporting、API contract、LLM integration 相关测试 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_excellence_gates.py tests/test_batch_reporting.py tests/test_api_contract.py tests/test_llm_integration.py -q`：71 passed。
- `python3 -m py_compile backend/scripts/run_batch_games.py backend/src/api/app.py backend/src/agents/llm_integration.py backend/scripts/run_single_game.py scripts/check_excellence.py`：通过。
- `python3 -m json.tool quality/excellence_gates.json >/dev/null`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告 `batch_20260603_165249_metrics.json`；失败原因包括缺少 `real_llm_runtime` 证明和 `info_leak_check_passed=false (3 leaks)`。

### 后续风险
- 旧真实报告不会被补写 runtime 证明；必须通过新的真实 LLM batch 生成 artifact。
- 当前仍未执行真实 LLM batch，因为该操作会调用外部 API、产生成本并写入 DB / memory / report，需要人工明确确认。

## 2026-06-04 Reports Runtime 证明前端展示

### 目标
让 Reports 页面把 `real_llm_runtime` 证据链展示给评审：不仅后端和 acceptance 会校验 runtime 证明，前端基准报告也能直接显示真实 LLM 预检、API Key 可读性和 fail-fast 状态。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 展示结构 | complete | 在 Primary Evidence Report 中新增 `RuntimeAttestationPanel`，展示 Runtime Ready、API Key、Fail-fast、Model / Endpoint |
| 2. 旧报告状态 | complete | 当前旧真实报告缺少 `real_llm_runtime` 时，页面显示 `Runtime 证明缺失`，与 acceptance 拒绝原因一致 |
| 3. 离线报告状态 | complete | 显示离线/FakeLLM 报告时，面板明确提示不参与正式真实 LLM 验收 |
| 4. 测试覆盖 | complete | `ReportsPage.test.js` 覆盖默认真实报告展示 runtime 证明通过 |
| 5. 静态门禁 | complete | `quality/excellence_gates.json` 新增 `frontend_reports_runtime_attestation` |
| 6. Browser QA | complete | Browser 验证 Reports 页面加载、控制台无 error/warn、runtime 面板可见、离线切换交互有效，移动 DOM 确认字段存在 |

### 最新验证
- `cd frontend && CI=true npm test -- --watch=false --runInBand src/components/ReportsPage.test.js`：5 passed。
- `cd frontend && npm run build`：Compiled successfully。
- `python3 -m json.tool quality/excellence_gates.json >/dev/null`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告；原因包括缺少 `real_llm_runtime` 证明和 `info_leak_check_passed=false (3 leaks)`。
- Browser：`http://localhost:3000` Reports 页面显示 `Real LLM Runtime Attestation`，旧报告为 `Runtime 证明缺失`；切换 `显示离线/FakeLLM 报告` 后基准报告切到 Offline，面板显示不参与正式验收。

### 后续风险
- 新 UI 已能展示 runtime 证明，但当前 artifact 仍是旧报告；需要新的真实 LLM batch 才能看到 `Runtime 证明通过` 的正式验收状态。

## 2026-06-04 真实 LLM Batch 执行确认开关

### 目标
把“真实 LLM batch 会调用外部 API、产生成本、写 DB / memory / report”从口头风险提示固化为脚本级确认机制：正式运行必须显式传入确认参数，dry-run 继续无副作用。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. CLI 硬确认 | complete | `run_batch_games.py` 新增 `--confirm-real-llm-cost-and-writes`；`use_real_llm=True` 且缺少该参数时拒绝运行 |
| 2. Dry-run 命令 | complete | dry-run 的 `estimated_command` 自动带上确认开关，并暴露 `execution_confirmation_flag` |
| 3. Runbook 同步 | complete | Reports、Memory、LatestRealLLMEvidence、ExcellenceScorecard、首页、API preflight、契约和主要文档均同步确认开关 |
| 4. 门禁固化 | complete | `quality/excellence_gates.json` 要求真实 LLM UI 命令包含 `--confirm-real-llm-cost-and-writes` |
| 5. 测试覆盖 | complete | `test_batch_reporting.py` 覆盖缺少确认参数拒绝运行，以及带确认后才进入 API Key fail-fast |
| 6. Browser 复核 | complete | 使用临时 8001/3001 验证最新后端 + 前端运行态，Reports 页面可查到确认开关，console 无 error/warn；临时服务已关闭 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_batch_reporting.py tests/test_history_memory_api.py -q`：18 passed。
- `cd frontend && CI=true npm test -- --watch=false --runInBand src/components/ReportsPage.test.js src/components/LatestRealLLMEvidence.test.js src/components/memory/MemoryPage.test.js src/components/ExcellenceScorecard.test.js`：13 passed。
- `cd frontend && npm run build`：Compiled successfully。
- `python3 -m py_compile backend/scripts/run_batch_games.py backend/src/api/app.py`：通过。
- `python3 -m json.tool quality/excellence_gates.json >/dev/null`：通过。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧 artifact。

### 后续风险
- 确认开关只能防止误执行，不能替代用户在当前线程中对外部 API 成本和写入风险的明确确认。
- acceptance 绿色仍依赖新的真实 LLM 零泄露、带 runtime 证明的 batch artifact。

## 2026-06-04 真实 LLM 确认开关回归审计

### 目标
确认新增 `--confirm-real-llm-cost-and-writes` 后，内部 FakeLLM 测试路径、前端 runbook、API preflight、文档和静态门禁没有出现旧命令或误触发真实 LLM 的回归。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 调用点搜索 | complete | 全局搜索 `run_batch_games(` 和 `--use-real-llm`，确认测试里的程序化 batch 调用均为 FakeLLM；真实 LLM 命令均已带确认开关 |
| 2. 文档补齐 | complete | `docs/PROJECT_SUMMARY.md` 的示例命令同步确认开关；`docs/operation-log.md` 保留历史已执行命令，不改写历史记录 |
| 3. 宽回归测试 | complete | 后端 harness / batch / history-memory 测试覆盖 FakeLLM 批量路径，前端 Reports / Memory / Evidence / Scorecard 测试覆盖 runbook 展示 |
| 4. 门禁复核 | complete | CI gate 100/100；acceptance 继续拒绝旧 artifact，符合预期 |

### 最新验证
- `cd backend && python3 -m pytest tests/test_harness.py tests/test_batch_reporting.py tests/test_history_memory_api.py -q`：162 passed。
- `cd frontend && CI=true npm test -- --watch=false --runInBand src/components/ReportsPage.test.js src/components/LatestRealLLMEvidence.test.js src/components/memory/MemoryPage.test.js src/components/ExcellenceScorecard.test.js`：13 passed。
- `python3 scripts/check_excellence.py --mode ci`：100/100 outstanding。
- `python3 scripts/check_excellence.py --mode acceptance`：95/100 outstanding，仍正确拒绝旧真实报告。
- `rg --pcre2 "run_batch_games\\.py --use-real-llm(?! --confirm-real-llm-cost-and-writes)" ...`：仅命中 `docs/operation-log.md` 的历史记录。

### 后续风险
- 当前已最大限度降低误执行真实 LLM batch 的风险；真正完成目标仍需要人工确认后生成新的真实 LLM artifact。

## 2026-06-04 答辩收尾与验收口径对齐

### 目标
把答辩口径从“页面看起来没问题”收紧为“工程门禁、前端展示、契约文档、只读 smoke 与 acceptance 结果一致”，并提前暴露唯一剩余阻塞：真实 artifact 仍需重跑。

### 阶段
| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 验收口径对齐 | complete | `/api/reports` 输出 `excellence_status`，Live / Reports 统一显示 CI 与 Acceptance，不再前端自算 100 分 |
| 2. 前端测试修复 | complete | 修复 `ExcellenceScorecard` / `ReportsPage` 断言过期，清掉 `MemoryPage` 的 `AggregateError` 与 `act(...)` 噪声 |
| 3. 浏览器运行态排查 | complete | 发现并修复 `MemoryPage` 在 React 18 StrictMode 下因 `unmountedRef` 永久置真导致的真实浏览器空数据问题 |
| 4. 契约与答辩文档 | complete | 更新 `shared/api-contract.md`，新增 `docs/defense-runbook.md`，重写 `docs/DEMO_GUIDE.md` 与 `docs/project-presentation-plan.md` |
| 5. 全量验证 | complete | 后端测试、前端测试、前端构建、CI 门禁、acceptance 门禁、四页只读 UI smoke 均完成 |

### 最新验证
- `cd backend && python3 -m pytest tests/ -v`：`365 passed, 1 skipped`
- `cd frontend && npm test -- --watchAll=false`：`22 suites / 59 tests passed`
- `cd frontend && npm run build`：`Compiled successfully`
- `python3 scripts/check_excellence.py --mode ci`：`100/100 outstanding`
- `python3 scripts/check_excellence.py --mode acceptance`：`95/100 outstanding`，失败 2 项
- Browser / in-app Browser：`Live / Memory / History / Reports` 四页桌面只读 smoke 通过，无业务 `error/warn`

### 后续风险
- 当前真实主报告 `batch_20260603_165249` 仍缺 `real_llm_runtime.*` 且 `private_info_leak_count=3`，因此 acceptance 不能宣称已完成。
- 若要让答辩基准 artifact 真正过门禁，仍需在人工确认外部 API 成本和本地写入后重跑真实 LLM batch。
