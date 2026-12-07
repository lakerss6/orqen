import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Engineering Note: Recovering an Agent Run — Orqen",
  description: "How Orqen checkpoints local runs, recovers interrupted tools, and tests its guarantees.",
};

export default function RecoveryNote() {
  return (
    <main className="wrap engineering-note">
      <p className="eyebrow">ENGINEERING NOTE</p>
      <h1>Recovering an agent run.</h1>
      <p>A worker can die after a tool changes the outside world. The runtime needs to recover the conversation and handle the uncertainty around that tool call.</p>

      <h2>What the demo does</h2>
      <p>A deterministic provider uses synthetic support data. The demo command authorizes this sample follow-up. The first worker looks up an account, checks the demo approval policy, writes the follow-up to a separate SQLite database, then receives SIGKILL before its tool result is checkpointed. A replacement worker resumes the same run and submits the same invocation key. The destination returns the existing record.</p>
      <pre><code>python examples/recovery_demo.py</code></pre>

      <h2>What Orqen persists</h2>
      <p>The journal checkpoints the model response, the next tool position, and completed tool results. A process lock gives one worker ownership for each run on the same host. A replacement can claim the run after the operating system releases the lock.</p>

      <h2>Where the guarantee comes from</h2>
      <p>An interrupted tool may be called again when its result is missing. The sample destination has a uniqueness constraint on the invocation key. Integrations that perform external writes need to enforce that key themselves or reconcile ambiguous writes. Provider requests may also repeat within their remaining attempt budget.</p>

      <h2>How it was tested</h2>
      <p>Subprocess tests kill the worker both before and after the destination write. They check that recovery finishes with the original run ID and one follow-up. A contention test starts a second process while the first holds the lock and verifies that the second process cannot advance the run.</p>

      <Link className="button secondary" href="/#recovery">Back to the recorded run</Link>
    </main>
  );
}
