/** Collects what the demo needs from the rest of the project: node demo/files.mjs [--into-dist] */
import { createHash } from "node:crypto";
import { copyFile, mkdir, readdir, readFile, writeFile } from "node:fs/promises";

const at = (path) => new URL(path, import.meta.url);
const api = at("../../api/");
const OURS = ["__init__", "auth", "bookings", "config", "db", "jobs", "live", "main", "migrate", "reports", "seed"];

export async function collect() {
  const names = [
    ...OURS.map((name) => [`app/${name}.py`, new URL(`app/${name}.py`, api)]),
    ...(await readdir(new URL("migrations/", api))).filter((n) => n.endsWith(".sql")).map((n) => [`migrations/${n}`, new URL(`migrations/${n}`, api)]),
    ...(await readdir(at("python/"))).filter((n) => n.endsWith(".py")).map((n) => [n, at(`python/${n}`)]),
  ];
  return Object.fromEntries(await Promise.all(names.map(async ([name, path]) => [name, await readFile(path, "utf8")])));
}

/** Pyodide, and only the Python packages that are needed. Its own list has their hashes, so a wrong file is noticed. */
export async function packages(out, wanted = ["pydantic", "fastapi"]) {
  const pyodide = at("../node_modules/pyodide/");
  await mkdir(out, { recursive: true });
  await Promise.all(["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip"].map((name) => copyFile(new URL(name, pyodide), new URL(name, out))));
  const lock = JSON.parse(await readFile(new URL("pyodide-lock.json", pyodide), "utf8"));
  const { version } = JSON.parse(await readFile(new URL("package.json", pyodide), "utf8"));
  const key = (name) => name.toLowerCase().replaceAll("_", "-");
  const all = new Map(Object.entries(lock.packages).map(([name, p]) => [key(name), [name, p]]));
  const needed = {};
  const add = (name) => {
    const [id, found] = all.get(key(name));
    if (needed[id]) return;
    needed[id] = found;
    found.depends.forEach(add);
  };
  wanted.forEach(add);
  await Promise.all(
    Object.values(needed).map(async ({ file_name, sha256 }) => {
      const right = (bytes) => createHash("sha256").update(bytes).digest("hex") === sha256;
      const there = await readFile(new URL(file_name, out)).catch(() => null);
      if (there && right(there)) return;
      const answer = await fetch(`https://cdn.jsdelivr.net/pyodide/v${version}/full/${file_name}`);
      const bytes = Buffer.from(await answer.arrayBuffer());
      if (!answer.ok || !right(bytes)) throw new Error(`${file_name} isn't the expected file (${answer.status})`);
      await writeFile(new URL(file_name, out), bytes);
    }),
  );
  await writeFile(new URL("pyodide-lock.json", out), JSON.stringify({ ...lock, packages: needed }));
}

if (process.argv.includes("--into-dist")) {
  const dist = at("../dist/");
  await packages(new URL("py/", dist));
  await writeFile(new URL("py/roomledger.json", dist), JSON.stringify(await collect()));
  await copyFile(at("vercel.json"), new URL("vercel.json", dist));
}
