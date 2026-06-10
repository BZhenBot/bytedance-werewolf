# Codex Review Prompt: Stage 2 — Round 1

审查 Stage 2 API 契约统一的改动。

## 项目背景

AI 狼人杀系统，FastAPI + React。

## Stage 2 目标

实现 `POST /api/games` 和 `POST /api/games/{id}/step` 标准契约接口，使后端与 `shared/api-contract.md` 完全对齐，保持旧接口兼容。

## 请阅读

- docs/reports/stage-2-api-contract-alignment.md
- git diff（重点: backend/src/api/app.py、shared/api-contract.md、backend/tests/test_api_contract.py）

## 检查要点

1. 新接口是否与契约定义一致（status code、返回结构、参数）
2. 旧接口是否保持兼容
3. 契约文档迁移表是否准确
4. 测试覆盖是否充分
5. 是否引入新的阻塞问题

## 输出格式

- 结论：Approved / Changes requested（含具体 Blocking Issues 列表）
- 回归核对：逐项确认
- 次要问题（如有）
