# 狼人杀多智能体系统 - 开发指南

## 一、项目架构

### 1.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                     狼人杀 Multi-Agent Arena                  │
├─────────────────────────────────────────────────────────────┤
│  前端层 (React)                                              │
│  ├── 观战UI (GameHeader, PlayerPanel, EventTimeline)        │
│  ├── 控制台 (ControlPanel, DebugLogPanel)                   │
│  └── 实时通信 (WebSocket Hook)                              │
├─────────────────────────────────────────────────────────────┤
│  API层 (FastAPI)                                            │
│  ├── REST API (游戏管理, 操作接口)                          │
│  └── WebSocket (实时状态推送)                               │
├─────────────────────────────────────────────────────────────┤
│  游戏引擎层                                                 │
│  ├── GameEngine (状态管理, 胜负裁决)                        │
│  ├── PhaseManager (阶段控制)                                │
│  └── RoleManager (角色分配)                                 │
├─────────────────────────────────────────────────────────────┤
│  Agent层                                                    │
│  ├── 6种角色Agent (狼人/预言家/女巫/猎人/守卫/平民)         │
│  ├── BaseAgent (基础类)                                     │
│  └── LLM集成 (决策生成)                                     │
├─────────────────────────────────────────────────────────────┤
│  通信层                                                     │
│  ├── MessageBus (消息总线)                                  │
│  └── InformationControl (信息隔离)                          │
├─────────────────────────────────────────────────────────────┤
│  自进化层                                                   │
│  ├── Analyzer (游戏分析)                                    │
│  ├── Optimizer (策略优化)                                   │
│  └── ExperienceStore (经验存储)                            │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 数据流向

```
用户操作 → 前端 → API → 游戏引擎 → Agent决策 → 状态更新 → WebSocket推送 → 前端更新
```

## 二、后端开发

### 2.1 目录结构

```
backend/src/
├── __init__.py
├── main.py              # 入口文件
├── agents/              # Agent模块
│   ├── __init__.py
│   ├── base_agent.py    # 基础Agent类
│   ├── werewolf_agent.py
│   ├── seer_agent.py
│   ├── witch_agent.py
│   ├── hunter_agent.py
│   ├── guard_agent.py
│   ├── villager_agent.py
│   └── llm_integration.py
├── api/                 # API接口
│   ├── __init__.py
│   └── app.py          # FastAPI应用
├── communication/       # 通信模块
│   ├── __init__.py
│   ├── message_bus.py
│   └── information_control.py
├── evolution/           # 自进化模块
│   ├── __init__.py
│   ├── analyzer.py
│   ├── optimizer.py
│   ├── experience_store.py
│   ├── leaderboard.py
│   └── evolution_manager.py
├── game/               # 游戏引擎
│   ├── __init__.py
│   ├── game_engine.py
│   ├── phase_manager.py
│   └── role_manager.py
└── logs/               # 日志模块
    ├── __init__.py
    └── game_logger.py
```

### 2.2 核心类说明

#### GameEngine

游戏主引擎，负责游戏状态管理和流程控制。

```python
class GameEngine:
    def __init__(self, logger, message_bus):
        self.state = GameState()
        self.phase_manager = PhaseManager()
        self.logger = logger
        self.message_bus = message_bus
    
    def initialize_game(self, player_ids, game_id):
        """初始化游戏，分配角色"""
        
    def advance_phase(self):
        """推进到下一阶段"""
        
    def process_night_actions(self):
        """处理夜晚行动"""
        
    def process_vote(self):
        """处理投票"""
        
    def check_game_end(self):
        """检查游戏是否结束"""
```

#### BaseAgent

所有角色Agent的基类。

```python
class BaseAgent:
    def __init__(self, agent_id, role, logger):
        self.agent_id = agent_id
        self.role = role
        self.logger = logger
        self.confidence = 0.5
    
    def observe(self, game_state):
        """观察游戏状态"""
        
    def decide(self, observations):
        """做出决策"""
        
    def speak(self):
        """公开发言"""
        
    def vote(self, candidates):
        """投票"""
```

### 2.3 添加新角色

1. 创建新的Agent类文件，例如 `my_role_agent.py`

