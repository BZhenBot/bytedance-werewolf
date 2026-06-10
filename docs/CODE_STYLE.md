# 狼人杀多智能体系统 - 代码规范

## 一、Python 代码规范 (后端)

### 1.1 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| 类名 | CapWords | `class GameEngine` |
| 函数名 | snake_case | `def initialize_game` |
| 变量名 | snake_case | `player_id`, `game_state` |
| 常量 | UPPER_SNAKE | `MAX_PLAYERS = 12` |
| 私有变量 | _leading_underscore | `_private_var` |
| 模块名 | snake_case | `game_engine.py` |

### 1.2 文件结构

```python
"""
模块文档字符串
描述模块的功能、用法和示例
"""

# 标准库导入
import os
import json
from typing import Dict, List, Optional

# 第三方库导入
from fastapi import FastAPI

# 本地模块导入
from .base_agent import BaseAgent
from ..game.role_manager import Role


class MyClass:
    """类的文档字符串"""
    
    def __init__(self, param1: str, param2: int = 10):
        """
        初始化方法
        
        Args:
            param1: 参数1描述
            param2: 参数2描述，默认10
        """
        self.param1 = param1
        self.param2 = param2
        self._private_attr = None
    
    def my_method(self, arg1: Dict) -> Optional[str]:
        """
        方法的文档字符串
        
        Args:
            arg1: 参数描述
        
        Returns:
            返回值描述
        
        Raises:
            ValueError: 当xxx时抛出
        """
        if not arg1:
            return None
        return "result"
    
    def _private_method(self):
        """私有方法"""
        pass


# 模块级函数
def module_function(data: List[int]) -> int:
    """
    模块级函数的文档字符串
    
    Args:
        data: 数据列表
    
    Returns:
        计算结果
    """
    return sum(data)


# 常量定义
MAX_RETRIES = 3
DEFAULT_TIMEOUT = 30
```

### 1.3 类型注解

```python
from typing import Dict, List, Optional, Any, Union, Tuple
from enum import Enum

class Role(Enum):
    WEREWOLF = "werewolf"
    VILLAGER = "villager"

# 函数类型注解
def process_game(game_id: str, players: List[str]) -> Dict[str, Any]:
    """处理游戏"""
    pass

def get_player_info(player_id: str) -> Optional[Dict[str, Any]]:
    """获取玩家信息，可能返回None"""
    pass

def vote_action(voter: str, target: str) -> Tuple[bool, str]:
    """投票操作"""
    return True, "success"
```

### 1.4 异常处理

```python
class GameError(Exception):
    """游戏相关异常基类"""
    pass

class InvalidPhaseError(GameError):
    """无效阶段异常"""
    pass

class PlayerNotFoundError(GameError):
    """玩家不存在异常"""
    pass

def safe_operation(func):
    """安全的操作装饰器"""
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except GameError as e:
            logger.error(f"游戏错误: {e}")
            return {'error': str(e)}
        except Exception as e:
            logger.error(f"未知错误: {e}")
            return {'error': '内部错误'}
    return wrapper
```

### 1.5 日志记录

```python
import logging

logger = logging.getLogger(__name__)

def my_function(param: str):
    """带日志的函数"""
    logger.info(f"开始执行，参数: {param}")
    
    try:
        result = do_something(param)
        logger.info(f"执行成功，结果: {result}")
        return result
    except Exception as e:
        logger.error(f"执行失败: {e}", exc_info=True)
        raise
```

---

## 二、JavaScript/React 代码规范 (前端)

### 2.1 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| 组件名 | PascalCase | `GameHeader` |
| 函数组件 | PascalCase | `function PlayerCard()` |
| 组件文件 | PascalCase | `PlayerCard.js` |
| 工具函数 | camelCase | `formatTime()` |
| 常量 | UPPER_SNAKE | `MAX_PLAYERS` |
| CSS类 | kebab-case | `text-center` |

### 2.2 组件结构

```jsx
import React, { useState, useEffect } from 'react';
import PropTypes from 'prop-types';

/**
 * 组件名称
 * 
 * @description 组件的详细描述
 * @param {Object} props - 组件属性
 * @param {string} props.title - 标题
 * @param {Array} props.items - 项目列表
 * @param {Function} props.onSelect - 选择回调
 */
const MyComponent = ({ title, items = [], onSelect }) => {
  // 状态定义
  const [activeIndex, setActiveIndex] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  
  // 副作用
  useEffect(() => {
    // 初始化逻辑
    setIsLoading(true);
    fetchData().then(() => setIsLoading(false));
    
    // 清理函数
    return () => {
      // 清理逻辑
    };
  }, []); // 依赖数组
  
  // 回调函数
  const handleClick = (item, index) => {
    setActiveIndex(index);
    onSelect?.(item);
  };
  
  // 渲染函数
  const renderItem = (item, index) => (
    <div 
      key={item.id}
      className={`p-4 ${index === activeIndex ? 'bg-blue-500' : 'bg-gray-700'}`}
      onClick={() => handleClick(item, index)}
    >
      <span className="text-white">{item.name}</span>
    </div>
  );
  
  // 主渲染
  if (isLoading) {
    return <div className="text-center">加载中...</div>;
  }
  
  return (
    <div className="container mx-auto">
      <h2 className="text-xl font-bold mb-4">{title}</h2>
      <div className="space-y-2">
        {items.map(renderItem)}
      </div>
    </div>
  );
};

MyComponent.propTypes = {
  title: PropTypes.string.isRequired,
  items: PropTypes.arrayOf(PropTypes.shape({
    id: PropTypes.string,
    name: PropTypes.string
  })),
  onSelect: PropTypes.func
};

MyComponent.defaultProps = {
  items: [],
  onSelect: null
};

export default MyComponent;
```

