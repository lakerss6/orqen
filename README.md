# Orqen

**The execution layer for autonomous intelligence.**

Orqen is an open-source Python SDK for building agents with bounded model and tool execution. The SDK runs inside your application and exposes provider, tool, and session interfaces. The Next.js site provides a quickstart, a live support-ticket run inspector with human approval, a browser calculator, captured execution traces, and a research library at `/research/`.

![Mouse walkthrough of Orqen. Run a sample support ticket, approve and deny a follow-up, inspect worker recovery, and browse the SDK examples and research library.](docs/assets/orqen-walkthrough.gif)

## Install and run

Python 3.11 or newer is required. Install the SDK from the checkout.

```sh
git clone https://github.com/lakerss6/orqen.git
cd orqen
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python examples/quickstart.py
python examples/local_tools.py
python examples/sqlite_session.py
```

```python
import asyncio

from orqen import Agent, EchoProvider

agent = Agent("hello", EchoProvider())
print(asyncio.run(agent.run("Hello, Orqen.")).output)
```

The local echo example needs no credentials. The calculator example uses a deterministic provider to demonstrate a tool call and trace.

To run the remote example, install the optional adapter, set `OPENAI_API_KEY` in your Python process environment, and set `ORQEN_OPENAI_MODEL` to a Chat Completions model ID you have access to.

```sh
python -m pip install -e '.[openai]'
python examples/openai_agent.py "Summarize the purpose of an agent tool allowlist."
```

The example writes conversation state to `orqen.sqlite3` by default. Set `ORQEN_SQLITE_PATH` to override the location. Never place provider credentials in frontend environment variables or bundles.

## Reproduce worker recovery

On Linux or macOS, run this from the repository root after installation:

```sh
python examples/recovery_demo.py
```

The demo uses synthetic support data. It stops a child worker with SIGKILL after the sample destination commits a follow-up but before the run journal saves its tool result. A replacement worker resumes the same run. The destination uses the tool invocation ID as its unique key, so the observed follow-up count stays at one. Use `--crash before-action` to interrupt before the write, or `--json` to print the complete recorded trace.

## Test the SDK

```sh
python -m pip install -e '.[test,openai]'
python -m pytest
```

The provider transport tests use mocked HTTP responses and require no API key. The example tests compare the site’s captured output and code with the actual Python examples.

## Run the site

Use Node.js 22 or newer and pnpm 10. From the checkout:

```sh
cd web
pnpm install --frozen-lockfile
pnpm dev
```

Visit `http://localhost:3000`. Run `pnpm build` for a static export in `web/out`. Both commands bundle the SDK source and calculator example for the browser demo. The first live run downloads Pyodide from jsDelivr. The demos use deterministic providers and keep their inputs and sample follow-ups in the browser.

To serve the export in Docker, build from the repository root:

```sh
docker build -f web/Dockerfile -t orqen-web .
docker run --rm -p 3000:8080 orqen-web
```

## Development status

| Phase | Status | Scope |
| --- | --- | --- |
| 1 | Available | Landing page, SDK playground with live calculator and recorded output, research links, docs preview, repository structure |
| 2 | Available | Async Python SDK, typed tools, provider abstraction, bounded execution, SQLite sessions and explicit memory, traces |
| 3 | Local preview | Recoverable worker with SQLite checkpoints, durable traces, and an idempotent tool example |
| 4 | Planned | FastAPI API and PostgreSQL persistence |
| 5 | Planned | Dashboard for agents, executions, live logs, workflows, usage and estimated costs, latency, tools, and API keys |
| 6 | Planned | MCP integration |
| 7 | Planned | Distributed execution and Redis queue |

See [Architecture](docs/architecture.md) and the [SDK guide](docs/sdk.md). Released under the [MIT License](LICENSE).
