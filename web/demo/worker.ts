/** Keeps PostgreSQL and Python away from the page's own thread, so loading never freezes it. */
import type { Answer } from "./client";
import { createEngine } from "./engine.mjs";

export type Ask = { id: number; method: string; address: string; body: string; session: string; stream?: boolean; leave?: boolean };
export type Told = { id: number; answer?: Answer; piece?: string; failed?: string };

const folder = new URL("/py/", self.location.origin).href;
const tell = (told: Told) => self.postMessage(told);

async function start() {
  const { loadPyodide } = await import(/* @vite-ignore */ `${folder}pyodide.mjs`);
  const [python, files] = await Promise.all([
    loadPyodide({ indexURL: folder }),
    fetch(`${folder}roomledger.json`).then((r) => r.json()),
  ]);
  const engine = await createEngine({ python, files });
  await engine.demo.begin();
  return engine;
}

const engine = start();
self.onmessage = async ({ data }: MessageEvent<Ask>) => {
  const { id, method, address, body, session, stream, leave } = data;
  try {
    const running = await engine;
    if (leave) return running.leave(id);
    const hear = stream ? (piece: string) => tell({ id, piece }) : undefined;
    tell({ id, answer: await running.ask(method, address, body, session, hear, id) });
  } catch (error) {
    tell({ id, failed: String(error) });
  }
};