### 2.3 Hooks 使用

```javascript
// 自定义Hook
const useGameState = (gameId) => {
  const [state, setState] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  
  useEffect(() => {
    const fetchState = async () => {
      try {
        setLoading(true);
        const data = await fetchGameState(gameId);
        setState(data);
        setError(null);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    
    if (gameId) {
      fetchState();
    }
  }, [gameId]);
  
  const updateState = (newState) => {
    setState(prev => ({ ...prev, ...newState }));
  };
  
  return { state, loading, error, updateState };
};
```

### 2.4 条件渲染

```jsx
// 使用三元运算符
{isLoading ? (
  <LoadingSpinner />
) : (
  <Content data={data} />
)}

// 使用短路运算
{error && <ErrorMessage message={error} />}

// 使用函数封装复杂逻辑
const renderContent = () => {
  if (loading) return <Loading />;
  if (error) return <Error error={error} />;
  if (!data) return <Empty />;
  return <DataList data={data} />;
};

return <div>{renderContent()}</div>;
```

### 2.5 列表渲染

```jsx
// 使用key
{items.map((item, index) => (
  <ListItem 
    key={item.id || index}
    item={item}
  />
))}

// 避免使用索引作为key（仅在列表不变时使用）
```

### 2.6 事件处理

```jsx
// 使用箭头函数或bind
<button onClick={(e) => handleClick(item.id, e)}>
  点击
</button>

// 事件对象
const handleChange = (e) => {
  const { name, value } = e.target;
  setFormData(prev => ({ ...prev, [name]: value }));
};

// 传递额外参数
const handleAction = (actionType, id) => {
  // 处理逻辑
};

<button onClick={() => handleAction('delete', item.id)}>
  删除
</button>
```

---

## 三、Git 提交规范

### 3.1 提交格式

```
<type>(<scope>): <subject>

<body>

<footer>
```

### 3.2 Type 类型

| Type | 说明 |
|------|------|
| feat | 新功能 |
| fix | 修复bug |
| docs | 文档更新 |
| style | 代码格式（不影响功能） |
| refactor | 重构 |
| test | 测试相关 |
| chore | 构建/工具相关 |

### 3.3 示例

```
feat(agent): 添加预言家Agent的查验功能

- 实现seer_agent的decide方法
- 添加check_player_role接口
- 更新测试用例

Closes #123
```

```
fix(game): 修复猎人开枪逻辑错误

问题：猎人被淘汰后无法开枪
修复：移除alive检查

参见 #456
```

---

## 四、API 设计规范

### 4.1 URL 规范

```
# 资源命名
GET    /games              # 获取游戏列表
POST   /games              # 创建游戏
GET    /games/{id}         # 获取单个游戏
PUT    /games/{id}         # 更新游戏
DELETE /games/{id}         # 删除游戏

# 嵌套资源
GET    /games/{id}/players     # 获取游戏玩家
POST   /games/{id}/actions     # 执行游戏操作

# 操作命名
POST   /games/{id}/start       # 开始游戏
POST   /games/{id}/pause       # 暂停游戏
POST   /games/{id}/resume      # 恢复游戏
```

### 4.2 响应格式

```json
// 成功响应
{
  "success": true,
  "data": {
    "game_id": "abc123",
    "phase": "night",
    "players": [...]
  }
}

// 错误响应
{
  "success": false,
  "error": {
    "code": "GAME_NOT_FOUND",
    "message": "游戏不存在",
    "details": {}
  }
}
```

### 4.3 状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 400 | 请求参数错误 |
| 404 | 资源不存在 |
| 500 | 服务器内部错误 |

---

## 五、数据库规范

### 5.1 表命名

- 使用 snake_case
- 表名单数形式
- 添加必要的前缀

```
game_games
game_players
game_actions
log_events
```

### 5.2 字段命名

```sql
CREATE TABLE game_games (
    id VARCHAR(36) PRIMARY KEY,
    game_id VARCHAR(36) NOT NULL,
    phase VARCHAR(20) NOT NULL,
    day_count INT DEFAULT 1,
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    finished_at TIMESTAMP NULL
);
```

---

## 六、注释规范

### 6.1 必要注释

- 复杂的业务逻辑
- 重要的算法实现
- 不直观的代码意图
- TODO 和 FIXME

```python
# TODO: 优化算法复杂度
# FIXME: 处理边界情况
# NOTE: 这里需要特殊处理因为...
```

### 6.2 避免注释

- 显而易见的代码
- 过时的注释
- 注释掉的代码（使用版本控制）

---

## 七、代码审查清单

### 7.1 功能性
- [ ] 代码实现了预期功能
- [ ] 边界情况已处理
- [ ] 错误处理完善
- [ ] 有适当的测试覆盖

### 7.2 代码质量
- [ ] 命名清晰规范
- [ ] 函数长度适中（<50行）
- [ ] 没有重复代码
- [ ] 类型注解完整

### 7.3 安全性
- [ ] 输入验证
- [ ] SQL注入防护
- [ ] XSS防护
- [ ] 敏感信息不泄露

### 7.4 性能
- [ ] 无明显性能问题
- [ ] 资源正确释放
- [ ] 缓存合理使用

---

遵循这些规范可以确保代码的一致性和可维护性。在提交代码前，请对照清单进行检查。
