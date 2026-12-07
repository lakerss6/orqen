"""Bounded, in-process execution of provider and tool turns."""

import asyncio
import json
import logging
import math
import re
import time
from dataclasses import dataclass
from typing import Awaitable, Callable
from uuid import uuid4

from .models import (
    ApprovalRequest, ExecutionLimit, Message, Provider, ProviderError, Reply, RetryableProviderError,
    RunResult, ToolCall, TraceEvent, Usage,
)
from .storage import InMemoryStore, SessionStore
from .tools import Tool

logger = logging.getLogger("orqen.execution")


@dataclass(frozen=True)
class Limits:
    max_steps: int = 8
    max_tool_calls: int = 12
    max_output_tokens: int = 1024
    max_input_chars: int = 16_000
    max_context_chars: int = 120_000
    max_tool_payload_chars: int = 12_000
    timeout_s: float = 60
    tool_timeout_s: float = 10
    provider_retries: int = 2

    def __post_init__(self) -> None:
        for field in (
            "max_steps", "max_tool_calls", "max_output_tokens", "max_input_chars",
            "max_context_chars", "max_tool_payload_chars", "provider_retries",
        ):
            value = getattr(self, field)
            minimum = 0 if field in {"max_tool_calls", "provider_retries"} else 1
            if type(value) is not int or value < minimum:
                raise ValueError(f"Invalid {field}")
        for field in ("timeout_s", "tool_timeout_s"):
            value = getattr(self, field)
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"Invalid {field}")


