# AI狼人杀多智能体系统 - 进度追踪

## 1. 会话记录

### 2026-05-20
- **开始时间**：09:00
- **结束时间**：完成
- **当前阶段**：系统联调完成
- **状态**：✅ 项目开发完成，所有功能已实现并通过测试

### 2026-06-04
- **开始时间**：答辩收尾阶段
- **结束时间**：完成当前收口
- **当前阶段**：验收口径对齐 + 只读答辩准备
- **状态**：✅ 工程、前端展示、契约与文档已收口；唯一剩余事项为人工确认后重跑真实 LLM artifact

### 今日完成
1. ✅ `/api/reports` 契约补充 `excellence_status`、`generated_at_raw`
2. ✅ `ExcellenceScorecard` / `ReportsPage` 统一展示 CI 与 Acceptance 状态
3. ✅ 修复 `MemoryPage` 测试噪声与 React 18 StrictMode 运行态空数据 bug
4. ✅ 重写答辩文档：`docs/defense-runbook.md`、`docs/DEMO_GUIDE.md`、`docs/project-presentation-plan.md`
5. ✅ 完成全量验证与浏览器四页只读 smoke

### 今日验证
- 后端：`365 passed, 1 skipped`
- 前端：`59 passed`
- 构建：`Compiled successfully`
- CI 门禁：`100/100`
- Acceptance：`95/100`，明确失败 2 项

### 已完成工作
1. ✅ 阅读项目要求文档
2. ✅ 创建项目规划 (task_plan.md)
3. ✅ 创建研究发现文档 (findings.md)
4. ✅ 创建进度追踪文档 (progress.md)
5. ✅ 搭建项目目录结构
6. ✅ 实现核心数据模型（角色系统、玩家系统）
7. ✅ 实现游戏引擎（回合管理、胜负裁决）
8. ✅ 实现6种角色Agent（狼人、预言家、女巫、猎人、守卫、平民）
9. ✅ 实现消息总线与信息隔离机制
10. ✅ 实现结构化日志系统
11. ✅ 实现自进化模块（分析器、优化器、经验存储）
12. ✅ 实现RESTful API接口
13. ✅ 完成游戏流程测试
14. ✅ 启动API服务（http://localhost:8000）
15. ✅ 完善测试覆盖（46个单元测试用例，全部通过）
16. ✅ WebSocket实时通信（支持游戏状态实时推送）
17. ✅ 前端观战UI（React项目，支持实时观战和自动游戏模式）
18. ✅ Leaderboard排行榜（支持全局和角色排行榜）
19. ✅ Docker部署配置（完成容器化部署）
20. ✅ 技术文档完善（SYSTEM_DESIGN.md、API_DOC.md）
21. ✅ 系统联调测试（验证完整游戏流程）

---

## 2. 开发日志

### 第1天 - 规划阶段
- 分析需求文档，理解核心目标
- 设计项目架构和模块划分
- 制定3周开发计划
- 研究狼人杀规则和多Agent系统设计

### 第2天 - 核心模块实现
- 实现角色系统（Role、Player、RoleManager）
- 实现游戏引擎（GameEngine）
- 实现回合阶段管理（PhaseManager）

### 第3天 - Agent实现
- 实现基础Agent类
- 实现狼人Agent（杀人策略）
- 实现预言家Agent（查验策略）
- 实现女巫Agent（用药策略）
- 实现猎人Agent（开枪策略）
- 实现守卫Agent（守护策略）
- 实现平民Agent（投票策略）

### 第4天 - 通信与日志
- 实现消息总线（MessageBus）
- 实现信息隔离控制（InformationControl）
- 实现游戏日志系统（GameLogger）

### 第5天 - 自进化模块
- 实现游戏分析器（Analyzer）
- 实现策略优化器（Optimizer）
- 实现经验存储（ExperienceStore）

### 第6天 - API与测试
- 实现RESTful API接口
- 编写游戏流程测试
- 修复JSON序列化问题
- 启动API服务

### 第7天 - WebSocket与前端
- 实现WebSocket实时通信
- 创建React前端项目
- 实现实时观战界面

### 第8天 - 排行榜与部署
- 实现Leaderboard排行榜系统
- 创建Docker部署配置
- 编写技术文档

### 第9天 - 系统联调与测试
- 验证完整游戏流程
- 修复猎人开枪逻辑错误
- 完成所有单元测试（46个用例全部通过）

---

## 3. 测试记录

### 测试用例清单
| 测试项 | 状态 | 备注 |
|--------|------|------|
| 环境配置测试 | ✅ passed | - |
| 角色分配测试 | ✅ passed | test_role_manager.py |
| 游戏流程测试 | ✅ passed | test_game_flow.py |
| Agent通信测试 | ✅ passed | test_message_bus.py |
| 胜负裁决测试 | ✅ passed | test_game_engine.py |
| API接口测试 | ✅ passed | 手动测试验证 |
| 阶段管理测试 | ✅ passed | test_phase_manager.py |
| 总测试用例数 | 46 | 全部通过 |

---

## 4. 问题记录

| 问题 | 描述 | 状态 | 处理方案 |
|------|------|------|----------|
| Q1 | 猎人开枪逻辑错误 | ✅ fixed | 移除alive检查，允许猎人被淘汰后开枪 |
| Q2 | python命令未找到 | ✅ fixed | 使用python3替代python |
| Q3 | WebSocket连接管理 | ✅ resolved | 实现broadcast_game_state函数 |
| Q4 | 预言家白天发言过早完整爆出查验链 | 🔄 investigating | 检查 SeerPolicy / ReasoningPipeline，改为按局势选择是否起跳，只报必要查验 |
| Q5 | 观战端缺少夜晚行动可复盘信息 | 🔄 investigating | 补充 debug/god 视角夜晚行动摘要，公开视角仅展示平安夜/死亡结果 |
| Q6 | 第二天仍围绕第一天旧话题打圈 | 🔄 investigating | 限制当天上下文权重，引入今日议题推进/话题刷新规则 |
| Q7 | 需要真实 LLM API 前端复盘，不使用 mock | ⏳ pending confirmation | 真实 API 调用涉及网络和费用，待本地配置确认后执行 |

