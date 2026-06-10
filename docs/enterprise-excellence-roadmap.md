# 企业级卓越推进路线图

> 目标：把狼人杀 Multi-Agent Arena 从“可运行项目”推进为“可审计、可验收、可持续演进”的企业级卓越项目。
> 原则：不重写主干，不回滚他人改动，不调用真实 LLM API 作为默认动作，不直接提交 main。

## 1. 现状判断

当前项目已经具备以下基础：

- 前后端主体闭环已完成，Live / History / Memory / Reports 四个工作区已成型。
- API 契约、测试、卓越门禁、真实 LLM 证据链、信息隔离、fallback / memory 审计都已进入工程化阶段。
- 真正缺口不在“有没有功能”，而在“证据是否新鲜、信息是否泄露、结果是否可复现、体验是否足够成品化”。

因此，下一阶段的主线不是扩功能，而是做三件事：

1. 把真实 LLM 证据补成可验收状态。
2. 把信息隔离和 fallback / memory 审计做成不可回退门禁。
3. 把前端体验收束成企业级控制台，而不是调试面板集合。

## 2. 当前主线

### P0

**真实 LLM 验收闭环恢复为绿色**

- 产出一份新的、满足门禁的新鲜真实 LLM 报告。
- 报告必须同时满足：
  - `use_real_llm=true`
  - `max_days=10`
  - `max_workers=1`
  - `success_count>=3` 或 `target_agent_games` 对应覆盖
  - `info_leak_check_passed=true`
  - `total_tokens>0`
  - `avg_llm_latency>0`
- 这是当前一切“卓越”叙事的真实证据源。

### P1

**信息隔离与可观测性加固**

- 继续定位并清除 `private_info_leak_count` 的来源。
- 保证 public / player / debug 视角的行为一致且可测试。
- fallback、memory_write、decision chain 的元数据完整且可追踪。

### P2

**前端成品感与演示可信度**

- Live 首屏继续收敛为企业控制台。
- Reports 强化“基准证据”而不是“排序结果”。
- History / Memory 保持审计可读，不向普通观众暴露调试信息。

## 3. 工作流分解

### 工作流 A：真实 LLM 证据链

负责人：项目总管 + 后端主线 subagent

任务：

1. 确认当前 acceptance 失败点是“旧报告不再满足门禁”，不是脚本误报。
2. 审核真实 LLM 运行参数、报告生成字段、时间戳和信息泄露检查。
3. 在用户确认成本和外部 API 风险后，重新生成符合门禁的新报告。
4. 重新执行 acceptance 检查，形成可引用证据。

完成标准：

- acceptance 通过。
- 报告时间新鲜。
- 证据字段齐全，且可在 Reports 页面展示。

### 工作流 B：信息隔离治理

负责人：后端/契约 subagent

任务：

1. 定位 private info leak 的具体来源。
2. 补测试，覆盖 public / player / debug 的边界行为。
3. 确保 history / events / decisions 的默认展示是 public-safe。
4. 保持 `shared/api-contract.md` 与后端实现一致。

完成标准：

- public 视角不泄露私密事件。
- debug 视角保留完整审计链。
- 回归测试稳定通过。

### 工作流 C：前端企业级体验

负责人：前端审美 subagent

任务：

1. 继续统一 Live / History / Memory / Reports 的视觉语义。
2. 把“看证据”优先级放在“看功能”之前。
3. 减少调试感组件的视觉噪声，保留必要的操作密度。
4. 保证桌面端和普通窗口下信息不拥挤、不遮挡。

完成标准：

- 首屏有明确主线。
- 各工作区能快速定位证据。
- 不依赖 mock 才能看懂项目价值。

### 工作流 D：工程门禁与发布质量

负责人：项目总管

任务：

1. 保持 `scripts/check_excellence.py --mode ci` 为常规门禁。
2. 保持后端测试和前端构建为最小发布条件。
3. 保持 PR 模板、API 契约、变更记录同步。
4. 不把运行产物、数据库、缓存目录纳入交付主干。

完成标准：

- CI/acceptance 语义清晰。
- 变更可审计。
- 发布节奏可预测。

## 4. 推进顺序

建议按以下顺序执行，不要并行打散主线：

1. 先修复/确认真实 LLM acceptance 证据。
2. 再收紧信息隔离与 fallback 审计。
3. 再做前端成品化收口。
4. 最后做文档、演示话术和交付包装。

这个顺序的原因很直接：

- 没有真实证据，前端再好看也只是展示层。
- 没有信息隔离，所有报告都不够可信。
- 没有门禁，后续改动会把成果慢慢磨掉。

## 5. 子代理分工建议

建议保留 3 类子代理，不需要复杂编排：

1. **项目总管**
   - 负责主线判断、优先级、阻塞项裁决、验收口径。
2. **前端审美 subagent**
   - 负责界面观感、信息层级、演示链路、视觉一致性。
3. **后端/门禁 subagent**
   - 负责 API 契约、信息隔离、fallback / memory 审计、测试与门禁。

原则很简单：子代理只负责局部推进，最终取舍由项目总管收口。

## 6. 当前阻塞项

1. 真实 LLM 运行需要用户确认成本和外部 API 风险。
2. acceptance 依赖新鲜真实报告，旧报告不能再冒充当前验收证据。
3. private info leak 的具体来源仍需要继续定位和回归验证。
4. 工作区存在运行产物和历史脏文件，交付时必须严格排除。

## 7. 验收标准

项目达到“企业级卓越”时，至少满足下面四条：

1. `python3 scripts/check_excellence.py --mode ci` 通过。
2. `python3 scripts/check_excellence.py --mode acceptance` 通过，且证据新鲜。
3. `cd backend && python3 -m pytest tests/ -q` 通过。
4. `cd frontend && npm run build` 通过，并且浏览器中 Live / History / Memory / Reports 的主链路清晰。

## 8. 交付口径

最终对外表述应收敛为：

- 这是一个基于统一 PlayerAgent Harness 的狼人杀 Multi-Agent Arena。
- 它不仅能跑，还能审计、能复现、能验收。
- 它的企业级价值不在“像不像游戏”，而在“是否具备可持续的多智能体证据链与治理能力”。

