import { readdir, readFile, mkdir, writeFile } from "node:fs/promises";

const sdk = new URL("../../src/orqen/", import.meta.url);
const files = {};
for (const name of (await readdir(sdk)).sort()) {
  if (name.endsWith(".py")) files[`orqen/${name}`] = await readFile(new URL(name, sdk), "utf8");
}
for (const name of ["local_tools.py", "support_triage.py", "support_cases.json"]) {
  files[name] = await readFile(new URL(`../../examples/${name}`, import.meta.url), "utf8");
}
const assets = new URL("../public/", import.meta.url);
await mkdir(assets, { recursive: true });
await writeFile(new URL("orqen-demo.json", assets), JSON.stringify(files));
