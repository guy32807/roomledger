/** The page around the two screens. It owns the engine, and who is signed in on which screen. */
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { errorMessage } from "@/lib/client-api";
import { addDays, halfHours, longDay, toMinutes, today, toTime } from "@/lib/time";
import type { Day, Me } from "@/lib/types";
import { type Answer, ask, listen } from "./client";
import "./shell.css";

const CODE = "https://github.com/guy32807/roomledger";
const PEOPLE = [
  { name: "Ana", email: "ana@maple.test", about: "Ana, manager at Maple Works" },
  { name: "Ben", email: "ben@maple.test", about: "Ben, Maple Works" },
  { name: "Cy", email: "cy@maple.test", about: "Cy, Maple Works" },
  { name: "Dina", email: "dina@harbor.test", about: "Dina, manager at Harbor Labs" },
  { name: "Eli", email: "eli@harbor.test", about: "Eli, Harbor Labs" },
];
const MAPLE = ["Ana", "Ben", "Cy"];
const SCREENS = ["left", "right"] as const;
type Screen = (typeof SCREENS)[number];

const sessions: Partial<Record<string, string>> = {};
let sessionsChanged = (_screen: string) => {};

function keep(screen: string, { cookie }: Answer) {
  if (cookie === null) return;
  sessions[screen] = cookie || undefined;
  sessionsChanged(screen);
}

window.roomledger = {
  session: (screen) => sessions[screen],
  async ask(screen, method, address, body) {
    const answer = await ask(method, address, body, sessions[screen]);
    keep(screen, answer);
    return answer;
  },
  listen: (screen, address, hear) => listen(address, sessions[screen] ?? "", hear),
};

async function signIn(screen: Screen, name: string) {
  const { email } = PEOPLE.find((p) => p.name === name)!;
  const before = sessions[screen];
  const answer = await ask("POST", "/api/sign-in", JSON.stringify({ email, password: "practice-only" }));
  if (answer.status !== 200) throw new Error(errorMessage(JSON.parse(answer.text)));
  if (before) await ask("POST", "/api/sign-out", "", before);
  keep(screen, answer);
}

const tomorrow = () => addDays(today("America/New_York"), 1);

/** The first hour tomorrow that is free in some room, as the calendar itself shows it. */
function freeHour({ rooms, bookings }: Day) {
  for (const room of rooms)
    for (const time of halfHours([room])) {
      const ends = toTime(toMinutes(time) + 60);
      const taken = bookings.some((b) => b.room_id === room.id && b.starts < ends && b.ends > time);
      if (ends <= room.closes && !taken) return { room, time };
    }
  return null;
}

