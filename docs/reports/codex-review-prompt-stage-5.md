# Codex Review Prompt: Stage 5 — Round 1

审查 Stage 5 复盘报告 API 与数据统计修复的改动。

## 项目背景

AI 狼人杀系统，FastAPI + React。后端使用 FastAPI，评估模块在 `backend/src/evaluation/`。

## Stage 5 目标

为复盘报告系统添加契约 API 端点（`POST/GET /api/games/{id}/review`），修复 `_analyze_team_performance` 从硬编码改为基于游戏日志的真实统计。

## 请阅读

- docs/reports/stage-5-review-report.md
- git diff（重点: backend/src/api/app.py 的 review 端点、backend/src/evaluation/reviewer.py 的 _analyze_team_performance）
- backend/tests/test_api_contract.py 的 TestGameReview 类
- shared/api-contract.md（接口定义参考）

## 检查要点

1. POST 和 GET review 端点是否功能正确
2. review JSON 结构与 GameReviewer.generate_review() 是否一致
3. `_analyze_team_performance` 统计逻辑是否正确
4. 路径使用（相对路径 `reports/`）是否有风险
5. 是否引入阻塞问题

## 输出格式（同前）
