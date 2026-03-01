"""Agent Loop 工厂模块

根据当前启用的技能，自动选择合适的 Agent Loop：
- 启用 cost_allocation skill 时：使用 NL2SQLLoop（强制工具调用验证）
- 其他情况：使用标准 AgentLoop

使用方式：
    from backend.modules.agent.factory import create_agent_loop
    
    agent_loop = create_agent_loop(
        provider=provider,
        workspace=workspace,
        tools=tools,
        context_builder=context_builder,
        skills_loader=skills_loader,  # 用于检测 skill
        ...
    )
"""

from pathlib import Path
from typing import Any

from loguru import logger

from backend.modules.agent.loop import AgentLoop
from backend.modules.agent.nl2sql_loop import NL2SQLLoop


def create_agent_loop(
    provider,
    workspace: Path,
    tools,
    context_builder=None,
    session_manager=None,
    subagent_manager=None,
    skills_loader=None,
    model: str | None = None,
    max_iterations: int = 25,
    max_retries: int = 3,
    retry_delay: float = 1.0,
    temperature: float = 0.7,
    max_tokens: int = 4096,
    **kwargs,
) -> AgentLoop:
    """创建合适的 Agent Loop 实例

    根据是否启用了 cost_allocation skill，自动选择：
    - NL2SQLLoop: 当 cost_allocation skill 启用时（强制 SQL 查询验证）
    - AgentLoop: 标准 ReAct 循环

    Args:
        provider: LLM 提供商
        workspace: 工作空间路径
        tools: 工具注册表
        context_builder: 上下文构建器
        session_manager: 会话管理器
        subagent_manager: 子代理管理器
        skills_loader: 技能加载器（用于检测启用的 skill）
        model: 模型名称
        max_iterations: 最大迭代次数
        max_retries: 工具执行最大重试次数
        retry_delay: 重试间隔
        temperature: 温度参数
        max_tokens: 最大输出 token 数
        **kwargs: 额外参数（传递给 NL2SQLLoop）

    Returns:
        AgentLoop 或 NL2SQLLoop 实例
    """
    # 检测 cost_allocation skill 是否启用
    use_nl2sql = _should_use_nl2sql_loop(skills_loader)

    if use_nl2sql:
        logger.info("Cost allocation skill enabled, using NL2SQLLoop")
        return NL2SQLLoop(
            provider=provider,
            workspace=workspace,
            tools=tools,
            context_builder=context_builder,
            session_manager=session_manager,
            subagent_manager=subagent_manager,
            model=model,
            max_iterations=max_iterations,
            max_retries=max_retries,
            retry_delay=retry_delay,
            temperature=temperature,
            max_tokens=max_tokens,
            # NL2SQL 特有配置
            require_schema_first=kwargs.get("require_schema_first", True),
            auto_retry_on_insufficient_calls=kwargs.get(
                "auto_retry_on_insufficient_calls", True
            ),
        )
    else:
        logger.debug("Using standard AgentLoop")
        return AgentLoop(
            provider=provider,
            workspace=workspace,
            tools=tools,
            context_builder=context_builder,
            session_manager=session_manager,
            subagent_manager=subagent_manager,
            model=model,
            max_iterations=max_iterations,
            max_retries=max_retries,
            retry_delay=retry_delay,
            temperature=temperature,
            max_tokens=max_tokens,
        )


def _should_use_nl2sql_loop(skills_loader) -> bool:
    """检查是否应该使用 NL2SQLLoop

    当 cost_allocation skill 启用时返回 True

    Args:
        skills_loader: 技能加载器实例

    Returns:
        bool: 是否使用 NL2SQLLoop
    """
    if not skills_loader:
        return False

    try:
        # 检查 cost_allocation skill 是否存在且启用
        skill = skills_loader.get_skill("cost_allocation")
        if skill and skill.enabled:
            return True
    except Exception as e:
        logger.warning(f"Failed to check cost_allocation skill status: {e}")

    return False


def is_nl2sql_loop(agent_loop: Any) -> bool:
    """检查给定的 agent_loop 是否是 NL2SQLLoop 类型

    Args:
        agent_loop: Agent Loop 实例

    Returns:
        bool: 是否是 NL2SQLLoop
    """
    return isinstance(agent_loop, NL2SQLLoop)
