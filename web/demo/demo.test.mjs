/** Runs the demo's engine in Node, with the API's own tests: node --test demo/demo.test.mjs */
import assert from "node:assert/strict";
import { readdir, readFile } from "node:fs/promises";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { loadPyodide } from "pyodide";
import { createEngine, HOME } from "./engine.mjs";
import { collect, packages } from "./files.mjs";

const cache = new URL("../.demo/", import.meta.url);
await packages(cache, ["pydantic", "fastapi", "pytest"]);
const files = await collect();
const engine = async (more = {}) =>
  createEngine({ python: await loadPyodide({ indexURL: fileURLToPath(cache), stdout: (line) => lines.push(line) }), files: { ...files, ...more }, packages: ["pytest"] });
const lines = [];
const soon = (ms) => new Promise((r) => setTimeout(r, ms));

test("the API's own tests pass in the demo's engine", async () => {
  const folder = new URL("../../api/tests/", import.meta.url);
  const more = { "tests/conftest.py": await readFile(new URL("./test/conftest.py", import.meta.url), "utf8") };
  // Left out: conftest.py starts a server, and test_live.py needs two connections. Live updates are tested below.
  for (const name of await readdir(folder)) if (/^test_(?!live)\w+\.py$/.test(name)) more[`tests/${name}`] = await readFile(new URL(name, folder), "utf8");
  const { demo } = await engine(more);
  demo.prepare();
  const code = demo.test(`${HOME}/tests`);
  assert.equal(code, 0, lines.join("\n"));
  assert.match(lines.join("\n"), /35 passed/);
});

test("people see each other's changes, and the next one waiting gets the room", async () => {
  const { ask, demo, leave } = await engine();
  await demo.begin();
  const signIn = async (email) => (await ask("POST", "/api/sign-in", JSON.stringify({ email, password: "practice-only" }))).cookie;
  const [ana, ben, cy, dina] = await Promise.all(["ana@maple.test", "ben@maple.test", "cy@maple.test", "dina@harbor.test"].map(signIn));
  const heard = { ana: [], dina: [] };
  const open = [ask("GET", "/api/live", "", ana, (piece) => heard.ana.push(piece), 1), ask("GET", "/api/live", "", dina, (piece) => heard.dina.push(piece), 2)];
  await soon(100);
  const get = async (path, who) => JSON.parse((await ask("GET", `/api${path}`, "", who)).text);
  const [found] = await get("/search?q=design", ben);
  assert.equal((await ask("POST", `/api/bookings/${found.id}/cancel`, "", cy)).status, 409);
  assert.equal((await ask("POST", `/api/bookings/${found.id}/cancel`, "", ben)).status, 200);
  await soon(300);
  assert.ok(heard.ana.some((piece) => piece.includes("event: changed")));
  assert.ok(!heard.dina.some((piece) => piece.includes("event: changed")));
  const day = await get(`/day/${found.day}`, ana);
  assert.ok(day.bookings.some((b) => b.title === "Sprint planning" && b.who === "Cy"));
  assert.match((await get("/emails", cy))[0].subject, /^Good news/);
  assert.ok((await get("/history", ana)).some((h) => h.who === "Waiting list"));
  leave(1);
  leave(2);
  await Promise.all(open);
  setTimeout(() => process.exit(process.exitCode ?? 0), 300); // the worker never stops by itself
});
