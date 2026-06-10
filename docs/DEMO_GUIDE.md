# 答辩演示指南

> 更新日期：2026-06-04
> 推荐文档：先看 [`docs/defense-runbook.md`](/Users/canghai/workspace/study/bytesdance-werewolf/docs/defense-runbook.md)

## 1. 演示定位

本轮答辩默认采用“预置证据 walkthrough”，不以现场新开真实 LLM 对局为主路径。

主展示链路固定为：

```text
Live -> Memory -> History -> Reports
```

## 2. 当前演示基线

- 后端测试：`365 passed, 1 skipped`
- 前端测试：`59 passed`
- 前端构建：通过
- `python3 scripts/check_excellence.py --mode ci`：`100/100`
- `python3 scripts/check_excellence.py --mode acceptance`：`95/100`，失败 2 项
- 当前主报告 ID：`batch_20260603_165249`

## 3. 演示前准备

1. 启动后端
```bash
cd backend
python3 -m src.api.app
```
2. 启动前端
```bash
cd frontend
npm start
```
3. 浏览器打开 `http://localhost:3000`
4. 只做只读检查：
- Live 首屏能正常渲染
- Memory 页显示 `20 Agent 覆盖矩阵`
- History 页 `public -> debug` 切换正常
- Reports 页顶部显示 `Acceptance 验收` 状态

## 4. 推荐 8 分钟版本

### 0:00 - 1:30 Live

展示点：
- Real LLM 状态
- 8 维卓越验收看板
- `CI 门禁` 与 `Acceptance 验收` 分离

强调：
- 不再把当前状态包装成 `100/100`
- 当前 acceptance 明确是 `95/100` 且有 2 项阻塞

### 1:30 - 3:00 Memory

展示点：
- `20 Agent 覆盖矩阵`
- `target_agent_games=10`
- `required_games=17`
- `不自动执行`

强调：
- 这页展示的是治理与调度证据，不是现场执行入口

### 3:00 - 5:00 History

展示点：
- public 视角只看公开链路
- debug 视角看完整决策链
- 决策链和私有事件不会在 public 静默泄露

强调：
- 信息隔离是实际可演示的，不是只写在文档里

### 5:00 - 8:00 Reports

展示点：
- 主报告 `batch_20260603_165249`
- `17/17 success`
- `Real LLM Runtime Attestation`
- `Memory Truth Audit`
- `Acceptance 验收`

强调：
- 当前仍失败 2 项：
  - `real_llm_runtime.*` 缺失
  - `info_leak_check_passed=false (3 leaks)`

## 5. 不推荐的现场操作

- 不现场运行真实 batch
- 不切换到 mock 模式
- 不在投屏时改 `.env` 或 API Key
- 不现场清理 DB / logs / memory

## 6. 真实 LLM 命令边界

以下命令会触发外部 API 调用、费用和本地写入，不作为默认现场演示动作：

```bash
cd backend && python3 scripts/run_batch_games.py --use-real-llm --confirm-real-llm-cost-and-writes --agent-pool preset_20 --target-agent-games 10 --max-workers 1 --max-days 10
```

如必须执行，需事先完成人工确认。

## 7. 备注

- `DEP0176` 为 Node / CRA 依赖层弃用告警，不是页面功能故障。
- 更细的逐页讲稿、禁点动作和兜底说法，见 [`docs/defense-runbook.md`](/Users/canghai/workspace/study/bytesdance-werewolf/docs/defense-runbook.md)。
