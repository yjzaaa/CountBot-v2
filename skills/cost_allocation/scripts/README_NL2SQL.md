# NL2SQL Loop 使用指南

## 简介

本项目将 `cost_allocation` 技能中的 NL2SQL 逻辑抽象成一个通用的 `NL2SQLLoop`，该 Loop：

1. **继承自 `AgentLoop`** - 保持与现有架构兼容
2. **脱离特定业务场景** - 可用于任何 NL2SQL 场景，不限于 cost_allocation
3. **强制执行工具调用** - 通过统计 `exec` 函数执行次数，强制 LLM 必须通过工具获取数据
4. **自动重新循环** - 如果 `exec` 执行次数不大于一，则判定为未给出正确答案，然后重新循环

## 核心机制

### Exec 调用次数验证

```python
MIN_EXEC_CALLS = 2  # 默认要求至少 2 次调用

# 第 1 次：获取数据库 schema
python cost_allocation.py schema --json

# 第 2 次：执行 SQL 查询
python cost_allocation.py sql "SELECT ..." --json
```

如果 LLM 尝试直接回答而不执行工具调用，或者只执行了 1 次调用，NL2SQLLoop 会：

1. 拒绝当前回答
2. 生成反馈消息（告知 LLM 为什么需要重新查询）
3. 自动重新循环，让 LLM 重新推理

### 状态追踪

NL2SQLLoop 通过 `NL2SQLState` 追踪：

- `exec_call_count`: 总 exec 调用次数
- `has_schema_query`: 是否已查询 schema
- `has_data_query`: 是否已执行数据查询

## 快速开始

### 1. 导入 NL2SQLLoop

```python
from backend.modules.agent.nl2sql_loop import NL2SQLLoop
```

### 2. 创建实例

```python
loop = NL2SQLLoop(
    provider=llm_provider,
    workspace=Path("/workspace"),
    tools=tool_registry,
    context_builder=context_builder,
    model="glm-4.7-flash",
    max_iterations=25,
    # NL2SQL 特定配置
    require_schema_first=True,
    auto_retry_on_insufficient_calls=True,
)
```

### 3. 处理查询

```python
async for chunk in loop.process_message(
    message="查询 FY26 IT 成本",
    session_id="session_1",
    min_exec_calls=2,  # 要求至少 2 次 exec 调用
):
    print(chunk, end="")
```

## 配置选项

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `require_schema_first` | bool | `True` | 是否要求先获取 schema |
| `auto_retry_on_insufficient_calls` | bool | `True` | 调用不足时是否自动重试 |
| `min_exec_calls` | int | 2 | 最小 exec 调用次数（可通过参数覆盖） |

## 完整示例

```python
import asyncio
from pathlib import Path
from backend.modules.agent.nl2sql_loop import NL2SQLLoop
from backend.modules.providers.litellm_provider import LiteLLMProvider
from backend.modules.tools.registry import ToolRegistry
from backend.modules.tools.setup import setup_tools

async def main():
    # 初始化组件
    workspace = Path("D:/countbot/countbot/workspace")
    provider = LiteLLMProvider(api_key="...", base_url="...")
    tools = ToolRegistry()
    setup_tools(tools, workspace)
    
    # 创建 NL2SQL Loop
    loop = NL2SQLLoop(
        provider=provider,
        workspace=workspace,
        tools=tools,
        model="glm-4.7-flash",
    )
    
    # 处理查询
    response = await loop.process_nl2sql_direct(
        content="FY26 IT 部门的总成本是多少？",
        min_exec_calls=2,
    )
    
    print(response)

if __name__ == "__main__":
    asyncio.run(main())
```

更多示例见 `nl2sql_example.py`。

## 与 Cost Allocation 的关系

### 之前的实现

- 业务逻辑（cost_allocation）和 NL2SQL 逻辑耦合
- 依赖 SKILL.md 中的提示词强制要求 LLM 执行工具
- LLM 可能忽略提示词，直接编造答案

### 现在的实现

- NL2SQL 逻辑抽象到 `NL2SQLLoop`，独立于业务
- 代码层面强制执行工具调用（通过统计 exec 次数）
- 自动重新循环机制确保数据准确性

## 文件结构

```
backend/modules/agent/
├── loop.py              # 基础 AgentLoop
├── nl2sql_loop.py       # NL2SQL Loop（新增）
└── __init__.py          # 导出 NL2SQLLoop

skills/cost_allocation/scripts/
├── cost_allocation.py   # 业务脚本（保持不变）
├── nl2sql_example.py    # 使用示例（新增）
└── README_NL2SQL.md     # 本文档

docs/design/
└── nl2sql-loop.md       # 设计文档
```

## 注意事项

1. **数据库连接**：`cost_allocation.py` 脚本需要配置正确的数据库连接参数
2. **LLM 配置**：确保设置了 `LLM_API_KEY` 和 `LLM_BASE_URL` 环境变量
3. **Python 路径**：运行示例时需要确保项目根目录在 Python 路径中

## 故障排除

### LLM 仍然直接回答

- 检查 `auto_retry_on_insufficient_calls` 是否为 `True`
- 检查 `min_exec_calls` 设置是否合理（建议至少 2 次）

### 循环次数过多

- 检查 LLM 是否能正确识别需要调用工具
- 考虑调整系统提示词，更明确地指导 LLM

### Schema 查询失败

- 检查数据库连接配置
- 检查 `cost_allocation.py` 脚本路径是否正确
