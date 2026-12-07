"use client";

import { useEffect, useRef, useState } from "react";


export type SupportCase = { id: string; account: string; subject: string; request: string };

type Trace = { name: string; tool: string; step: number; detail: string };
type Followup = { ticket: string; account_id: string; body: string };
type Approval = Followup & { tool: string };
type Result = { run_id: string; output: string; followups: Followup[] };
type WorkerMessage =
  | { type: "ready" }
  | { type: "event"; event: Trace }
  | { type: "approval"; request: Approval }
  | { type: "completed"; result: Result }
  | { type: "error"; message: string };

const explanations: Record<string, string> = {
  "run.started": "Orqen opened a fresh in-memory session for this sample run.",
  "model.requested": "Orqen passed the conversation and allowed tool schemas to the sample provider.",
  "model.responded": "The sample provider returned a tool request or a final answer.",
  "tool.started": "Orqen validated the request and started the Python tool.",
  "tool.completed": "The tool returned and its result was added to the conversation.",
  "tool.denied": "The requested tool was outside the agent’s allowlist.",
  "tool.rejected": "The tool request failed input validation.",
  "tool.failed": "The function raised an error before returning a usable result.",
  "approval.requested": "The follow-up request has been validated. Orqen is waiting before calling the function.",
  "approval.granted": "The reviewer approved this request. Orqen can now call the follow-up function.",
  "approval.denied": "The reviewer declined the request. The follow-up function was never called.",
  "approval.failed": "The approval policy failed, so Orqen blocked the tool call.",
  "run.completed": "Orqen returned the provider’s final reply.",
  "run.failed": "The run stopped before returning a final reply.",
};