```python
from .base_agent import BaseAgent
from ..game.role_manager import Role

class MyRoleAgent(BaseAgent):
    def __init__(self, agent_id, logger):
        super().__init__(agent_id, Role.MY_ROLE, logger)
    
    def decide(self, observations):
        # 实现决策逻辑
        return {
            'action': 'my_action',
            'target': 'target_player_id',
            'confidence': 0.8,
            'reasoning': '决策原因'
        }
```

2. 在 `api/app.py` 中注册

```python
def create_agent(player_id, role, logger):
    if role == Role.MY_ROLE:
        from .my_role_agent import MyRoleAgent
        return MyRoleAgent(player_id, logger)
    # ... 其他角色
```

### 2.4 添加新API接口

在 `api/app.py` 中添加：

```python
@app.post("/api/games/{game_id}/new_action")
async def new_action(game_id: str, param: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    # 业务逻辑
    
    # 广播更新
    await broadcast_game_state(game_id, 'new_event', {...})
    
    return {'success': True, 'data': ...}
```

### 2.5 LLM集成

使用 `llm_integration.py` 中的函数：

```python
from .llm_integration import get_llm_response

def my_decision_function(context):
    prompt = f"基于以下情况做出决策：{context}"
    response = get_llm_response(prompt, system_prompt="你是一个狼人杀高手")
    return parse_response(response)
```

## 三、前端开发

### 3.1 目录结构

```
frontend/src/
├── components/          # React组件
│   ├── AgentReasoningPanel.js
│   ├── ControlPanel.js
│   ├── DebugLogPanel.js
│   ├── GameEventTimeline.js
│   ├── GameHeader.js
│   ├── PhaseProgress.js
│   ├── PlayerCard.js
│   ├── PlayerPanel.js
│   ├── RightSideTabs.js
│   ├── SpeechBubble.js
│   ├── SpeechFeed.js
│   └── VoteStatsPanel.js
├── hooks/              # 自定义Hooks
│   └── useGameState.js
├── App.js              # 主应用
└── index.js            # 入口
```

### 3.2 组件规范

```jsx
import React from 'react';

const MyComponent = ({ prop1, prop2, onAction }) => {
  // 状态
  const [state, setState] = useState(null);
  
  // 副作用
  useEffect(() => {
    // 初始化逻辑
  }, []);
  
  // 回调函数
  const handleClick = () => {
    onAction(state);
  };
  
  return (
    <div className="bg-gray-800 rounded-lg p-4">
      <h2 className="text-white font-bold">组件标题</h2>
      {/* 内容 */}
    </div>
  );
};

export default MyComponent;
```

### 3.3 添加新组件

1. 在 `components/` 创建文件
2. 实现组件逻辑
3. 在 `App.js` 中导入使用

```jsx
// components/MyNewComponent.js
const MyNewComponent = ({ data }) => {
  return <div>{data}</div>;
};

export default MyNewComponent;

// App.js
import MyNewComponent from './components/MyNewComponent';

function App() {
  return (
    <div>
      <MyNewComponent data={someData} />
    </div>
  );
}
```

### 3.4 样式规范

使用 Tailwind CSS：

- 背景：`bg-gray-800`
- 文字：`text-white`, `text-gray-400`
- 边框：`border border-gray-700`
- 圆角：`rounded-lg`, `rounded-xl`
- 间距：`p-4`, `m-2`, `gap-2`
- 布局：`flex`, `grid`, `flex-col`

### 3.5 API调用

```javascript
const fetchGameState = async (gameId) => {
  try {
    const response = await fetch(`http://localhost:8000/api/games/${gameId}`);
    const data = await response.json();
    return data;
  } catch (error) {
    console.error('获取游戏状态失败:', error);
  }
};

