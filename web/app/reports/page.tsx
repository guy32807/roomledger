import type { Metadata } from "next";
import Form from "next/form";
import Link from "next/link";
import { Suspense } from "react";
import { get, getMe } from "@/lib/server-api";
import { addDays, today } from "@/lib/time";
import type { Found, HistoryItem, Usage } from "@/lib/types";

export const metadata: Metadata = { title: "Reports" };
type Search = Promise<{ q?: string | string[] }>;

export default function ReportsPage({ searchParams }: { searchParams: Search }) {
  return (
    <>
      <h1>Reports</h1>
      <Suspense fallback={<p className="muted">Loading reports…</p>}>
        <Reports searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function Reports({ searchParams }: { searchParams: Search }) {
  const [{ q }, me] = await Promise.all([searchParams, getMe()]);
  if (me.role !== "manager") return <p className="card">Only managers can see reports.</p>;
  const first = today(me.timezone);
  const last = addDays(first, 27);
  const words = typeof q === "string" ? q.trim().slice(0, 100) : "";
  // Nothing here depends on anything else, so all three questions go out together.
  const [usage, history, found] = await Promise.all([
    get<Usage[]>(`/usage?first=${first}&last=${last}`),
    get<HistoryItem[]>("/history"),
    words ? get<Found[]>(`/search?q=${encodeURIComponent(words)}`) : null,
  ]);
  return (
    <>
      <section className="card stack">
        <h2>Find a booking</h2>
        <Form action="/reports" className="row">
          <label className="field">
            Words in the title
            <input key={words} name="q" defaultValue={words} maxLength={100} />
          </label>
          <button>Search</button>
        </Form>
        {found?.length === 0 && <p>Nothing found for “{words}”.</p>}
        {found?.map((f) => (
          <p key={f.id}>
            <Link href={`/?day=${f.day}`}>{f.title}</Link>{" "}
            <span className="muted small">
              {f.room}, {f.day} at {f.starts}, {f.who}
            </span>
          </p>
        ))}
      </section>
      <section className="card">
        <h2>The next four weeks</h2>
        <p className="muted small">Share of opening hours that are booked, counting Monday to Friday.</p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Room</th>
                <th scope="col">Bookings</th>
                <th scope="col">Hours</th>
                <th scope="col">Booked</th>
                <th scope="col">Busiest day</th>
              </tr>
            </thead>
            <tbody>
              {usage.map((u) => (
                <tr key={u.room}>
                  <td>{u.room}</td>
                  <td>{u.bookings}</td>
                  <td>{u.hours}</td>
                  <td>{(u.share * 100).toFixed(1)}%</td>
                  <td>{u.busiest ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card">
        <h2>History</h2>
        <p className="muted small">Written by the database. The app can read it but can&apos;t change it.</p>
        <div className="scroll">
          <table className="named">
            <thead>
              <tr>
                <th scope="col">When</th>
                <th scope="col">Who</th>
                <th scope="col">What</th>
                <th scope="col">Booking</th>
              </tr>
            </thead>
            <tbody>
              {history.map((h) => (
                <tr key={h.id}>
                  <td>{h.at}</td>
                  <td>{h.who}</td>
                  <td>{h.action}</td>
                  <td>{h.title}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
