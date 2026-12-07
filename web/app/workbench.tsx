"use client";

import { useState } from "react";
import examples from "./examples.json";

type Example = keyof typeof examples;
const filenames: Record<Example, string> = { quickstart: "quickstart.py", local_tools: "local_tools.py" };

function Highlight({ source }: { source: string }) {
  const tokens = source.split(/("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|#.*|\b(?:async|await|from|import|def|if|return|class|for|in|or)\b|@\w+\.\w+)/g);
  return <>{tokens.map((token, index) => index % 2 === 0 ? token : <span key={index} className={token.startsWith("#") ? "comment" : /^["']/.test(token) ? "string" : "keyword"}>{token}</span>)}</>;
}

export function CodeExample() {
  const [active, setActive] = useState<Example>("quickstart");
  const [replayed, setReplayed] = useState(false);
  const [copyStatus, setCopyStatus] = useState("");
  const example = examples[active];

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
          {(Object.keys(filenames) as Example[]).map((key) => (
            <button key={key} type="button" aria-pressed={active === key} onClick={() => { setActive(key); setReplayed(false); setCopyStatus(""); }}>
              {filenames[key]}
            </button>
          ))}
        </div>
        <button type="button" className="copy" onClick={copy}>Copy code</button>
        <span className="sr-only" role="status">{copyStatus}</span>
        {copyStatus && <span className="copy-notice" aria-hidden="true">{copyStatus}</span>}
      </div>
      <div className="bench-body grid">
        <pre className="source" tabIndex={0} aria-label={filenames[active]}><code>{example.source.trimEnd().split("\n").map((line, index) => (
          <span className="code-line" key={index}><span aria-hidden="true" className="line-number">{index + 1}</span><Highlight source={line} />{"\n"}</span>
        ))}</code></pre>
        <div className="output">
          <div className="output-head flex flex-wrap items-center justify-between"><span>CAPTURED OUTPUT</span><button type="button" onClick={() => setReplayed(true)}>Replay output</button></div>
          <div aria-live="polite">
            {replayed ? <pre className="output-lines"><code>{example.output}</code></pre> : <p className="output-empty">Replay a recorded local run.</p>}
          </div>
        </div>
      </div>
    </div>
  );
}