---

## 5. 代码审查记录

| 文件 | 审查人 | 状态 | 问题 |
|------|--------|------|------|
| game_engine.py | 自动 | ✅ passed | 猎人开枪逻辑已修复 |
| app.py | 自动 | ✅ passed | WebSocket实现完整 |
| evolution_manager.py | 自动 | ✅ passed | 自进化循环实现完整 |

---

## 6. 会议纪要

### 2026-05-20 项目启动会
- 确认项目目标和范围
- 确定技术栈和架构
- 制定开发计划和里程碑
- 分配任务和责任

---

## 7. 资源链接

| 资源 | URL/路径 |
|------|----------|
| 需求文档 | /Users/canghai/workspace/study/bytesdance-werewolf/要求.md |
| 项目规划 | /Users/canghai/workspace/study/bytesdance-werewolf/task_plan.md |
| 研究发现 | /Users/canghai/workspace/study/bytesdance-werewolf/findings.md |
| 系统设计文档 | /Users/canghai/workspace/study/bytesdance-werewolf/docs/SYSTEM_DESIGN.md |
| API文档 | /Users/canghai/workspace/study/bytesdance-werewolf/docs/API_DOC.md |

---

## 8. 项目完成总结

### 已实现功能
1. **核心游戏引擎**：完整的回合管理、胜负裁决、角色技能处理
2. **多Agent系统**：6种角色Agent，各有独立策略和决策逻辑
3. **信息隔离机制**：严格的消息过滤，确保信息不对称博弈
4. **结构化日志**：完整的游戏日志记录和导出功能
5. **RESTful API**：完整的游戏管理和操作接口
6. **WebSocket通信**：实时游戏状态推送
7. **前端观战UI**：React实现的实时观战界面
8. **自进化模块**："对局→分析→优化→再对局"循环
9. **Leaderboard排行榜**：全局和角色排行榜系统
10. **Docker部署**：完整的容器化配置

---

## 9. 2026-05-25 持续开发 Loop 记录

### Loop 1：PublicGameState 地基
- 新增 `GET /api/games/{game_id}/public-state`，返回普通观众专用公开状态。
- 公开状态包含 12 名玩家、AI 人格资料、投票状态、公开事件、暂停和倍速字段。
- public WebSocket `initial_state/state_update` 改为推送 PublicGameState。
- 前端 public 模式改优先消费 `/public-state`，player/debug 视角继续使用旧视角接口。
- 更新 `shared/api-contract.md` 和契约测试。
- 验证：`backend/tests/test_api_contract.py` 22 passed；`frontend npm run build` 通过。

### Loop 2：P0 全量测试修复
- 修复 `InformationFilter.build_visible_state` 旧语义，public/player 视角不再返回 top-level `players`。
- 原始 PlayerAgent 和 Harness 解析非法 JSON 时不再用另一个全局 LLM 重试导致 fallback 被洗白。
- Harness system prompt 明确标注对手风格记忆是“非本局身份信息”，不能作为身份判断依据。
- 验证：失败集合 5 passed；全量后端 `264 passed, 1 skipped`；前端构建通过。

### Loop 3：12 人局控制能力
- 新增后端 `pause/resume/speed/restart` 控制接口，均返回 PublicGameState。
- `speed` 限定为 `1 / 2 / 4 / 8`。
- 前端控制面板接入暂停/继续、倍速和重新开局。
- 更新 API 契约和控制接口测试。
- 验证：`backend/tests/test_api_contract.py` 25 passed；前端构建通过。

### Loop 4：Agent 人格化展示
- 玩家卡片展示后端下发的 `display_name/title/personality/speech_style/status_tags`。
- 玩家详情展示昵称、称号、人格、发言风格、简介。
- 身份详情改用 `role_revealed/public_role`，保持普通观战态隐藏活人身份。
- 验证：前端构建通过。

### Loop 5：游戏桌 UI
- 新增 `GameTable` 和 `PlayerSeat`，把主观战区域改为 12 人围桌布局。
- 桌面端使用环形座位和中央阶段焦点；移动端自动退化为两列座位网格。
- 主布局从三栏调试台改为“游戏桌 + 发言/事件 + 右侧控制”。
- 玩家席位继续使用 `role_revealed/public_role`，普通公众视角只显示“身份隐藏”。
- 验证：前端构建通过；契约测试 25 passed；Chrome headless 截图检查桌面/手机均渲染 12 个席位且无座位重叠。

### Loop 6：观众预测系统
- 新增 `PredictionPanel`，右侧标签增加“预测”。
- 支持本地猜 4 名狼人、猜胜方、猜今晚死亡玩家。
- 预测按 `game_id` 存入 `localStorage`，刷新后可恢复，不依赖后端和 debug 数据。
- 游戏结束或身份/死亡公开后，基于 `PublicGameState` 的公开字段计算命中情况。
- 验证：前端构建通过；Chrome headless 截图检查预测面板可见，狼人/胜方/死亡预测控件均渲染。

### Loop 7：局后战报
- 后端新增 `GET /api/games/{game_id}/summary`，启发式生成局后战报，不依赖 LLM。
- `PublicGameState.summary` 在游戏结束后自动附带战报，供普通观众直接查看。
- 前端新增 `GameSummaryPanel` 和“战报”标签，可查看胜方、MVP、背锅侠、最佳发言、神之一票、关键转折点，并复制复盘文本。
- 验证：`backend/tests/test_api_contract.py` 27 passed；`backend/tests/` 269 passed, 1 skipped；前端构建通过。

### Loop 8：Mock 与战报入口收紧
- 首页“加载示例数据”仅在 `REACT_APP_USE_MOCK=true` 时显示，避免默认可进入 Mock。
- `AGENTS.md` 和 `CLAUDE.md` 中的 Mock 环境变量统一为 CRA 实际使用的 `REACT_APP_USE_MOCK=true`。

