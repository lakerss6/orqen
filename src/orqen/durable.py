"""Recoverable execution using an Agent and a local SQLite journal."""

import asyncio
import hashlib
import json
import time
from contextvars import ContextVar
from dataclasses import asdict
from typing import Callable
from uuid import uuid4

from .agent import Agent, logger
from .durable_store import RunConfigurationError, RunFailed, SQLiteRunStore, _Checkpoint
from .models import ExecutionLimit, Message, Reply, RetryableProviderError, RunResult, TraceEvent, Usage

_invocation_id: ContextVar[str | None] = ContextVar("orqen_invocation_id", default=None)


def current_tool_invocation_id() -> str:
    """Return the stable idempotency key inside a durable tool invocation."""
    invocation = _invocation_id.get()
    if invocation is None:
        raise RuntimeError("No durable tool invocation is active")
    return invocation


class DurableRunner:
    """Run existing agent tools and providers with SQLite checkpoints.

    Change revision whenever model settings, tool behavior, or application policy changes.
    """

    def __init__(self, agent: Agent, store: SQLiteRunStore, *, revision: str) -> None:
        if not isinstance(revision, str) or not revision.strip():
            raise ValueError("A non-empty agent revision is required")
        self.agent = agent
        self.store = store
        self.revision = revision

    def _configuration(self, schemas: tuple[dict, ...]) -> str:
        config = (self.revision, self.agent.name, self.agent.instructions,
                  asdict(self.agent.limits), schemas)
        if self.agent.approval_required:
            config = (*config, sorted(self.agent.approval_required))
        return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()

    def create(self, prompt: str) -> str:
        self.agent._validate_prompt(prompt)
        schemas = tuple(tool.schema() for _, tool in sorted(self.agent._permitted_tools().items()))
        run_id = uuid4().hex
        self.store._create(run_id, self._configuration(schemas), prompt)
        return run_id

    async def resume(self, run_id: str) -> RunResult:
        with self.store._claim(run_id):
            record = self.store._load(run_id)
            tools = dict(sorted(self.agent._permitted_tools().items()))
            schemas = tuple(tool.schema() for tool in tools.values())
            if record.configuration != self._configuration(schemas):
                raise RunConfigurationError("Worker configuration differs from the stored run")
            if record.status == "failed":
                raise RunFailed(f"Run {run_id} has already failed")
            state = record.state
            if record.status == "completed":
                return self._result(run_id, state)
            deadline = record.deadline if record.deadline is not None else time.time() + self.agent.limits.timeout_s

            def event(name: str, step: int = 0, tool: str | None = None, detail: str | None = None) -> TraceEvent:
                observed = TraceEvent(run_id, name, max(0, time.time() - record.started) * 1000, step, tool, detail)
                logger.info("%s", observed, extra={"orqen_event": observed})
                return observed

            def emit(name: str, step: int = 0, tool: str | None = None, detail: str | None = None) -> None:
                self.store._emit(event(name, step, tool, detail))

            self.store._save(run_id, state, event("run.started" if record.status == "queued" else "run.recovered"),
                             deadline=deadline)
            try:
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise ExecutionLimit("Durable run deadline exceeded")
                async with asyncio.timeout(remaining):
                    while True:
                        if time.time() >= deadline:
                            raise ExecutionLimit("Durable run deadline exceeded")
                        if state.pending:
                            call = state.pending[state.cursor]
                            invocation = f"{run_id}:{state.step}:{state.cursor}"
                            first_attempt = self.store._begin_tool(run_id, invocation, state.step, state.cursor)
                            if not first_attempt:
                                emit("tool.retried", state.step, call.name)
                            token = _invocation_id.set(invocation)
                            try:
                                result = await self.agent._call_tool(call, tools.get(call.name), state.step, emit)
                            finally:
                                _invocation_id.reset(token)
                            state.history.append(Message("tool", result, tool_call_id=call.id))
                            checkpoint = event("run.checkpointed", state.step, call.name, "tool")
                            state.cursor += 1
                            if state.cursor == len(state.pending):
                                state.pending = ()
                                state.cursor = 0
                                state.step += 1
                            self.store._save(run_id, state, checkpoint, finished_tool=(invocation, result))
                            await asyncio.sleep(0)
                            continue

                        reply = await self._request(run_id, state, schemas, event)
                        state.history.append(Message("assistant", reply.content, reply.calls))
                        state.usage = Usage(state.usage.input_tokens + reply.usage.input_tokens,
                                            state.usage.output_tokens + reply.usage.output_tokens)
                        responded = event("model.responded", state.step)
                        if not reply.calls:
                            state.output = reply.content
                            self.store._save(run_id, state, responded, event("run.completed", state.step),
                                             status="completed")
                            break
                        state.tool_count += len(reply.calls)
                        if state.tool_count > self.agent.limits.max_tool_calls:
                            raise ExecutionLimit("Tool call limit exceeded")
                        if state.step >= self.agent.limits.max_steps:
                            raise ExecutionLimit("Step limit exceeded before a final response")
                        state.pending = reply.calls
                        state.attempts = 0
                        self.store._save(run_id, state, responded, event("run.checkpointed", state.step, detail="model"))
                        await asyncio.sleep(0)
            except asyncio.CancelledError:
                self.store._save(run_id, self.store._load(run_id).state, event("run.interrupted"), status="interrupted")
                raise
            except Exception as error:
                self.store._save(run_id, self.store._load(run_id).state,
                                 event("run.failed", state.step, detail=type(error).__name__), status="failed")
                if isinstance(error, TimeoutError):
                    raise ExecutionLimit("Durable run deadline exceeded") from error
                raise
            return self._result(run_id, state)

    async def _request(
        self, run_id: str, state: _Checkpoint, schemas: tuple[dict, ...],
        event: Callable[[str, int, str | None, str | None], TraceEvent],
    ) -> Reply:
        system = (Message("system", self.agent.instructions),) if self.agent.instructions else ()
        messages = (*system, *state.history)
        self.agent._check_context(messages, schemas)
        while state.attempts <= self.agent.limits.provider_retries:
            if state.attempts:
                self.store._emit(event("model.retry", state.step, None, str(state.attempts)))
                await self.agent._backoff(state.attempts - 1)
            state.attempts += 1
            self.store._save(run_id, state, event("model.requested", state.step, None, None))
            try:
                reply = await self.agent.provider.complete(
                    messages, schemas, max_output_tokens=self.agent.limits.max_output_tokens
                )
            except RetryableProviderError:
                self.store._emit(event("model.failed", state.step, None, "RetryableProviderError"))
                if state.attempts > self.agent.limits.provider_retries:
                    raise
            else:
                self.agent._validate_reply(reply)
                return reply
        raise ExecutionLimit("Provider attempt budget exhausted during recovery")

    def _result(self, run_id: str, state: _Checkpoint) -> RunResult:
        return RunResult(run_id, run_id, state.output, state.usage, self.store.inspect(run_id).events)
