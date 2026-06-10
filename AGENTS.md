# AGENTS.md

用于约束所有 coding agent（包括 Claude Code、Codex、以及其他自动化工具）在本仓库中的行为。

## 项目目标

狼人杀 Multi-Agent Arena — 基于多智能体的狼人杀游戏系统。核心目标：通过统一的 PlayerAgent（Harness 架构）+ 角色特定 Prompt 驱动行为，而非为每个角色硬编码独立 Agent。

**当前阶段：前后端协同开发 + 半托管自动化**。工程重点为建立稳定的协同开发闭环，而非大规模重写业务逻辑。

## 技术栈

- **后端**：Python 3.9+ / FastAPI / uvicorn / Pydantic v2 / WebSocket
- **前端**：React 18 (CRA) / Tailwind CSS / WebSocket
- **LLM 集成**：OpenAI / DeepSeek / 通用 API；FakeLLM 降级模式
- **部署**：Docker Compose（可选）

## 分支规则

1. **严禁直接提交到 `main`**。所有变更必须通过 feature/fix 分支 + PR 合并。
2. 分支命名：`feature/<描述>`、`fix/<描述>`、`cleanup/<描述>`、`docs/<描述>`。
3. PR 合并前必须通过 CI 检查（后端测试 + 前端构建）。
4. 保持 commit 原子化，避免巨型 commit。

## 前后端协同规则

1. **API 契约是唯一真相源**。`shared/api-contract.md` 定义了前后端之间的数据结构与接口，任何变更必须同步更新此文件。
2. 所有接口变更必须同步更新：
   - 后端 schema / route
   - 前端 hook / 类型
   - `shared/api-contract.md`
   - 相关测试
3. 后端不得直接向前端暴露 engine 内部对象（如 `GameState` 原始实例）。必须通过 API 层序列化为契约定义的结构。
4. 前端不得静默使用 mock 数据。Mock 模式必须通过环境变量显式开启（`REACT_APP_USE_MOCK=true`），并在 UI 中明确标记。

## API 契约维护规则

1. `shared/api-contract.md` 是前后端接口的唯一权威定义。
2. 任何新增/修改/删除 API 端点的 PR 必须在 `API Contract Changes` 章节说明变更。
3. 端点的 request/response 示例必须与实际行为保持一致。
4. 后端返回字段必须与契约定义对齐，不得随意增减。

## Memory 系统安全规则

1. 所有 `memory_write` 事件必须包含：
   - `actor_id` — 写入者
   - `scope` — 作用域（public/private/debug）
   - `source_event_id` — 触发源事件
   - `timestamp` — 时间戳
2. `private` 和 `debug` 级别的 memory 不得进入普通 `public` timeline。
3. Memory 系统的读写必须经过信息隔离检查。

## Fallback 透明性规则

1. 所有 fallback 行为必须显式记录，不得静默降级。
2. 所有 fallback 事件必须包含：
   - `actor_id` — 触发 fallback 的 Agent
   - `fallback_reason` — 降级原因（如 parse_failure、validation_failure、llm_timeout）
   - `original_action` — 原始未修正的动作
   - `repaired_action` — 修正后的动作
3. Fallback 统计必须在 debug 面板可查看。

## 信息隔离规则

1. `private` / `debug` 信息不得进入普通 `public` timeline。
2. 前端展示必须根据 `visibility` 字段过滤：
   - `public` — 所有观众可见
   - `private` — 仅特定玩家可见
   - `debug` — 仅开发/调试模式可见
3. 角色身份在非 debug 模式下不得泄露。

## 测试要求

1. PR 合并前必须通过后端测试：`cd backend && python -m pytest tests/ -v`
2. 新增功能必须包含对应测试用例。
3. 修改 API 接口必须更新相关测试。
4. 前端构建必须成功：`cd frontend && npm run build`

## PR 要求

1. 使用 PR 模板（`.github/pull_request_template.md`）。
2. PR 描述必须包含：
   - Summary（变更概述）
   - API Contract Changes（接口变更，如无则写 N/A）
   - Frontend Impact（前端影响）
   - Backend Impact（后端影响）
   - Memory / Fallback Impact（Memory 和 Fallback 影响）
   - Test Results（测试结果）
   - How to Verify（验证步骤）
   - Risks（风险评估）
3. 至少需要一次 Review 批准才能合并。

## 硬规则清单

以下规则对所有 agent 具有强制约束力：

1. **不要直接提交到 main。**
2. **所有接口变化必须同步更新 `shared/api-contract.md`。**
3. **前端不得静默使用 mock 数据。** Mock 必须显式开启且 UI 中有标记。
4. **如果保留 mock 模式，必须通过环境变量显式开启（`REACT_APP_USE_MOCK=true`）并在 UI 中标记。**
5. **后端不得直接向前端暴露 engine 内部对象。** 必须经过 API 序列化。
6. **所有 fallback 行为必须显式记录。** 包括 actor_id、fallback_reason、original_action、repaired_action。
7. **所有 memory_write 事件必须包含完整元数据。** 包括 actor_id、scope、source_event_id、timestamp。
8. **private / debug 信息不得进入普通 public timeline。**
9. **PR 合并前必须通过后端测试和前端构建。**
10. **环境变量中的密钥（API Key 等）严禁提交到仓库。**