class Agent:
    def __init__(
        self,
        name: str,
        provider: Provider,
        *,
        instructions: str = "",
        store: SessionStore | None = None,
        limits: Limits = Limits(),
        allowed_tools: frozenset[str] = frozenset(),
        approval_required: frozenset[str] = frozenset(),
        approve: Callable[[ApprovalRequest], Awaitable[bool]] | None = None,
    ) -> None:
        if not isinstance(name, str) or not re.fullmatch(r"[\w-]{1,80}", name):
            raise ValueError("Invalid agent name")
        if not isinstance(instructions, str) or len(instructions) > limits.max_context_chars:
            raise ValueError("Invalid agent instructions")
        self.name = name
        self.provider = provider
        self.instructions = instructions
        self.store = store if store is not None else InMemoryStore()
        self.limits = limits
        self.allowed_tools = frozenset(allowed_tools)
        self.approval_required = frozenset(approval_required)
        self.approve = approve
        self._tools: dict[str, Tool] = {}

    def tool(self, handler: Callable[..., Awaitable[object]]) -> Callable[..., Awaitable[object]]:
        """Register a tool. The allowlist separately grants execution permission."""
        tool = Tool.from_function(handler)
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool
        return handler

    async def run(
        self, prompt: str, *, session_id: str | None = None,
        on_event: Callable[[TraceEvent], None] | None = None,
    ) -> RunResult:
        self._validate_prompt(prompt)
        if session_id is None:
            session_id = uuid4().hex
        if not isinstance(session_id, str) or not re.fullmatch(r"[\w-]{1,128}", session_id):
            raise ValueError("Invalid session ID")

        run_id = uuid4().hex
        started = time.monotonic()
        events: list[TraceEvent] = []

        def emit(name: str, step: int = 0, tool: str | None = None, detail: str | None = None) -> None:
            event = TraceEvent(run_id, name, (time.monotonic() - started) * 1000, step, tool, detail)
            events.append(event)
            logger.info("%s", event, extra={"orqen_event": event})
            if on_event is not None:
                on_event(event)

        emit("run.started")
        try:
            async with asyncio.timeout(self.limits.timeout_s):
                key = f"{self.name}:{session_id}"
                if isinstance(self.store, InMemoryStore):
                    version, history = self.store.load(key)
                else:
                    version, history = await asyncio.to_thread(self.store.load, key)
                history.append(Message("user", prompt))
                tools = self._permitted_tools()
                output, usage = await self._execute(history, tools, emit)
            if isinstance(self.store, InMemoryStore):
                self.store.save(key, version, history)
            else:
                await asyncio.to_thread(self.store.save, key, version, history)
        except TimeoutError as error:
            emit("run.failed", detail="TimeoutError")
            raise ExecutionLimit("Execution deadline exceeded") from error
        except asyncio.CancelledError:
            emit("run.cancelled")
            raise
        except Exception as error:
            emit("run.failed", detail=type(error).__name__)
            raise
        emit("run.completed")
        return RunResult(run_id, session_id, output, usage, tuple(events))

    async def _execute(
        self, history: list[Message], tools: dict[str, Tool], emit: Callable[..., None]
    ) -> tuple[str, Usage]:
        schemas = tuple(tool.schema() for tool in tools.values())
        system = [Message("system", self.instructions)] if self.instructions else []
        input_tokens = output_tokens = tool_count = 0
        for step in range(1, self.limits.max_steps + 1):
            messages = (*system, *history)
            self._check_context(messages, schemas)
            emit("model.requested", step)
            for attempt in range(self.limits.provider_retries + 1):
                try:
                    reply = await self.provider.complete(
                        messages, schemas, max_output_tokens=self.limits.max_output_tokens
                    )
                    break
                except RetryableProviderError:
                    if attempt == self.limits.provider_retries:
                        raise
                    emit("model.retry", step, detail=str(attempt + 1))
                    await self._backoff(attempt)
            self._validate_reply(reply)
            input_tokens += reply.usage.input_tokens
            output_tokens += reply.usage.output_tokens
            emit("model.responded", step)
            history.append(Message("assistant", reply.content, reply.calls))
            if not reply.calls:
                return reply.content, Usage(input_tokens, output_tokens)
            tool_count += len(reply.calls)
            if tool_count > self.limits.max_tool_calls:
                raise ExecutionLimit("Tool call limit exceeded")
            if step == self.limits.max_steps:
                raise ExecutionLimit("Step limit exceeded before a final response")
            for call in reply.calls:
                tool = tools.get(call.name)
                result = await self._call_tool(call, tool, step, emit)
                history.append(Message("tool", result, tool_call_id=call.id))
        raise ExecutionLimit("Step limit exceeded")

    def _permitted_tools(self) -> dict[str, Tool]:
        return {name: tool for name, tool in self._tools.items() if name in self.allowed_tools}

    def _check_context(self, messages: tuple[Message, ...], schemas: tuple[dict, ...]) -> None:
        size = sum(
            len(message.content) + sum(len(call.id) + len(call.name) + len(call.arguments) for call in message.calls)
            for message in messages
        ) + len(json.dumps(schemas))
        if size > self.limits.max_context_chars:
            raise ExecutionLimit("Context character limit exceeded")

    @staticmethod
    async def _backoff(attempt: int) -> None:
        await asyncio.sleep(min(0.1 * 2 ** min(attempt, 6), 5))

    def _validate_prompt(self, prompt: str) -> None:
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > self.limits.max_input_chars:
            raise ValueError("Prompt must be non-empty and within max_input_chars")

    def _validate_reply(self, reply: Reply) -> None:
        if (
            not isinstance(reply, Reply) or not isinstance(reply.content, str)
            or not isinstance(reply.calls, tuple) or not isinstance(reply.usage, Usage)
            or any(type(count) is not int or count < 0 for count in (
                reply.usage.input_tokens, reply.usage.output_tokens,
            ))
        ):
            raise ProviderError("Invalid provider response")
        ids: set[str] = set()
        for call in reply.calls:
            if (
                not isinstance(call, ToolCall) or not isinstance(call.id, str)
                or not 0 < len(call.id) <= 256 or call.id in ids
                or not isinstance(call.name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", call.name)
                or not isinstance(call.arguments, str)
            ):
                raise ProviderError("Invalid provider tool call")
            ids.add(call.id)
        if len(reply.content) > self.limits.max_context_chars:
            raise ExecutionLimit("Response character limit exceeded")

    async def _call_tool(
        self, call: ToolCall, tool: Tool | None, step: int, emit: Callable[..., None]
    ) -> str:
        if tool is None:
            emit("tool.denied", step, call.name)
            return '{"error":"tool not permitted"}'
        try:
            if len(call.arguments) > self.limits.max_tool_payload_chars:
                raise ValueError("Arguments too large")
            arguments = tool.parse(call.arguments)
        except (ValueError, OverflowError, RecursionError):
            emit("tool.rejected", step, call.name)
            return '{"error":"invalid tool arguments"}'

        if call.name in self.approval_required:
            emit("approval.requested", step, call.name)
            try:
                approved = self.approve is not None and (
                    await self.approve(ApprovalRequest(call.name, arguments.copy()))
                ) is True
            except Exception as error:
                emit("approval.failed", step, call.name, type(error).__name__)
                return '{"error":"tool approval failed"}'
            if not approved:
                emit("approval.denied", step, call.name)
                return '{"error":"tool approval denied"}'
            emit("approval.granted", step, call.name)

        emit("tool.started", step, call.name)
        try:
            async with asyncio.timeout(self.limits.tool_timeout_s):
                value = await tool.handler(**arguments)
            result = json.dumps({"result": value}, allow_nan=False)
            if len(result) > self.limits.max_tool_payload_chars:
                raise ValueError("Tool result too large")
        except Exception as error:
            emit("tool.failed", step, call.name, type(error).__name__)
            return '{"error":"tool execution failed"}'
        emit("tool.completed", step, call.name)
        return result