const performAction = async (gameId, action, params) => {
  try {
    const response = await fetch(
      `http://localhost:8000/api/games/${gameId}/${action}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      }
    );
    return await response.json();
  } catch (error) {
    console.error('操作失败:', error);
  }
};
```

## 四、游戏规则实现

### 4.1 角色系统

```python
from enum import Enum

class Role(Enum):
    WEREWOLF = "werewolf"
    SEER = "seer"
    WITCH = "witch"
    HUNTER = "hunter"
    GUARD = "guard"
    VILLAGER = "villager"

class Team(Enum):
    WEREWOLF = "werewolf"
    VILLAGER = "villager"
```

### 4.2 夜晚流程

```python
def process_night(self):
    # 1. 狼人行动
    for wolf in self.get_role_players(Role.WEREWOLF):
        target = wolf.decide_night(self.state)
        self.set_night_kill(target)
    
    # 2. 预言家行动
    for seer in self.get_role_players(Role.SEER):
        target = seer.decide_night(self.state)
        result = self.check_player_role(target)
        seer.receive_result(target, result)
    
    # 3. 女巫行动
    # 4. 守卫行动
    
    # 5. 结算
    self.resolve_night()
```

### 4.3 投票流程

```python
def process_vote(self):
    votes = {}
    for player_id in self.get_alive_players():
        agent = self.get_agent(player_id)
        target = agent.vote(self.get_vote_candidates(player_id))
        votes[player_id] = target
    
    # 统计票数
    vote_counts = self.count_votes(votes)
    
    # 找出最高票
    eliminated = self.get_highest_vote(vote_counts)
    
    # 处理淘汰
    if eliminated:
        self.eliminate_player(eliminated)
```

## 五、测试规范

### 5.1 后端测试

```python
# tests/test_my_feature.py
import pytest
from src.game.game_engine import GameEngine

@pytest.fixture
def game_engine():
    logger = GameLogger()
    message_bus = MessageBus()
    return GameEngine(logger, message_bus)

def test_my_feature(game_engine):
    game_engine.initialize_game(['p1', 'p2'], 'test')
    # 测试逻辑
    assert result == expected
```

### 5.2 运行测试

```bash
cd backend
python3 -m pytest tests/ -v
```

### 5.3 API测试

```bash
# 健康检查
curl http://localhost:8000/api/health

# 开始游戏
curl -X POST "http://localhost:8000/api/games/start?player_count=12"
```

## 六、调试技巧

### 6.1 后端调试

```python
# 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 查看游戏状态
print(game_engine.state)

# 查看日志
import json
with open('logs/game_xxx.json') as f:
    logs = json.load(f)
```

### 6.2 前端调试

```javascript
// 启用React DevTools
// 使用console.log调试状态

// 查看WebSocket消息
const ws = new WebSocket('ws://localhost:8000/ws/games/xxx');
ws.onmessage = (event) => {
  console.log('Received:', JSON.parse(event.data));
};
```

## 七、常见问题

### 7.1 端口占用

```bash
# 查找占用端口的进程
lsof -i :8000
lsof -i :3000

# 杀掉进程
kill -9 <PID>
```

### 7.2 依赖安装失败

```bash
# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 清理缓存
pip cache purge
```

### 7.3 前端构建失败

```bash
# 清理并重新安装
rm -rf node_modules package-lock.json
npm install
```

## 八、性能优化

### 8.1 后端优化

- 使用异步API (`async/await`)
- 连接池复用数据库连接
- 缓存频繁访问的数据

### 8.2 前端优化

- 使用 `React.memo` 避免不必要的重渲染
- 懒加载组件 (`lazy`)
- 减少 WebSocket 消息频率

### 8.3 游戏引擎优化

- 批量处理玩家行动
- 增量更新游戏状态
- 使用事件驱动代替轮询

## 九、部署指南

### 9.1 Docker部署

```bash
# 构建镜像
docker-compose build

# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 9.2 生产环境配置

```yaml
# docker-compose.prod.yml
services:
  backend:
    environment:
      - DEBUG=false
      - LOG_LEVEL=INFO
    ports:
      - "8000:8000"
  
  frontend:
    environment:
      - REACT_APP_API_URL=https://api.example.com
```

## 十、版本更新

### 10.1 更新依赖

```bash
# 后端
pip install -r requirements.txt --upgrade

# 前端
npm update
```

### 10.2 数据库迁移

如果使用持久化存储，按照数据库迁移规范执行迁移脚本。

---

本指南会随项目发展持续更新。如有问题，请提交Issue。