### 2026-06-03：企业级真实 LLM 标准证据链
- 后端新增 `GameRepository.update_game_config`，单局/批量脚本把真实 LLM 运行配置写入 SQLite。
- `run_batch_games.py` 的 preset_20 阵容改为 balanced 轮转；`num_games=17` 时每个 Agent 至少覆盖 10 局。
- Reports 标准 Demo 判定新增 `success_count>=3` 和 `failure_count=0`；acceptance 门禁同步收紧。
- History 支持 `status=completed` 映射内部 `finished`，前端默认查询真实 LLM 完成局。
- Memory 默认只展示当前启用 registry 的 20 个 Agent，并补齐无记忆 Agent 的 0 值状态；旧数据/测试数据只在显式开关显示。
- 验证：后端 `328 passed, 1 skipped`；前端 `7 suites / 12 tests passed`；前端 build 成功；CI 卓越门禁 `100/100 outstanding`。
- 验收门禁：当前 `97/100 outstanding` 但失败于 `real_llm_demo_artifact`，原因是尚未运行新的 `max_days=10`、3 局成功完成的真实 LLM Demo batch。
- 右侧“战报”标签仅在 `game_over` 或 `summary` 已存在时显示，避免对局中途开放未完成战报入口。
- 验证：前端构建通过。

### 2026-06-03：企业级交互与 memory 覆盖命令完善
- `run_batch_games.py` 新增 `--target-agent-games`，当目标为每个 Agent 10 局时自动把 preset_20 / 12 人局的 `num_games` 提升到 17，并在 batch summary / metrics / markdown report 中写入 `target_agent_games`、`min_scheduled_agent_games`、`agent_memory_target_met_by_schedule`。
- `/api/reports` 透出上述 memory 覆盖字段；`shared/api-contract.md` 和 `docs/excellence-gates.md` 同步补充固定真实 LLM memory 覆盖命令。
- Reports 页新增 Agent 记忆覆盖展示；运行态 Header、ControlPanel、RightSideTabs、GameTable、PhaseProgress、SpeechFeed、GameEventTimeline 主链路收敛为企业控制台样式，减少演示化图标和渐变干扰。
- 验证：`python3 -m py_compile backend/scripts/run_batch_games.py` 通过；`cd backend && python3 -m pytest tests/test_batch_reporting.py -q` 4 passed；`cd backend && python3 -m pytest tests/ -q` 328 passed, 1 skipped；`cd frontend && npm test -- --watchAll=false` 7 suites / 12 tests passed；`cd frontend && npm run build` 成功；`python3 scripts/check_excellence.py --mode ci` 100/100 outstanding。
- 验收门禁：`python3 scripts/check_excellence.py --mode acceptance` 仍为 97/100 outstanding，唯一失败为缺少人工确认后运行的 `max_days=10`、`game_count>=3`、`success_count>=3` 真实 LLM 标准报告，符合安全边界预期。
- 浏览器验证截图：`output/playwright/enterprise-live-final.png`、`output/playwright/enterprise-reports-polished.png`、`output/playwright/enterprise-live-game-final-verified.png`。

### 2026-06-03：真实 LLM 10 局 memory 覆盖验收
- 用户确认真实 LLM 调用费用与本地持久化写入风险后，执行标准覆盖命令：`cd backend && python3 scripts/run_batch_games.py --use-real-llm --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10`。
- 批量结果：17/17 成功，0 失败；模型为 `deepseek-v4-flash`；狼人胜率 100.00%，好人胜率 0.00%，平均 3.71 天，平均 111.12 actions/game。
- 费用与调用：`llm_call_count=1890`，`total_tokens=3897251`（prompt 2630508 / completion 1266743），估算费用 `¥1.549198`，平均 LLM 延迟 `8134.88ms`。
- Memory 覆盖：`agent_memory_target_met_by_schedule=true`，20 个 preset agent 全部达到 10-11 局真实 LLM 入场覆盖；产生 `lessons_created=1889`，`memory_usage_count=11658`。
- 行为质量：`fallback_count=15`，`invalid_action_count=15`，`fallback_rate=0.79%`；真实 LLM 发言明显具备查杀、金水、起跳、归票、票型复盘、狼队互踩与伪装、守卫保护预言家、女巫毒杀等可复盘行为。
- 风险记录：`info_leak_check_passed=false`，`private_info_leak_count=3`；仍需后续治理 private/debug 信息隔离与审计面板追踪。另观察到 JSON 尾部中文引号/不完整触发 fallback、死亡玩家被误当作当日焦点、长局围绕弃票/票型重复拉扯等问题。
- 产物：`backend/reports/batch_20260603_165249_metrics.json`、`backend/reports/batch_20260603_165249_report.md`、`backend/reports/batch_20260603_165249_leaderboard.json`、`backend/logs/batch_20260603_165247_cross_game_review.json`、`backend/batch_summary.json`。
- 修复：`/api/memory/real-llm-preflight` 在 assignment 表为空时回退读取 `games.config_json.agent_ids` 统计真实 LLM 覆盖，避免真实 batch 已完成但 API 显示 0 覆盖。
- 回归测试：新增 `test_real_llm_memory_coverage_falls_back_to_game_config_agent_ids`；验证命令 `cd backend && python3 -m pytest tests/test_history_memory_api.py::test_real_llm_memory_preflight_reports_ten_game_target_without_running_llm tests/test_history_memory_api.py::test_real_llm_memory_coverage_falls_back_to_game_config_agent_ids -v`，结果 2 passed。

