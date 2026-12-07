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
