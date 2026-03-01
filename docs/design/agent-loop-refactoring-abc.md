# Agent Loop 重构 - 抽象基类设计

## 概述

将 `loop.py` 和 `nl2sql_loop.py` 中的重复代码抽离成抽象基类 `BaseAgentLoop`，提高代码复用性和可维护性。

## 重构前的问题

```
backend/modules/agent/
├── loop.py          # 536 行 - AgentLoop 类
└── nl2sql_loop.py   # 400+ 行 - NL2SQLLoop 继承 AgentLoop

问题：
1. NL2SQLLoop 继承 AgentLoop，但重写了几乎所有方法
2. 大量重复代码（工具执行、消息管理、会话管理等）
3. 基类不够抽象，子类难以复用
```

## 重构后的架构

```
backend/modules/agent/
├── base_loop.py     # 350+ 行 - BaseAgentLoop (ABC)
├── loop.py          # 150 行 - AgentLoop 继承 BaseAgentLoop
└── nl2sql_loop.py   # 300 行 - NL2SQLLoop 继承 BaseAgentLoop
```

### 类层次结构

```
BaseAgentLoop (ABC)
    ├── AgentLoop      # 标准 ReAct 循环
    └── NL2SQLLoop     # 强制工具调用的 NL2SQL 循环
```

## BaseAgentLoop 职责

### 共享属性

```python
provider: LLM 提供商
workspace: Path 工作空间
tools: ToolRegistry 工具注册表
context_builder: ContextBuilder 上下文构建器
session_manager: SessionManager 会话管理器
subagent_manager: SubagentManager 子代理管理器

# 配置参数
max_iterations: int = 25
max_retries: int = 3
retry_delay: float = 1.0
temperature: float = 0.7
max_tokens: int = 4096
```

### 共享方法

| 方法 | 说明 | 可被重写 |
|------|------|----------|
| `_initialize_tools()` | 初始化工具配置 | ✅ |
| `_build_initial_messages()` | 构建初始消息列表 | ✅ |
| `_stream_llm_response()` | 流式获取 LLM 响应 | ✅ |
| `_add_assistant_message()` | 添加助手消息 | ✅ |
| `_process_tool_calls()` | 处理工具调用列表 | ✅ |
| `_execute_and_record_single_tool()` | 执行单个工具 | ✅ |
| `_execute_tool_with_retry()` | 带重试的工具执行 | ✅ |
| `_notify_tool_start()` | 发送工具开始通知 | ✅ |
| `_record_tool_execution()` | 记录工具执行 | ✅ |
| `_add_tool_result_to_messages()` | 添加工具结果 | ✅ |
| `_handle_limit_reached()` | 处理限制达到 | ✅ |
| `_finalize_session()` | 结束会话 | ✅ |
| `execute_tool()` | 执行工具 | ❌ |

### 抽象方法

```python
@abstractmethod
async def process_message(
    self, message: str, session_id: str, ...
) -> AsyncIterator[str]:
    """子类必须实现主处理流程"""
    raise NotImplementedError
```

## 子类实现

### AgentLoop

```python
class AgentLoop(BaseAgentLoop):
    """标准 ReAct 循环"""
    
    async def process_message(self, ...):
        # 简洁的实现，复用基类方法
        self._initialize_tools(session_id, channel)
        messages = self._build_initial_messages(...)
        
        while iteration < self.max_iterations:
            response = AgentResponse()
            async for chunk in self._stream_llm_response(messages, response):
                yield chunk
            
            if not response.tool_calls:
                break
            
            self._add_assistant_message(messages, response)
            await self._process_tool_calls(...)
```

### NL2SQLLoop

```python
class NL2SQLLoop(BaseAgentLoop):
    """NL2SQL 专用循环，增加 exec 调用验证"""
    
    def __init__(self, ..., require_schema_first=True, ...):
        super().__init__(...)
        self.require_schema_first = require_schema_first
    
    async def process_message(self, ...):
        # 复用基类方法
        self._initialize_tools(session_id, channel)
        messages = self._build_initial_messages(...)
        messages = self._add_nl2sql_system_prompt(messages)
        
        while iteration < self.max_iterations:
            # ...
            # 使用基类方法
            async for chunk in self._stream_llm_response(messages, response):
                yield chunk
            
            # NL2SQL 特有逻辑：验证 exec 调用次数
            if not response.tool_calls:
                validation_result = self._validate_exec_calls(state, min_calls)
                if not validation_result["valid"]:
                    # 重新循环
                    continue
            
            # 使用增强的工具调用处理（带追踪）
            await self._process_tool_calls_with_tracking(...)
    
    # NL2SQL 特有方法
    def _validate_exec_calls(self, state, min_calls): ...
    def _add_nl2sql_system_prompt(self, messages): ...
    async def _process_tool_calls_with_tracking(self, ...): ...
```

## 代码行数对比

| 文件 | 重构前 | 重构后 | 减少 |
|------|--------|--------|------|
| loop.py | 536 | ~150 | 72% |
| nl2sql_loop.py | 400+ | ~300 | 25% |
| base_loop.py (新增) | - | ~350 | - |
| **总计** | ~936 | ~800 | **14%** |

## 好处

### 1. 代码复用

```python
# 之前：每个子类都重复实现
def _execute_tool_with_retry(self, tool_name, tool_args):
    for attempt in range(self.max_retries):
        try:
            return await self.execute_tool(tool_name, tool_args)
        except Exception as e:
            if attempt < self.max_retries - 1:
                await asyncio.sleep(self.retry_delay)

# 之后：在基类中实现一次，所有子类复用
```

### 2. 易于扩展

添加新的 Agent Loop 类型时，只需：
1. 继承 `BaseAgentLoop`
2. 实现 `process_message()`
3. 按需重写特定方法
4. 添加特有方法

### 3. 易于维护

- 工具执行逻辑的修改只需在 `base_loop.py` 中修改一次
- 所有子类自动受益
- 避免遗漏修改某个子类的情况

### 4. 清晰的职责分离

| 类 | 职责 |
|----|------|
| BaseAgentLoop | 基础设施（工具执行、消息管理、会话管理） |
| AgentLoop | 标准 ReAct 循环流程 |
| NL2SQLLoop | 强制工具调用的 NL2SQL 流程 |

## 导出更新

```python
# backend/modules/agent/__init__.py
from backend.modules.agent.base_loop import BaseAgentLoop, AgentResponse
from backend.modules.agent.loop import AgentLoop
from backend.modules.agent.nl2sql_loop import NL2SQLLoop, NL2SQLState

__all__ = [
    "AgentLoop",
    "AgentResponse",      # 新增
    "BaseAgentLoop",      # 新增
    "NL2SQLLoop",
    "NL2SQLState",
    # ...
]
```

## 使用方式不变

```python
# 标准 Agent
from backend.modules.agent import AgentLoop
agent = AgentLoop(provider=..., tools=..., ...)

# NL2SQL Agent
from backend.modules.agent import NL2SQLLoop
agent = NL2SQLLoop(provider=..., tools=..., require_schema_first=True)

# 扩展自定义 Loop
from backend.modules.agent import BaseAgentLoop
class CustomLoop(BaseAgentLoop):
    async def process_message(self, ...):
        # 自定义实现，复用基类方法
        ...
```