### 2026-06-03：Agent 阵容控制台增强
- `AgentSelector` 从单列候选卡片升级为阵容控制台：顶部展示 12 个 seat 的 Agent 绑定摘要，候选池支持搜索与策略标签筛选，右侧展示 Human 席位、策略覆盖和开局约束。
- 候选 Agent 头像从 emoji 改为稳定编号 `A001` 等，减少演示感；选中态显示绑定座位 `P1..P12`，未选候选在阵容满员时禁用，避免误操作。
- `MemoryPage` 增加客户端侧 Agent Registry 过滤，默认只展示当前启用 preset Agent；同时新增真实 LLM memory 覆盖命令卡，明确 `--target-agent-games 10` 不会自动执行。
- 浏览器验证：Playwright 打开 `http://localhost:3000/`，控制台 0 error；搜索“压迫”后候选从 20 个缩小为 2 个。
- 验证：`cd frontend && npm test -- --watchAll=false` 7 suites / 12 tests passed；`cd frontend && npm run build` 成功；`python3 scripts/check_excellence.py --mode ci` 100/100 outstanding。
- 截图：`output/playwright/enterprise-roster-console.png`、`output/playwright/enterprise-roster-search.png`、`output/playwright/enterprise-memory-command-filtered.png`。

### 2026-06-03：真实 LLM memory 覆盖 acceptance 门禁收口
- `scripts/check_excellence.py` 的 `real_llm_report` 检查已支持 memory 覆盖字段：`target_agent_games`、`min_scheduled_agent_games`、`agent_memory_target_met_by_schedule`。
- `quality/excellence_gates.json` 新增 acceptance-only `real_llm_memory_artifact`：要求真实 LLM、`game_count>=17`、`success_count>=17`、`max_days=10`、`max_workers=1`、每 Agent 计划覆盖至少 10 局、token 和平均延迟有效。
- `backend/tests/test_excellence_gates.py` 增加 memory 覆盖报告通过用例和“3 局 Demo 不得冒充每 Agent 10 局 memory 覆盖”的拒绝用例。
- 只读 API 预检确认当前模型为 `deepseek-v4-flash`，计划需要 17 局，`max_days=10`、`max_workers=1`、`target_agent_games=10`，并标记 `external_api_call_required=true`、`safety_confirmation_required=true`、`no_auto_execute=true`。
- Playwright 页面复查：Live 显示 Real LLM 和 3 局/10 天标准 Demo；History 默认只显示真实 LLM 完成局；Reports 默认显示真实 LLM readiness 和 `max_days=10` 标准命令；Memory 显示 20 个 preset Agent、17 局预估、10/10 计划覆盖和剩余 200 个 Agent-局。
- 验证：`cd backend && python3 -m pytest tests/test_excellence_gates.py -q` 7 passed；`python3 scripts/check_excellence.py --mode ci` 100/100 outstanding；`cd backend && python3 -m pytest tests/ -q` 333 passed, 1 skipped；`cd frontend && npm test -- --watchAll=false --runInBand` 9 suites / 16 tests passed；`cd frontend && npm run build` 成功。
- 验收门禁：`python3 scripts/check_excellence.py --mode acceptance` 得分 95/100 但退出码为 1，失败项为 `real_llm_demo_artifact` 和 `real_llm_memory_artifact`；这是因为尚未人工确认并运行真实 LLM 标准 Demo / memory 覆盖 batch。
- 截图：`output/playwright/enterprise-live-real-llm-max-days-10.png`、`output/playwright/enterprise-history-real-llm-empty.png`、`output/playwright/enterprise-reports-real-llm-readiness-max-days-10.png`、`output/playwright/enterprise-memory-real-llm-preflight-17games.png`。

### 2026-06-03：Live 首屏 8 维卓越看板
- 新增 `frontend/src/components/ExcellenceScorecard.js`，把 LLM 状态、真实标准报告、History 真实局和 Memory preflight 汇总为 8 维企业级成熟度。
- Live 空态接入该看板，当前真实 LLM 已配置但尚未运行 `max_days=10` 标准 Demo / 17 局 memory 覆盖时，稳定显示 75 分、6/8 达标。
- 语义修正：`交付可预测` 可因 17 局计划、`max_days=10`、`max_workers=1` 达标；`持续演进` 必须等 20 个 preset Agent 真实 memory 覆盖均达标后才显示达标，当前 0/20 Agent 为待验收。
- `quality/excellence_gates.json` 新增 `frontend_excellence_scorecard`，确保 CI 持续检查该前端看板存在且包含 8 维看板和 `--target-agent-games 10` 命令。
- 新增 `frontend/src/components/ExcellenceScorecard.test.js` 覆盖 8 维状态、17 局 memory 计划和待真实 memory 覆盖文案。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 10 suites / 17 tests passed；`cd frontend && npm run build` 成功；`cd backend && python3 -m pytest tests/test_excellence_gates.py -q` 7 passed；`python3 scripts/check_excellence.py --mode ci` 100/100 outstanding。
- 浏览器验证：Playwright 刷新 `http://localhost:3000/` 后看板显示 Real LLM `deepseek-v4-flash`、标准报告 0、Memory 目标 10 局/Agent、6/8 达标；控制台 0 warning / 0 error。截图：`output/playwright/enterprise-excellence-scorecard-6of8.png`。

### 2026-06-03：Memory 20 Agent 覆盖矩阵
- 新增 `frontend/src/components/memory/MemoryCoverageMatrix.js`，按 preflight `agent_statuses` 展示 preset_20 每个 Agent 的当前真实 LLM 覆盖、计划入场局数和剩余缺口。
- `MemoryPage` 在 preflight 卡片后接入矩阵，当前稳定态显示 0/20 达标、当前最小真实覆盖 0/10、计划最小入场 10/10，并逐格展示 A001-A020 的 10/11 局计划。
- 新增 `frontend/src/components/memory/MemoryCoverageMatrix.test.js`，并扩展 `MemoryPage.test.js` 确认页面级矩阵渲染。
- `quality/excellence_gates.json` 新增 `memory_coverage_matrix` 检查，防止后续丢失每 Agent 10 局目标的前端证据。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 11 suites / 18 tests passed；`cd frontend && npm run build` 成功；`cd backend && python3 -m pytest tests/test_excellence_gates.py -q` 7 passed；`python3 scripts/check_excellence.py --mode ci` 100/100 outstanding。
- 浏览器验证：Playwright Memory 页无 warning / error，截图：`output/playwright/enterprise-memory-coverage-matrix.png`。

