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
