import { readdir, readFile, mkdir, writeFile } from "node:fs/promises";

const sdk = new URL("../../src/orqen/", import.meta.url);
const files = {};
for (const name of (await readdir(sdk)).sort()) {
  if (name.endsWith(".py")) files[`orqen/${name}`] = await readFile(new URL(name, sdk), "utf8");
}
files["local_tools.py"] = await readFile(new URL("../../examples/local_tools.py", import.meta.url), "utf8");
const assets = new URL("../public/", import.meta.url);
await mkdir(assets, { recursive: true });
await writeFile(new URL("orqen-demo.json", assets), JSON.stringify(files));
