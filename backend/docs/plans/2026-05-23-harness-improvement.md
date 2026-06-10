# Agent Harness 下一轮改进计划

> 基于 3 局真实 LLM (DSv4 Flash) demo 的复盘数据生成

**Demo 结果：**
- Game 1 (aac013ce): good 胜，6天119行动，0 fallback
- Game 2 (d940e833): werewolf 胜（狼数平衡），4天98行动，0 fallback
- Game 3 (d23979d7): werewolf 胜（狼数平衡），3天56行动，0 fallback
- 总 fallback 率: 0.00%，总非法行动: 3，总 token: ~297K

**核心数据 (3局汇总):**
| 问题类型 | 数量 |
|----------|------|
| follow_vote_without_evidence | 104 |
| private_info_leak | 25 |
| agenda_manipulation | 17 |
| claim_misread | 0 |

---

## 改进方向 P0：狼人私有信息泄露 (25次)

**根因：** DSv4 Flash 在角色扮演时产生 "作为狼人" 短语，当前 `WEREWOLF_LEAK_PATTERNS` 不包含此模式。

**修复点：**
1. `action_validator.py`: 新增 "作为狼人" 到 `WEREWOLF_LEAK_PATTERNS`
2. `agent_harness.py` `_build_enhanced_system_prompt`: 在狼人 system prompt 中添加强约束 "绝对禁止在发言中使用'作为狼人'、'我是狼'、'我们狼人'等暴露身份的短语，即使用于思维推理也必须省略"
3. `prompt_builder.py`: 在狼人 prompt 模板中增加 "role_play_rule"，提示 LLM 以村民身份发言

## 改进方向 P1：无证据跟风投票 (104次)

**根因：** 投票时 suspicion_evidence 提取不足，导致大量投票被标记为 "无证据"。两类问题：(a) 证据确实被提取但投票未引用，(b) 证据提取正则覆盖不全。

**修复点：**
1. `memory_updater.py`: 扩展 `_extract_suspicion()` 正则，覆盖更多口语化怀疑表述
2. `role_policy.py` `VillagerPolicy`: 投票优先级增加 "有 verified_seer 查验结果且已翻牌验证的目标 > 有 ≥2 条独立 suspicion_evidence 的目标 > agenda_initiator > echo 目标"。证据不足时返回 pass 而非盲投
3. `review_engine.py`: 区分 "vote_without_evidence" (无证据) 和 "vote_with_insufficient_evidence" (证据不足 < 2 条) 两个等级

## 改进方向 P2：狼人议程操控检测 (17次)

**根因：** 复盘检测到操控但未在运行时阻止。狼人制造的错误焦点成功引导了好人投票。

**修复点：**
1. `reasoning_pipeline.py` `_villager_analysis()`: 增加 agenda_manipulation 运行时检测：当某焦点的 echoer 数 / initiator 数 > 2 且 initiator 后续被证实为狼人时，标记 `possible_manipulation`
2. `role_policy.py` `VillagerPolicy`: 对标记为 `possible_manipulation` 的焦点降低投票优先级
3. `agent_harness.py`: 在增强 system prompt 中注入 manipulation 警告

## 改进方向 P3：DSv4 Flash Prompt 优化

**观察到的行为：**
- 模型有时产生中文引号 JSON (如 `{"action_type":"vote","target":"player_10","reason_summary":"玩家10..."}`)，有时标准 JSON
- 狼人角色扮演时容易 "入戏"，产生泄露
- JSON 字段偶尔错位（如 "action" 而非 "action_type"），当前 ActionParser 恢复机制已能处理

**修复点：**
1. `_build_enhanced_system_prompt()`: 增加 JSON 输出格式的严格约束示例（英文双引号、标准字段名），明确禁止 markdown 代码块包裹
2. `PromptBuilder`: 在 system prompt 尾部追加格式校验提示

## 改进方向 P4：PatchSuggester 去重

**观察到：** 17 次 agenda_manipulation 产生了 17 条几乎相同的 patch 建议（仅 detail 不同），应合并为 1 条聚合建议。

**修复点：**
1. `patch_suggester.py` `generate()`: 对同类型 agenda_manipulation 按 target_focus 分组，只生成 1 条聚合建议，evidence 中列出所有受害目标

---

## 执行优先级

1. **立即执行 (P0):** 泄露模式修复 — 改动 3 处，预计 30 分钟
2. **本周内 (P1+P2):** 投票证据链 + 议程操控检测 — 改动 5 处，预计 2 小时  
3. **下周 (P3+P4):** Prompt 优化 + Patch 去重 — 改动 3 处，预计 1 小时
