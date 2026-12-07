import { LiveDemo } from "./live-demo";
import { ExecutionTrace } from "./execution-trace";
import { CodeExample } from "./workbench";

const github = "https://github.com/lakerss6/orqen";
const guides = [
  { title: "Quickstart", text: "Install from source and run a local agent without credentials.", href: "#install", icon: "terminal" },
  { title: "Tools and permissions", text: "Register typed tools, validate arguments, and grant permissions per agent.", href: "#permissions", icon: "tools" },
  { title: "Sessions and memory", text: "Resume a conversation and store application data with SQLite.", href: "#sessions", icon: "memory" },
];

const papers = [
  {
    topic: "Agent loops", id: "2210.03629", date: "2022",
    title: "ReAct: Synergizing Reasoning and Acting in Language Models",
    authors: "Shunyu Yao et al.",
    note: "ReAct explores interleaving reasoning with actions. Orqen’s execution loop similarly feeds tool results into the next model turn.",
    section: "#trace", related: "Inspect the execution loop",
  },
  {
    topic: "Tool use", id: "2302.04761", date: "2023",
    title: "Toolformer: Language Models Can Teach Themselves to Use Tools",
    authors: "Timo Schick et al.",
    note: "Toolformer studies how models learn to invoke APIs. Orqen handles the application side with typed tool schemas and explicit permissions.",
    section: "#playground", related: "Try tool permissions",
  },
  {
    topic: "Memory", id: "2310.08560", date: "2023",
    title: "MemGPT: Towards LLMs as Operating Systems",
    authors: "Charles Packer et al.",
    note: "MemGPT explores moving information between memory tiers. Orqen provides explicit SQLite persistence and leaves retrieval decisions to the application.",
    section: "#sessions", related: "Explore session storage",
  },
];

function Icon({ name }: { name: string }) {
  const paths: Record<string, string> = {
    mark: "M12 2 21 7v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5",
    terminal: "m5 6 5 6-5 6 M12 18h7",
    tools: "m8 5-6 7 6 7 M16 5l6 7-6 7 M14 3l-4 18",
    pulse: "M2 12h5l3-6 4 12 3-6h5",
    memory: "M4 5c0-2 16-2 16 0v14c0 2-16 2-16 0z M4 5c0 2 16 2 16 0 M4 12c0 2 16 2 16 0",
  };
  return <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.45" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}

function Brand() {
  return <a href="#" className="brand"><Icon name="mark" />Orqen</a>;
}

function Architecture() {
  return (
    <figure className="diagram" aria-labelledby="architecture-caption">
      <div className="diagram-title mono"><span className="signal" /> SDK ARCHITECTURE</div>
      <div className="diagram-stage">
        <svg aria-hidden="true" className="routes" viewBox="0 0 600 320" preserveAspectRatio="none">
          <path className="wire" d="M300 42V120 M300 178V218H100V269 M300 178V269 M300 218H500V269"/>
          <path className="pulse" d="M300 42V120 M300 178V218H100V269 M300 178V269 M300 218H500V269"/>
          <circle cx="300" cy="218" r="4" fill="var(--mint)" />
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

export default function Home() {
  return (
    <>
      <header className="site-header">
        <div className="wrap flex items-center justify-between">
          <Brand />
          <nav aria-label="Main navigation" className="flex items-center"><a href="#docs">Docs</a><a href={github}>GitHub</a><a href="#playground">Playground</a><a href="#research">Research</a></nav>
        </div>
      </header>
      <main>
        <section className="hero">
          <div className="wrap hero-layout grid items-center">
            <div className="hero-copy">
              <p className="eyebrow"><span className="signal" /> OPEN SOURCE · PYTHON SDK</p>
              <h1>Intelligence needs <em>infrastructure.</em></h1>
              <p className="lede">Build, orchestrate, and execute autonomous agents with a programmable runtime.</p>
              <div className="actions flex flex-wrap"><a className="button primary" href="#install">Get Started</a><a className="button secondary" href={github}>View GitHub</a></div>
            </div>
            <Architecture />
          </div>
        </section>
        <section className="sdk-band" aria-label="SDK capabilities">
          <div className="wrap sdk-grid">
            <div><Icon name="tools" /><div><h2>Scoped tool execution</h2><p>Choose which Python functions each agent can call.</p></div></div>
            <div><Icon name="memory" /><div><h2>Durable session state</h2><p>Resume conversations and store explicit memory with SQLite.</p></div></div>
            <div><Icon name="pulse" /><div><h2>Structured traces</h2><p>Track provider turns, tool calls, retries, and failures.</p></div></div>
          </div>
        </section>
        <section id="playground" className="wrap work-section">
          <div className="section-intro">
            <p className="eyebrow">SDK PLAYGROUND</p>
            <h2>Run an agent in your browser.</h2>
            <p>Add two integers with the Python SDK. Turn off tool access and run again to see how the allowlist responds. The calculator uses a deterministic provider and needs no API key.</p>
          </div>
          <LiveDemo />
          <div className="source-preview">
            <h3>Run the examples locally</h3>
            <p>Copy the Python source or replay output captured from the example scripts.</p>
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
        <section id="research" className="research-section">
          <div className="wrap">
            <div className="section-intro">
              <p className="eyebrow">RESEARCH</p>
              <h2>Research behind agent systems.</h2>
              <p>Three arXiv papers on the problems Orqen works with. Each connects to an SDK feature you can explore here.</p>
            </div>
            <div className="research-grid">
              {papers.map((paper) => (
                <article className="paper" key={paper.id}>
                  <p className="eyebrow">{paper.topic} · {paper.date}</p>
                  <h3>{paper.title}</h3>
                  <p className="paper-author">{paper.authors}</p>
                  <p>{paper.note}</p>
                  <div className="paper-links">
                    <a href={`https://arxiv.org/abs/${paper.id}`}>Read on arXiv</a>
                    <a href={paper.section}>{paper.related}</a>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>
        <section className="roadmap">
          <div className="wrap roadmap-grid grid">
            <div><p className="eyebrow"><span className="signal" /> AVAILABLE</p><h2>Python SDK</h2><p>In-process execution, provider adapters, typed tools, SQLite sessions and memory, and structured traces.</p></div>
            <div><p className="eyebrow planned">PLANNED</p><h2>Hosted execution</h2><p>Standalone runtime, FastAPI and PostgreSQL services, developer dashboard, MCP integration, and distributed execution with Redis.</p></div>
          </div>
          <div className="wrap faq">
            <h2>Common questions</h2>
            <details><summary>Do I need an API key?</summary><p>The browser calculator and both local examples use deterministic providers. The optional OpenAI adapter reads credentials from your Python environment when you connect to a remote model.</p></details>
            <details><summary>Where does an agent run?</summary><p>The SDK normally runs inside your Python application. The live calculator runs a copy of the SDK in a browser worker. The first run downloads Python, and the calculator inputs stay in the browser.</p></details>
            <details><summary>What happens when a tool is blocked?</summary><p>The allowlist prevents the function from running. The provider receives an error result and the trace records a <code>tool.denied</code> event.</p></details>
          </div>
        </section>
      </main>
      <footer className="wrap site-footer flex flex-wrap items-center justify-between"><Brand /><p>The execution layer for autonomous intelligence.</p><a href={`${github}/blob/main/LICENSE`}>MIT License</a></footer>
    </>
  );
}
