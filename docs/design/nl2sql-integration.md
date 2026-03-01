# NL2SQLLoop 项目集成方案

## 概述

本方案以**最小侵入**的方式将 `NL2SQLLoop` 集成到 CountBot 项目中，实现：
- 当 `cost_allocation` skill **启用**时，使用 `NL2SQLLoop`（强制 SQL 查询验证）
- 当 `cost_allocation` skill **禁用**时，使用标准 `AgentLoop`
- `NL2SQLLoop` 与 `AgentLoop` 是**互斥关系**（二选一）

## 实现架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                           工厂模式                                    │
│                    backend/modules/agent/factory.py                  │
│                                                                     │
│   ┌─────────────────┐         ┌─────────────────┐                  │
│   │  SkillsLoader   │────────▶│ cost_allocation │ 是否存在且启用？  │
│   └─────────────────┘         └─────────────────┘                  │
│                                         │                          │
│                           ┌─────────────┴─────────────┐            │
│                           ▼                           ▼            │
│                  ┌─────────────────┐        ┌─────────────────┐   │
│                  │  NL2SQLLoop     │        │   AgentLoop     │   │
│                  │ (强制工具调用)   │        │ (标准 ReAct)    │   │
│                  └─────────────────┘        └─────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

## 核心组件

### 1. 工厂模块 `backend/modules/agent/factory.py`

```python
def create_agent_loop(
    provider, workspace, tools, ..., skills_loader=None
) -> AgentLoop:
    """根据启用的技能自动选择合适的 Loop"""
    use_nl2sql = _should_use_nl2sql_loop(skills_loader)
    
    if use_nl2sql:
        return NL2SQLLoop(..., require_schema_first=True)
    else:
        return AgentLoop(...)
```

### 2. 互斥选择逻辑

```python
def _should_use_nl2sql_loop(skills_loader) -> bool:
    """检查 cost_allocation skill 是否启用"""
    skill = skills_loader.get_skill("cost_allocation")
    return skill and skill.enabled
```

## 修改的文件清单

| 文件 | 修改内容 |
|------|----------|
| `backend/modules/agent/factory.py` | 新增：工厂函数 `create_agent_loop` |
| `backend/modules/agent/__init__.py` | 导出 `create_agent_loop`, `is_nl2sql_loop` |
| `backend/app.py` | WebSocket 端点使用工厂函数；ChannelMessageHandler 传入 skills_loader |
| `backend/api/chat.py` | HTTP API 使用工厂函数创建 AgentLoop |
| `backend/modules/channels/handler.py` | 添加 `skills_loader` 参数，使用工厂函数 |

## 使用方式

### WebSocket 端点 (Web UI)

```python
# backend/app.py - websocket_endpoint()
from backend.modules.agent.factory import create_agent_loop

agent_loop = create_agent_loop(
    provider=provider,
    workspace=shared["workspace"],
    tools=tool_registry,
    context_builder=shared["context_builder"],
    skills_loader=shared.get("skills"),  # 自动检测 cost_allocation
    model=config.model.model,
    ...
)
```

### HTTP API

```python
# backend/api/chat.py
from backend.modules.agent.factory import create_agent_loop

agent_loop = create_agent_loop(
    provider=provider,
    workspace=workspace,
    tools=tools,
    skills_loader=skills,  # 传入 skills_loader
    ...
)
```

### 频道处理器

```python
# backend/modules/channels/handler.py
self.agent_loop = create_agent_loop(
    provider=provider,
    workspace=workspace,
    tools=self.tool_registry,
    skills_loader=skills_loader,  # 新增参数
    ...
)
```

## 行为说明

### 当 cost_allocation skill 启用时

1. **自动选择 NL2SQLLoop**
2. **强制要求**：
   - 至少执行 2 次 `exec` 调用（schema + data query）
   - 首次查询必须先获取数据库结构
   - 禁止编造数据
3. **验证失败时**：自动重新循环，直到满足要求

### 当 cost_allocation skill 禁用时

1. **使用标准 AgentLoop**
2. **正常 ReAct 循环**：
   - 不强制要求工具调用次数
   - 标准的推理-行动流程

### 运行时切换

```python
# 用户启用 cost_allocation skill
# ↓
# 下次创建 AgentLoop 时自动使用 NL2SQLLoop
# ↓
# 无需重启服务，自动生效
```

## 验证方式

### 1. 检查日志

```
# 启用 cost_allocation 时
INFO  - Cost allocation skill enabled, using NL2SQLLoop

# 禁用时
DEBUG - Using standard AgentLoop
```

### 2. 运行时检测

```python
from backend.modules.agent import create_agent_loop, is_nl2sql_loop

agent = create_agent_loop(..., skills_loader=skills)
if is_nl2sql_loop(agent):
    print("当前使用 NL2SQLLoop，强制 SQL 查询验证已启用")
else:
    print("当前使用标准 AgentLoop")
```

## 回滚方案

如果需要恢复使用标准 AgentLoop：

1. **禁用 skill**：在设置页面禁用 `cost_allocation` skill
2. **修改代码**：如需完全移除 NL2SQLLoop，将 `create_agent_loop` 替换回 `AgentLoop`

```python
# 原代码
from backend.modules.agent.factory import create_agent_loop
agent = create_agent_loop(...)

# 恢复为原代码
from backend.modules.agent import AgentLoop
agent = AgentLoop(...)
```

## 扩展性

### 支持更多 NL2SQL 技能

```python
# factory.py
def _should_use_nl2sql_loop(skills_loader) -> bool:
    nl2sql_skills = ["cost_allocation", "sales_query", "log_analysis"]
    for skill_name in nl2sql_skills:
        skill = skills_loader.get_skill(skill_name)
        if skill and skill.enabled:
            return True
    return False
```

### 不同 skill 使用不同配置

```python
def create_agent_loop(...):
    if _should_use_nl2sql_loop(skills_loader):
        # 根据具体 skill 调整配置
        if skills_loader.get_skill("cost_allocation"):
            return NL2SQLLoop(..., min_exec_calls=2)
        elif skills_loader.get_skill("sales_query"):
            return NL2SQLLoop(..., min_exec_calls=1)
```

## 与原始设计的差异

| 原始方案 | 当前集成方案 |
|----------|-------------|
| NL2SQLLoop 继承 AgentLoop | NL2SQLLoop 和 AgentLoop 都继承 BaseAgentLoop |
| 手动选择使用哪个 Loop | 工厂函数根据 skill 自动选择 |
| 侵入式修改业务代码 | 最小侵入，通过工厂函数封装 |
| 需要修改所有调用点 | 仅需替换创建方式，业务逻辑不变 |

## 注意事项

1. **Cron 任务**：定时任务仍使用标准 `AgentLoop`（无需强制 SQL 验证）
2. **Subagent**：子代理仍使用标准 `AgentLoop`（通过 `SubagentManager` 创建）
3. **技能热重载**：启用/禁用 skill 后，新会话自动生效，无需重启服务
