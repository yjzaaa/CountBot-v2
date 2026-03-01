"""NL2SQL Loop - 专门用于自然语言转 SQL 查询的 Agent 循环

该循环继承自 BaseAgentLoop，增加了对 exec 工具执行次数的验证机制：
- 要求 LLM 必须通过 exec 工具执行 SQL 查询（至少 2 次：一次获取 schema，一次执行查询）
- 如果 exec 调用次数 <= 1，判定为未给出正确答案，重新循环
"""

from pathlib import Path
from typing import Any, AsyncIterator, Dict, Optional
from dataclasses import dataclass

from loguru import logger

from backend.modules.agent.base_loop import BaseAgentLoop, AgentResponse


@dataclass
class NL2SQLState:
    """NL2SQL 循环状态追踪"""

    exec_call_count: int = 0
    iteration_exec_count: int = 0  # 当前迭代的 exec 调用次数
    has_schema_query: bool = False  # 是否已查询 schema
    has_data_query: bool = False  # 是否已执行数据查询
    last_query_result: Optional[str] = None
    retry_reason: Optional[str] = None


class NL2SQLLoop(BaseAgentLoop):
    """NL2SQL 专用 Agent 循环

    强制要求 LLM 必须通过工具获取数据，防止幻觉：
    1. 至少执行 2 次 exec 调用（获取 schema + 执行 SQL）
    2. 如果未达到要求，自动重新循环

    Usage:
        loop = NL2SQLLoop(
            provider=llm_provider,
            workspace=workspace,
            tools=tool_registry,
            context_builder=ctx_builder,
            max_iterations=25,
        )
        async for chunk in loop.process_message("查询 FY26 IT 成本", session_id="xxx"):
            print(chunk)
    """

    # 最小 exec 调用次数要求（schema + data query）
    MIN_EXEC_CALLS = 2

    def __init__(
        self,
        provider,
        workspace: Path,
        tools,
        context_builder=None,
        session_manager=None,
        subagent_manager=None,
        model: str | None = None,
        max_iterations: int = 25,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        # NL2SQL 特定参数
        require_schema_first: bool = True,  # 是否要求先获取 schema
        auto_retry_on_insufficient_calls: bool = True,  # 调用不足时是否自动重试
    ):
        super().__init__(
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
        self.require_schema_first = require_schema_first
        self.auto_retry_on_insufficient_calls = auto_retry_on_insufficient_calls

    async def process_message(
        self,
        message: str,
        session_id: str,
        context: list[dict[str, Any]] | None = None,
        media: list[str] | None = None,
        channel: str | None = None,
        chat_id: str | None = None,
        cancel_token=None,
        # NL2SQL 特定参数
        min_exec_calls: int | None = None,
    ) -> AsyncIterator[str]:
        """处理 NL2SQL 查询消息

        Args:
            message: 用户查询消息
            session_id: 会话 ID
            context: 历史消息上下文
            media: 媒体文件路径列表
            channel: 消息来源渠道
            chat_id: 聊天 ID
            cancel_token: 取消令牌
            min_exec_calls: 最小 exec 调用次数要求（覆盖默认值）

        Yields:
            流式响应内容
        """
        min_calls = min_exec_calls or self.MIN_EXEC_CALLS
        state = NL2SQLState()

        logger.info(f"NL2SQL loop started for session {session_id}: {message[:50]}...")

        # 初始化上下文和工具
        self._initialize_tools(session_id, channel)
        messages = self._build_initial_messages(
            message, context, media, channel, chat_id
        )

        # 添加 NL2SQL 系统提示
        messages = self._add_nl2sql_system_prompt(messages)

        iteration = 0
        total_tool_calls = 0
        final_content = ""

        try:
            while iteration < self.max_iterations:
                iteration += 1
                state.iteration_exec_count = 0  # 重置当前迭代的计数

                # 检查是否被取消
                if cancel_token and cancel_token.is_cancelled:
                    logger.info(f"NL2SQL loop cancelled at iteration {iteration}: {session_id}")
                    return

                logger.info(
                    f"[NL2SQL] Iteration {iteration}/{self.max_iterations} | "
                    f"exec_calls={state.exec_call_count} "
                    f"(iteration={state.iteration_exec_count}) | "
                    f"schema={state.has_schema_query} | "
                    f"data={state.has_data_query}"
                )

                # 如果有重试原因，添加到消息中
                if state.retry_reason and iteration > 1:
                    messages = self._add_retry_prompt(messages, state)
                    state.retry_reason = None

                # 获取 LLM 响应
                response = AgentResponse()
                # 前3次迭代强制要求工具调用，避免LLM只输出SQL文本
                force_tools = iteration <= 3 or state.exec_call_count < min_calls
                async for chunk in self._stream_llm_response(messages, response, force_tools=force_tools):
                    if isinstance(chunk, str):
                        yield chunk
                    else:
                        yield chunk
                        return

                if response.content:
                    final_content = response.content
                    logger.info(f"[NL2SQL] AI response length={len(response.content)}, content preview: {response.content[:200]}...")

                # 如果没有工具调用，检查是否满足条件
                if not response.tool_calls:
                    # 检查 exec 调用次数是否满足要求
                    validation_result = self._validate_exec_calls(state, min_calls)
                    
                    if validation_result["valid"]:
                        logger.info(f"[NL2SQL] Loop completed successfully | total_exec_calls={state.exec_call_count} | iterations={iteration}")
                        break
                    else:
                        # 不满足要求，生成重试提示
                        state.retry_reason = validation_result["reason"]
                        logger.warning(
                            f"[NL2SQL] Validation FAILED | reason={state.retry_reason} | "
                            f"exec_calls={state.exec_call_count}/{min_calls} | "
                            f"schema={state.has_schema_query} | data={state.has_data_query} | "
                            f"retrying..."
                        )
                        
                        if self.auto_retry_on_insufficient_calls:
                            # 添加提示消息并继续循环
                            messages = self._add_validation_feedback(messages, state, min_calls)
                            yield f"\n\n[系统: {state.retry_reason}，需要重新查询...]\n\n"
                            continue
                        else:
                            # 不自动重试，直接结束并给出警告
                            yield f"\n\n[警告: {state.retry_reason}]"
                            break

                # 添加助手消息到历史
                self._add_assistant_message(messages, response)

                # 执行工具调用，并统计 exec 调用次数
                tool_results_count = await self._process_tool_calls_with_tracking(
                    response.tool_calls,
                    messages,
                    session_id,
                    message,
                    total_tool_calls,
                    cancel_token,
                    state,
                )

                total_tool_calls += tool_results_count

                # 检查是否被取消
                if cancel_token and cancel_token.is_cancelled:
                    return

            # 检查是否达到迭代限制
            if iteration >= self.max_iterations:
                warning_msg = self._handle_limit_reached(iteration, total_tool_calls)
                yield warning_msg
                final_content += warning_msg

            # 保存会话和日志
            self._finalize_session(session_id, message, final_content)

        except Exception as e:
            logger.exception(f"Error in NL2SQL loop: {e}")
            raise

    def _validate_exec_calls(self, state: NL2SQLState, min_calls: int) -> Dict[str, Any]:
        """验证 exec 调用次数是否满足要求

        Returns:
            {"valid": bool, "reason": str}
        """
        if state.exec_call_count < min_calls:
            return {
                "valid": False,
                "reason": (
                    f"必须至少执行 {min_calls} 次 SQL 查询工具调用（"
                    f"当前仅执行 {state.exec_call_count} 次）。"
                    f"请先获取数据库结构(schema)，然后执行查询。"
                )
            }
        
        if self.require_schema_first and not state.has_schema_query:
            return {
                "valid": False,
                "reason": "未检测到 schema 查询。请先执行 schema 查询了解数据库结构。"
            }
        
        if not state.has_data_query:
            return {
                "valid": False,
                "reason": "未检测到数据查询。请执行 SQL 查询获取实际数据。"
            }
        
        return {"valid": True, "reason": ""}

    def _add_nl2sql_system_prompt(
        self, messages: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """添加 NL2SQL 专用系统提示词"""
        nl2sql_prompt = """# NL2SQL 强制协议 - 必须使用工具调用

你正在进行自然语言到 SQL 的查询转换。**绝对禁止直接输出 SQL 代码，必须通过工具调用执行查询。**

## ⚠️ 绝对禁止
- ❌ 禁止在回复中输出 ```sql 代码块
- ❌ 禁止直接回答任何数据相关问题
- ❌ 禁止编造任何数字、表名、字段名或数据内容

## ✅ 必须执行（工具调用）
1. **获取 Schema**：调用 exec 工具执行 `python cost_allocation.py schema --json`
2. **执行 SQL**：调用 exec 工具执行 `python cost_allocation.py sql "SELECT ..." --json`
3. **分析结果**：基于工具返回的真实数据回答用户

## 如何调用工具
当你需要执行命令时，必须调用 `exec` 工具，参数为：
- `command`: 要执行的命令字符串
- `description`: 命令描述

**不要解释你会做什么，直接调用工具去做！**

## 验证机制
系统会严格统计你的 exec 工具调用次数：
- 需要至少 2 次 exec 调用（1 次 schema + 1 次数据查询）
- **如果你只输出文字而不调用工具，系统会拒绝你的回答并要求重新查询**

## 正确示例
用户问："查询 FY26 IT 成本"
❌ 错误：输出 ```sql SELECT ... ``` 然后给结果
✅ 正确：立即调用 exec 执行 schema 查询，然后调用 exec 执行 sql 查询，最后基于返回数据回答

**警告**：如果你输出 SQL 代码而不调用 exec 工具，系统将判定为失败并要求你重新回答。
"""
        
        # 检查是否已有 system 消息
        if messages and messages[0].get("role") == "system":
            # 追加到现有系统提示词
            original_content = messages[0].get("content", "")
            messages[0]["content"] = original_content + "\n\n" + nl2sql_prompt
        else:
            # 在开头添加新的 system 消息
            messages.insert(0, {"role": "system", "content": nl2sql_prompt})
        
        return messages

    def _add_retry_prompt(
        self,
        messages: list[dict[str, Any]],
        state: NL2SQLState,
    ) -> list[dict[str, Any]]:
        """添加重试提示消息"""
        retry_message = {
            "role": "system",
            "content": (
                f"⚠️ 重新查询提醒: {state.retry_reason}\n"
                f"当前已执行 {state.exec_call_count} 次查询。\n"
                f"请继续使用 exec 工具执行必要的 SQL 查询。"
            )
        }
        messages.append(retry_message)
        return messages

    def _add_validation_feedback(
        self,
        messages: list[dict[str, Any]],
        state: NL2SQLState,
        min_calls: int,
    ) -> list[dict[str, Any]]:
        """添加验证反馈到消息历史，用于重新循环"""
        feedback = {
            "role": "system",
            "content": (
                f"⚠️ **工具调用验证失败** ⚠️\n\n"
                f"你刚才的回答被系统拒绝了，原因是你只输出了文字/SQL代码，但没有真正调用 exec 工具执行查询。\n\n"
                f"当前状态：\n"
                f"- exec 工具调用次数: {state.exec_call_count}（要求至少 {min_calls} 次）❌\n"
                f"- Schema 查询: {'✓ 已执行' if state.has_schema_query else '✗ 未执行'}\n"
                f"- 数据查询: {'✓ 已执行' if state.has_data_query else '✗ 未执行'}\n\n"
                f"**你必须立即调用 exec 工具**，步骤如下：\n"
                f"1. 调用 exec 工具，command='python cost_allocation.py schema --json'\n"
                f"2. 调用 exec 工具，command='python cost_allocation.py sql \"SELECT ...\" --json'\n"
                f"3. 然后基于工具返回的真实数据回答用户\n\n"
                f"**不要输出 SQL 代码！不要解释！直接调用 exec 工具！**"
            )
        }
        messages.append(feedback)
        return messages

    async def _process_tool_calls_with_tracking(
        self,
        tool_calls: list[Any],
        messages: list[dict[str, Any]],
        session_id: str,
        user_message: str,
        current_total_calls: int,
        cancel_token: Any,
        state: NL2SQLState,
    ) -> int:
        """处理工具调用并追踪 exec 调用次数

        Returns:
            执行的工具数量
        """
        executed_count = 0

        for tool_call in tool_calls:
            if current_total_calls + executed_count >= self.max_iterations:
                logger.warning(
                    f"Reached max tool calls limit ({self.max_iterations})"
                )
                break

            if cancel_token and cancel_token.is_cancelled:
                logger.info(f"NL2SQL loop cancelled before tool execution: {session_id}")
                break

            executed_count += 1

            # 追踪 exec 工具调用
            tool_name = tool_call.name
            tool_args = tool_call.arguments

            if tool_name == "exec" or tool_name == "spawn":
                command = tool_args.get("command", "")
                if "cost_allocation.py" in command or "schema" in command or "sql" in command:
                    state.exec_call_count += 1
                    state.iteration_exec_count += 1
                    
                    # 检测是否为 schema 查询
                    if "schema" in command:
                        state.has_schema_query = True
                        logger.info("Schema query detected")
                    
                    # 检测是否为数据查询（sql 但不是 schema）
                    if "sql" in command and "schema" not in command:
                        state.has_data_query = True
                        logger.info("Data query detected")

                    logger.info(
                        f"Exec call #{state.exec_call_count} detected: {command[:100]}..."
                    )

            # 执行工具（调用基类方法）
            await self._execute_and_record_single_tool(
                tool_call,
                messages,
                session_id,
                user_message,
                executed_count + current_total_calls,
            )

        return executed_count

    async def process_nl2sql_direct(
        self,
        content: str,
        session_id: str = "nl2sql:direct",
        channel: str = "nl2sql",
        chat_id: str = "direct",
        min_exec_calls: int | None = None,
    ) -> str:
        """直接处理 NL2SQL 查询并返回完整结果

        Args:
            content: 查询内容
            session_id: 会话 ID
            channel: 渠道
            chat_id: 聊天 ID
            min_exec_calls: 最小 exec 调用次数

        Returns:
            完整的响应字符串
        """
        response_parts = []

        async for chunk in self.process_message(
            message=content,
            session_id=session_id,
            channel=channel,
            chat_id=chat_id,
            min_exec_calls=min_exec_calls,
        ):
            response_parts.append(chunk)

        return "".join(response_parts)

    def get_loop_stats(self, state: NL2SQLState) -> Dict[str, Any]:
        """获取循环统计信息"""
        return {
            "exec_call_count": state.exec_call_count,
            "has_schema_query": state.has_schema_query,
            "has_data_query": state.has_data_query,
            "is_valid": state.exec_call_count >= self.MIN_EXEC_CALLS,
        }
