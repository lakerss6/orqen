import asyncio
import json

import pytest

from orqen import (
    Agent, EchoProvider, ExecutionLimit, Limits, ProviderError, Reply,
    RetryableProviderError, SQLiteStore, ToolCall, Usage,
)


class ScriptedProvider:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.requests = []

    async def complete(self, messages, tools, *, max_output_tokens):
        self.requests.append((messages, tools, max_output_tokens))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


def test_quickstart():
    result = asyncio.run(Agent("hello", EchoProvider()).run("Hello"))
    assert result.output == "Echo: Hello"
    assert [event.name for event in result.events] == [
        "run.started", "model.requested", "model.responded", "run.completed",
    ]
    assert all(event.run_id == result.run_id for event in result.events)


def test_async_tool_round_trip_and_usage(caplog):
    provider = ScriptedProvider(
        Reply(calls=(ToolCall("x", "add", '{"a":2,"b":3}'),), usage=Usage(4, 2)),
        Reply("5", usage=Usage(7, 1)),
    )
    agent = Agent("math", provider, allowed_tools={"add"}, limits=Limits(max_output_tokens=64))

    @agent.tool
    async def add(a: int, b: int = 1) -> int:
        return a + b

    with caplog.at_level("INFO", logger="orqen.execution"):
        result = asyncio.run(agent.run("Add 2 and 3"))
    assert result.output == "5"
    assert result.usage == Usage(11, 3)
    assert provider.requests[0][1][0]["function"]["parameters"]["required"] == ["a"]
    assert provider.requests[0][2] == 64
    tool_reply = provider.requests[1][0][-1]
    assert tool_reply.tool_call_id == "x"
    assert json.loads(tool_reply.content) == {"result": 5}
    assert any(record.orqen_event.name == "tool.completed" for record in caplog.records)


@pytest.mark.parametrize(
    ("allow", "arguments", "event"),
    [
        (False, '{"a":2}', "tool.denied"),
        (True, '{"a":true}', "tool.rejected"),
        (True, '{"a":2,"extra":1}', "tool.rejected"),
        (True, '[]', "tool.rejected"),
    ],
)
def test_tool_permissions_and_input_validation(allow, arguments, event):
    provider = ScriptedProvider(Reply(calls=(ToolCall("x", "run", arguments),)), Reply("done"))
    agent = Agent("bounded", provider, allowed_tools={"run"} if allow else frozenset())

    @agent.tool
    async def run(a: int) -> None:
        pytest.fail("Rejected tools must never execute")

    result = asyncio.run(agent.run("test"))
    assert any(item.name == event for item in result.events)
    assert bool(provider.requests[0][1]) == allow
    assert "error" in json.loads(provider.requests[1][0][-1].content)


def test_retryable_errors_are_retried_and_session_resumes(tmp_path):
    provider = ScriptedProvider(RetryableProviderError("transient"), Reply("first"))
    database = tmp_path / "state.sqlite3"
    agent = Agent("assistant", provider, store=SQLiteStore(database))
    result = asyncio.run(agent.run("initial", session_id="thread"))
    assert any(event.name == "model.retry" for event in result.events)
    second = ScriptedProvider(Reply("second"))
    reopened = Agent("assistant", second, store=SQLiteStore(database))
    asyncio.run(reopened.run("continue", session_id="thread"))
    assert [message.content for message in second.requests[0][0]] == ["initial", "first", "continue"]


def test_provider_failure_does_not_commit_session():
    provider = ScriptedProvider(ProviderError("permanent"), Reply("after"))
    agent = Agent("assistant", provider)
    with pytest.raises(ProviderError):
        asyncio.run(agent.run("failed", session_id="thread"))
    asyncio.run(agent.run("retry", session_id="thread"))
    assert [message.content for message in provider.requests[1][0]] == ["retry"]


@pytest.mark.parametrize("limits", [Limits(max_steps=1), Limits(max_tool_calls=0)])
def test_tool_budget_checks_before_side_effects(limits):
    provider = ScriptedProvider(Reply(calls=(ToolCall("a", "mutate", "{}"),)))
    agent = Agent("budget", provider, allowed_tools={"mutate"}, limits=limits)

    @agent.tool
    async def mutate() -> None:
        pytest.fail("Over-budget tool ran")

    with pytest.raises(ExecutionLimit):
        asyncio.run(agent.run("execute"))


def test_run_timeout_cancels_provider():
    cancelled = False

    class SlowProvider:
        async def complete(self, messages, tools, *, max_output_tokens):
            nonlocal cancelled
            try:
                await asyncio.sleep(10)
            finally:
                cancelled = True

    agent = Agent("slow", SlowProvider(), limits=Limits(timeout_s=0.03))
    with pytest.raises(ExecutionLimit, match="deadline"):
        asyncio.run(agent.run("execute"))
    assert cancelled


def test_tool_timeout_returns_safe_error():
    provider = ScriptedProvider(Reply(calls=(ToolCall("a", "slow", "{}"),)), Reply("finished"))
    agent = Agent("slow", provider, allowed_tools={"slow"}, limits=Limits(tool_timeout_s=0.02))

    @agent.tool
    async def slow() -> str:
        await asyncio.sleep(10)
        return "private content"

    result = asyncio.run(agent.run("execute"))
    assert result.output == "finished"
    assert any(event.name == "tool.failed" and event.detail == "TimeoutError" for event in result.events)
    assert json.loads(provider.requests[1][0][-1].content) == {"error": "tool execution failed"}


@pytest.mark.parametrize("prompt", [" ", 1, "x" * 20_000])
def test_invalid_user_input(prompt):
    agent = Agent("assistant", EchoProvider())
    with pytest.raises(ValueError):
        asyncio.run(agent.run(prompt))


@pytest.mark.parametrize("decision", ["approve", "deny", "missing", "error"])
def test_tool_approval_blocks_execution_until_granted(decision):
    from orqen import ApprovalRequest, Reply, ToolCall

    entered = asyncio.Event()
    release = asyncio.Event()
    invoked = []
    names = []

    class Provider:
        async def complete(self, messages, tools, *, max_output_tokens):
            if messages[-1].role == "tool":
                return Reply(messages[-1].content)
            return Reply(calls=(ToolCall("write-1", "write", '{"item":"sample"}'),))

    async def approve(request: ApprovalRequest) -> bool:
        assert request.tool == "write"
        assert request.arguments == {"item": "sample"}
        entered.set()
        await release.wait()
        if decision == "error":
            raise RuntimeError("private credential")
        return decision == "approve"

    async def scenario():
        agent = Agent("approval", Provider(), allowed_tools=frozenset({"write"}),
                      approval_required=frozenset({"write"}), approve=None if decision == "missing" else approve)

        @agent.tool
        async def write(item: str) -> str:
            invoked.append(item)
            return item

        task = asyncio.create_task(agent.run("try", on_event=lambda event: names.append(event.name)))
        if decision != "missing":
            await asyncio.wait_for(entered.wait(), 1)
            assert invoked == []
            assert "tool.started" not in names
            release.set()
        result = await task
        return result

    result = asyncio.run(scenario())
    assert "approval.requested" in names
    if decision == "approve":
        assert invoked == ["sample"]
        assert names.index("approval.granted") < names.index("tool.started")
    else:
        assert invoked == [] and "tool.started" not in names
        assert "error" in result.output
        assert "private credential" not in result.output
        assert ("approval.failed" if decision == "error" else "approval.denied") in names
