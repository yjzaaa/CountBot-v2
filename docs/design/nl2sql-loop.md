# NL2SQL Loop 设计文档

## 概述

NL2SQLLoop 是一个从特定业务场景（cost_allocation）抽象出来的通用 **Agent Loop**，专门用于处理**自然语言到 SQL 查询**的场景。

## 设计目标

1. **脱离特定业务场景**：NL2SQLLoop 是通用的，不绑定特定的数据库或业务逻辑
2. **强制执行工具调用**：通过统计 exec 调用次数，强制 LLM 必须通过工具获取数据
3. **防止幻觉**：如果 LLM 试图直接回答而不执行查询，自动重新循环

## 架构

```
┌─────────────────────────────────────────────────────────────┐
│                        NL2SQLLoop                            │
│                     (继承 AgentLoop)                          │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  process_message()                                     │  │
│  │                                                        │  │
│  │  while iteration < max_iterations:                     │  │
│  │    │                                                   │  │
│  │    ├─ 添加 NL2SQL 系统提示词                           │  │
│  │    │  (强制要求执行工具调用)                            │  │
│  │    │                                                   │  │
│  │    ├─ 流式获取 LLM 响应                                │  │
│  │    │                                                   │  │
│  │    ├─ 如果没有 tool_calls:                             │  │
│  │    │   ├─ 验证 exec_call_count >= MIN_EXEC_CALLS      │  │
│  │    │   ├─ 如果满足: 结束循环                           │  │
│  │    │   └─ 如果不满足: 添加反馈 → 继续循环              │  │
│  │    │                                                   │  │
│  │    ├─ 执行工具调用                                     │  │
│  │    │   └─ 统计 exec 调用次数 (NL2SQLState)             │  │
│  │    │                                                   │  │
│  │    └─ 更新消息历史                                     │  │
│  │                                                        │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 核心机制

### 1. Exec 调用次数验证

```python
MIN_EXEC_CALLS = 2  # 至少 2 次：schema + data query

def _validate_exec_calls(state: NL2SQLState, min_calls: int) -> Dict:
    if state.exec_call_count < min_calls:
        return {
            "valid": False,
            "reason": f"必须至少执行 {min_calls} 次 SQL 查询工具调用"
        }
    # ...
```

### 2. 状态追踪

```python
@dataclass
class NL2SQLState:
    exec_call_count: int = 0      # 总 exec 调用次数
    has_schema_query: bool = False   # 是否已查询 schema
    has_data_query: bool = False     # 是否已执行数据查询
    retry_reason: Optional[str] = None  # 重试原因
```

### 3. 自动重试机制

当验证失败时，NL2SQLLoop 会自动：
1. 生成反馈消息（告知 LLM 为什么需要重新查询）
2. 将反馈添加到消息历史
3. 继续循环，让 LLM 重新推理

## 与 Cost Allocation 的关系

### 之前的实现（耦合）

```python
# skills/cost_allocation/scripts/cost_allocation.py
# 业务逻辑和 NL2SQL 逻辑耦合在一起

class CostAllocationManager:
    async def get_schema(self): ...
    async def execute_sql(self, sql): ...
    
# SKILL.md 中通过提示词强制要求 LLM 执行工具
```

### 现在的实现（解耦）

```
┌─────────────────────┐      ┌─────────────────────┐
│   NL2SQLLoop        │      │  Cost Allocation    │
│   (通用 NL2SQL 引擎) │◄─────│  (业务特定脚本)     │
│                     │      │                     │
│ - 验证 exec 调用次数 │      │ - 数据库连接        │
│ - 强制执行工具调用   │      │ - SQL 执行          │
│ - 自动重试机制      │      │ - 结果格式化        │
└─────────────────────┘      └─────────────────────┘
```

### 使用方式

```python
# 创建通用的 NL2SQL Loop
loop = NL2SQLLoop(
    provider=llm_provider,
    workspace=workspace,
    tools=tools,  # 包含 exec 工具
    require_schema_first=True,
    auto_retry_on_insufficient_calls=True,
)

# 处理任何 NL2SQL 查询
async for chunk in loop.process_message(
    message="查询 FY26 IT 成本",
    session_id="session_1",
    min_exec_calls=2,  # 要求至少 2 次 exec 调用
):
    print(chunk)
```

## 配置选项

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `require_schema_first` | bool | True | 是否要求先获取 schema |
| `auto_retry_on_insufficient_calls` | bool | True | 调用不足时是否自动重试 |
| `min_exec_calls` | int | 2 | 最小 exec 调用次数要求 |

## 使用场景

### 1. Cost Allocation 查询

```python
# 成本分摊查询（PostgreSQL）
result = await loop.process_message(
    "FY26 IT 部门各项服务的总成本是多少？",
    session_id="cost_query_1",
)
```

### 2. 其他 NL2SQL 场景

由于 NL2SQLLoop 是通用的，可以用于任何类似场景：
- 日志分析查询
- 销售数据分析
- 用户行为统计
- 任何需要 NL2SQL 的场景

## 扩展性

### 添加新的验证规则

```python
class NL2SQLLoop(AgentLoop):
    def _validate_exec_calls(self, state: NL2SQLState, min_calls: int):
        # 可以在这里添加更多验证规则
        if not state.has_schema_query:
            return {"valid": False, "reason": "..."}
        if not state.has_data_query:
            return {"valid": False, "reason": "..."}
        # 添加自定义规则...
```

### 自定义反馈消息

```python
def _add_validation_feedback(self, messages, state, min_calls):
    # 自定义反馈格式
    feedback = {
        "role": "system",
        "content": "自定义反馈消息..."
    }
    messages.append(feedback)
```

## 与 AgentLoop 的对比

| 特性 | AgentLoop | NL2SQLLoop |
|------|-----------|------------|
| 通用性 | ✅ 通用 | ✅ 通用（针对 NL2SQL 优化） |
| Exec 调用追踪 | ❌ 无 | ✅ 有 |
| 强制执行工具 | ❌ 提示词约束 | ✅ 代码层面强制 |
| 自动重试 | ❌ 无 | ✅ 有 |
| Schema 优先 | ❌ 无 | ✅ 可配置 |

## 文件位置

- **核心实现**: `backend/modules/agent/nl2sql_loop.py`
- **导出**: `backend/modules/agent/__init__.py`
- **示例**: `skills/cost_allocation/scripts/nl2sql_example.py`
- **设计文档**: `docs/design/nl2sql-loop.md`

## 后续改进建议

1. **支持更多验证规则**：如 SQL 语法验证、结果集非空验证等
2. **支持多轮对话**：记住之前的 schema，避免重复查询
3. **性能优化**：缓存 schema 信息
4. **支持多种数据库**：MySQL、SQLite、MongoDB 等
