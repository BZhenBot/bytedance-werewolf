
你是一名资深 Python 后端工程师、LLM Multi-Agent Harness 稳定性工程师、测试负责人和信息安全审计专家。

当前 AI 狼人杀项目已完成 Harness 主流程迁移，并完成基础稳定性验证：

已通过：

- test_harness_observation.py：8/8
- test_action_parser.py：8/8
- test_player_agent.py：10/10
- test_harness_e2e_game.py：4/4
- run_single_game.py：连续 3 局成功
- run_batch_games.py：5 局批量运行完成
- metrics.py：已生成 evaluation_report.json

当前运行结果：

- 最新单局：game_id=517eeb4d，winner=draw，days=3，total_actions=76，fallback_count=34，invalid_action_count=34
- 批量 5 局：success_count=4，failure_count=1，fallback_rate=47.02%
- API Visibility 测试暂未真正跑通
- WebSocket 信息过滤尚未检查
- 真实 LLM 尚未小规模验证

本轮目标：

1. 完成 API Visibility 测试，不允许继续跳过；
2. 将 FakeLLM / Parser / Prompt 的 fallback 率降到合理范围；
3. 真实 LLM 跑 3-5 局小规模验证；
4. 检查 WebSocket / 旧 API 是否泄露 true_state；
5. 输出真实 LLM 验证报告和下一步前端适配清单。

---

# 一、任务 1：修复并跑通 API Visibility 测试

当前 test_api_visibility.py 因 FastAPI TestClient 版本问题被搁置。本轮必须解决。

请检查：

- backend/tests/test_api_visibility.py
- backend/src/api/app.py
- backend/src/api/routes.py，如存在
- requirements.txt / pyproject.toml 中 fastapi、starlette、httpx 版本

要求：

1. 不允许跳过 API Visibility 测试；
2. 如果 TestClient 不兼容，使用 httpx.AsyncClient + ASGITransport；
3. 测试必须真正调用 API 层；
4. 默认接口不能返回 true_state；
5. public 视角不能返回玩家真实身份；
6. public 视角不能返回 private_history；
7. player 视角必须传 viewer_id；
8. player 视角只能返回 viewer 自己身份；
9. player 视角不能返回其他玩家身份；
10. debug 视角必须显式 view_mode=debug；
11. DEBUG_VIEW_ENABLED=false 时 debug 不可用；
12. 旧 API 如果仍存在，也不能泄露隐藏身份。

验收：

- python3 -m pytest tests/test_api_visibility.py -v 全部通过；
- 如发现 API 泄露，必须修复；
- 不允许用“逻辑已验证”替代测试结果。

---

# 二、任务 2：分析 fallback_rate 过高原因

当前 batch fallback_rate 约 47.02%，过高。请定位原因。

检查：

