const runtime = "https://cdn.jsdelivr.net/pyodide/v0.29.4/full/";
let python;

async function initialize() {
  importScripts(new URL("pyodide.js", runtime).href);
  const response = await fetch(new URL("orqen-demo.json", self.location.href));
  if (!response.ok) throw new Error("SDK files unavailable");
  const [py, files] = await Promise.all([
    self.loadPyodide({ indexURL: runtime }),
    response.json(),
  ]);
  py.FS.mkdirTree("/orqen_demo/orqen");
  for (const [name, source] of Object.entries(files)) {
    py.FS.writeFile(`/orqen_demo/${name}`, source);
  }
  py.runPython(`
import sys
sys.path.insert(0, "/orqen_demo")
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
