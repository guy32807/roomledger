import Link from "next/link";
import { Suspense } from "react";
import { Board } from "@/components/board";
import { Live } from "@/components/live";
import { get, getMe } from "@/lib/server-api";
import { addDays, isDay, longDay, today } from "@/lib/time";
import type { Day } from "@/lib/types";

type Search = Promise<{ day?: string | string[] }>;

export default function CalendarPage({ searchParams }: { searchParams: Search }) {
  return (
    <Suspense fallback={<p className="muted">Loading the calendar…</p>}>
      <Calendar searchParams={searchParams} />
    </Suspense>
  );
}

async function Calendar({ searchParams }: { searchParams: Search }) {
  const [query, me] = await Promise.all([searchParams, getMe()]);
  // The day is in the address, so it can be shared. Anyone can type anything there, so it's checked first.
  const day = isDay(query.day) ? query.day : today(me.timezone);
  const data = await get<Day>(`/day/${day}`);
  return (
    <>
      <div className="row between">
        <div>
          <h1>{longDay(day)}</h1>
          <p className="muted small">Times are local to {me.timezone.split("/").at(-1)?.replace("_", " ")}.</p>
        </div>
        <div className="row center">
          <Link href={`/?day=${addDays(day, -1)}`}>Previous day</Link>
          <Link href="/">Today</Link>
          <Link href={`/?day=${addDays(day, 1)}`}>Next day</Link>
        </div>
      </div>
      <Live />
      <Board key={day} data={data} manager={me.role === "manager"} />
    </>
  );
}
