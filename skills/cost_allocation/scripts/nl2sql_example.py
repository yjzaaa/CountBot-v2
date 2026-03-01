"""
NL2SQL Loop 使用示例

演示如何使用 NL2SQLLoop 替代直接调用 cost_allocation.py 脚本。
这个示例展示了如何将业务特定的 nltosql 逻辑抽象成通用的 NL2SQLLoop。
"""

import asyncio
import os
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from backend.modules.agent.nl2sql_loop import NL2SQLLoop, NL2SQLState
from backend.modules.agent.context import ContextBuilder
from backend.modules.providers.litellm_provider import LiteLLMProvider
from backend.modules.tools.registry import ToolRegistry
from backend.modules.tools.setup import setup_tools


async def create_nl2sql_agent(workspace: Path) -> NL2SQLLoop:
    """创建 NL2SQL Agent 实例
    
    这个函数展示了如何初始化 NL2SQLLoop，它独立于具体的业务场景（cost_allocation）。
    通过配置不同的工具和工作空间，可以用于任何 NL2SQL 场景。
    """
    # 初始化 LLM Provider
    provider = LiteLLMProvider(
        api_key=os.getenv("LLM_API_KEY"),
        base_url=os.getenv("LLM_BASE_URL"),
    )
    
    # 设置工具注册表
    tools = ToolRegistry()
    setup_tools(tools, workspace)
    
    # 可选：使用上下文构建器
    context_builder = ContextBuilder(
        workspace=workspace,
        memory=None,
        skills=None,
    )
    
    # 创建 NL2SQL Loop 实例
    loop = NL2SQLLoop(
        provider=provider,
        workspace=workspace,
        tools=tools,
        context_builder=context_builder,
        model=os.getenv("LLM_MODEL", "glm-4.7-flash"),
        max_iterations=25,
        # NL2SQL 特定配置
        require_schema_first=True,  # 要求先获取 schema
        auto_retry_on_insufficient_calls=True,  # 调用不足时自动重试
    )
    
    return loop


async def query_cost_allocation(user_question: str) -> str:
    """使用 NL2SQLLoop 查询成本分摊数据
    
    这个函数演示了如何将用户的自然语言问题转换为 SQL 查询。
    NL2SQLLoop 会自动：
    1. 追踪 exec 工具调用次数
    2. 确保至少执行 2 次调用（schema + data）
    3. 如果调用次数不足，自动重新循环
    """
    workspace = Path("D:/countbot/countbot/workspace")
    
    # 创建 NL2SQL Agent
    agent = await create_nl2sql_agent(workspace)
    
    # 处理用户查询
    # NL2SQLLoop 会确保 exec 调用次数 >= 2
    print(f"用户问题: {user_question}")
    print("-" * 50)
    
    response_parts = []
    async for chunk in agent.process_message(
        message=user_question,
        session_id="cost_allocation_demo",
        min_exec_calls=2,  # 要求至少 2 次 exec 调用
    ):
        print(chunk, end="", flush=True)
        response_parts.append(chunk)
    
    print("\n" + "-" * 50)
    return "".join(response_parts)


async def demonstrate_validation():
    """演示验证机制
    
    展示当 LLM 尝试不执行工具直接回答时，NL2SQLLoop 如何强制重新循环。
    """
    workspace = Path("D:/countbot/countbot/workspace")
    agent = await create_nl2sql_agent(workspace)
    
    # 测试问题 - 这要求 LLM 必须执行工具
    test_cases = [
        "FY26 IT 部门的总成本是多少？",
        "查询成本中心 412011 的 IT 分摊费用",
        "FY25 Budget 中 HR 的各项费用明细",
    ]
    
    for question in test_cases:
        print(f"\n{'='*60}")
        print(f"测试问题: {question}")
        print('='*60)
        
        result = await query_cost_allocation(question)
        
        print(f"\n[结果长度: {len(result)} 字符]")


async def demonstrate_state_tracking():
    """演示状态追踪
    
    展示如何手动追踪和检查 NL2SQLState。
    """
    state = NL2SQLState()
    
    # 模拟执行过程
    state.exec_call_count = 1
    state.has_schema_query = True
    state.has_data_query = False
    
    print("当前状态:")
    print(f"  - exec 调用次数: {state.exec_call_count}")
    print(f"  - 已查询 schema: {state.has_schema_query}")
    print(f"  - 已查询数据: {state.has_data_query}")
    print(f"  - 是否有效: {state.exec_call_count >= 2}")
    
    # 模拟第二次调用（数据查询）
    state.exec_call_count = 2
    state.has_data_query = True
    
    print("\n第二次调用后:")
    print(f"  - exec 调用次数: {state.exec_call_count}")
    print(f"  - 是否有效: {state.exec_call_count >= 2}")


if __name__ == "__main__":
    print("NL2SQL Loop 示例")
    print("=" * 60)
    print()
    
    # 运行验证演示
    print("1. 状态追踪演示")
    print("-" * 60)
    asyncio.run(demonstrate_state_tracking())
    
    print("\n")
    print("2. 完整查询演示")
    print("-" * 60)
    
    # 注意：实际运行需要配置好 LLM API 和数据库连接
    # asyncio.run(demonstrate_validation())
    
    print("\n要使用实际查询演示，请:")
    print("1. 设置 LLM_API_KEY 和 LLM_BASE_URL 环境变量")
    print("2. 确保 PostgreSQL 数据库可访问")
    print("3. 取消注释最后一行的 demonstrate_validation() 调用")
