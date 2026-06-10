# AI狼人杀多智能体系统 - 技术设计文档

## 1. 系统概述

本系统是一个基于多Agent协作框架的狼人杀游戏系统，能够实现AI智能体之间的自主博弈。系统包含完整的游戏引擎、多角色Agent、信息隔离机制、实时通信和自进化模块。

### 1.1 核心特性

- **多角色Agent**: 狼人、预言家、女巫、猎人、守卫、平民
- **信息隔离**: 严格的角色视角隔离机制
- **实时观战**: WebSocket实时推送游戏状态
- **自进化**: 对局分析、策略优化、经验积累
- **排行榜**: 支持不同Agent版本同台竞技

### 1.2 技术栈

| 分类 | 技术 | 版本 |
|------|------|------|
| 语言 | Python | 3.12+ |
| 框架 | FastAPI | 0.100+ |
| 前端 | React | 18+ |
| 数据库 | SQLite | 内置 |
| 部署 | Docker | 20+ |

---

## 2. 系统架构

### 2.1 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        前端观战UI                              │
│  ┌─────────────┐  ┌─────────────┐  ┌───────────────────────┐   │
│  │ 玩家列表    │  │ 事件日志    │  │ 操作面板             │   │
│  └──────┬──────┘  └──────┬──────┘  └──────────┬──────────┘   │
└─────────┼─────────────────┼───────────────────┼───────────────┘
          │                 │                   │
          ▼                 ▼                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                        REST API / WebSocket                   │
└─────────────────────────────┬─────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│    游戏引擎     │  │   通信模块      │  │   自进化模块    │
│ GameEngine     │  │ MessageBus     │  │ Evolution       │
│ PhaseManager   │  │ InfoControl    │  │ Analyzer        │
│ RoleManager    │  │                │  │ Optimizer       │
└───────┬────────┘  └───────┬────────┘  └───────┬────────┘
        │                   │                   │
        └───────────────────┼───────────────────┘
                            │
                            ▼
              ┌─────────────────────────┐
              │      Agent模块          │
              │ ┌─────┐ ┌─────┐ ┌─────┐│
              │ │狼人 │ │预言 │ │女巫 ││
              │ └─────┘ └─────┘ └─────┘│
              │ ┌─────┐ ┌─────┐ ┌─────┐│
              │ │猎人 │ │守卫 │ │平民 ││
              │ └─────┘ └─────┘ └─────┘│
              └─────────────────────────┘
```

### 2.2 模块职责

| 模块 | 职责 | 关键类/文件 |
|------|------|------------|
| 游戏引擎 | 游戏状态管理、回合控制、胜负裁决 | GameEngine, PhaseManager, RoleManager |
| Agent模块 | 角色决策逻辑、策略执行 | WerewolfAgent, SeerAgent, WitchAgent等 |
| 通信模块 | 消息总线、信息隔离 | MessageBus, InformationControl |
| 日志系统 | 结构化日志、对局记录 | GameLogger |
| 自进化模块 | 对局分析、策略优化、经验存储 | GameAnalyzer, StrategyOptimizer, ExperienceStore |
| API层 | RESTful接口、WebSocket通信 | FastAPI |
| 前端 | 实时观战界面 | React |

---

## 3. 核心数据模型

### 3.1 角色定义

| 角色 | 数量 | 阵营 | 能力 |
|------|------|------|------|
| 狼人 | 4 | 狼人阵营 | 每晚刀杀一名玩家 |
| 预言家 | 1 | 好人阵营 | 每晚查验一名玩家身份 |
| 女巫 | 1 | 好人阵营 | 解药和毒药各一瓶 |
| 猎人 | 1 | 好人阵营 | 被投票出局可开枪 |
| 守卫 | 1 | 好人阵营 | 每晚守护一名玩家 |
| 平民 | 4 | 好人阵营 | 无特殊能力 |

### 3.2 游戏状态

```python
class GameState:
    players: Dict[str, Player]      # 玩家状态
    witch_has_potion: bool          # 女巫毒药
    witch_has_antidote: bool        # 女巫解药
    guard_last_target: str          # 守卫上次守护目标
    hunter_has_shoot: bool          # 猎人是否可开枪
    night_kill_target: str          # 夜晚刀杀目标
    night_heal_target: str          # 夜晚解药目标
    night_poison_target: str        # 夜晚毒药目标
    night_guard_target: str         # 夜晚守护目标
    night_seer_target: str          # 夜晚查验目标
    seer_results: Dict[str, Role]    # 预言家查验结果
    votes: Dict[str, str]           # 投票结果
    eliminated_players: List[str]   # 出局玩家
```

### 3.3 游戏阶段

```python
class GamePhase(Enum):
    NIGHT = "night"           # 夜晚阶段
    DAY = "day"               # 白天阶段
    VOTE = "vote"             # 投票阶段
    JUDGEMENT = "judgement"   # 裁决阶段
    GAME_OVER = "game_over"   # 游戏结束

class NightPhase(Enum):
    WEREWOLF_ACTION = "werewolf_action"
    SEER_ACTION = "seer_action"
    WITCH_ACTION = "witch_action"
    GUARD_ACTION = "guard_action"
    NIGHT_RESOLVE = "night_resolve"