### 2026-06-03：真实 LLM memory 安全复制入口
- `MemoryPage` 的 preflight 命令区升级为 runbook command 卡片，新增“复制命令”按钮、成功提示和剪贴板不可用失败提示。
- 复制行为只调用浏览器剪贴板，不触发后端执行、不调用真实 LLM；页面继续显示“安全状态：不自动执行，真实 LLM API 调用前必须再次确认”。
- `MemoryPage.test.js` 新增两条测试：复制成功时写入固定 `--target-agent-games 10 --max-days 10` 命令；剪贴板不可用时展示手动复制提示。
- `quality/excellence_gates.json` 的 `memory_ui_filter` 检查新增安全复制 token。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand --runTestsByPath src/components/memory/MemoryPage.test.js`：4 passed。

### Loop 9：发言系统与夜晚复盘修正
- 修复女巫 Harness 毒人路径中的 `ocus` 未定义变量，避免真实局进入毒药分支时崩溃。
- 前端发言流的开场/归票摘要改为读取当天真实 `day_opening` / `vote_rally` 事件，不再从发言日志截取旧内容冒充摘要。
- `PublicGameState` 契约补充 `current_speech_day`，明确主屏只聚焦当前发言日。
- 契约补充 `night_end`、`day_opening`、`vote_rally`、`wolf_discussion_message` 以及 debug/god 专用 `night_actions` 字段说明。
- WebSocket `night_end` 对 public 视角裁剪 `night_actions`，debug/god 视角保留夜晚行动复盘，满足信息隔离。
- 新增契约测试覆盖 public 夜晚结算负载不得包含私密夜晚行动。
- 验证：`cd backend && python3 -m pytest tests/test_api_contract.py tests/test_harness.py tests/test_phase_manager.py -q` 通过，`169 passed, 5 warnings`；`cd frontend && npm run build` 通过。
- 真实 LLM 短局验证待外部 API 数据传输授权：当前尝试访问 DeepSeek 被安全审查拦截，原因是会向第三方发送本地提示词和对局状态。

### 2026-06-03 10:01 CST：Reports 证据页浏览器收尾验证
- 使用真实浏览器打开 `http://localhost:3000/`，确认首页企业级控制台、8 维卓越看板、Agent Roster 和 Reports 入口正常渲染。
- Reports 页完成最终核验：默认真实 LLM 标准 Demo 视图显示 `Evaluation Command Center`、`Evidence Readiness`、`Evidence Gap` 和人工执行 runbook command；页面明确不自动触发真实 LLM API。
- 修复一处证据状态误导：勾选“显示离线/FakeLLM 报告”后，非标准 Offline/历史报告不再显示“标准 Demo 证据已就绪”，改为“正在查看离线/历史报告 / 不计入标准 Demo 验收”。
- 新增 `ReportsPage.test.js` 边界测试，覆盖离线报告可查看但不得计入标准 Demo 证据。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand ReportsPage.test.js` 3 passed；`cd frontend && npm test -- --watchAll=false --runInBand` 11 suites / 21 tests passed；`cd frontend && npm run build` compiled successfully，gzip JS `92.81 kB`、CSS `10.5 kB`。
- 浏览器 console：最新日志仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-reports-command-center-final.png`、`output/playwright/enterprise-reports-offline-history-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 均属于需要人工确认的危险/外部影响操作，本轮未自动执行。

### 2026-06-03 10:12 CST：Mission Navigation 产品壳增强
- 新增 `MissionNavigation` 顶部产品导航，把 `Live Game`、`History`、`Agent Memory`、`Reports / Evaluation` 升级为带中文业务上下文、状态标签和当前页 `aria-current` 的 Mission Navigation。
- `App.js` 使用该组件替换原简易按钮组；不改变 API、对局状态、Mock 开关或真实 LLM 安全边界。
- 新增 `MissionNavigation.test.js`，覆盖四个入口渲染、当前页状态和点击切换 tab。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand MissionNavigation.test.js` 2 passed；`cd frontend && npm test -- --watchAll=false --runInBand` 12 suites / 23 tests passed；`cd frontend && npm run build` compiled successfully，gzip JS `93.23 kB`、CSS `10.63 kB`。
- 注意：全量前端测试仍有既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 浏览器验证：Playwright 打开 `http://localhost:3000/`，桌面和 390px 移动 viewport 均正常显示 Mission Navigation；最新 console 仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-mission-navigation-final.png`、`output/playwright/enterprise-mission-navigation-mobile-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 10:23 CST：Live Operation Banner 运行态增强
- `AutoPlayStatus` / `RunStatusBanner` 升级为企业级 Live Operation Banner：使用状态码、运行点、人工复核提示和统一 glass 样式，移除 demo 感较强的 emoji/大旋转图标。
- 保持原 props 与 `App.js` 接入不变，不改变自动运行、手动执行、暂停、真实 LLM 调用或 Mock 安全逻辑。
- 新增 `AutoPlayStatus.test.js`，覆盖自动运行、未运行不渲染、手动真实 LLM 进度和失败态人工复核。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand AutoPlayStatus.test.js` 4 passed；`cd frontend && npm test -- --watchAll=false --runInBand` 13 suites / 27 tests passed；`cd frontend && npm run build` compiled successfully，gzip JS `93 kB`、CSS `10.71 kB`。
- 注意：全量前端测试仍有既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Live 页面显示 MOCK 模式警示，不会静默冒充真实后端状态；点击自动运行不会在无 `currentGame` 的 Mock 示例局中触发后端调用，符合安全边界。最新 console 仅 React DevTools info。
- 截图：`output/playwright/enterprise-live-operation-shell-mock-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 10:32 CST：Prediction Desk 预测档案增强
- `PredictionPanel` 从普通“猜测面板”升级为 Prediction Desk：新增 `Prediction Lock` 完整度条、本地 `game_id` 归档状态、已锁定狼人位摘要和夜晚风险席位摘要。
- 保持原 localStorage 数据结构不变，仍按 `werewolf.prediction.{game_id}` 本地保存，不改 API、不向后端写入。
- 文案从“猜”收敛为“锁定/研判”，更贴近企业级评测产品语境。
- 新增 `PredictionPanel.test.js`，覆盖完整度、本地归档状态、交互后摘要更新和 localStorage 持久化。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand PredictionPanel.test.js` 2 passed；`cd frontend && npm test -- --watchAll=false --runInBand` 14 suites / 29 tests passed；`cd frontend && npm run build` compiled successfully，gzip JS `93.61 kB`、CSS `10.73 kB`。
- 注意：全量前端测试仍有既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Mock 警示可见；切到右侧“预测”工作区后，Prediction Lock、Local Archive、Locked Wolf Seats、Night Risk Seat 均正常渲染，交互选择 P1/好人阵营/P5 后摘要更新。最新 console 仅 React DevTools info。
- 截图：`output/playwright/enterprise-prediction-lock-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 10:37 CST：Vote War Room 票型压力增强
- `VoteStatsPanel` 新增 `Turnout`、`Pressure`、`Abstain Risk` 三个战情指标，用于展示投票完成率、领先差距和弃票风险。
- 保持弃票不计入玩家得票的规则不变；当后端未显式传 `abstain_count` 时，前端可从 `votes` 中派生弃票风险用于展示。
- `VoteStatsPanel.test.js` 扩展覆盖投票完成率、一票差/并列高压、弃票风险和“弃票不计入任何玩家得票”规则。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand VoteStatsPanel.test.js` 2 passed；`cd frontend && npm test -- --watchAll=false --runInBand` 14 suites / 30 tests passed；`cd frontend && npm run build` compiled successfully，gzip JS `93.98 kB`、CSS `10.73 kB`。
- 注意：全量前端测试仍有既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Mock 警示可见；切到右侧“投票”工作区后，Turnout `45%`、Pressure `一票差`、Abstain Risk `1 张弃票`、Current Heat 和票数统计均正常展示。最新 console 仅 React DevTools info。
- 截图：`output/playwright/enterprise-vote-war-room-pressure-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 技术栈
- 后端：Python 3.12 + FastAPI + Uvicorn
- 前端：React 18 + JavaScript
- 通信：WebSocket + RESTful API
- 部署：Docker + Docker Compose

