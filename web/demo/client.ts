/** Hands requests to the engine, which runs in a worker of this page. Nothing is sent to a server. */
import type { Ask, Told } from "./worker";

export type Answer = { status: number; text: string; cookie: string | null };

const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
const waiting = new Map<number, (told: Told) => void>();
let last = 0;

worker.onmessage = ({ data }: MessageEvent<Told>) => waiting.get(data.id)?.(data);
worker.onerror = (e) => {
  for (const tell of waiting.values()) tell({ id: 0, failed: e.message || "The demo's engine could not start." });
  waiting.clear();
};

export function ask(method: string, address: string, body = "", session = ""): Promise<Answer> {
  const id = ++last;
  return new Promise((resolve, reject) => {
    waiting.set(id, ({ answer, failed }) => {
      waiting.delete(id);
      if (answer) resolve(answer);
      else reject(new Error(failed));
    });
    worker.postMessage({ id, method, address, body, session } satisfies Ask);
  });
}

/** An answer that goes on until the returned function is called. */
export function listen(address: string, session: string, hear: (piece: string) => void): () => void {
  const id = ++last;
  waiting.set(id, ({ piece }) => piece && hear(piece));
  worker.postMessage({ id, method: "GET", address, body: "", session, stream: true } satisfies Ask);
  return () => {
    waiting.delete(id);
    worker.postMessage({ id, method: "", address: "", body: "", session: "", leave: true } satisfies Ask);
  };
}
