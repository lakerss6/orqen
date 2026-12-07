import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import Link from "next/link";
import { github, Icon } from "./site-chrome";
import { RecoveryWalkthrough } from "./recovery-walkthrough";
import { RunInspector, type SupportCase } from "./run-inspector";
import { LiveDemo } from "./live-demo";
import { ExecutionTrace } from "./execution-trace";
import { CodeExample } from "./workbench";
import { BeginnerGuide } from "./beginner-guide";
import recording from "./recovery-recording.json";

const guides = [
  { title: "Quickstart", text: "Install from source and run a local agent without credentials.", href: "#install", icon: "terminal" },
  { title: "Tools and permissions", text: "Register typed tools, validate arguments, and grant permissions per agent.", href: "#permissions", icon: "tools" },
  { title: "Sessions and memory", text: "Resume a conversation and store application data with SQLite.", href: "#sessions", icon: "memory" },
];

function Architecture() {
  return (
    <figure className="diagram" aria-labelledby="architecture-caption">
      <div className="diagram-title mono"><span className="signal" /> SDK ARCHITECTURE</div>
      <div className="diagram-stage">
        <svg aria-hidden="true" className="routes" viewBox="0 0 600 320" preserveAspectRatio="none">
          <path className="wire" d="M300 42V120 M300 178V218H100V269 M300 178V269 M300 218H500V269"/>
          <path className="pulse" d="M300 42V120 M300 178V218H100V269 M300 178V269 M300 218H500V269"/>
          <circle cx="300" cy="218" r="4" fill="var(--ink)" />
        </svg>
        <div className="node input-node">Application</div>
        <div className="node core-node"><Icon name="mark" /> <span>Orqen Agent<small>Async execution loop</small></span></div>
        <div className="leaf-nodes">
          <div className="node"><span>Model</span><small>Provider</small></div>
          <div className="node"><span>Tools</span><small>Allowlist</small></div>
          <div className="node"><span>State</span><small>Session store</small></div>
        </div>
      </div>
      <figcaption id="architecture-caption" className="mono">Provider turns, scoped tools, and session state run in your Python process.</figcaption>
    </figure>
  );
}

function RunPreview() {
  const milestones = [
    { name: "tool.completed", tool: "lookup_account", title: "Account looked up" },
    { name: "approval.granted", tool: "create_followup", title: "Follow-up approved" },
    { name: "run.recovered", title: "Worker recovered" },
    { name: "run.completed", title: "Run completed" },
  ];

  return (
    <div className="hero-preview">
      <div className="hero-preview-bar">
        <span><Icon name="pulse" /> Execution trace</span>
        <span className="mono">RECORDED RUN</span>
      </div>
      <div className="hero-preview-body">
        <p className="mono">DEMO-42 / SUPPORT TRIAGE</p>
        <h2>Broken shipment link</h2>
        <ol aria-label="Recorded support run milestones">
          {milestones.flatMap((item) => {
            const event = recording.events.find((entry) => entry.name === item.name &&
              (!item.tool || entry.tool === item.tool));
            return event ? [(
              <li key={item.name}>
                <span className="preview-event-dot" aria-hidden="true" />
                <span>{item.title}<code>{event.name}</code></span>
                <span className="mono hero-preview-elapsed">{Math.round(event.elapsed_ms)} ms</span>
              </li>
            )] : [];
          })}
        </ol>
      </div>
      <div className="hero-preview-footer">
        <span>{recording.followups_after_recovery} follow-up recorded</span>
        <a href="#recovery">Inspect recovery</a>
      </div>
    </div>
  );
}

