# SDK guide

Install from the repository with `python -m pip install -e .`. Python 3.11 or newer is required.

## Configure an agent

```python
from orqen import Agent, EchoProvider, Limits, SQLiteStore

store = SQLiteStore("orqen.sqlite3")
agent = Agent(
    "calculator",
    EchoProvider(),
    instructions="Use the add tool for arithmetic.",
    store=store,
    allowed_tools={"add"},
    limits=Limits(max_steps=4, max_tool_calls=3, timeout_s=20),
)

@agent.tool
async def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b
```

Use the [local tools example](../examples/local_tools.py) to exercise a tool-capable deterministic provider. The echo provider returns the last user prompt with an `Echo:` prefix. For an LLM, pass an adapter such as `OpenAIProvider` or implement the `Provider` protocol.

Tool arguments support `str`, `bool`, `int`, and `float`. Defaults make parameters optional. Return a JSON-serializable value. The SDK calls tools by keyword and rejects unexpected parameters and invalid types.

## Run and resume

Inside an async function:

```python
result = await agent.run("Hello", session_id="thread-1")
print(result.output)
print(result.usage)
for event in result.events:
    print(event.name, event.elapsed_ms)
```

Pass the same session ID to resume. Omit the ID to generate a new one, returned on `RunResult.session_id`. Sessions are scoped by agent name. Use separate names or stores for independent applications.

## Store explicit memory

```python
store.remember("team-1", "preferences", {"style": "concise"})
preferences = store.recall("team-1", "preferences", {})
```

Store values are JSON. SQLite operations are synchronous. The agent offloads SQLite session reads and writes to worker threads. Its built-in in-memory store runs directly. For explicit memory calls from async tools, use `await asyncio.to_thread(store.recall, namespace, key)` and the corresponding call for writes.

## Observe and handle failures

Subscribe to Python logging for `orqen.execution` at INFO. Each record has an `orqen_event` attribute with a run ID, event name, elapsed time, and optional step and tool details. Provider usage is aggregated across successful responses, when supplied.

Handle `ExecutionLimit`, `ProviderError`, and `SessionConflict` at your application boundary. A custom provider can raise `RetryableProviderError` for transient failures. Invalid run inputs raise `ValueError`. Tool failures are returned to the model in-band as sanitized error results.

## Resume an interrupted run

Preserve the generated run ID before starting a worker. A replacement process can use the same directory, agent definition, and revision to call `resume` again.

```python
from orqen import DurableRunner, SQLiteRunStore

runner = DurableRunner(agent, SQLiteRunStore("runs.sqlite3"), revision="triage-v1")
run_id = runner.create("Triage the sample ticket")
result = await runner.resume(run_id)
trace = runner.store.inspect(run_id)
```

Each durable run owns a separate conversation and does not write through the agent’s regular session store. The worker journals status, accepted model replies, provider attempt counts, and completed tool results. The total deadline starts on the first claim and continues while the worker is offline. A failed run is terminal. An interrupted or abandoned run can resume within its original limits. A completed run returns its stored result.

This local worker uses POSIX file locks on Linux or macOS. Put the database and its lock directory on a local filesystem and point every worker at the same canonical database path. Keep the lock files in place while any workers can run. `RunBusy` means another worker owns the run. Set a new revision when changing tool behavior, provider settings, or application policies. The runtime also checks the agent name, instructions, limits, and allowed tool schemas before resuming.

For a side-effecting tool, call `current_tool_invocation_id()` inside the handler and pass it to the destination’s idempotency mechanism. A tool may be invoked again if its effect succeeded just before the worker stopped. The runtime commits the completed result and its checkpoint together. Provider attempts reserved before a crash count against the retry budget, even when their responses were lost.

The inspection API shows status and trace metadata. The local SQLite checkpoint contains full messages and tool results so the worker can resume. Restrict access to the database and keep its contents out of public traces.

## Require human approval for a tool

Set `approval_required` to the subset of tool names that need review and pass an async `approve` policy. The runtime first checks the allowlist and validates the arguments. It then calls the policy with an `ApprovalRequest` and starts the tool only if the policy returns `True`. Missing policies, denied requests, and approval errors produce a sanitized tool error. Waiting for approval uses the run’s overall deadline.

The live support-ticket example waits for a browser decision before creating a sample follow-up. For durable runs, the approval policy may be called again when a tool invocation resumes. Applications that want to reuse a previous decision can store it against `current_tool_invocation_id()`, with their own reviewer identity and policy checks.
