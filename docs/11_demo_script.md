# 狼人杀多智能体长期记忆 Demo — 演示脚本

**预计时长**: 6-8 分钟
**目标观众**: 技术评审 / 投资人 / 开发团队
**演示模式**: Live Demo（终端 + 浏览器）

---

## 时间线

| 分钟 | 环节 | 方式 |
|------|------|------|
| 0:00-0:30 | 项目概览 | 口头 + 架构图 |
| 0:30-1:30 | 引擎单局演示 | 终端 live |
| 1:30-2:30 | 50局批量 + 产出 | 终端 live |
| 2:30-3:30 | REST API 演示 | 浏览器 + curl |
| 3:30-5:30 | 前端展示台 | 浏览器 9 页 |
| 5:30-6:30 | 记忆系统 | 终端 + 前端 |
| 6:30-7:00 | 总结 + Q&A | 口头 |

---

## 环节 1 — 项目概览（0:00-0:30）

### 口播要点

> "这是一个基于多智能体的狼人杀长期记忆系统 Demo。6 个 AI Agent 分别扮演狼人、预言家、女巫、村民，在标准狼人杀规则下进行多局对战。系统记录每局的行为数据，构建玩家画像、行为模式和自我反思，形成跨局长期记忆。"

### 关键数字

- 6 Agent × 50 局 × 每局多轮交互
- 11 个 REST API 端点
- 9 页前端展示台
- 251 个测试用例，100% 通过率

---

## 环节 2 — 引擎单局演示（0:30-1:30）

### 操作

```bash
python3 scripts/run_one_game.py
```

### 预期输出

```
Seed: 34270
角色分配: player_0=werewolf, player_1=seer, player_2=villager,
          player_3=werewolf, player_4=witch, player_5=villager

游戏结束！胜者: wolf，总轮数: 1
```

### 讲解要点

1. 角色分配：2狼人 + 1预言家 + 1女巫 + 2村民
2. 游戏阶段：NIGHT_WOLF → NIGHT_SEER → NIGHT_WITCH → DAY_SPEECH → DAY_VOTE → GAME_OVER
3. 每个 Agent 根据角色做决策：狼人选目标刀人，预言家查验身份，女巫使用药水，投票阶段每人发言并投票
4. 每步生成事件日志，记录到 `outputs/games/game_001.json`

### 展示文件

```bash
cat outputs/games/game_001.json | python3 -m json.tool | head -40
```

---

## 环节 3 — 50局批量 + 产出（1:30-2:30）

### 操作

```bash
python3 scripts/run_50_games.py
```

### 预期输出

```
Experiment complete: exp_20260512_HHMMSS
  Total:   50
  Success: 50
  Failed:  0
  Good wins: 5 (10%)
  Wolf wins: 45 (90%)
  Avg rounds: 1.0
```

### 讲解要点

1. 50局全部成功，平均每局 < 0.1s
2. 狼人胜率 90% 是因为 HeuristicAgent 是规则驱动，不具备真实推理能力（这正是需要 LLM 的原因）
3. 前 10 局 cold start（无记忆），第 11 局起 memory_enabled

### 产出展示

```bash
ls outputs/games/ | wc -l          # 50 JSON
ls outputs/memory/                  # 3 files: profiles, patterns, reflections
ls outputs/reports/                 # final_report.md, memory_summary.md
ls outputs/metrics/                 # 50_games_metrics.json
```

---

## 环节 4 — REST API 演示（2:30-3:30）

### 启动服务

```bash
cd backend
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 &
```

### API 调用

```bash
# 健康检查
curl -s http://localhost:8000/health

# 50局对局列表
curl -s "http://localhost:8000/api/games?limit=3" | python3 -m json.tool

# 单局详情（30 events + 6 玩家状态）
curl -s http://localhost:8000/api/games/game_001

# 6个Agent统计
curl -s http://localhost:8000/api/agents

# Agent个人画像（4角色统计）
curl -s http://localhost:8000/api/agents/player_0/profile

# 记忆系统概览
curl -s http://localhost:8000/api/memory

# 指标摘要
curl -s http://localhost:8000/api/metrics/summary

# 最终报告
curl -s http://localhost:8000/api/reports/final

# Dashboard聚合（新增）
curl -s http://localhost:8000/api/dashboard
```