### 运行方式
```bash
# 启动后端服务
cd backend && python3 -m uvicorn src.api.app:app --host 0.0.0.0 --port 8000

# 启动前端服务
cd frontend && npm start

# 或使用Docker Compose
docker-compose up -d
```

## 2026-05-26 比赛交付级改造
- 创建新的交付改造计划，目标为 SQLite 持久化、History/Memory API、前端入口、报告与文档闭环。
- 已确认仓库已有后端 harness、memory、logger、API、测试与前端 CRA 结构，需要基于现有结构接入而非重写。
- 阶段 2 进展：新增 `backend/src/db/database.py`、`models.py`、`repositories.py`、`init_db.py`，使用 SQLAlchemy + SQLite，默认 `sqlite:///data/werewolf_arena.db`。
- 验证：在 `backend` 下运行 `python3 -m src.db.init_db` 成功创建表。
- 阶段 3 进展：`GameLogger._log` 已同步写入 `game_events`，并在 `game_start/game_end/phase_change` 更新 `games`。
- 阶段 3 进展：新增 History API `/api/history/games`、`/api/history/games/{game_id}`、`/events`、`/decisions`，新增 Memory API 基础查询入口。
- 验证：用 `GameLogger` 写入 `codex_test_db`，数据库返回 `finished`，事件包含 `game_created/speech/vote/game_over`。
- 阶段 4 进展：`PersistentMemoryStore` 增加 DB 优先读写与 JSON 兼容导入；新增 `backend/scripts/import_memory_json_to_db.py`。
- 阶段 4 进展：`MemoryRetriever` 记录 `retrieved/injected_to_prompt` usage，`AgentHarness` 将长期记忆和 RolePolicy 建议注入 prompt，并记录 `agent_decision/action_repair/action_fallback`。
- 验证：写入 `agent_codex` self_lesson 后可从 `agent_memories` 查询到 `self_lesson`。
- 阶段 5/6/7：前端新增 History / Agent Memory / Reports tab；批量评测生成 `reports/batch_{timestamp}_metrics.json` 与 `reports/batch_{timestamp}_report.md`；更新 README、DELIVERY_REPORT、database_design、API contract。
- 验证结果：`cd backend && python -m src.db.init_db` 通过；`cd backend && python scripts/run_single_game.py --use-fake-llm --max-days 1` 通过；`cd backend && python scripts/run_batch_games.py --num-games 1 --max-workers 1 --max-days 1` 通过；`cd backend && python -m pytest -q` 280 passed, 1 skipped；`cd frontend && npm test -- --watchAll=false --runTestsByPath ...` 2 passed；`cd frontend && npm run build` 通过。

## 2026-06-02 卓越项目持续检验
- 开始建立企业级“卓越项目”评分体系，目标是 Codex/CI/人工验收都能执行同一套门禁。
- 已完成盘点：现有后端测试、前端测试、批量报告、真实 LLM API 状态、Reports/History/Memory 页面均可作为评分输入。
- 用户确认后执行真实 LLM smoke：DeepSeek `deepseek-v4-flash` 已成功返回夜晚行动与白天发言，累计 token 至少 12176；随后因任务切回指标体系主动中止，避免继续消耗额度。
- 新增 `quality/excellence_gates.json`，定义 7 个维度、100 分权重、CI 90 分门槛、验收 95 分门槛。
- 新增 `scripts/check_excellence.py`，支持 `--mode ci` 和 `--mode acceptance`，只读本地代码与报告，不调用外部服务。
- 新增 `docs/excellence-gates.md`，说明 Codex 持续提升流程与真实 LLM 验收边界。
- 更新 `Makefile`：新增 `frontend-test`、`excellence`、`excellence-acceptance`。
- 更新 `.github/workflows/ci.yml`：新增前端测试与 excellence gates job。
- 新增 `backend/tests/test_excellence_gates.py`，确保评分配置权重与 CI 静态基线可被 pytest 验证。
- 验证：CI 模式与验收模式卓越门禁均 100/100；后端 322 passed, 1 skipped；前端 7 suites / 11 tests passed；前端 build 通过。

