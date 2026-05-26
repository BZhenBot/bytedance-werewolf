# AI狼人杀多智能体系统 - 进度追踪

## 1. 会话记录

### 2026-05-20
- **开始时间**：09:00
- **结束时间**：完成
- **当前阶段**：系统联调完成
- **状态**：✅ 项目开发完成，所有功能已实现并通过测试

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
- 右侧“战报”标签仅在 `game_over` 或 `summary` 已存在时显示，避免对局中途开放未完成战报入口。
- 验证：前端构建通过。

### Loop 9：发言系统与夜晚复盘修正
- 修复女巫 Harness 毒人路径中的 `ocus` 未定义变量，避免真实局进入毒药分支时崩溃。
- 前端发言流的开场/归票摘要改为读取当天真实 `day_opening` / `vote_rally` 事件，不再从发言日志截取旧内容冒充摘要。
- `PublicGameState` 契约补充 `current_speech_day`，明确主屏只聚焦当前发言日。
- 契约补充 `night_end`、`day_opening`、`vote_rally`、`wolf_discussion_message` 以及 debug/god 专用 `night_actions` 字段说明。
- WebSocket `night_end` 对 public 视角裁剪 `night_actions`，debug/god 视角保留夜晚行动复盘，满足信息隔离。
- 新增契约测试覆盖 public 夜晚结算负载不得包含私密夜晚行动。
- 验证：`cd backend && python3 -m pytest tests/test_api_contract.py tests/test_harness.py tests/test_phase_manager.py -q` 通过，`169 passed, 5 warnings`；`cd frontend && npm run build` 通过。
- 真实 LLM 短局验证待外部 API 数据传输授权：当前尝试访问 DeepSeek 被安全审查拦截，原因是会向第三方发送本地提示词和对局状态。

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
