# Architecture

Orqen executes an agent in the calling Python process. Each run loads a session snapshot, adds the prompt, and alternates between model completions and scoped tool calls until a final response or an execution limit. The static Next.js site contains captured examples and a live calculator. The frontend build packages the SDK source and calculator example into a static asset. A browser worker loads Pyodide on demand and runs the calculator with the in-memory store and a deterministic provider. No host-side Python process or API credentials are needed for the site.

```mermaid
flowchart LR
    App[Python application] --> Agent[Agent executor]
    Agent --> Provider[Provider adapter]
    Agent --> Tools[Registered and permitted tools]
    Agent --> Store[Session store]
    Agent --> Trace[Structured trace events]
    App --> Memory[SQLite key-value memory]
```

## Execution contracts

- **Provider.** Implement the async `Provider.complete` protocol to receive messages, tool schemas, and a per-request output token budget. Return a `Reply` containing terminal text or tool calls and any usage reported by the model. The OpenAI adapter uses Chat Completions. The echo provider works offline.
- **Tools.** Registration creates a function schema from supported scalar annotations. An explicit allowlist controls both which tools are advertised and which can run. The SDK validates arguments before invoking trusted application code. Calls in a model turn run sequentially.
- **Sessions.** `InMemoryStore` is process-local. `SQLiteStore` provides durable state and versioned compare-and-swap writes. An agent name and session ID identify a session. Failed execution does not commit the conversation. Concurrent runs can both start, and one raises `SessionConflict` if the other saves first. Applications should serialize runs per session when tools have side effects.
- **Memory.** SQLite stores explicit namespaced JSON values through `remember` and `recall`. Your application decides which data to pass into tools or prompts.
- **Tracing.** The executor publishes structured events on the `orqen.execution` logger, including failures and cancellation. Successful runs also return their events, elapsed timings, and provider-reported token totals. Events omit prompts, model output, and tool payloads.

## Limits and failure behavior

`Limits` bounds input characters, request context characters, turn count, cumulative tool calls per run, tool argument and result sizes, tool duration, and the execution deadline. Output token limits are forwarded per completion and depend on provider support. The deadline covers session reads and execution. The successful session write follows the deadline and may finish if cancellation arrives during the SQLite commit.

The executor retries transient provider errors with bounded exponential backoff inside the deadline. Tool failures produce a sanitized error result for the model, and the executor does not automatically retry tool calls. A provider can request another attempt within the remaining tool budget. Tools run as trusted Python code and must yield to the event loop for cooperative cancellation. Use idempotent operations where possible, since tool side effects and session commits are separate.

Treat model output and tool arguments as untrusted data. Authorize resource access inside tools and namespace session and memory data at the application boundary. SQLite persists raw conversation and memory content on disk. Control access and retention at the application and filesystem layers.

## Related research

- ReAct studies alternating model reasoning and external actions. The SDK's provider and tool turns have a similar shape, with limits and permissions enforced by the application. [ReAct](https://arxiv.org/abs/2210.03629)
- Toolformer studies training language models to use APIs. Orqen handles runtime concerns such as publishing schemas, validating inputs, and permitting selected tools. [Toolformer](https://arxiv.org/abs/2302.04761)
- MemGPT studies tiered memory management for LLMs. Orqen exposes an explicit SQLite memory interface and leaves retrieval and context assembly to the application. [MemGPT](https://arxiv.org/abs/2310.08560)

## Local worker recovery

The durable runner holds a per-run OS file lock while it advances a SQLite journal. Model replies are checkpointed before a tool runs. Tool results and the next step are committed together. If the worker dies between a tool's external write and that commit, a replacement can call the tool again with the same invocation key. The destination controls deduplication. The local demo uses a separate SQLite database with a unique key to validate this failure window. See the [SDK recovery guide](sdk.md#resume-an-interrupted-run) for usage and constraints.

## Future services

The planned FastAPI service owns API authentication and execution routing. PostgreSQL will store shared platform records, and Redis will queue work for isolated workers. The dashboard will use those service interfaces for execution history, logs, workflow inspection, usage, latency, and credential management. These services and MCP integration are future phases.
