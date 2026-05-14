# P0 执行计划：狼人杀多智能体长期记忆 Demo

> **冻结声明：** 本文档基于 docs/01 ~ docs/06 的最终 P0 范围。不再扩展需求。
> P1/P2 任务不在本计划覆盖范围内。—— 2026-05-12

## 0. 前置条件

在执行任何 Session 之前，先完成：

```bash
mkdir -p /Users/canghai/collaborationfile/wolf/backend
mkdir -p /Users/canghai/collaborationfile/wolf/data/{games,profiles,chroma}
touch /Users/canghai/collaborationfile/wolf/.env
```

所有 Session 默认从仓库根目录 `/Users/canghai/collaborationfile/wolf` 开始。

---

## Session 1：P0-1 — 项目骨架与数据模型

### 任务描述

创建后端项目脚手架、配置管理系统、所有数据模型、数据持久化层、测试框架。

### 允许修改的目录

```
backend/
├── config/          ← 新建
├── models/          ← 新建
├── storage/         ← 新建
├── main.py          ← 新建
└── requirements.txt ← 新建
tests/
├── conftest.py      ← 新建
├── unit/
└── integration/
data/                ← 仅创建目录结构
.env                 ← 创建 .env 模板
```

### 禁止修改的目录

```
game_engine/      # P0-2 的领地
agents/           # P0-3 的领地
memory/           # P0-4 的领地
profiling/        # P0-6 的领地
ws/               # P0-2.5 的领地
api/              # P0-5 的领地
frontend/         # P2-1 的领地
```

### 关键约束

- `models/events.py` 是唯一的事件模型定义点。`ws/events.py` 不存在——WebSocket 模块直接 import `models/events`
- `agents/` 目录不包含 `role_agents.py`，角色差异通过 `base_agent.py` 的 `role` 属性 + `prompts.py` 实现
- `storage/base.py` 定义抽象基类，`storage/game_repo.py` 使用 aiosqlite（异步 SQLite）
- Pydantic v2 + `pydantic-settings`（`BaseSettings` 从此包导入）
- `.env` 模板包含 02_tech_stack.md 2.6 节定义的所有配置项

### 验收命令

```bash
# 1. 服务启动
cd backend && uvicorn main:app --port 8000 &
sleep 2
curl -s http://localhost:8000/health | python -c "import sys,json; d=json.load(sys.stdin); assert d['status']=='ok'"
kill %1

# 2. Pydantic 模型校验
cd backend && python -c "
from models.game import Game, Round, PlayerState, GameResult
from models.agent import AgentConfig, AgentDecision
from models.memory import MemoryEntry, MemoryQuery
from models.profile import PlayerProfile, PhaseProfile
from models.events import GameStartEvent, SpeechEvent, VoteEvent, GameEndEvent
print('All models OK')
"

# 3. 配置加载
cd backend && python -c "
from config.settings import Settings
s = Settings()
assert s.PORT == 8000
print('Settings OK')
"

# 4. 持久化层
cd backend && python -c "
import asyncio
from storage.game_repo import GameRepo
async def test():
    repo = GameRepo('../../data/games/test.db')
    await repo.save({'game_id': 'test-1', 'result': 'good_wins'})
    record = await repo.get('test-1')
    assert record['result'] == 'good_wins'
    print('Repo OK')
asyncio.run(test())
"

# 5. 测试框架
cd backend && python -m pytest tests/ -v --collect-only
```

### 集成顺序

本 Session 是基础层，所有后续 Session 都依赖它。完成后立即进入 Session 2。

---

## Session 2：P0-2 — 游戏引擎 + P0-2.5 — WebSocket

### 任务描述

实现狼人杀游戏引擎（含完整状态机）和 WebSocket 基础设施。

### 允许修改的目录

