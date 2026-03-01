---
name: cost_allocation
description: Query cost allocation from PostgreSQL database using AI-generated SQL
homepage: https://github.com/countbot-ai/CountBot
always: true
requires:
  env:
    - POSTGRES_HOST
    - POSTGRES_PORT
    - POSTGRES_DB
    - POSTGRES_USER
    - POSTGRES_PASSWORD
---

# 成本分摊查询技能 (AI-SQL Enhanced)

**🛑 数据库查询强制协议 (ANTI-HALLUCINATION PROTOCOL) 🛑**

**警告：严禁编造任何数据！**
**警告：必须且只能通过执行工具获取数据！**

当用户询问任何关于成本、分摊、金额、趋势的问题时，你必须严格遵守以下协议：

1.  **Mandatory Tool Execution (必须执行工具)**：
    *   **Trigger**: 用户问题涉及“多少钱”、“成本”、“费用”、“分摊”、“预算”、“实际”、“FYxx”等关键词。
    *   **Action**: 你**必须**调用 `exec` 工具运行 `cost_allocation.py` 脚本。
    *   **Prohibition**: 绝对禁止在没有成功执行 `exec` 并获得 JSON 输出的情况下直接回答数字。

2.  **No Data = No Answer (无数据即无知)**：
    *   如果工具执行失败、报错、或返回空结果，你必须回答“我无法获取相关数据”或“数据库中没有找到记录”。
    *   **严禁**使用“根据经验”、“通常情况下”或示例中的数字来回答。

3.  **Schema First (结构优先)**：
    *   在构建 SQL 之前，如果不确定表结构（如字段名、表名），先执行 `python cost_allocation.py schema --json`。

4.  **SQL Generation (SQL 生成)**：
    *   优先使用 `sql` 命令执行由 LLM 生成的 SQL 查询。
    *   命令格式：`python cost_allocation.py sql "YOUR_SQL_QUERY" --json`

脚本完整路径：`D:/countbot/countbot/skills/cost_allocation/scripts/cost_allocation.py`

## 核心工作流：语义 -> Schema -> SQL -> 结果

当用户提出问题时，请遵循以下流程：

### Step 1: 获取/确认数据库结构 (Schema Awareness)
如果这是当前会话中的第一次查询，或者你不确定表名、字段名或特定的枚举值（如 Function 名称），请先获取 Schema。

*   **命令**: `python cost_allocation.py schema --json`
*   **目的**: 获取数据库中实际存在的表结构、字段名称和数据类型。不要猜测表名或字段名。

### Step 2: 知识库检索 (Knowledge Retrieval)
使用 `schema` 命令获取物理结构后，结合以下业务含义构建查询：

**1. 成本数据库表 (`cost_database`)**
*   **业务含义**: 存储原始成本记录和待分摊的成本池。
*   **关键字段**:
    *   `year`: 财年 (如 'FY25', 'FY26')
    *   `scenario`: 场景 (如 'Actual', 'Budget1')
    *   `function`: 功能部门 (如 'IT', 'HR', 'Procurement') 或 分摊池 (如 'IT Allocation')
    *   `cost_text`: 成本项描述 (如 'M365 Collaboration', '7092 GS IT_End user')
    *   `amount`: 金额 (分摊池通常为负数，表示转出；原始成本通常为正数)
    *   `key`: 分摊键 (用于关联 rate_table)

**2. 费率表 (`rate_table`)**
*   **业务含义**: 存储各业务线 (BL) 或成本中心 (CC) 的分摊比例。
*   **关键字段**:
    *   `year`, `scenario`, `month`, `key`: 联合主键，用于与 `cost_database` 关联
    *   `cc`: 接收方成本中心 (Cost Center Code)
    *   `bl`: 接收方业务线 (Business Line Code)
    *   `rate_no`: 分摊比例 (0.0 - 1.0)

**3. 关联逻辑 (Join Logic)**
分摊计算必须通过 Key 和时间维度关联两张表：
```sql
FROM cost_database cd
JOIN rate_table rt ON cd.key = rt.key 
    AND cd.year = rt.year 
    AND cd.scenario = rt.scenario 
    AND cd.month = rt.month
```

