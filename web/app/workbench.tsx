"use client";

import { useState } from "react";
import examples from "./examples.json";

type Example = keyof typeof examples;
const guides: Record<Example, { label: string; description: string; reference: string; href: string }> = {
  quickstart: { label: "First agent", description: "Send a prompt to the deterministic echo provider and read the response from RunResult.", reference: "Install the SDK", href: "#install" },
  local_tools: { label: "Tool calling", description: "Allow an async add function, validate its inputs, and inspect the events emitted during execution.", reference: "Read about permissions", href: "#permissions" },
  sqlite_session: { label: "SQLite sessions", description: "Open the same SQLite database in a new store instance, recover the conversation, and continue it.", reference: "Read about sessions", href: "#sessions" },
};

function Highlight({ source }: { source: string }) {
  const tokens = source.split(/("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|#.*|\b(?:async|await|from|import|def|if|return|class|for|in|or)\b|@\w+\.\w+)/g);
  return <>{tokens.map((token, index) => index % 2 === 0 ? token : <span key={index} className={token.startsWith("#") ? "comment" : /^["']/.test(token) ? "string" : "keyword"}>{token}</span>)}</>;
}

export function CodeExample() {
  const [active, setActive] = useState<Example>("quickstart");
  const [replayed, setReplayed] = useState(true);
  const [copyStatus, setCopyStatus] = useState("");
  const example = examples[active];
  const guide = guides[active];
  const filename = `${active}.py`;

  async function copy() {
    try {
      await navigator.clipboard.writeText(example.source);
      setCopyStatus("Copied");
    } catch {
      setCopyStatus("Copy unavailable");
    }
  }

  return (
    <div className="workbench">
      <div className="bench-bar flex flex-wrap items-center justify-between">
        <div role="group" aria-label="Python examples" className="example-tabs">
          {(Object.keys(guides) as Example[]).map((key) => (
            <button key={key} type="button" aria-pressed={active === key} onClick={() => { setActive(key); setReplayed(true); setCopyStatus(""); }}>
              {guides[key].label}
            </button>
          ))}
        </div>
        <button type="button" className="copy" onClick={copy}>Copy code</button>
        <span className="sr-only" role="status">{copyStatus}</span>
        {copyStatus && <span className="copy-notice" aria-hidden="true">{copyStatus}</span>}
      </div>
      <div className="bench-body grid">
        <div className="editor"><div className="file-bar mono"><span>examples/{filename}</span><span>PYTHON</span></div><pre className="source" tabIndex={0} aria-label={filename}><code>{example.source.trimEnd().split("\n").map((line, index) => (
          <span className="code-line" key={index}><span aria-hidden="true" className="line-number">{index + 1}</span><Highlight source={line} />{"\n"}</span>
        ))}</code></pre></div>
        <div className="output">
          <div className="output-head flex flex-wrap items-center justify-between"><span>CAPTURED TERMINAL</span><button type="button" aria-expanded={replayed} onClick={() => setReplayed(!replayed)}>{replayed ? "Hide output" : "Show output"}</button></div>
          <p className="shell-command"><span aria-hidden="true">$ </span>python examples/{filename}</p>
          <div aria-live="polite">
            {replayed ? <pre className="output-lines"><code>{example.output}</code></pre> : <p className="output-empty">Replay a recorded local run.</p>}
          </div>
        </div>
      </div>
      <div className="example-guide"><p>{guide.description}</p><a href={guide.href}>{guide.reference}</a></div>
    </div>
  );
}
