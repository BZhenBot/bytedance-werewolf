# Agent 记忆系统设计文档

> 基于代码实际实现的完整分析，涵盖数据结构、运行时流程和跨局持久化。

---

## 一、架构概览：双层记忆系统

项目实现了一套**双层记忆架构**，将局内工作记忆与跨局长期记忆严格分离：

| 层级 | 数据结构 | 作用域 | 持久化 | 存储位置 |
|------|----------|--------|--------|----------|
| 局内记忆 | `MemoryState` | 单局游戏中的单个玩家 | 内存（局终丢弃） | `MemoryStore` (dict) |
| 跨局记忆 | `PersistentMemory` | 跨多局游戏的单个 Agent | 磁盘 JSON | `data/memory/{agent_id}_memory.json` |

核心源文件：

| 文件 | 职责 |
|------|------|
| `backend/src/agents/harness/schemas.py` | `MemoryState`、`Evidence`、`Analysis`、`ActionPlan` 数据结构 |
| `backend/src/agents/harness/memory_state.py` | `MemoryStore` — 局内记忆的 key-value 存储层 |
| `backend/src/agents/harness/memory_updater.py` | `MemoryUpdater` — 从公开事件中提取结构化记忆 |
| `backend/src/agents/harness/memory_retriever.py` | `MemoryRetriever` — 跨局记忆的检索、评分、排序 |
| `backend/src/agents/harness/persistent_memory.py` | `PersistentMemory`、`PersistentMemoryStore` — 跨局持久化 |
| `backend/src/agents/harness/memory_consolidator.py` | `MemoryConsolidator` — 局后将复盘结果提炼为长期记忆 |
| `backend/src/agents/harness/agent_profile.py` | `AgentProfile` — 长期风格画像 |
| `backend/src/agents/harness/agent_harness.py` | `AgentHarness` — 编排器，连接所有记忆组件 |

---

## 二、局内记忆：MemoryState

### 2.1 数据结构

定义在 `schemas.py:122-150`，每个玩家独立维护一份，纯 Python dataclass：

```
MemoryState
├── public_claims: dict[str, dict]
│      player_id → {claimed_role, raw_text, self_claim, check_details}
│      例: "player_3" → {"claimed_role": "seer", "check_details": [{"target":"player_5","result":"好人"}]}
│
├── claim_discussions: list[dict]
│      非自跳的身份讨论
│      例: {"speaker": "player_1", "discussion_type": "suggest_claim", "raw_text": "建议预言家报验人"}
│
├── vote_history: list[dict]
│      {voter, target, day, phase, reason}
│      按 voter+day 去重，上限 200 条
│
├── suspicion_evidence: dict[str, list[Evidence]]
│      target → 对该目标的怀疑证据列表
│      Evidence: {day, phase, actor, raw_text, event_id, confidence}
│      每条证据绑定到原始发言文本
│
├── trust_evidence: dict[str, list[Evidence]]
│      信任证据，结构同上
│
├── role_hypotheses: dict[str, dict]
│      player_id → {hypothesis, confidence, basis}
│      对每个玩家的角色假设
│
├── verified_facts: list[dict]
│      翻牌后验证的事实，含 verification 字段 (matched/mismatched)
│      上限 50 条
│
├── contradictions: list[dict]
│      {type, claimer, target, claimed, revealed, day}
│      声明与翻牌结果不一致的记录
│
├── private_facts: list[dict]
│      {type: "seer_check"|"wolf_team", target, result, day}
│      预言家查验结果、狼人队友——不入 Prompt，仅用于策略分析
│      上限 50 条
│
├── confirmed_facts: list[dict]
│      公开确认的事实（翻牌信息等）
│
└── self_reflections: list[dict]
       {day, phase, action, reason_summary}
       自己的行动记录，行动后追加
       上限 50 条
```

### 2.2 MemoryStore — 存储层

`memory_state.py` — 简单的内存 key-value 存储：