export function RunInspector({ cases }: { cases: SupportCase[] }) {
  const worker = useRef<Worker | null>(null);
  const timer = useRef<number | null>(null);
  const [caseId, setCaseId] = useState(cases[0].id);
  const [events, setEvents] = useState<Trace[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [approval, setApproval] = useState<Approval | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [phase, setPhase] = useState<"idle" | "loading" | "running" | "waiting" | "done">("idle");
  const busy = phase === "loading" || phase === "running" || phase === "waiting";
  const ticket = cases.find((item) => item.id === caseId) ?? cases[0];
  const event = selected === null ? events.at(-1) : events[selected];

  function clearTimer() {
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = null;
  }

  function terminate() {
    clearTimer();
    worker.current?.terminate();
    worker.current = null;
  }

  useEffect(() => () => {
    if (timer.current !== null) window.clearTimeout(timer.current);
    worker.current?.terminate();
    worker.current = null;
  }, []);

  function fail(message: string) {
    terminate();
    setApproval(null);
    setPhase("idle");
    setError(message);
  }

  function reset() {
    setEvents([]);
    setSelected(null);
    setResult(null);
    setError("");
  }

  function start() {
    if (busy) return;
    reset();
    setPhase("loading");
    try {
      const active = worker.current ??= new Worker("/orqen-triage-worker.js");
      active.onmessage = ({ data }: MessageEvent<WorkerMessage>) => {
        if (worker.current !== active) return;
        switch (data.type) {
          case "ready":
            clearTimer();
            timer.current = window.setTimeout(() => fail("The run waited too long. Start a new run."), 125000);
            setPhase("running");
            break;
          case "event":
            setEvents((current) => [...current, data.event]);
            break;
          case "approval":
            setApproval(data.request);
            setPhase("waiting");
            break;
          case "completed":
            clearTimer();
            setApproval(null);
            setResult(data.result);
            setPhase("done");
            break;
          case "error":
            fail(data.message);
            break;
        }
      };
      active.onerror = () => fail("The browser could not start Python. Try again.");
      timer.current = window.setTimeout(() => fail("Python took too long to load. Try again."), 45000);
      active.postMessage({ type: "start", caseId });
    } catch {
      fail("This browser could not start the sample run.");
    }
  }

  function decide(approved: boolean) {
    if (phase !== "waiting" || !worker.current) return;
    setApproval(null);
    setPhase("running");
    worker.current.postMessage({ type: "decision", approved });
  }

  return (
    <section className="inspector-section" id="playground">
      <div className="wrap">
        <div className="section-intro">
          <p className="eyebrow">RUN INSPECTOR</p>
          <h2>Give an agent a task. Review what it does.</h2>
          <p>Run a support ticket through the Python SDK. The agent can look up a sample account, then waits for your decision before creating a follow-up.</p>
        </div>
        <div className="inspector-panel">
          <div className="recovery-bar mono">SUPPORT TRIAGE <span>LIVE PYTHON · SAMPLE DATA</span></div>
          <div className="inspector-body">
            <div className="inspector-ticket">
              <label htmlFor="support-ticket">Sample ticket</label>
              <select id="support-ticket" value={caseId} disabled={busy} onChange={(change) => {
                setCaseId(change.target.value);
                reset();
                setPhase("idle");
              }}>
                {cases.map((item) => <option key={item.id} value={item.id}>{item.id} · {item.subject}</option>)}
              </select>
              <p className="eyebrow">{ticket.account}</p>
              <p>{ticket.request}</p>
              <div className="inspector-actions">
                <button type="button" className="button primary" disabled={busy} onClick={start}>{result ? "Run again" : "Run ticket"}</button>
                {busy && <button type="button" className="button secondary" onClick={() => {
                  terminate();
                  setApproval(null);
                  setPhase("idle");
                  setError("Run canceled.");
                }}>Cancel run</button>}
              </div>
              {approval && <div className="inspector-approval" role="group" aria-labelledby="approval-heading">
                <h3 id="approval-heading">Approve this follow-up?</h3>
                <p>{approval.body}</p>
                <p className="mono">{approval.ticket} · {approval.account_id}</p>
                <div className="inspector-actions">
                  <button type="button" className="button primary" onClick={() => decide(true)}>Approve follow-up</button>
                  <button type="button" className="button secondary" onClick={() => decide(false)}>Deny follow-up</button>
                </div>
              </div>}
              <div className="inspector-status" aria-live="polite">
                {phase === "loading" && <p>Starting Python in your browser…</p>}
                {phase === "waiting" && <p>Waiting for your decision. No follow-up has been written.</p>}
                {error && <p>{error}</p>}
                {result && <>
                  <strong>{result.output}</strong>
                  <p>{result.followups.length} {result.followups.length === 1 ? "record" : "records"} created in the browser’s sample destination.</p>
                  {result.followups.map((record) => <div className="inspector-record" key={record.ticket}>
                    <p className="eyebrow">SAVED SAMPLE FOLLOW-UP</p>
                    <p>{record.body}</p>
                  </div>)}
                  <p className="mono">Run {result.run_id}</p>
                </>}
              </div>
            </div>
            <div className="inspector-trace">
              <h3>Execution timeline</h3>
              {events.length ? <ol className="recovery-events" aria-label="Live execution events">
                {events.map((entry, index) => <li key={index}>
                  <button type="button" aria-pressed={index === (selected ?? events.length - 1)} onClick={() => setSelected(index)}>
                    <span>{entry.name}</span><span>{entry.tool || (entry.step ? `Step ${entry.step}` : "")}</span>
                  </button>
                </li>)}
              </ol> : <p>Run a ticket to inspect its events.</p>}
              {event && <div className="inspector-event">
                <strong className="mono">{event.name}</strong>
                <p>{explanations[event.name] ?? "The SDK recorded this execution event."}</p>
                {event.detail && <p className="mono">{event.detail}</p>}
              </div>}
            </div>
          </div>
        </div>
        <p className="inspector-footnote">The live demo uses a deterministic provider and an in-memory destination. <a href="#recovery">See the same workflow recover with SQLite.</a> <a href="#calculator">Try the calculator quickstart.</a></p>
      </div>
    </section>
  );
}
