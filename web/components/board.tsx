"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { api } from "@/lib/client-api";
import { halfHours } from "@/lib/time";
import type { Booking, Day, Room } from "@/lib/types";
import { BookingForm } from "./booking-form";

export function Board({ data, manager }: { data: Day; manager: boolean }) {
  const router = useRouter();
  const [refreshing, startRefresh] = useTransition();
  const [chosen, setChosen] = useState<{ room: Room; time: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const times = halfHours(data.rooms);
  const row = (time: string) => times.indexOf(time) + 2; // row 1 holds the names of the rooms
  const last = times.length + 2;

  const refresh = () => startRefresh(() => router.refresh());

  async function cancel(b: Booking) {
    if (!window.confirm(`Cancel "${b.title}"?`)) return;
    setError(null);
    try {
      await api(`/bookings/${b.id}/cancel`, { method: "POST" });
    } catch (e) {
      setError((e as Error).message);
    }
    refresh(); // after an error too: the screen was probably out of date
  }

  return (
    <>
      {error && (
        <p role="alert" className="card bad">
          {error}
        </p>
      )}
      <div className={refreshing ? "card board pending" : "card board"}>
        <div className="grid" style={{ gridTemplateColumns: `56px repeat(${data.rooms.length}, minmax(0, 1fr))` }}>
          {data.rooms.map((r, i) => (
            <div key={r.id} className="head" style={{ gridColumn: i + 2, gridRow: 1 }}>
              {r.name} <span className="muted small">{r.seats} seats</span>
            </div>
          ))}
          {times.map((t) => (
            <div key={t} className="hour" style={{ gridColumn: 1, gridRow: row(t) }}>
              {t.endsWith("00") && t}
            </div>
          ))}
          {data.rooms.map((r, i) =>
            times.map((t) => (
              <button
                key={`${r.id}-${t}`}
                className="slot"
                style={{ gridColumn: i + 2, gridRow: row(t) }}
                aria-label={`Book ${r.name} at ${t}`}
                disabled={t < r.opens || t >= r.closes}
                onClick={() => setChosen({ room: r, time: t })}
              />
            )),
          )}
          {data.bookings.map((b) => (
            <div
              key={b.id}
              className={b.mine ? "booking mine" : "booking"}
              style={{
                gridColumn: data.rooms.findIndex((r) => r.id === b.room_id) + 2,
                gridRow: `${row(b.starts)} / ${times.includes(b.ends) ? row(b.ends) : last}`,
              }}
            >
              <b>{b.title}</b> <span className="muted">{b.who}</span>{" "}
              {(b.mine || manager) && (
                <button aria-label={`Cancel ${b.title}`} onClick={() => cancel(b)}>
                  Cancel
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
      {chosen && (
        <BookingForm
          key={`${chosen.room.id}-${chosen.time}`}
          day={data.day}
          room={chosen.room}
          time={chosen.time}
          onClose={() => setChosen(null)}
          onChange={refresh}
        />
      )}
    </>
  );
}
