"use client";

import { useState } from "react";
import examples from "./examples.json";

const lines = examples.local_tools.output.trimEnd().split("\n");
const events = lines.slice(0, -1);
const output = lines.at(-1);

const descriptions: Record<string, string> = {
  "run.started": "The SDK starts a run and loads the conversation state.",
  "model.requested": "The provider receives the conversation and the schemas for permitted tools.",
  "model.responded": "The provider returns a tool request or a final answer.",
  "tool.started": "The SDK checks the allowlist and validates arguments before calling add.",
  "tool.completed": "The tool result is added to the conversation for the next provider turn.",
  "run.completed": "The SDK saves the successful session and returns the result.",
};

export function ExecutionTrace() {
  const [selected, setSelected] = useState(3);
  const [event, tool] = events[selected].trim().split(/\s+/);

  return (
    <div className="trace-panel">
      <div className="trace-bar"><span>local_tools.py</span><span>RECORDED SDK TRACE</span></div>
      <div className="trace-body">
        <ol aria-label="Execution events">
          {events.map((line, index) => {
            const [name, toolName] = line.trim().split(/\s+/);
            return (
              <li key={index}>
                <button type="button" aria-pressed={index === selected} onClick={() => setSelected(index)}>
                  <span aria-hidden="true" className="trace-dot" />
                  <span>{name}</span>
                  {toolName && <span className="trace-tool">{toolName}</span>}
                </button>
              </li>
            );
          })}
        </ol>
        <div className="trace-detail" aria-live="polite">
          <h3><code>{event}</code></h3>
          <p>{descriptions[event]}</p>
          {tool && <p className="trace-meta">Tool <code>{tool}</code></p>}
          {event === "run.completed" && <pre>{output}</pre>}
        </div>
      </div>
    </div>
  );
}
