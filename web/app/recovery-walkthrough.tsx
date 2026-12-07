"use client";

import { useState } from "react";
import Link from "next/link";
import recording from "./recovery-recording.json";

const source = `runner = build_runner(directory)
run_id = runner.create(TICKET)

# In the first worker:
await runner.resume(run_id)

# After SIGKILL, in a replacement worker:
restarted = build_runner(directory)
result = await restarted.resume(run_id)
print(result.output)`;

const explanations: Record<string, string> = {
  "run.queued": "Orqen assigns a run ID and writes the initial state to SQLite.",
  "run.started": "The first worker takes exclusive ownership of the run.",
  "model.requested": "The worker reserves a provider attempt before sending the completion request.",
  "model.failed": "The sample provider raises a transient error. The trace records the error type.",
  "model.retry": "The runtime schedules another attempt within the run’s original budget.",
  "model.responded": "The provider responds with a tool request or a final answer.",
  "run.checkpointed": "The worker commits the current state so a replacement can continue from this point.",
  "tool.started": "The worker checks permissions and arguments before calling the Python tool.",
  "tool.completed": "The Python function returned. The checkpoint event records when its result is durable.",
  "approval.requested": "The worker asks the application’s policy to review the follow-up request.",
  "approval.granted": "The demo policy authorizes this synthetic follow-up.",
  "run.recovered": "A replacement worker acquires the run and reloads its last checkpoint after SIGKILL.",
  "tool.retried": "The result was missing from the journal. The replacement worker passes the same invocation key to the destination.",
  "run.completed": "The final response and completion status are committed together.",
};

export function RecoveryWalkthrough() {
  const events = recording.events;
  const [selection, setSelection] = useState(events.findIndex((entry) => entry.name === "run.recovered"));
  const selected = events[selection];

  return (
    <section className="recovery-section" id="recovery">
      <div className="wrap">
        <div className="section-intro">
          <p className="eyebrow">DURABLE EXECUTION</p>
          <h2>Kill the worker. Keep the run.</h2>
          <p>In this recording, the same support workflow uses a local SQLite worker. We stop it after the approved write, then resume with the same run ID.</p>
        </div>
        <div className="recovery-panel">
          <div className="recovery-source">
            <div className="recovery-bar mono">examples/recovery_demo.py <span>PYTHON</span></div>
            <pre tabIndex={0}><code>{source}</code></pre>
            <div className="recovery-result">
              <p className="eyebrow">SAMPLE RESULT</p>
              <strong>{recording.output}</strong>
              <p>Follow-ups at crash and after recovery <span className="mono">{recording.followups_at_crash} → {recording.followups_after_recovery}</span></p>
            </div>
          </div>
          <div className="recovery-inspector">
            <div className="recovery-bar mono">RECORDED SDK RUN <span>{recording.status.toUpperCase()}</span></div>
            <div className="recovery-run-id mono">Run {recording.run_id}</div>
            <ol aria-label="Recovery timeline" className="recovery-events">
              {events.map((entry, index) => (
                <li key={index}>
                  {entry.name === "run.recovered" && <p className="recovery-crash mono">FIRST WORKER STOPPED WITH SIGKILL</p>}
                  <button type="button" aria-pressed={index === selection} onClick={() => setSelection(index)}>
                    <span>{entry.name}</span><span>{entry.tool ?? entry.detail ?? (entry.step ? `Step ${entry.step}` : "")}</span>
                  </button>
                </li>
              ))}
            </ol>
            <div className="recovery-detail" aria-live="polite">
              <strong className="mono">{selected.name}</strong>
              <p>{explanations[selected.name]}</p>
            </div>
          </div>
        </div>
        <Link className="recovery-note" href="/engineering/recovery/">Read the Engineering Note</Link>
      </div>
    </section>
  );
}