```
backend/
├── game_engine/        ← P0-2：新建
│   ├── __init__.py
│   ├── engine.py       # 核心引擎（状态机、规则）
│   ├── adapter.py      # 统一接口封装
│   ├── models.py       # 游戏专用模型（Action, GameState 等）
│   └── orchestrator.py # 流程编排
├── ws/                 ← P0-2.5：新建
│   ├── __init__.py
│   ├── connection_manager.py
│   └── broadcast.py
└── main.py             ← 追加 WS 路由注册
tests/
├── unit/
│   └── test_engine.py  ← 新建
└── integration/
    └── test_ws.py      ← 新建
```

### 禁止修改的目录

```
agents/           # P0-3 的领地
memory/           # P0-4 的领地
profiling/        # P0-6 的领地
api/              # P0-5 的领地
config/           # 只读，不修改
models/           # 只读，不修改（仅 game_engine/models.py 可扩展）
storage/          # 只读，不修改
```

### 关键约束

- 引擎是纯逻辑模块，不依赖 LLM。提供 step-by-step 接口供外部（P0-3 Agent 管理器）注入决策
- 回合编号从 1 开始（第 1 轮 = 第 1 个夜晚+白天）
- 胜负判定：好人存活数 ≤ 狼人存活数 → 狼人胜；所有狼人出局 → 好人胜
- P0-2.5 的 `ws/` 目录不建立 `events.py`，直接 `from models.events import *`
- WS 推送：广播所有事件到所有已连接客户端，不做按客户端过滤
- 附加进度类事件：`schedule_progress`、`schedule_paused`、`schedule_resumed`、`schedule_error`（与 P0-5 约定）

### 验收命令

```bash
# 1. 引擎单元测试
cd backend && python -m pytest tests/unit/test_engine.py -v

# 2. 引擎自洽性：用固定规则决策跑 10 局
cd backend && python -c "
from game_engine.engine import GameEngine
# 分别跑 10 局，统计胜负分布
good_wins = 0
for i in range(10):
    engine = GameEngine()
    # 用随机策略代替代理（测试用）
    result = engine.run_with_random_agents()
    if result['winner'] == 'good':
        good_wins += 1
print(f'Good wins: {good_wins}/10')
# 不做通过/失败断言，仅验证不崩溃
"

# 3. WebSocket 连接测试
cd backend && python -m pytest tests/integration/test_ws.py -v

# 4. WS 手动测试
# 启动服务后，用 websocat 连接：
# websocat ws://localhost:8000/ws/game
```

### 集成顺序

Session 1 完成后，可立即开始。完成后进入 Session 3（P0-3 需要引擎接口）。

---

## Session 3：P0-3 — Agent 基础系统

### 任务描述

实现 6 个 Agent 的 LLM 驱动决策系统，包括 Prompt 组装、LLM 客户端、Agent 管理器、Mock 模式。

### 允许修改的目录

```
backend/
├── agents/             ← 新建
│   ├── __init__.py
│   ├── base_agent.py
│   ├── llm_client.py   # 含 MockLLMClient
│   ├── prompts.py
│   └── manager.py
├── main.py             ← 追加 Agent 相关路由（可选）
└── .env                ← 追加 LLM 配置项
tests/
├── unit/
│   └── test_agent.py   ← 新建
├── integration/
│   └── test_agent_engine.py ← 新建
└── mock_llm.py         ← 新建（Mock LLM 客户端）
```

### 禁止修改的目录

```
game_engine/       # 只读
ws/                # 只读
memory/            # P0-4 的领地
profiling/         # P0-6 的领地
api/               # P0-5 的领地
config/            # 只读
models/            # 只读
storage/           # 只读
```

### 关键约束

- **MockLLMClient 是必选项**：在 `tests/mock_llm.py` 实现，不调用真实 API，返回预设 JSON 响应。`agents/llm_client.py` 的构造函数通过 `mock: bool = False` 切换
- 真实 LLM 调用必须解耦：`AgentManager` 注入 `LLMClient`，不直接依赖具体实现
- 狼人夜间协商：两狼各自独立调用 LLM → 各自出目标 → 程序层合并（目标一致则执行，不一致则按记忆中的优先级合并）
- 发言按照 player_0 → player_5 固定顺序
- 6 个 Agent 对应 6 个固定 ID，50 局不变
- 验收条件：`Agent 管理器正确分发角色信息，无信息泄漏` 是指 agent.known_info 字典中不应含无权查看的字段

