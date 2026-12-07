"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

type Outcome = {
  output: string;
  events: { name: string; tool: string | null }[];
};

export function LiveDemo() {
  const worker = useRef<Worker | null>(null);
  const timer = useRef<number | null>(null);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);

  useEffect(() => () => {
    worker.current?.terminate();
    worker.current = null;
    if (timer.current !== null) window.clearTimeout(timer.current);
  }, []);

  function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (running) return;
    const fields = new FormData(event.currentTarget);
    setOutcome(null);
    setError("");
    setRunning(true);
    function finish() {
      if (timer.current !== null) window.clearTimeout(timer.current);
      timer.current = null;
      setRunning(false);
    }

    function fail(message: string) {
      worker.current?.terminate();
      worker.current = null;
      setError(message);
      finish();
    }

    try {
      const activeWorker = worker.current ??= new Worker("/orqen-worker.js");
      activeWorker.onmessage = ({ data }) => {
        if (data.error) fail(data.error);
        else {
          setOutcome(data.result);
          finish();
        }
      };
      activeWorker.onerror = () => fail("The browser could not start Python. Try again or use the local quickstart.");
      timer.current = window.setTimeout(() => fail("Python took too long to load. Try again or use the local quickstart."), 45000);
      activeWorker.postMessage({
        a: Number(fields.get("a")),
        b: Number(fields.get("b")),
        allowed: fields.has("allowed"),
      });
    } catch {
      fail("This browser could not start the Python demo.");
    }
  }

  return (
    <div className="live-panel">
      <div className="live-top"><span><span className="signal" /> Live calculator</span><span className="mono">PYTHON IN YOUR BROWSER</span></div>
      <form className="live-form" onSubmit={run}>
        <div className="operands">
          <label>First integer<input name="a" type="number" required min={-1000000} max={1000000} defaultValue={21} /></label>
          <label>Second integer<input name="b" type="number" required min={-1000000} max={1000000} defaultValue={21} /></label>
        </div>
        <label className="permission"><input name="allowed" type="checkbox" defaultChecked /> Allow the <code>add</code> tool</label>
        <button type="submit" className="button primary" disabled={running}>{running ? "Running Python…" : "Run agent"}</button>
      </form>
      <div className="live-result" aria-live="polite" aria-busy={running}>
        {error ? <p className="demo-error">{error}</p> : outcome ? <>
          <strong>{outcome.output}</strong>
          <ol className="live-events">{outcome.events.map((entry, index) => (
            <li key={index}><code>{entry.name}</code>{entry.tool && <span>{entry.tool}</span>}</li>
          ))}</ol>
        </> : <p>{running ? "The first run loads the Python runtime." : "Run the agent to see a result and trace."}</p>}
      </div>
    </div>
  );
}