export default function Home() {
  const cases: SupportCase[] = JSON.parse(readFileSync(resolve("../examples/support_cases.json"), "utf8"));
  return (
    <main>
      <section className="hero">
        <div className="wrap hero-layout grid items-center">
          <div className="hero-copy">
            <p className="eyebrow hero-kicker"><span className="signal" /> OPEN-SOURCE PYTHON SDK</p>
            <h1>Intelligence needs <em>infrastructure.</em></h1>
            <p className="lede">Build AI agents that pause for approval, record their actions, and recover from a worker crash.</p>
            <div className="actions flex flex-wrap"><a className="button primary" href="#playground">Open the live demo</a><a className="button secondary" href="#install">SDK quickstart</a></div>
            <p className="hero-status mono"><a href="#availability">Developer preview</a><span aria-hidden="true">·</span><a href="#start-here">New to agents?</a></p>
          </div>
          <RunPreview />
        </div>
      </section>
      <BeginnerGuide />
      <RunInspector cases={cases} />
      <section id="platform" className="platform-section">
        <div className="wrap platform-intro">
          <div className="section-intro"><p className="eyebrow">THE PLATFORM</p><h2>Give models a controlled way to act.</h2><p>Orqen runs between your model, your Python tools, and the state your application keeps. Start with the local provider, then connect OpenAI or implement your own adapter.</p></div>
          <Architecture />
        </div>
        <div className="sdk-band" aria-label="SDK capabilities">
          <div className="wrap sdk-grid">
            <div><Icon name="tools" /><div><h3>Control what can run</h3><p>Register async Python tools, allow them by name, and validate arguments before calling them. Set a budget for steps, tool calls, and time.</p></div></div>
            <div><Icon name="memory" /><div><h3>Keep state in your app</h3><p>Use an in-memory store for tests or SQLite for durable sessions. Decide which application data to store and when to give it back to the model.</p></div></div>
            <div><Icon name="pulse" /><div><h3>Know what happened</h3><p>Inspect provider turns, tool calls, retries, and failures. Use a deterministic provider to exercise the same loop without a remote model.</p></div></div>
          </div>
        </div>
      </section>
      <RecoveryWalkthrough />
      <section id="calculator" className="wrap work-section">
        <div className="section-intro">
          <p className="eyebrow">SDK QUICKSTART</p>
          <h2>Try the tool allowlist.</h2>
          <p>Add two integers with the Python SDK. Turn off tool access and run again to see how the allowlist responds. The calculator uses a deterministic provider and needs no API key.</p>
        </div>
        <LiveDemo />
      </section>
      <section id="code" className="code-section">
        <div className="wrap">
          <div className="section-intro">
            <p className="eyebrow">SDK EXAMPLES</p>
            <h2>From Python source to a run.</h2>
            <p>Start with the local provider, add a scoped tool, then reopen a conversation from SQLite. Each example shows the original source and output captured from the Python script.</p>
          </div>
          <CodeExample />
        </div>
      </section>
      <section className="trace-section" id="trace">
        <div className="wrap trace-layout">
          <div className="section-intro">
            <p className="eyebrow">EXECUTION TRACE</p>
            <h2>See what your agent did.</h2>
            <p>Follow a calculator agent through a provider turn, an allowed tool call, and the final response. Select an event to see what happened at that step.</p>
          </div>
          <ExecutionTrace />
        </div>
      </section>
      <section id="docs" className="wrap docs-section">
        <div className="section-intro">
          <p className="eyebrow">DOCUMENTATION</p>
          <h2>Build your first agent.</h2>
          <p>Start locally, then add tools, persistent state, and a model provider.</p>
        </div>
        <div className="docs-grid grid">
          {guides.map((guide) => <a className="guide" href={guide.href} key={guide.href}><Icon name={guide.icon} /><h3>{guide.title}</h3><p>{guide.text}</p></a>)}
        </div>
        <div className="manual">
          <article id="install"><h3>Install from source</h3><p>Use Python 3.11 or newer.</p><pre><code>{`git clone ${github}.git
cd orqen
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python examples/quickstart.py`}</code></pre></article>
          <article id="permissions"><h3>Configure tool permissions</h3><p>Register async functions with <code>@agent.tool</code> and grant access by name with <code>allowed_tools</code>. Orqen validates arguments before calling a tool. Set turn, tool-call, and timeout budgets with <code>Limits</code>.</p></article>
          <article id="sessions"><h3>Persist sessions and memory</h3><p>Pass <code>SQLiteStore("orqen.sqlite3")</code> to your agent and reuse a <code>session_id</code> to resume a conversation. Use <code>remember</code> and <code>recall</code> for explicit, namespaced JSON memory.</p></article>
        </div>
      </section>
      <section className="reading-strip">
        <div className="wrap reading-inner">
          <div><p className="eyebrow">RESEARCH LIBRARY</p><h2>Read the work behind agent systems.</h2><p>Twelve papers on model and tool loops, agent memory, and evaluation.</p></div>
          <Link className="button secondary" href="/research/">Browse research</Link>
        </div>
      </section>
      <section className="roadmap" id="availability">
        <div className="wrap roadmap-grid grid">
          <div><p className="eyebrow"><span className="signal" /> DEVELOPER PREVIEW</p><h2>Python SDK and local runner</h2><p>Try tool approval, traces, SQLite sessions, and single-host crash recovery. The current release is intended for evaluation and controlled internal pilots.</p></div>
          <div><p className="eyebrow planned">PLANNED</p><h2>Hosted execution</h2><p>Standalone runtime, FastAPI and PostgreSQL services, developer dashboard, MCP integration, and distributed execution with Redis.</p></div>
        </div>
        <div className="wrap faq">
          <h2>Common questions</h2>
          <details><summary>Do I need an API key?</summary><p>The browser calculator and the local examples use deterministic providers. The optional OpenAI adapter reads credentials from your Python environment when you connect to a remote model.</p></details>
          <details><summary>Where does an agent run?</summary><p>The SDK normally runs inside your Python application. The live calculator runs a copy of the SDK in a browser worker. The first run downloads Python, and the calculator inputs stay in the browser.</p></details>
          <details><summary>What happens when a tool is blocked?</summary><p>The allowlist prevents the function from running. The provider receives an error result and the trace records a <code>tool.denied</code> event.</p></details>
        </div>
      </section>
    </main>
  );
}
