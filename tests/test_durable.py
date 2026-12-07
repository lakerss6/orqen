import asyncio
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from runpy import run_path

import pytest

from orqen import (
    Agent, DurableRunner, EchoProvider, ExecutionLimit, Limits, RunConfigurationError,
    Message, Reply, RunFailed, SQLiteRunStore, ToolCall, current_tool_invocation_id,
)

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Local worker ownership uses flock")
ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/recovery_demo.py"


@pytest.mark.parametrize(("crash_point", "initial_count"), [("before-action", 0), ("after-action", 1)])
def test_worker_recovers_after_sigkill(crash_point, initial_count):
    output = subprocess.check_output(
        [sys.executable, str(EXAMPLE), "--json", "--crash", crash_point],
        text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, timeout=25,
    )
    run = json.loads(output)
    assert run["initial_run_id"] == run["run_id"]
    assert run["status_at_crash"] == "running"
    assert run["status"] == "completed"
    assert run["followups_at_crash"] == initial_count
    assert run["followups_after_recovery"] == 1
    events = [(entry["name"], entry["tool"]) for entry in run["events"]]
    assert events.count(("tool.started", "lookup_account")) == 1
    assert events.count(("tool.started", "create_followup")) == 2
    assert events.count(("tool.retried", "create_followup")) == 1
    assert events.count(("run.recovered", None)) == 1
    assert events.count(("model.retry", None)) == 1
    if crash_point == "after-action":
        recorded = json.loads((ROOT / "web/app/recovery-recording.json").read_text())
        assert [(entry["name"], entry["tool"]) for entry in recorded["events"]] == events
        assert recorded["followups_after_recovery"] == run["followups_after_recovery"]
        assert recorded["output"] == run["output"]


def test_a_second_process_cannot_advance_a_claimed_run(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "examples"))
    demo = run_path(str(EXAMPLE))
    runner = demo["build_runner"](tmp_path)
    run_id = runner.create(demo["TICKET"])
    command = demo["worker_command"]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    with subprocess.Popen(command(tmp_path, run_id, "after-action"), stdout=subprocess.PIPE,
                          text=True, env=env) as original:
        try:
            demo["wait_for_crash_point"](original)
            trace = runner.store.inspect(run_id)
            duplicate = subprocess.run(command(tmp_path, run_id), env=env, timeout=8, check=False)
            assert duplicate.returncode == 3
            assert runner.store.inspect(run_id) == trace
        finally:
            original.kill()
            original.wait(timeout=5)
    result = asyncio.run(runner.resume(run_id))
    assert result.output == "Prepared one follow-up for DEMO-42."
    assert asyncio.run(runner.resume(run_id)) == result
    with closing(sqlite3.connect(runner.store.path)) as journal:
        rows = journal.execute(
            "SELECT id, result FROM agent_tool_invocations WHERE run_id = ? ORDER BY step", (run_id,)
        ).fetchall()
    assert [key for key, _ in rows] == [f"{run_id}:1:0", f"{run_id}:2:0"]
    assert all("result" in json.loads(result) for _, result in rows)


def test_cancelled_provider_attempt_does_not_reset_retry_budget(tmp_path):
    entered = asyncio.Event()

    class SlowProvider:
        async def complete(self, messages, tools, *, max_output_tokens):
            entered.set()
            await asyncio.sleep(60)

    async def scenario():
        store = SQLiteRunStore(tmp_path / "runs.sqlite3")
        agent = Agent("slow", SlowProvider(), limits=Limits(provider_retries=0))
        runner = DurableRunner(agent, store, revision="v1")
        run = runner.create("private prompt")
        task = asyncio.create_task(runner.resume(run))
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert store.inspect(run).status == "interrupted"
        with pytest.raises(ExecutionLimit, match="attempt budget"):
            await runner.resume(run)
        assert store.inspect(run).status == "failed"
        with pytest.raises(RunFailed):
            await runner.resume(run)
        assert "private prompt" not in repr(store.inspect(run))
    asyncio.run(scenario())


def test_recovery_requires_matching_permissions_and_revision(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs.sqlite3")
    agent = Agent("hello", EchoProvider(), allowed_tools={"lookup"})

    @agent.tool
    async def lookup() -> str:
        return "sample"

    runner = DurableRunner(agent, store, revision="v1")
    run = runner.create("test")
    with pytest.raises(RunConfigurationError):
        asyncio.run(DurableRunner(agent, store, revision="v2").resume(run))
    agent.allowed_tools = frozenset()
    with pytest.raises(RunConfigurationError):
        asyncio.run(runner.resume(run))
    assert store.inspect(run).status == "queued"


def test_recovery_reuses_first_result_in_a_batch(tmp_path):
    first_calls = []
    second_calls = []
    entered = asyncio.Event()

    class BatchProvider:
        async def complete(self, messages, tools, *, max_output_tokens):
            if messages[-1].role == "user":
                return Reply(calls=(ToolCall("a", "first", "{}"), ToolCall("b", "second", "{}")))
            assert messages[-2:] == (
                Message("tool", '{"result": 1}', tool_call_id="a"),
                Message("tool", '{"result": 2}', tool_call_id="b"),
            )
            return Reply("both results received")

    async def scenario():
        agent = Agent("batch", BatchProvider(), allowed_tools={"first", "second"}, limits=Limits(max_tool_calls=2))

        @agent.tool
        async def first() -> int:
            first_calls.append(current_tool_invocation_id())
            return 1

        @agent.tool
        async def second() -> int:
            second_calls.append(current_tool_invocation_id())
            if len(second_calls) == 1:
                entered.set()
                await asyncio.sleep(60)
            return 2

        store = SQLiteRunStore(tmp_path / "runs.sqlite3")
        runner = DurableRunner(agent, store, revision="batch-v1")
        run = runner.create("run both")
        task = asyncio.create_task(runner.resume(run))
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        result = await DurableRunner(agent, store, revision="batch-v1").resume(run)
        assert result.output == "both results received"
        assert first_calls == [f"{run}:1:0"]
        assert second_calls == [f"{run}:1:1"] * 2
    asyncio.run(scenario())


def test_worker_downtime_counts_toward_original_deadline(tmp_path, monkeypatch):
    entered = asyncio.Event()
    timestamp = 1_000.0
    monkeypatch.setattr("orqen.durable.time.time", lambda: timestamp)

    class SlowProvider:
        async def complete(self, messages, tools, *, max_output_tokens):
            entered.set()
            await asyncio.sleep(60)

    async def scenario():
        nonlocal timestamp
        store = SQLiteRunStore(tmp_path / "runs.sqlite3")
        agent = Agent("slow", SlowProvider(), limits=Limits(timeout_s=3))
        runner = DurableRunner(agent, store, revision="v1")
        run = runner.create("wait")
        task = asyncio.create_task(runner.resume(run))
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        timestamp += 4
        with pytest.raises(ExecutionLimit, match="deadline"):
            await runner.resume(run)
        events = store.inspect(run).events
        assert sum(event.name == "model.requested" for event in events) == 1
    asyncio.run(scenario())