function App() {
  const frames = useRef<Partial<Record<Screen, HTMLIFrameElement | null>>>({});
  const [who, setWho] = useState<Partial<Record<Screen, string>>>({});
  const [state, setState] = useState<"starting" | "ready" | "failed">("starting");
  const [racing, setRacing] = useState(false);
  const [result, setResult] = useState("");
  const turn = useRef(0);

  useEffect(() => {
    sessionsChanged = async (screen) => {
      const session = sessions[screen];
      const answer = session ? await ask("GET", "/api/me", "", session) : null;
      if (sessions[screen] !== session) return;
      const name = answer?.status === 200 ? (JSON.parse(answer.text) as Me).name : "";
      setWho((now) => ({ ...now, [screen]: name }));
    };
    Promise.all([signIn("left", "Ana"), signIn("right", "Ben")]).then(
      () => setState("ready"),
      (error) => {
        console.error(error);
        setState("failed");
      },
    );
  }, []);

  const show = (screen: Screen, address: string) => frames.current[screen]?.contentWindow?.go?.(address);

  async function change(screen: Screen, name: string) {
    await signIn(screen, name);
    frames.current[screen]?.contentWindow?.location.assign(`/?day=${tomorrow()}`);
  }

  async function race() {
    setRacing(true);
    setResult("");
    try {
      let names = SCREENS.map((s) => who[s] ?? "");
      if (names[0] === names[1] || !names.every((n) => MAPLE.includes(n))) {
        names = ["Ana", "Ben"];
        await Promise.all(SCREENS.map((s, i) => change(s, names[i])));
      }
      const day = tomorrow();
      const calendar = await ask("GET", `/api/day/${day}`, "", sessions.left);
      const free = freeHour(JSON.parse(calendar.text));
      if (!free) return setResult("Every room is full tomorrow. Cancel a booking, or reload to start over.");
      const first = turn.current++ % 2; // they take turns to be a moment faster
      const order = first ? [1, 0] : [0, 1];
      const answers = await Promise.all(
        order.map(async (i) => {
          const body = { room_id: free.room.id, title: `${names[i]}'s meeting`, start: `${day}T${free.time}`, minutes: 60, request_key: crypto.randomUUID() };
          const answer = await ask("POST", "/api/bookings", JSON.stringify(body), sessions[SCREENS[i]]);
          return { name: names[i], ok: answer.status < 300, says: JSON.parse(answer.text) as unknown };
        }),
      );
      await Promise.all(SCREENS.map((s) => show(s, `/?day=${day}`)));
      const won = answers.find((a) => a.ok);
      const lost = answers.find((a) => !a.ok);
      setResult(won && lost ? `${won.name} got ${free.room.name} at ${free.time}. ${lost.name} was told: “${errorMessage(lost.says)}”` : "That didn't work. Try again.");
    } catch (error) {
      console.error(error);
      setResult("That didn't work. Try again, or reload to start over.");
    } finally {
      setRacing(false);
    }
  }

  return (
    <>
      <p className="about">
        Demo with invented data. It all runs in your browser, and a reload starts over. <a href={CODE}>See the code on GitHub</a>
      </p>
      <header>
        <img src="/icon.svg" alt="" width="52" height="52" />
        <div>
          <h1>RoomLedger</h1>
          <p>Meeting rooms for several companies. PostgreSQL itself makes sure that a room is never booked twice.</p>
        </div>
      </header>
      <section className="tries" aria-label="Things to try">
        <p>
          <b>Book a room.</b> Click a free half hour on one screen. The booking shows up on the other.
        </p>
        <p>
          <b>Free a room.</b> Cancel Ben&apos;s “Design review”. Cy is on the waiting list and gets the room at once.
        </p>
        <p>
          <b>Change company.</b> Switch a screen to Dina. Nothing of Maple Works is there.
        </p>
        <div>
          <button type="button" onClick={race} disabled={state !== "ready" || racing}>
            Book the same hour from both screens
          </button>
          <p role="status">{result || "Only one of them can get it."}</p>
        </div>
      </section>
      <section className="screens" aria-label={`Two people using RoomLedger, ${longDay(tomorrow())}`}>
        {SCREENS.map((screen, i) => (
          <div key={screen} className="screen">
            <label>
              {i ? "Second screen" : "First screen"}
              <select value={who[screen] ?? ""} disabled={state !== "ready"} onChange={(e) => void change(screen, e.target.value)}>
                {!who[screen] && <option value="">{state === "ready" ? "Signed out" : "Nobody yet"}</option>}
                {PEOPLE.map((p) => (
                  <option key={p.name} value={p.name}>
                    {p.about}
                  </option>
                ))}
              </select>
            </label>
            {state === "ready" ? (
              <iframe
                ref={(frame) => {
                  frames.current[screen] = frame;
                }}
                name={screen}
                title={i ? "Second person's screen" : "First person's screen"}
                src={`/?day=${tomorrow()}`}
              />
            ) : (
              <div className="wait" role={i ? undefined : "status"}>
                {state === "starting" ? (
                  "Starting PostgreSQL and Python in your browser. The first time takes a few seconds."
                ) : (
                  <span>
                    The demo could not start. <button onClick={() => window.location.reload()}>Reload</button>
                  </span>
                )}
              </div>
            )}
          </div>
        ))}
      </section>
      <footer>
        These are the project&apos;s own pages, Python API and database rules, unchanged. In the full system they run on Next.js, FastAPI and a PostgreSQL server,
        where a test sends 20 people after the same room at the same moment.
      </footer>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