```python
class MemoryStore:
    def __init__(self):
        self._stores: dict[str, MemoryState] = {}

    def get(self, player_id: str) -> MemoryState  # 不存在则创建
    def save(self, player_id: str, memory: MemoryState) -> None
    def reset(self, player_id: str) -> None
    def reset_all(self) -> None
```

### 2.3 MemoryUpdater — 更新逻辑

`memory_updater.py` — 从公开事件中提取结构化记忆，每回合调用 `update()`：

```
update(memory, observation, public_history)
  ├── 1. _extract_claims()         从发言中提取身份声明
  │      ├── _detect_self_claims()       "我跳预言家" → self_claim
  │      │     使用 12 组中文正则（覆盖预言家/女巫/猎人/守卫/平民的自跳模式）
  │      │     预言家自跳同时提取查验链（"验了player_6是好人"）
  │      └── _detect_claim_discussions()  "建议预言家报验人" → comment_on_claim
  │
  ├── 2. _extract_votes()          从 vote 事件提取投票记录
  │      voter+day 去重，上限 200 条
  │
  ├── 3. _extract_suspicion()      检测 16 种中文怀疑模式
  │      ├── 显性怀疑: "怀疑X号"、"X号可疑"、"X号像狼"
  │      ├── 行为模式: "X号在带节奏"、"X号跟风"、"X号划水"
  │      ├── 关系型: "X号保护Y号"、"X号攻击Y号没证据"
  │      ├── 身份型: "X号可能悍跳"、"X号像在抗推"
  │      └── 传统标狼: "标狼X号"、"出局X号"
  │      每条怀疑绑定 Evidence（day/phase/actor/raw_text/event_id）
  │
  ├── 4. _update_verified_facts()  翻牌验证
  │      检测 claimer.claimed_result ≠ revealed_role → contradiction
  │      上限 50 条
  │
  └── 5. _record_private_facts()   私有信息（不入 prompt）
         预言家查验结果 → private_facts
         狼人队友列表 → private_facts
         上限 50 条
```

`apply_action_result()` — 行动后将 trace 追加到 `self_reflections`。

---

## 三、跨局记忆：PersistentMemory

### 3.1 数据结构

定义在 `persistent_memory.py:118-161`，按 `agent_id` 持久化：

```
PersistentMemory
├── agent_id: str
├── self_lessons: list[Lesson]           (≤20条)
│     Lesson: {lesson_id, content, source_games, confidence, created_at, last_used_at, times_used}
│
├── role_lessons: dict[str, list[RoleLesson]]
│     按 6 个角色分组: villager/seer/witch/guard/hunter/werewolf
│     RoleLesson: {role, content, source_games, priority(high|medium|low)}
│
├── opponent_style_memory: dict[str, OpponentStyleEntry]
│     opp_agent_id → OpponentStyleEntry
│     OpponentStyleEntry:
│       ├── observed_style: {aggression, echo_tendency, claim_tendency,
│       │                     vote_independence, agenda_initiation, consistency}
│       ├── notes: list[str]  (≤5条)
│       ├── evidence: list[dict]  (≤20条)
│       ├── games_observed: int
│       └── do_not_use_as_identity_evidence: True  ← 保护标志
│
├── recent_game_summaries: list[dict]     (≤10条)
├── metrics_history: list[dict]           (≤20条)
└── games_played: int
```

### 3.2 PersistentMemoryStore — 持久化层

`persistent_memory.py:165-370`：

- **存储路径**：`data/memory/{agent_id}_memory.json`（JSON 格式，2 空格缩进）
- **加载策略**：惰性加载（`get_or_create()` 首次访问时从磁盘读取到内存缓存）
- **写入策略**：即时写入（每次 add/update 后立即 `_save_to_file()`）
- **Lesson 合并**：`add_self_lesson` 按 Jaccard 相似度 (阈值 0.5) 合并相似 lesson
- **容量限制**：各字段硬上限（self_lessons≤20, summaries≤10, metrics≤20, notes≤5, evidence≤20）
- **数据库双写**：`use_database=True` 时同步写入数据库（通过 `AgentMemoryRepository`）

