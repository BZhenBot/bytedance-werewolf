# Codex Review Prompt: Stage 4 — Round 1

审查 Stage 4 前端切换真实 API 的改动。

## 项目背景

AI 狼人杀系统，FastAPI + React。前端 React 18 CRA + Tailwind。

## Stage 4 目标

将前端从旧接口（`/start`、`/advance`）切换到标准契约接口（`/api/games`、`/api/games/{id}/step`），集中管理 API 端点。

## 请阅读

- docs/reports/stage-4-frontend-real-api.md
- git diff（重点: frontend/src/api.js、frontend/src/hooks/useGameState.js）
- shared/api-contract.md（接口定义参考）

## 检查要点

1. 所有旧端点引用是否已清除
2. 新端点路径是否与契约一致
3. `apiFetch` 错误处理是否正确
4. `startGame` 返回格式变化是否影响前端逻辑
5. 是否引入阻塞问题

## 输出格式（同前）