### 验收命令

```bash
# 1. Agent 单元测试（Mock 模式，不调真实 API）
cd backend && python -m pytest tests/unit/test_agent.py -v

# 2. Agent + 引擎联调（Mock 模式，1 局）
cd backend && python -m pytest tests/integration/test_agent_engine.py -v

# 3. 信息泄漏检查（Mock 模式）
cd backend && python -c "
from agents.manager import AgentManager
from tests.mock_llm import MockLLMClient
# 创建 6 Agent，检查已知信息边界
mgr = AgentManager(llm_client=MockLLMClient())
agent = mgr.get_agent('player_0')
agent.set_role('villager')
# 断言：村民不应知道狼队友
assert 'wolf_teammate' not in agent.known_info
print('No info leak: OK')
"

# 4. 降级测试（Mock 模式模拟超时/格式错误）
cd backend && python -c "
from agents.llm_client import LLMClient
client = LLMClient(mock=True)
# 模拟超时场景
client.set_mock_response(timeout=True)
result = client.call(...)
assert result.action == 'vote' and result.target is None  # 默认弃权
print('Degradation OK')
"
```

### 集成顺序

Session 1 + Session 2 完成后可开始。Mock 模式下可不依赖真实 API Key。完成后进入 Session 4。

---

## Session 4：P0-4 — 记忆系统

### 任务描述

实现基于 Chroma 的向量记忆存储、检索、每局后记忆生成和压缩。

### 允许修改的目录

```
backend/
├── memory/             ← 新建
│   ├── __init__.py
│   ├── vector_store.py
│   ├── schemas.py
│   ├── summarizer.py
│   └── memory_manager.py
└── requirements.txt    ← 追加 chromadb
tests/
├── unit/
│   └── test_memory.py  ← 新建
└── integration/
    └── test_memory_pipeline.py ← 新建
data/chroma/            ← Chroma 持久化目录
```

### 禁止修改的目录

```
game_engine/       # 只读
ws/                # 只读
agents/            # 只读（调用 Agent LLM 做记忆总结时需 import，但不修改）
profiling/         # P0-6 的领地
api/               # P0-5 的领地
config/            # 只读
models/            # 只读
storage/           # 只读
```

### 关键约束

- Chroma 使用 `all-MiniLM-L6-v2`（内置默认），接受 MVP 阶段中文检索质量有限。不替换为中文模型以控制范围
- `importance` 字段采用规则赋值：按分类预定义基础分 + 时间衰减（每局 -0.1，最低 1），不存在通过 LLM 动态评分的路径
- 每局后记忆生成调用 LLM（复用 P0-3 的 `LLMClient`），不是 Mock 模式
- 记忆压缩触发条件：单 Agent 记忆超过 200 条 → 调用 LLM 对 `importance < 5` 的记忆做合并压缩
- `memory_manager.py` 不直接依赖 `agents/manager.py`，而是接收通用的 `trajectory: dict` 参数

### 验收命令

```bash
# 1. 记忆单元测试
cd backend && python -m pytest tests/unit/test_memory.py -v

# 2. 记忆流水线集成测试（需要 Mock Agent 轨迹）
cd backend && python -m pytest tests/integration/test_memory_pipeline.py -v

# 3. 手动验证 Chroma 检索
cd backend && python -c "
from memory.vector_store import VectorStore
store = VectorStore()
store.add('agent_1', '玩家 3 在发言中频繁转移话题，怀疑是狼人', {'game_id': 1, 'category': 'player_impression'})
results = store.search('谁是狼人', agent_id='agent_1', top_k=3)
assert len(results) > 0
print(f'Found {len(results)} results')
"

# 4. 重要性衰减计算
cd backend && python -c "
from memory.schemas import MemoryEntry
from datetime import datetime, timedelta
# 验证 importance 随 game_id 衰减
entry = MemoryEntry(agent_id='test', game_id=1, category='game_result', content='test', importance=10, timestamp=datetime.now())
assert entry.importance == 10  # 刚写入
# 模拟 30 局后检索
from memory.memory_manager import compute_effective_importance
assert compute_effective_importance(10, 30) < 10
assert compute_effective_importance(10, 100) >= 1  # 不跌破底线
print('Importance decay OK')
"
```

