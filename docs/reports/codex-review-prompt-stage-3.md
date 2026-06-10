# Codex Review Prompt: Stage 3 — Round 1

审查 Stage 3 Events / Debug API 完善的改动。

## 项目背景

AI 狼人杀系统，FastAPI + React。

## Stage 3 目标

将 events 返回格式标准化为契约 GameEvent；确认 debug 接口对齐。

## 请阅读

- docs/reports/stage-3-events-debug-api.md
- git diff（重点: backend/src/api/app.py、backend/tests/test_api_contract.py）
- shared/api-contract.md（GameEvent 和 DebugInfo 定义）

## 检查要点

1. events 返回的 GameEvent 格式是否与契约定义一致
2. debug 返回是否与 DebugInfo 对齐
3. `_normalize_event()` 逻辑是否覆盖主要事件类型
4. 测试是否验证了契约字段
5. 是否引入阻塞问题

## 输出格式（同前）