### 2026-06-03 10:53 CST：Postgame Report 赛后战报增强
- `GameSummaryPanel` 从基础结算摘要升级为 `Postgame Report`：新增胜负结果胶囊、关键人物卡、Executive Recap、Best Speech、关键转折 timeline、Decisive Vote 和复制复盘按钮。
- `App.js` 的显式 Mock 示例 `mockGameState` 增加 `summary` 字段，仅用于 `REACT_APP_USE_MOCK=true` 下的浏览器验证；真实后端数据流不受影响。
- 新增 `GameSummaryPanel.test.js`，覆盖空态、完整战报结构和复制复盘交互。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand GameSummaryPanel.test.js` 3 passed。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 15 suites / 33 tests passed；仍存在既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `94.64 kB`、CSS `10.72 kB`。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Mock 标记可见；切到赛后战报工作区后，Postgame Report 完整渲染并通过复制复盘交互。最新 console 仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-postgame-report-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 11:05 CST：LLM Ops Console 调试观测增强
- `LLMStatsPanel` 从基础调试折叠区升级为 `LLM Ops Console`：新增成本、延迟、Token Mix、Operational Health、审计证据充分性和 fallback 复核状态。
- 保持原安全边界：仅 `viewMode === 'debug'` 时展示；不改变 API，不向后端写入，不触发真实 LLM 调用。
- `App.js` 的显式 Mock 示例 `mockGameState` 增加 `llm_stats` 字段，仅用于 `REACT_APP_USE_MOCK=true` 浏览器验证。
- 新增 `LLMStatsPanel.test.js`，覆盖非 debug 不展示、debug 入口、展开后的成本/延迟/token/证据样本和 fallback 复核提示。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand LLMStatsPanel.test.js` 4 passed。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 16 suites / 37 tests passed；仍存在既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `96.02 kB`、CSS `10.74 kB`。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Mock 标记可见；公众视角不展示 debug-only 面板；切换调试视角后，`LLM Ops Console` 展开内容包含 `deepseek-v4-flash`、`38,640` tokens、`1,640 ms`、`¥0.4286`、Token Mix、Operational Health、Representative Speeches、Key Vote Explanations 和 Debug Visibility Guard。
- Console：Playwright CLI console 仅 React DevTools info，无新增 error/warn。
- 截图：in-app Browser 截图通道连续出现 `Page.captureScreenshot` 超时，本轮未生成新的 LLM Ops 截图；DOM 浏览器验证已通过。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 11:12 CST：Phase Command Rail 阶段指挥轨增强
- `PhaseProgress` 从基础步骤网格升级为 `Phase Command Rail`：新增当前阶段说明、完成度、下一节点、Night Ops / Day Ops / Decision 三段轨道、节点代码和已锁定/执行中/待触发状态。
- 保持原 props 与阶段索引契约不变，不修改后端 API、不改变游戏阶段推进逻辑。
- 新增 `PhaseProgress.test.js`，覆盖夜晚执行节点、投票决策轨、游戏结束完成态和阶段索引契约。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand PhaseProgress.test.js` 4 passed。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 17 suites / 41 tests passed；仍存在既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `97.01 kB`、CSS `10.78 kB`。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Mock 标记可见；Live 页面展示 Phase Command Rail，当前 `夜晚结算` 执行中，完成度 `40%`、`4/10` steps locked，下一节点 `白天发言`，三段轨道与节点状态均正常渲染。
- Console：Playwright CLI console 仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-phase-command-rail-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 11:21 CST：Debug Audit Console 调试审计台增强
- `DebugLogPanel` 从基础 raw JSON 调试区升级为 `Debug Audit Console`：新增系统事件、fallback、memory、phase 四个审计指标，Recent Event Mix、Audit Signals、System Events、Game State Snapshot、Recent Raw Events 和 Debug Visibility Guard。
- 保持原 props 与数据来源不变，只从现有 `events` / `gameState` 派生展示；不修改 API、不写入 memory、不触发真实 LLM 调用。
- 新增 `DebugLogPanel.test.js`，覆盖入口风险状态、fallback/memory/agent_decision 审计事件、raw state 展示和无审计事件空态。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand DebugLogPanel.test.js` 3 passed。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 18 suites / 44 tests passed；仍存在既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `97.45 kB`、CSS `10.77 kB`。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Mock 标记可见；切换顶部 debug 视角和右侧“调试”tab 后，Debug Audit Console 展开内容包含 System、Fallback、Memory、Phase、Recent Event Mix、Audit Signals、Game State Snapshot、Recent Raw Events 与 Debug Visibility Guard。
- Console：Playwright CLI console 仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-debug-audit-console-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 11:31 CST：Audit Timeline 事件证据流增强
- `GameEventTimeline` 从基础事件列表升级为更接近企业级观战证据流：新增 public/debug 视角提示、隐藏私有事件计数、Pivotal 关键事件摘要、Signal Mix 分类统计、事件类型标签和 pivotal 高亮。
- 保持原过滤规则与 `getSystemEvents` 行为不变；public 视角继续隐藏 `wolf_discussion`、`night_action`、`role_assignment` 等私有/身份敏感事件。
- 新增 `GameEventTimeline.test.js`，覆盖 public 信息隔离、debug 完整战术展示、pivotal 标签、空态和 `getSystemEvents` 分类契约。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand GameEventTimeline.test.js` 4 passed。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 19 suites / 48 tests passed；仍存在既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `97.91 kB`、CSS `10.78 kB`。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端，Mock 标记可见；Audit Timeline 展示 `Public 视角：隐藏夜晚身份与私有战术`、隐藏 `7` 条私有事件、Pivotal `7`、Signal Mix、pivotal 标签和公开事件流。
- Console：Playwright CLI console 仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-audit-timeline-final.png`。
- 未执行项：真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍等待人工确认。