### 集成顺序

Session 3（P0-3 Agent）完成后可开始。需要 Agent 系统的 LLMClient 做记忆总结。完成后进入 Session 5。

---

## Session 5：P0-5 — 50 局编排 + REST API

### 任务描述

实现 REST API 路由层、50 局游戏编排器、进度管理，集成所有已有模块（引擎 + Agent + 记忆 + WS）。

### 允许修改的目录

```
backend/
├── api/                ← 新建
│   ├── __init__.py
│   ├── game.py
│   ├── agents.py
│   ├── schedule.py
│   └── memory.py
├── main.py             ← 追加所有 API 路由
└── game_engine/
    └── scheduler.py    ← 新建（编排器）
tests/
└── integration/
    └── test_scheduler.py ← 新建
data/
├── schedule_progress.json ← 运行时生成（编排器写入）
└── games/                 ← 编排器写入游戏记录
```

### 禁止修改的目录

```
agents/            # 只读
memory/            # 只读
profiling/         # P0-6 的领地
ws/                # 只读
config/            # 只读
models/            # 只读
storage/           # 只读，通过接口调用
```

### 关键约束

- **暂停粒度：仅支持局间暂停**。编排器在每局开始前检查暂停标志（`asyncio.Event`），暂停时等待恢复信号。无法在局中暂停
- **崩溃恢复：每局完成后写 `schedule_progress.json`**（当前局号 + 已完成局列表）。重启后从断点继续
- **失败容忍：** 单局失败 → 跳过 → 记录到 error 日志 → 继续下一局
- **进度持久化格式：** `{"current_game": 12, "completed": [0,1,2,...,11], "status": "running", "started_at": "..." }`
- **结构化日志：** 编排器写入 `data/games/game_{id}.json`（完整记录），`data/games/summary.jsonl`（每局一行摘要）
- Scheduler 通过 `POST /api/schedule/start` 启动（FastAPI 后台任务 `asyncio.create_task`）
- 10 局触发阶段性画像（调用 P0-6 接口），50 局触发最终画像
- Token 统计：编排器会话内累计

### 验收命令

```bash
# 1. API 端点测试
cd backend && python -m pytest tests/integration/test_scheduler.py -v

# 2. REST API curl 验收
# 启动服务后：
curl -s http://localhost:8000/health
curl -s http://localhost:8000/api/agents | python -c "import sys,json; d=json.load(sys.stdin); assert len(d)==6"
curl -s -X POST http://localhost:8000/api/schedule/start -H 'Content-Type: application/json' -d '{"total_games": 5}'  # 验证 5 局

# 3. 进度持久化验证
curl -s http://localhost:8000/api/schedule/status | python -c "import sys,json; d=json.load(sys.stdin); print(d)"

# 4. 游戏记录完整性
ls -la data/games/ | wc -l  # 应有 N 个 .json 文件
cat data/games/summary.jsonl | wc -l  # 应有 N 行
```

### 集成顺序

Session 2/2.5/3/4 全部完成后可开始。这是 P0 的最顶层集成点，所有模块在此聚合。

---

## Session 6：P0-6 — 画像引擎

### 任务描述

实现统计分析指标计算、LLM 驱动的画像生成、阶段性画像和最终画像输出。

### 允许修改的目录

```
backend/
├── profiling/          ← 新建
│   ├── __init__.py
│   ├── metrics.py
│   ├── generator.py
│   └── templates.py
└── main.py             ← 追加画像查询 API（如 P0-5 未加）
tests/
├── unit/
│   └── test_metrics.py ← 新建
└── integration/
    └── test_profiling.py ← 新建
data/profiles/          ← 画像输出目录
```