- backend/scripts/run_single_game.py
- backend/scripts/run_batch_games.py
- backend/src/agents/action_parser.py
- backend/src/agents/prompt_builder.py
- backend/src/communication/information_filter.py
- backend/logs/*.json
- batch_summary.json
- evaluation_report.json

请输出 fallback 分类统计：

1. 非 JSON 输出导致 fallback；
2. action_type 不在 available_actions 中；
3. target 不在 legal_targets 中；
4. 缺少必填字段；
5. phase 与 available_actions 不匹配；
6. FakeLLM 输出与当前阶段不匹配；
7. Parser 过严；
8. Prompt / output_schema 不明确。

要求：

- 不要只看总数，要分类；
- 从日志中抽样至少 10 条 fallback 记录；
- 找出主要原因。

验收：

- 输出 fallback_root_cause_report.json；
- 包含每类 fallback 的数量、比例和示例。

---

# 三、任务 3：降低 FakeLLM fallback 率

当前默认 fake 对局应该用于稳定性测试，fallback 率不应过高。

请优化：

- FakeLLMClient；
- ActionParser fallback 策略；
- InformationFilter.available_actions / legal_targets；
- output_schema；
- run_single_game.py / run_batch_games.py 的 deterministic fake response。

目标：

1. FakeLLM 根据 prompt 或 observation 对当前阶段输出合法 action；
2. speak 阶段输出：
   {"action_type":"speak","public_message":"...","reason_summary":"..."}
3. vote 阶段输出合法 target；
4. kill 阶段输出合法 target；
5. inspect / guard / poison / save 阶段输出合法 target 或 skip；
6. 当 legal_targets 为空时，应输出 skip 或 speak，不应输出非法 target；
7. ActionParser 不应把可修复的小问题直接 fallback，例如 action_type 大小写、target 字段为 null 等。

验收：

- 重新运行：
  python3 scripts/run_batch_games.py --num-games 5 --max-days 5
- fallback_rate 降到 10% 以下，最好接近 0；
- invalid_action_rate 明显下降；
- batch_summary.json 和 evaluation_report.json 更新。

---

# 四、任务 4：真实 LLM 小规模验证

完成 FakeLLM 稳定后，开始真实 LLM 验证。

请运行：
python3 scripts/run_single_game.py --use-real-llm --max-days 3

如果成功，再运行 3 局：
python3 scripts/run_batch_games.py --num-games 3 --use-real-llm --max-days 3

要求：

1. 不要默认真实调用 LLM，只在显式参数下调用；
2. 如果没有 API Key，输出明确说明，并保留脚本能力；
3. 记录真实 LLM 的：
   - valid_json_rate
   - invalid_json_count
   - invalid_action_count
   - fallback_count
   - fallback_rate
   - average_latency_ms
   - llm_error_count
   - average_tokens，如可用
4. 抽样保存至少 5 条真实 LLM raw_output 和 parsed_action；
5. 不要在日志中泄露 API Key。

验收：

- 如果有 API Key：至少完成 1 局真实 LLM 对局；
- 如果没有 API Key：脚本要优雅失败，并说明缺少配置；
- 输出 real_llm_validation_report.json。

---

# 五、任务 5：检查 WebSocket 和旧 API 信息泄露

请检查：

- backend/src/api/app.py
- backend/src/api/routes.py
- backend/src/api/websocket.py，如存在
- frontend 调用的所有接口
- 所有返回 game_state 的地方

要求：

1. 搜索所有返回 self.state / game_state / true_state 的路径；
2. 搜索所有 websocket send_json / emit 的内容；
3. 所有 public/player 视角必须经过 InformationFilter 或 get_visible_state；
4. WebSocket 默认不能推送完整身份；
5. debug 视角必须显式开启；
6. 若旧 API 需要保留，请加 deprecation 注释并做信息过滤。

验收：

- 输出 visibility_audit_report.md；
- 列出：
  - 安全接口；
  - 有风险接口；
  - 已修复接口；
  - 暂未修复但需要迁移的接口。

---

# 六、任务 6：整理前端适配清单

不要大改前端，但请输出前端适配清单。

检查：

- frontend 目录；
- 前端 API 调用；
- 前端是否依赖 true_state；
- 玩家卡片、时间线、debug 面板的数据结构。

输出：
frontend_visible_state_migration_plan.md

内容包括：

1. 当前前端依赖哪些旧字段；
2. 新 visible_state 应提供哪些字段；
3. public/player/debug 三种模式前端如何展示；
4. WebSocket 事件应该包含哪些字段；
5. 哪些组件需要修改；
6. 最小改造路径。

---

# 七、运行命令

请至少运行：

cd backend

python3 -m pytest tests/test_api_visibility.py -v
python3 -m pytest tests/test_harness_observation.py tests/test_action_parser.py tests/test_player_agent.py tests/test_harness_e2e_game.py -v

python3 scripts/run_batch_games.py --num-games 5 --max-days 5
python3 -m src.evaluation.metrics --batch-summary batch_summary.json --output evaluation_report.json

如果可用真实 LLM：
python3 scripts/run_single_game.py --use-real-llm --max-days 3
python3 scripts/run_batch_games.py --num-games 3 --use-real-llm --max-days 3

---

# 八、禁止事项

本轮不要做：

1. 不要继续跳过 API Visibility 测试；
2. 不要默认真实调用 LLM；
3. 不要把 API Key 写入日志；
4. 不要大改 GameEngine；
5. 不要删除 legacy Agent；
6. 不要做自进化；
7. 不要做 Leaderboard；
8. 不要大改前端；
9. 不要把 debug 视角作为默认返回；
10. 不要用“已逻辑验证”替代真实测试运行。

---

# 九、最终输出格式

完成后请严格输出：

## 1. 修改摘要

- 新增文件
- 修改文件
- 删除文件
- 核心修复

## 2. API Visibility 测试结果

| 测试项 | 结果 | 说明 |
| ------ | ---- | ---- |

## 3. Fallback 根因分析

- fallback 总数
- fallback_rate
- 主要原因分类
- 示例
- 修复措施

## 4. FakeLLM 批量运行结果

- num_games
- success_count
- failure_count
- fallback_rate
- invalid_action_rate
- average_days
- batch_summary_path
- evaluation_report_path

## 5. 真实 LLM 验证结果

- 是否有 API Key
- 是否成功运行
- game_count
- fallback_rate
- valid_json_rate
- average_latency_ms
- llm_error_count
- real_llm_validation_report_path

## 6. Visibility 审计结果

- 安全接口
- 风险接口
- 已修复接口
- 待迁移接口

## 7. 前端适配清单

- 需要改的组件
- 需要改的 API 调用
- public/player/debug 展示策略
- WebSocket 事件建议

## 8. 当前稳定性判断

明确说明是否可以进入：

- 前端适配
- WebSocket 接入
- 基础复盘报告
- Prompt 版本管理

## 9. 下一步建议

P0：

- 真实 LLM Prompt 调优
- WebSocket 信息过滤实现
- 前端 visible_state 适配

P1：

- 基础复盘报告
- Prompt 版本管理
- 多局评测报告

P2：

- 自进化
- Leaderboard
- 多模型对战

请现在开始执行。