### 讲解要点

- FastAPI 自动生成 OpenAPI 文档：浏览器打开 `http://localhost:8000/docs`
- 所有数据来自 `outputs/` 目录的 JSON 文件
- 支持查询参数：limit、agent_id、category

---

## 环节 5 — 前端展示台（3:30-5:30）

### 启动

```bash
cd frontend
NEXT_PUBLIC_USE_MOCK=false npm run dev
# 浏览器: http://localhost:3000
```

### 页面导览（每页约30秒）

#### 5.1 Dashboard (`/`)

- 4 个统计卡片：已完成对局 / Agent总数 / 好人胜率 / 执行进度
- 胜负分布饼图 + 轮次柱状图
- 最近5局表格（含角色分配标签）
- 启动/暂停按钮

#### 5.2 对局记录 (`/games`)

- 50局列表，含胜负 Badge、轮次、角色、时长
- 搜索过滤对局 ID
- 好人胜/狼人胜 计数

#### 5.3 对局详情 (`/games/game_001`)

- 点击任意对局进入
- 完整事件时间线
- 角色分配卡片（含存活/死亡状态）
- 淘汰记录

#### 5.4 Agent 列表 (`/agents`)

- 6 Agent 卡片：胜率、总局数、偏好角色

#### 5.5 Agent 画像 (`/agents/player_0`)

- 4 角色统计（每角色的局数、胜场、胜率）
- 最近对局记录

#### 5.6 记忆系统 (`/memory`)

- 按 Agent 筛选的记忆条目列表
- 记忆分类：game_result / player_impression / strategy_insight / key_event / speech_pattern
- 重要性评分

#### 5.7 分析报告 (`/reports`)

- 综合统计：总局数、总轮次、好人/狼人胜率
- Agent 胜率排名表
- 角色分布饼图
- 阶段胜率变化折线图

#### 5.8 实验控制 (`/experiments`)

- 实验配置面板：总对局数、玩家数、角色、LLM 设置
- 启动/暂停/恢复控制

### 技术栈提示

- Next.js 14 + React 18 + TypeScript
- Tailwind CSS + shadcn/ui 组件库
- Recharts 图表库
- TanStack Query 数据获取
- 支持 Mock/真实 API 双模式切换

---

## 环节 6 — 记忆系统（5:30-6:30）

### 数据展示

```bash
# 玩家画像
cat outputs/memory/player_profiles.json | python3 -m json.tool | head -30

# 行为模式
cat outputs/memory/pattern_memory.json | python3 -m json.tool | head -20

# Agent自我反思
cat outputs/memory/agent_self_reflections.json | python3 -m json.tool | head -20
```

### 讲解要点

1. **PlayerProfile**: 每玩家的角色统计（胜率、存活轮数、投票准确率）
2. **PatternEntry**: 跨局行为模式（投票一致性、发言特征）
3. **SelfReflection**: Agent 对自身表现的文本反思
4. 当前为 JSON 文件存储，架构预留了 Chroma 向量数据库接口

---

## 环节 7 — 总结（6:30-7:00）

### 核心卖点

| 维度 | 当前状态 | 扩展方向 |
|------|----------|----------|
| Agent | HeuristicAgent 规则驱动 | LLM Agent (Anthropic SDK) |
| 记忆 | JSON 文件存储 | Chroma 向量检索 + RAG |
| 通信 | REST API | WebSocket 实时推送 |
| 画像 | 统计指标 | LLM 生成定性画像 |

### 收尾语

> "这个 Demo 展示了多智能体长期记忆系统的完整骨架：游戏引擎 → Agent决策 → 记忆存储 → API服务 → 展示台。下一步是将 Agent 从规则驱动升级为 LLM 驱动，将记忆从 JSON 升级为向量检索，实现真正的跨局学习能力。"

---

## 备用：快速验证命令

```bash
# 一键验证全部
pytest tests/ -q && \
python3 scripts/run_50_games.py && \
curl -s http://localhost:8000/health && \
cd frontend && npm run build
```

## 备用：Mock 模式启动

```bash
# 无需后端即可演示前端
cd frontend
NEXT_PUBLIC_USE_MOCK=true npm run dev
```