### 禁止修改的目录

```
game_engine/       # 只读
ws/                # 只读
agents/            # 只读
memory/            # 只读（调用检索，不修改存储逻辑）
api/               # 只读（在已有路由上追加，不修改现有端点）
config/            # 只读
models/            # 只读
storage/           # 只读
```

### 关键约束

- MVP 不输出 `behavioral_profile` 5 维评分（aggression/deception 等 LLM 主观打分不可验证）
- `metrics.py` 纯统计计算，不调用 LLM
- `generator.py` 调用 LLM 分析记忆，生成 `notable_patterns` 和 `improvement_summary` 两个文本字段
- 画像输出格式：JSON 文件，包含 `role_stats` / `improvement_curve` / `notable_patterns`
- 阶段性画像（每 10 局）和最终画像（50 局）使用同一套 generator，区别在于输入的记忆范围
- 画像中的统计数字必须与 `storage/game_repo.py` 中的游戏记录一致。验收时抽查 3 局比对

### 验收命令

```bash
# 1. 统计指标单元测试
cd backend && python -m pytest tests/unit/test_metrics.py -v

# 2. 画像生成集成测试
cd backend && python -m pytest tests/integration/test_profiling.py -v

# 3. 画像数据一致性验证
cd backend && python -c "
from profiling.metrics import compute_stats
from storage.game_repo import GameRepo
import asyncio

async def verify():
    repo = GameRepo('../../data/games/test.db')
    games = await repo.get_all()  # 取 10 局
    stats = compute_stats('player_0', games)
    # 抽查：role_stats 中的游戏次数之和 = total_games
    total = sum(r['games'] for r in stats['role_stats'].values())
    assert total == len(games), f'{total} != {len(games)}'
    print('Stats consistent OK')

asyncio.run(verify())
"
```

### 集成顺序

Session 5（P0-5 50 局编排）完成后可开始。P0-5 编排器会调用画像引擎的接口，所以 Session 5 需要知道 P0-6 的接口签名（可以提前约定）。

---

## P0 集成总览

```
Session 1 (P0-1)  ─── 基础层 ───┐
                                 ├──→ Session 3 (P0-3) ──→ Session 4 (P0-4) ──┐
Session 2 (P0-2/P0-2.5) ── 引擎/WS ─┘                                         │
                                                                              │
                                                                              ▼
                                                                    Session 5 (P0-5)
                                                                        │
                                                                        ▼
                                                                    Session 6 (P0-6)
```

### 可并行化的 Session

| Session 对 | 条件 |
|-----------|------|
| Session 2 与 Session 1 部分并行 | Session 2 开始前至少需要 P0-1 的 models/ 目录完成 |
| Session 4 与 Session 2 的后半段 | 如果 Session 2 的 engine 测试已完成，Session 4 可先写 vector_store（不依赖 Agent） |

> 不建议过度并行化。P0 总共 6 个 Session，按顺序执行风险更低。

### 每个 Session 结束后的集成检查点

| Session | 检查点 |
|---------|--------|
| 1 | `uvicorn` 启动 + `/health` 返回 200 + `pytest` 跑通 |
| 2 | 引擎 10 局随机跑通 + WS 连接测试通过 |
| 3 | Mock 模式 1 局 Agent 驱动跑通 + 信息泄漏检查通过 |
| 4 | 1 局后 6 份记忆写入 + 检索返回相关结果 |
| 5 | 5 局 Mock 模式跑通 + REST API 全部端点可调用 |
| 6 | 10 局画像生成 + 统计数据与游戏记录一致 |

### 不在此计划内的 P1/P2

| 任务 | 不在 P0 范围的理由 |
|------|-------------------|
| P1-1 角色策略增强 | P0-3 基础策略已足够跑通 |
| P1-2 向量检索增强 | P0-4 基础检索已可用 |
| P1-3 游戏日志增强 | P0-5 结构化日志 + summary.jsonl 已覆盖核心需求 |
| P2-1 前端 | 纯后端可演示版本即 Demo 通过 |