### Step 3: 构建 SQL 查询 (SQL Construction)
根据用户的自然语言问题和 Schema 信息，构建 PostgreSQL 兼容的 SQL 查询语句。

**业务规则 (Business Logic):**
1.  **基础成本**: 直接查询 `cost_database`。
    *   `SELECT sum(amount) FROM cost_database WHERE ...`
2.  **分摊计算**: 计算公式为 `ABS(原始金额) * 分摊比例`。
    *   `SELECT sum(ABS(cd.amount) * rt.rate_no) ...`
3.  **注意**: `IT Allocation` 等分摊 Function 的 `cost_text` 通常是汇总值（如 "Function IT allocation to BL CC"），不包含原始明细。

### Step 4: 执行 SQL (Execute)
使用 `sql` 命令执行构建好的查询。

*   **命令**: `python cost_allocation.py sql "YOUR_SQL_QUERY" --json`

### Step 5: 解释结果 (Response)
根据 SQL 返回的 JSON 数据回答用户问题。如果结果为空，如实告知“未找到数据”。

---

## 典型场景示例

### 场景 A: 复杂的多维汇总
> **用户问**：“FY26 预算中，IT 部门各项服务的总成本是多少？按金额降序排列。”

1.  **思考**: 需要按 `cost_text` 分组求和。
2.  **SQL**:
    ```sql
    SELECT cost_text, SUM(amount) as total 
    FROM cost_database 
    WHERE year='<TARGET_YEAR>' AND scenario='<TARGET_SCENARIO>' AND function='<TARGET_FUNCTION>' 
    GROUP BY cost_text 
    ORDER BY total DESC
    ```
3.  **执行**:
    ```bash
    exec(command='D:/countbot/countbot/venv/Scripts/python D:/countbot/countbot/skills/cost_allocation/scripts/cost_allocation.py sql "SELECT cost_text, SUM(amount) as total FROM cost_database WHERE year=\'<TARGET_YEAR>\' AND scenario=\'<TARGET_SCENARIO>\' AND function=\'<TARGET_FUNCTION>\' GROUP BY cost_text ORDER BY total DESC" --json')
    ```

### 场景 B: 跨表分摊查询
> **用户问**：“412011 在 10月份分摊到了多少 IT 费用？”

1.  **思考**: 这是分摊查询，需要 Join `rate_table`。注意过滤 Function 为 'IT Allocation'。
2.  **SQL**:
    ```sql
    SELECT SUM(ABS(cd.amount) * rt.rate_no) as allocated_cost
    FROM cost_database cd
    JOIN rate_table rt ON cd.key = rt.key AND cd.year = rt.year AND cd.scenario = rt.scenario AND cd.month = rt.month
    WHERE cd.year='<TARGET_YEAR>' AND cd.scenario='<TARGET_SCENARIO>' AND cd.month='<TARGET_MONTH>' AND cd.function='<TARGET_FUNCTION>' AND rt.cc='<TARGET_CC>'
    ```
3.  **执行**:
    ```bash
    exec(command='D:/countbot/countbot/venv/Scripts/python D:/countbot/countbot/skills/cost_allocation/scripts/cost_allocation.py sql "SELECT SUM(ABS(cd.amount) * rt.rate_no) as allocated_cost FROM cost_database cd JOIN rate_table rt ON cd.key = rt.key AND cd.year = rt.year AND cd.scenario = rt.scenario AND cd.month = rt.month WHERE cd.year=\'<TARGET_YEAR>\' AND cd.scenario=\'<TARGET_SCENARIO>\' AND cd.month=\'<TARGET_MONTH>\' AND cd.function=\'<TARGET_FUNCTION>\' AND rt.cc=\'<TARGET_CC>\'" --json')
    ```

### 场景 C: 简单查询 (Legacy 模式)
如果问题很简单，也可以使用旧的 `query` 模式（参数化查询）。

> **用户问**：“HR 部门 FY25 的总花费？”

*   **执行**:
    ```bash
    exec(command='D:/countbot/countbot/venv/Scripts/python D:/countbot/countbot/skills/cost_allocation/scripts/cost_allocation.py query --type cost --year <TARGET_YEAR> --scenario <TARGET_SCENARIO> --function <TARGET_FUNCTION> --json')
    ```
