"use client";

import Link from "next/link";
import { useState } from "react";

const steps = [
  {
    label: "Give it a goal",
    actor: "You",
    title: "A customer reports a broken shipment link.",
    explanation: "Someone gives the agent a task. In this example, the task is to check the ticket and prepare a follow-up.",
  },
  {
    label: "Look up information",
    actor: "Agent + Orqen",
    title: "The agent asks to look up the customer.",
    explanation: "The agent chooses a tool. Orqen checks that the tool is allowed and the request is valid, then gives the lookup result back to the agent.",
  },
  {
    label: "Review the action",
    actor: "You",
    title: "Orqen pauses before creating the follow-up.",
    explanation: "Anyone reviewing the run can see the proposed action. Try approving or denying it below.",
  },
  {
    label: "See the outcome",
    actor: "Orqen",
    title: "The trace shows how the run ended.",
    explanation: "A trace is a timeline of what happened. It shows the account lookup, your decision, and whether the tool ran.",
  },
];

const resources = [
  { title: "Try a sample ticket", description: "Run the real demo in your browser. No code or API key needed.", href: "#playground" },
  { title: "Build your first agent", description: "Install the Python SDK and try a small example on your computer.", href: "#install" },
  { title: "Explore the research", description: "Read about the ideas behind agents, tools, memory, and testing.", href: "/research/" },
];

export function BeginnerGuide() {
  const [active, setActive] = useState(0);
  const [approval, setApproval] = useState<"approved" | "denied" | null>(null);
  const step = steps[active];

  function decide(decision: "approved" | "denied") {
    setApproval(decision);
    setActive(3);
  }

  return (
    <section className="beginner-section" id="start-here" aria-labelledby="beginner-title">
      <div className="wrap">
        <div className="beginner-intro">
          <div>
            <p className="eyebrow">START HERE</p>
            <h2 id="beginner-title">New to AI agents?</h2>
          </div>
          <div>
            <p>An <strong>AI agent</strong> is a program that uses an AI model to decide what to do next. It can ask to use a tool, such as looking up a delivery or creating a support follow-up.</p>
            <p><strong>Orqen runs that process.</strong> It checks which tools the agent can use, pauses for approval when required, and records what happened. A local worker can pick up a saved run after a crash.</p>
          </div>
        </div>

        <div className="beginner-flow">
          <div className="beginner-flow-heading">
            <h3>How a support ticket moves through Orqen</h3>
            <span className="mono">INTERACTIVE EXAMPLE</span>
          </div>
          <ol className="beginner-steps" aria-label="Support-ticket walkthrough">
            {steps.map(({ label, actor }, index) => (
              <li key={label}>
                <button type="button" aria-pressed={active === index} onClick={() => setActive(index)}>
                  <span className="beginner-step-number mono">{index + 1}</span>
                  <span><strong>{label}</strong><small>{actor}</small></span>
                </button>
              </li>
            ))}
          </ol>
          <div className="beginner-stage">
            <div aria-live="polite">
              <p className="eyebrow">STEP {active + 1} OF {steps.length}</p>
              <h3>{step.title}</h3>
              <p>{step.explanation}</p>
              {active === 3 && (
                <p className="beginner-outcome">
                  {approval === "approved" ? "Approved. The agent creates one sample follow-up." :
                    approval === "denied" ? "Denied. The agent finishes without creating a follow-up." :
                    "A follow-up is created only if the reviewer approves. Go to step 3 to try both decisions."}
                </p>
              )}
            </div>
            <div className="beginner-actions">
              {active === 2 ? (
                <>
                  <button type="button" className="button primary" onClick={() => decide("approved")}>Approve</button>
                  <button type="button" className="button secondary" onClick={() => decide("denied")}>Deny</button>
                </>
              ) : active < steps.length - 1 ? (
                <button type="button" className="button secondary" onClick={() => setActive(active + 1)}>Next step</button>
              ) : (
                <a className="button primary" href="#playground">Run the live demo</a>
              )}
            </div>
          </div>
        </div>

        <div className="beginner-resources">
          <h3>Where to go next</h3>
          <ul>
            {resources.map((resource) => (
              <li key={resource.href}>
                <Link href={resource.href}>
                  <strong>{resource.title}</strong>
                  <span>{resource.description}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
