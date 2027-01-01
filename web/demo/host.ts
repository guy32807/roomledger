/** What the two screens may ask of the page around them. */
import type { Answer } from "./client";

export type Host = {
  session(screen: string): string | undefined;
  ask(screen: string, method: string, address: string, body: string): Promise<Answer>;
  listen(screen: string, address: string, hear: (piece: string) => void): () => void;
};

declare global {
  interface Window {
    roomledger?: Host;
    /** Set by a screen, so that the page around it can move it. */
    go?: (address: string) => Promise<void>;
  }
}

export const host = () => window.parent.roomledger!;
/** True inside one of the two screens. Both are this same page, so that addresses such as /login work in them. */
export const isScreen = window.parent !== window && ["left", "right"].includes(window.name);