### 3.3 AgentProfile — 风格画像

`agent_profile.py` — 与 PersistentMemory 分开维护的独立画像系统：

```
AgentProfile
├── agent_id
├── style: {speech_style, aggression, risk_tolerance, claim_tendency,
│           vote_independence, cooperation}
├── strengths: list[str]
├── weaknesses: list[str]
├── current_training_focus: list[str]
└── profile_update_history: list[dict]
```

**更新策略**：保守更新，`MAX_DELTA = 0.05`，需要 `MIN_GAMES_REQUIRED = 3` 局数据。

持久化到 `data/profiles/{agent_id}_profile.json`。

---

## 四、检索系统：MemoryRetriever

### 4.1 检索时机

每回合在 `AgentHarness.run_turn()` 的 Stage 1 调用：

```python
long_term_memory = self.memory_retriever.retrieve(
    agent_id=agent_id,
    role=role_value,
    phase=phase,
    game_id=game_id,
)
```

### 4.2 五维评分算法

`memory_retriever.py:117-224` 中的 `score_memory()`：

| 维度 | 权重 | 评分方式 |
|------|------|----------|
| 角色匹配 | 0.35 | 关键词命中（狼人→"刀/杀/队友"、预言家→"查验/金水/查杀"等），每次命中 +0.12 |
| 阶段匹配 | 0.20 | 关键词命中（night→"技能/查验/刀"、vote→"投票/放逐/归票"等），每次命中 +0.08 |
| 问题匹配 | 0.25 | 通用问题关键词（"证据不足/跟票/泄露/矛盾/事实"等），每次命中 +0.10 |
| 时效性 | 0.10 | >48h 未使用→满分，>24h→70%，>1h→30%，<1h→0% |
| 置信度 | 0.10 | `confidence × 0.10` |

**过滤**：分数 < `MIN_SCORE = 0.10` 的记忆被过滤。

**特殊规则**：`role_lessons` 中 `priority == "high"` 的条目即使低分也保留。

### 4.3 检索限制

- `self_lessons`：最多 3 条，按分数降序
- `role_lessons`：最多 3 条，双重排序（priority → score）
- `opponent_style_notes`：每个对手最多 1 条，按 games_observed 降序
- **全局上限 8 条**，超出时依次裁减 opponent → role → self

### 4.4 对手风格格式化

`_retrieve_opponent_style()` 将数值维度转为人类可读标签：
- aggression > 0.5 → "高攻击性"
- echo_tendency > 0.5 → "易跟风"
- vote_independence > 0.5 → "投票独立"
- agenda_initiation > 0.3 → "常主导议程"
- claim_tendency > 0.3 → "频繁跳身份"

---

## 五、记忆注入 Prompt 的流程

### 5.1 局内记忆 → User Prompt

`_build_memory_context()` (`agent_harness.py:480-560`) 是记忆到 Prompt 的桥接层：

```
MemoryState (结构化数据)
        ↓
_build_memory_context()
        ↓
自然语言段落（注入 user prompt）
```

生成的 prompt 片段示例：

```
=== 场上记忆（基于前序发言提取，你必须基于这些信息行动） ===

【场上已跳身份】
  - P3 跳【预言家】 [查验链: P5=好人/金水]
    原话: "我是预言家，昨晚验了P5是好人"

【当前指控关系】
  - P5 被 3 条指控（来自 P1, P3, P8）
    P1: "P5发言前后矛盾，很可疑"

【已验证事实】
  - player_2 翻牌确认: 狼人 (声明: 预言家, 不匹配)

【矛盾检测】
  - player_2 声称预言家，实际翻牌狼人

【投票历史】
  Day 1: P1→P5(reason: 发言矛盾), P3→P8, P5→P1
```

