# Codex Review Prompt: Stage 1

你现在是本项目的代码审查 Agent。

请审查 Claude Code 本轮阶段性改动是否可以接受。

## 项目背景

这是 AI 狼人杀多智能体系统，包含：

- FastAPI 后端
- React CRA 前端
- Agent / Memory / Game Engine
- REST API + WebSocket
- Events / Debug Timeline
- shared/api-contract.md 作为前后端契约

## 请重点阅读

- AGENTS.md
- CLAUDE.md
- README.md
- shared/api-contract.md
- 本轮阶段报告：docs/reports/stage-1-integration-validation.md
- 当前 git diff

## 通用审查标准

请重点检查：

1. 是否符合本阶段目标
2. 是否超出本阶段范围
3. 是否破坏已有功能
4. 是否破坏已有测试
5. 是否造成 API 契约漂移
6. 是否存在 silent fallback
7. 是否存在 private/debug 信息泄露
8. 是否仍然静默使用 mock 数据
9. 是否引入不必要的大规模重构
10. 是否缺少必要测试
11. 是否缺少必要文档
12. 阶段报告是否真实
13. 测试结果是否可信
14. 是否适合进入下一阶段

## Stage 1：端到端联调验收 重点检查

- 是否真实验证了 backend/frontend 启动
- 是否真实验证了 create game → get state → advance/step → events/debug
- README / Makefile / env 是否一致
- Mock Mode 是否显式
- 是否有错误被前端吞掉

## 输出格式

请按以下格式输出：

# Codex Review Report

## 1. Review Target

- Stage:
- Report file:
- Diff scope:

## 2. Overall Verdict

只能选择一个：

- Approved
- Approved with comments
- Changes requested
- Blocked

## 3. Blocking Issues

| 问题 | 文件 | 影响 | 建议修复 |
|---|---|---|---|

## 4. Non-blocking Issues

| 问题 | 文件 | 影响 | 建议修复 |
|---|---|---|---|

## 5. API Contract Issues

## 6. Frontend Issues

## 7. Backend Issues

## 8. Memory / Fallback Risks

## 9. Privacy / Visibility Risks

## 10. Test Gaps

## 11. Documentation Gaps

## 12. Suggested Patches

## 13. Next-stage Recommendation

只能选择一个：

- 可以进入下一阶段
- 修复 non-blocking 后进入下一阶段
- 必须修复 blocking 后再进入下一阶段
- 不建议继续，需要回滚或重做