### 2026-06-03 11:37 CST：Speech Intelligence 与真实 LLM smoke
- `SpeechFeed` 升级为 `Speech Intelligence`：新增公开发言证据统计、Public/Debug 视角提示、发言/讨论类型标签和当天发言空态。
- Mock 示例局从夜晚占位调整为 `phase=day` + `subphase=day_discussion` + `day_count=1`，只用于 `REACT_APP_USE_MOCK=true` 演示；真实后端/API 契约不变。
- 浏览器验证：Mock 标记可见；public 视角展示 `Speech Intelligence`、`Speech=3`、`Discuss=1`、`Seats=4`、`Latest=P3`，且角色身份保持隐藏。
- 截图：`output/playwright/enterprise-speech-intelligence-final.png`。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand SpeechFeed.test.js` 4 passed。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `98.63 kB`、CSS `10.8 kB`。
- 真实 LLM smoke：用户确认后执行 `cd backend && python3 scripts/run_single_game.py --use-real-llm --max-days 1`。
- 真实 LLM 结果：Game ID `301b4d42`，DeepSeek `deepseek-v4-flash` 成功完成 1 天局；39 次行动、0 fallback、0 非法行动、0 LLM error、平均延迟 `7153.77ms`、总耗时 `619142ms`。
- Token 与费用：输入 `49774`、输出 `18697`、总计 `68471`，脚本估算费用 `¥0.0262`。
- 日志产物：`backend/logs/301b4d42.json`、`backend/logs/301b4d42_summary.json`、`backend/logs/301b4d42_llm_full.json`、`backend/logs/301b4d42_llm_output.json`、`backend/logs/301b4d42_agent_review.json`、`backend/logs/301b4d42_patch_suggestions.json`。
- 事件审计：完整日志包含 346 条事件，其中 39 条 `llm_io`、12 条 `public_speech`、8 条 `discussion`、12 条 `vote`；未发现 fallback 事件。
- Memory 写入：脚本从本局提炼 9 条长期经验，涉及 12 个 agent；最近更新 12 个 `backend/data/memory/agent_*_memory.json` 文件。
- 未执行项：每个 agent 10 局真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍需独立确认后执行。

### 2026-06-03 11:47 CST：Director Console 操作指挥台增强
- `ControlPanel` 从普通按钮组升级为 `Director Console`：新增 Ready/Busy/Game/Guard 状态、Next Best Action、阶段 playbook、Alive/Speed/Phase 指标和 Safety Rails。
- 阶段策略保持 KISS：仅从现有 `gameState.phase/subphase` 和运行态派生展示，不改后端 API、不新增远程调用、不触发真实 LLM。
- 安全护栏显式提示：public 视角不展示身份与夜晚私有行动；真实 LLM 批量 memory 与 git 上传需独立确认。
- 新增 `ControlPanel.test.js`，覆盖无游戏创建建议、白天讨论态、夜晚私有隔离和运行中禁用推进。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand ControlPanel.test.js` 4 passed。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 21 suites / 56 tests passed；仍存在既有 `MemoryPage.test` 的 jsdom XHR `AggregateError` console 噪声，但测试全部通过。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `99.77 kB`、CSS `10.89 kB`。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端并启动后端避免轮询错误；Playwright CLI 快照确认 `Director Console`、`对局指挥台`、`Next Best Action`、`展开自由讨论`、`Safety Rails` 和确认护栏均可见。
- Console：后端启动后重新打开页面，Playwright CLI console 仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-director-console-final.png`。
- Memory 覆盖盘点：当前 `backend/data/memory` 下 32 个 `agent_*_memory.json` 均可解析到 10 个 game refs；但是否全部为真实 LLM 仍需进一步审计真实 LLM run metadata，不能直接视为最终完成。
- 未执行项：每个 agent 10 局真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍需独立确认后执行。

### 2026-06-03 11:54 CST：Memory Truth Audit 验收面板增强
- 完成 memory 覆盖真实性审计：`backend/data/memory` 下 32 个 `agent_*_memory.json` 均有 10 个 game refs；但与 `backend/logs/*_summary.json` 交叉后，32/32 个 agent 的 `use_real_llm=true` 可证明 refs 都不足 10。
- 审计结论：现有 memory 文件“数量覆盖”达标，但“每个 agent 10 局真实 LLM memory”不能判定完成；需要后续确认后运行真实 LLM memory batch 或补齐 run metadata。
- `ReportsPage` 新增 `Memory Truth Audit` 区块，区分“调度目标”与“来源证明”，避免把未审计数据误标为完成。
- 在标准 Demo 报告缺失时也展示 memory 审计面板，当前真实后端状态显示 `Memory 10 局目标未纳入当前报告`、`来源证明：待审计`。
- 新增补齐 runbook 展示：`cd backend && python3 scripts/run_batch_games.py --use-real-llm --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10`；页面不会自动触发真实 API，执行前必须确认费用与写入风险。
- 更新 `ReportsPage.test.js`，覆盖标准报告存在和缺失两种情况下的 memory 审计展示。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand ReportsPage.test.js` 3 passed。
- 验证：`cd frontend && npm test -- --watchAll=false --runInBand` 21 suites / 56 tests passed。
- 验证：`cd frontend && npm run build` compiled successfully，gzip JS `100.55 kB`、CSS `10.9 kB`。
- 浏览器验证：以 `REACT_APP_USE_MOCK=true` 显式启动前端并启动后端；Playwright CLI 快照确认 `Memory Truth Audit`、`真实 LLM Memory 覆盖审计`、`来源证明`、`待审计`、`target-agent-games 10` 均可见。
- Console：Playwright CLI console 仅 React DevTools info，无新增 error/warn。
- 截图：`output/playwright/enterprise-memory-truth-audit-final.png`。
- 未执行项：每个 agent 10 局真实 LLM memory 覆盖 batch、`git commit`、`git push` 仍需独立确认后执行。
