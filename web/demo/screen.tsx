/** One of the two screens: RoomLedger's own pages and components. This file does the part of Next's server. */
import { Children, cloneElement, type FC, isValidElement, type ReactElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import RootLayout from "@/app/layout";
import LoginPage from "@/app/login/page";
import MessagesPage from "@/app/messages/page";
import CalendarPage from "@/app/page";
import ReportsPage from "@/app/reports/page";
import { host } from "./host";
import { Redirect } from "./next/navigation";
import { go, onDraw, refresh } from "./router";
import "./screen.css";

type WithChildren = ReactElement<{ children?: ReactNode }>;

/** Runs the Server Components: every async one is replaced by what it returns. The others are left to React. */
async function resolve(node: ReactNode): Promise<ReactNode> {
  if (Array.isArray(node)) return Promise.all(node.map(resolve));
  if (!isValidElement(node)) return node;
  const element = node as WithChildren;
  if (element.type instanceof Function && element.type.constructor.name === "AsyncFunction")
    return resolve(await (element.type as (props: object) => Promise<ReactNode>)(element.props));
  const { children } = element.props;
  if (children === undefined) return element;
  const done = await resolve(children);
  return Array.isArray(done) ? cloneElement(element, undefined, ...done) : cloneElement(element, undefined, done);
}

const PAGES: Record<string, FC<{ searchParams: Promise<Record<string, string>> }>> = {
  "/": CalendarPage,
  "/login": LoginPage as FC,
  "/messages": MessagesPage as FC,
  "/reports": ReportsPage,
};

/** The layout is a whole document. This one already has its <html> and <body>, so only what's inside is used. */
function inside(layout: ReactNode): ReactNode {
  const body = (layout as WithChildren).props.children as WithChildren;
  return <>{Children.toArray(body.props.children)}</>;
}

const root = createRoot(document.getElementById("root")!);
const frame = window.frameElement as HTMLElement;
let latest = 0;

onDraw(async () => {
  const turn = ++latest;
  const { pathname, search } = window.location;
  const Page = PAGES[pathname] ?? CalendarPage;
  try {
    const searchParams = Promise.resolve(Object.fromEntries(new URLSearchParams(search)));
    const page = (Page as (props: object) => ReactNode)({ searchParams });
    const drawn = await resolve(inside(RootLayout({ children: page })));
    if (turn === latest) root.render(drawn);
  } catch (error) {
    if (turn !== latest) return;
    if (error instanceof Redirect) return go(error.to);
    console.error(error);
    root.render(<main>This page could not load. Reload the demo to start again.</main>);
  }
  frame.style.visibility = "visible";
});

// --- what the browser and Next's rewrite do for /api in the full system

const network = window.fetch.bind(window);
window.fetch = async (input, init) => {
  if (typeof input !== "string" || !input.startsWith("/api/")) return network(input, init);
  const { status, text } = await host().ask(window.name, init?.method ?? "GET", input, (init?.body as string) ?? "");
  return new Response(text, { status, headers: { "Content-Type": "application/json" } });
};

const open = new Set<() => void>();

class Events extends EventTarget {
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  private stop: () => void;

  constructor(address: string) {
    super();
    this.stop = host().listen(window.name, address, (piece) => {
      const name = /^event: (.+)$/m.exec(piece)?.[1];
      if (name) this.dispatchEvent(new Event(name));
    });
    open.add(this.stop);
  }

  close() {
    open.delete(this.stop);
    this.stop();
  }
}
window.EventSource = Events as unknown as typeof EventSource;

window.addEventListener("pagehide", () => {
  frame.style.visibility = "hidden";
  for (const stop of open) stop();
});

window.go = go;
void refresh();
