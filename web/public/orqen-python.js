/* Shared loader for the demo workers. */
async function loadOrqenPython() {
  const runtime = "https://cdn.jsdelivr.net/pyodide/v0.29.4/full/";
  importScripts(new URL("pyodide.js", runtime).href);
  const response = await fetch(new URL("orqen-demo.json", self.location.href));
  if (!response.ok) throw new Error("SDK files unavailable");
  const [python, files] = await Promise.all([
    self.loadPyodide({ indexURL: runtime }),
    response.json(),
  ]);
  python.FS.mkdirTree("/orqen_demo/orqen");
  for (const [name, source] of Object.entries(files)) {
    python.FS.writeFile(`/orqen_demo/${name}`, source);
  }
  python.runPython('import sys; sys.path.insert(0, "/orqen_demo")');
  return python;
}
