importScripts("orqen-python.js");

let python;
let running = false;
let resolveApproval = null;

async function initialize() {
  const py = await loadOrqenPython();
  py.registerJsModule("triage_browser", {
    emit_event(name, tool, step, detail) {
      self.postMessage({ type: "event", event: { name, tool, step, detail } });
    },
    request_decision(request) {
      return new Promise(resolve => {
        resolveApproval = resolve;
        self.postMessage({ type: "approval", request: JSON.parse(request) });
      });
    },
  });
  py.runPython(`
import json
from support_triage import CASES, ticket_prompt, triage_agent
from triage_browser import emit_event, request_decision

async def run_triage(case_id):
    case = CASES[case_id]
    followups = []

    async def create_followup(ticket: str, account_id: str) -> dict:
        """Create a follow-up in the sample destination."""
        followups.append({"ticket": ticket, "account_id": account_id, "body": case["followup"]})
        return {"ticket": ticket}

    async def approve(request):
        return await request_decision(json.dumps({
            "tool": request.tool, **request.arguments, "body": case["followup"],
        }))

    def show(event):
        emit_event(event.name, event.tool or "", event.step, event.detail or "")

    agent = triage_agent(case, create_followup, approve)
    result = await agent.run(ticket_prompt(case), on_event=show)
    return json.dumps({"run_id": result.run_id, "output": result.output, "followups": followups})
`);
  return py;
}

self.onmessage = async ({ data }) => {
  if (data.type === "decision") {
    if (resolveApproval && typeof data.approved === "boolean") {
      const resolve = resolveApproval;
      resolveApproval = null;
      resolve(data.approved);
    }
    return;
  }
  if (data.type !== "start" || running) return;
  running = true;
  try {
    const py = await (python ??= initialize());
    self.postMessage({ type: "ready" });
    py.globals.set("case_id", data.caseId);
    const result = await py.runPythonAsync("await run_triage(case_id)");
    self.postMessage({ type: "completed", result: JSON.parse(result) });
  } catch {
    self.postMessage({ type: "error", message: "The sample run could not finish. Start a new run to try again." });
  } finally {
    resolveApproval = null;
    running = false;
  }
};
