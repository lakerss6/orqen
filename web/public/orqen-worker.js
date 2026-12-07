importScripts("orqen-python.js");

let python;

async function initialize() {
  const py = await loadOrqenPython();
  py.runPython(`
import json
from local_tools import calculate

async def run_demo(a, b, allowed):
    result = await calculate(a, b, allow_tool=allowed)
    return json.dumps({
        "output": result.output,
        "events": [{"name": event.name, "tool": event.tool} for event in result.events],
    })
`);
  return py;
}

self.onmessage = async ({ data: { a, b, allowed } }) => {
  try {
    if (![a, b].every(value => Number.isInteger(value) && Math.abs(value) <= 1000000) ||
        typeof allowed !== "boolean") {
      throw new Error("Invalid calculator input");
    }
    const py = await (python ??= initialize());
    py.globals.set("operand_a", a);
    py.globals.set("operand_b", b);
    py.globals.set("tool_allowed", allowed);
    const result = await py.runPythonAsync("await run_demo(operand_a, operand_b, tool_allowed)");
    self.postMessage({ result: JSON.parse(result) });
  } catch {
    python = undefined;
    self.postMessage({ error: "The Python demo could not run. Try again or use the local quickstart." });
  }
};
