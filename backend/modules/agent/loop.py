"""Agent Loop - 核心 Agent 循环处理逻辑"""

from __future__ import annotations

from pathlib import Path
from typing import Any, AsyncIterator

from loguru import logger

from backend.modules.agent.base_loop import BaseAgentLoop, AgentResponse


class AgentLoop(BaseAgentLoop):
    """Agent 主循环类 - 处理消息、调用 LLM、执行工具、生成响应

    这是标准的 ReAct 循环实现，适用于大多数场景。
    对于需要强制工具调用的场景（如 NL2SQL），请使用 NL2SQLLoop。
    """

    async def process_message(
        self,
        message: str,
        session_id: str,
        context: list[dict[str, Any]] | None = None,
        media: list[str] | None = None,
        channel: str | None = None,
        chat_id: str | None = None,
        cancel_token=None,
    ) -> AsyncIterator[str]:
        """处理用户消息并生成流式响应"""
        logger.info(f"Processing message for session {session_id}: {message[:50]}...")

        # 1. 初始化上下文和工具
        self._initialize_tools(session_id, channel)
        messages = self._build_initial_messages(
            message, context, media, channel, chat_id
        )

        iteration = 0
        total_tool_calls = 0
        final_content = ""

        try:
            while iteration < self.max_iterations:
                iteration += 1

                # 检查是否被取消
                if cancel_token and cancel_token.is_cancelled:
                    logger.info(
                        f"Agent loop cancelled at iteration {iteration}: {session_id}"
                    )
                    return

                logger.debug(
                    f"Agent iteration {iteration}/{self.max_iterations}, total tool calls: {total_tool_calls}"
                )

                # 2. 获取 LLM 响应
                response = AgentResponse()
                async for chunk in self._stream_llm_response(messages, response):
                    if isinstance(chunk, str):
                        yield chunk
                    else:
                        # 错误情况
                        yield chunk
                        return

                if response.content:
                    final_content = response.content
                    logger.info(
                        f"AI完整响应 (长度: {len(response.content)}字符):\n{response.content}"
                    )

                # 3. 如果没有工具调用，结束循环
                if not response.tool_calls:
                    logger.info("No tool calls, ending agent loop")
                    break

                # 4. 更新助手消息到历史
                self._add_assistant_message(messages, response)

                # 5. 执行工具调用
                tool_results_count = await self._process_tool_calls(
                    response.tool_calls,
                    messages,
                    session_id,
                    message,
                    total_tool_calls,
                    cancel_token,
                )

                total_tool_calls += tool_results_count

                # 检查是否被取消（在工具执行后）
                if cancel_token and cancel_token.is_cancelled:
                    return

            # 6. 检查是否达到限制
            if (
                iteration >= self.max_iterations
                or total_tool_calls >= self.max_iterations
            ):
                warning_msg = self._handle_limit_reached(iteration, total_tool_calls)
                yield warning_msg
                final_content += warning_msg

            # 7. 保存会话和日志
            self._finalize_session(session_id, message, final_content)

        except Exception as e:
            logger.exception(f"Error in agent loop: {e}")
            raise

    async def process_direct(
        self,
        content: str,
        session_id: str = "cli:direct",
        channel: str = "cli",
        chat_id: str = "direct",
    ) -> str:
        """直接处理消息（用于 CLI 或 cron 使用）

        Args:
            content: 消息内容
            session_id: 会话标识符
            channel: 来源渠道（用于上下文）
            chat_id: 来源聊天 ID（用于上下文）

        Returns:
            Agent 的响应
        """
        response_parts = []

        async for chunk in self.process_message(
            message=content,
            session_id=session_id,
            channel=channel,
            chat_id=chat_id,
        ):
            response_parts.append(chunk)

        return "".join(response_parts)