### 5.2 跨局记忆 → System Prompt

仅 `opponent_style_notes` 在 system prompt 中添加警告 (`agent_harness.py:456-458`)：

```python
opponent_style_notes = (obs.long_term_memory or {}).get("opponent_style_notes", [])
if opponent_style_notes:
    parts.append("- 历史对手风格记忆仅作发言习惯参考，属于非本局身份信息，不能作为身份判断依据")
```

**已知断点**：`self_lessons` 和 `role_lessons` 已通过 MemoryRetriever 检索并放入 `AgentObservation.long_term_memory`，但在 `_build_memory_context()` 中**未被格式化为 prompt 文本**。参见 `PROJECT_SUMMARY.md` 中"问题 2"。

---

## 六、局后记忆固化

### 6.1 MemoryConsolidator

`memory_consolidator.py` — 在 GameEngine 赛后调用 `AgentHarness.save_review_and_patches()` 触发：

```
ReviewEngine.review()  →  检出问题列表
        ↓
MemoryConsolidator.consolidate()
  ├── 1. _issue_to_lesson()      将每个 Review Issue 转化为可泛化 lesson
  │      过滤规则:
  │      - _contains_role_identity() → 拒绝（含"本局是狼人"等标记）
  │      - _is_generalizable() → 检查是否引用具体 player_id
  │      - 对胜利或关键行动有影响 → 必须
  │
  ├── 2. _extract_opponent_styles()  从 DecisionTrace 计算对手行为维度
  │      aggression / echo_tendency / claim_tendency /
  │      vote_independence / agenda_initiation / consistency
  │      → 写入 opponent_style_memory (带 do_not_use_as_identity_evidence)
  │
  ├── 3. 写入游戏摘要 + 指标
  │      recent_game_summaries (≤10) / metrics_history (≤20) / games_played++
  │
  └── 4. PersistentMemoryStore.save() → 磁盘 JSON
```

### 6.2 CrossGameReviewer

`cross_game_review.py` — 批量对局后的跨局趋势分析，解析所有 agent 的 memory 文件，输出到 `data/memory/cross_game_summary.json`。

---

## 七、记忆系统的安全机制

1. **身份泄露防护**：`_contains_role_identity()` 在 lesson 写入前过滤 "本局是狼人/预言家/女巫" 等身份标记
2. **对手风格保护**：`do_not_use_as_identity_evidence = True`，system prompt 明确警告 "不能作为身份判断依据"
3. **私有信息隔离**：`private_facts` 写入但不入 Prompt，仅用于 ReasoningPipeline 和 RolePolicy 的本地分析
4. **信息最小化**：`_build_memory_context` 仅展示摘要（每个目标最近 2 条证据、最近 5 条事实、按天分组投票）
5. **公开视角过滤**：前端 public 视角下不展示任何私有记忆内容

---

## 八、已知问题与改进方向

| 问题 | 严重度 | 描述 |
|------|--------|------|
| self_lessons/role_lessons 未注入 Prompt | **高** | 检索成功但未格式化到 prompt 文本中 |
| Lesson 噪声 | 中 | 重复 lesson 大量存在（Fallback 产生的 "LLM输出为空" 类 lesson） |
| 无语义压缩 | 中 | 超出容量上限时直接丢弃，而非压缩保留关键信息 |
| 双重持久化路径 | 低 | `data/memory/` vs `backend/data/memory/` 存在两份文件 |
| 缺少 Memory 评测指标 | 低 | 无 memory_hit_rate、lesson_diversity、contamination_rate 等指标 |

## 防串台
- `verified_fact`、`claim`、`suspicion_evidence`、`opponent_style` 分层处理。
- `opponent_style` 仅用于发言/讨论提示，不进入投票/击杀决策。
- `DISCUSSION` 事件会进入记忆更新链路。