```

---

## 4. API接口设计

### 4.1 游戏管理

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | /api/games/start | 开始新游戏 |
| GET | /api/games | 获取游戏列表 |
| GET | /api/games/{game_id} | 获取游戏状态 |
| DELETE | /api/games/{game_id} | 结束游戏 |

### 4.2 游戏操作

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | /api/games/{game_id}/advance | 推进阶段 |
| POST | /api/games/{game_id}/night/action | 夜晚行动 |
| POST | /api/games/{game_id}/vote | 投票 |

### 4.3 AI操作

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | /api/games/{game_id}/ai/act | AI夜晚行动 |
| POST | /api/games/{game_id}/ai/speak | AI发言 |
| POST | /api/games/{game_id}/ai/vote | AI投票 |

### 4.4 日志与分析

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | /api/games/{game_id}/logs | 获取游戏日志 |

### 4.5 WebSocket

| 路径 | 描述 |
|------|------|
| /ws/games/{game_id} | 实时游戏状态推送 |

---

## 5. 信息隔离机制

### 5.1 设计原则

1. **严格隔离**: 不同阵营Agent不能直接通信
2. **有限共享**: 同阵营Agent可共享部分信息
3. **视角差异**: 每个角色有独特的信息获取渠道

### 5.2 信息获取规则

| 角色 | 可获取信息 |
|------|-----------|
| 狼人 | 狼队友身份、存活玩家、出局玩家 |
| 预言家 | 查验结果、存活玩家、出局玩家 |
| 女巫 | 用药状态、存活玩家、出局玩家 |
| 猎人 | 开枪状态、存活玩家、出局玩家 |
| 守卫 | 守护状态、存活玩家、出局玩家 |
| 平民 | 存活玩家、出局玩家 |

### 5.3 消息过滤

```python
class InformationControl:
    def filter_message(player_id: str, message: Message) -> bool:
        # 根据玩家角色过滤消息
        # 狼人可见狼队友通信
        # 好人阵营可见公共消息
        # 禁止跨阵营信息泄露
```

---

## 6. 自进化模块

### 6.1 进化流程

```
对局执行 → 数据记录 → 分析评估 → 策略优化 → 再对局
     ↓          ↓          ↓          ↓
   GameEngine  Logger    Analyzer  Optimizer
```

### 6.2 评估指标

| 指标 | 说明 | 计算方式 |
|------|------|----------|
| 胜率 | 阵营获胜概率 | 获胜局数/总局数 |
| 生存时间 | Agent存活轮数 | 存活回合数 |
| 信息利用率 | 关键信息使用程度 | 正确判断次数 |
| 发言影响力 | 发言对投票影响 | 拉票成功率 |

### 6.3 策略优化

```python
class StrategyOptimizer:
    def optimize_agent(agent: Agent, analysis: Dict) -> None:
        # 根据分析结果优化Agent策略
        # 调整击杀优先级、查验策略、用药策略等
    
    def optimize_strategy_template(role: str, analysis: Dict) -> Dict:
        # 优化角色策略模板
        # 根据胜率调整策略参数
```

---

## 7. 部署架构

### 7.1 Docker Compose

```yaml
services:
  backend:
    ports: ["8000:8000"]
    volumes: [logs, experience_data, evolution_data]
  
  frontend:
    ports: ["3000:3000"]
    depends_on: [backend]
  
  nginx:
    ports: ["80:80", "443:443"]
    depends_on: [backend, frontend]
```

### 7.2 网络架构

```
用户浏览器 ←→ Nginx ←→ Frontend ←→ Backend
                           ↓              ↓
                        WebSocket      日志/数据
```

---

## 8. 安全性

### 8.1 信息隔离

- 使用消息过滤确保Agent只能获取其角色应有的信息
- 禁止LLM"幻觉"泄露信息
- 动态权限管理

### 8.2 API安全

- 输入验证和清理
- 速率限制
- 错误处理和日志记录

### 8.3 数据保护

- 日志文件安全存储
- 经验数据加密
- 定期备份

---

## 9. 性能优化

### 9.1 LLM调用优化

- 缓存机制
- 批量处理
- 规则引擎降级

### 9.2 对局速度

- 异步处理
- 并行计算
- 状态缓存

---

## 10. 测试策略

### 10.1 测试类型

| 类型 | 覆盖范围 |
|------|----------|
| 单元测试 | 各模块独立测试 |
| 集成测试 | 多Agent协作测试 |
| 端到端测试 | 完整对局流程 |
| 压力测试 | 连续多局对战 |

### 10.2 测试用例

- 角色分配测试
- 游戏流程测试
- Agent通信测试
- 胜负裁决测试
- API接口测试

---

## 附录

### A. 项目目录结构

```
backend/
├── src/
│   ├── agents/          # Agent实现
│   ├── game/            # 游戏引擎
│   ├── communication/   # 通信模块
│   ├── evolution/       # 自进化模块
│   ├── logs/            # 日志系统
│   └── api/             # API接口
├── tests/               # 测试用例
├── logs/                # 日志文件
└── requirements.txt     # 依赖配置

frontend/
├── src/
│   ├── components/      # React组件
│   ├── hooks/           # 自定义hooks
│   └── App.js          # 主应用
└── package.json         # 依赖配置
```

### B. 事件类型

| 事件 | 描述 |
|------|------|
| game_start | 游戏开始 |
| night_action | 夜晚行动 |
| vote | 投票 |
| phase_change | 阶段变化 |
| night_end | 夜晚结束 |
| vote_end | 投票结束 |
| speech | 玩家发言 |
| game_end | 游戏结束 |