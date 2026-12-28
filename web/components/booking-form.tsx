"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { api } from "@/lib/client-api";
import type { Room } from "@/lib/types";

type Props = { day: string; room: Room; time: string; onClose: () => void; onChange: () => void };
const LENGTHS = [30, 60, 90, 120, 180, 240];

export function BookingForm({ day, room, time, onClose, onChange }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  // One key for this form. If the network fails and the person tries again, the server knows it's the same booking.
  const [requestKey] = useState(() => crypto.randomUUID());
  const [title, setTitle] = useState("");
  const [minutes, setMinutes] = useState(60);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(false);

  useEffect(() => dialog.current?.showModal(), []); // the browser then handles focus and the Escape key

  async function send(path: "/bookings" | "/waitlist") {
    setBusy(true);
    setError(null);
    const body = { room_id: room.id, title, start: `${day}T${time}`, minutes, request_key: requestKey };
    try {
      await api(path, { method: "POST", body });
      onChange();
      if (path === "/waitlist") setWaiting(true);
      else onClose();
    } catch (e) {
      setError((e as Error).message);
      onChange(); // show what is there now, behind the form
    }
    setBusy(false);
  }

  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="book-title">
      <form
        className="stack"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          void send("/bookings");
        }}
      >
        <h2 id="book-title">
          {room.name} at {time}
        </h2>
        {waiting ? (
          <p role="status">You&apos;re on the waiting list. If the room becomes free, it&apos;s yours, and you get a message.</p>
        ) : (
          <>
            <label className="field">
              What is it for?
              <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80} required pattern=".*\S.*" />
            </label>
            <label className="field">
              How long?
              <select value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
                {LENGTHS.map((m) => (
                  <option key={m} value={m}>
                    {m < 60 ? `${m} minutes` : `${m / 60} ${m === 60 ? "hour" : "hours"}`}
                  </option>
                ))}
              </select>
            </label>
          </>
        )}
        {error && (
          <p role="alert" className="bad">
            {error}
          </p>
        )}
        <div className="row">
          {!waiting && (
            <button className="primary" disabled={busy}>
              Book it
            </button>
          )}
          {error && (
            <button type="button" disabled={busy} onClick={() => send("/waitlist")}>
              Join the waiting list
            </button>
          )}
          <button type="button" onClick={onClose}>
            Close
          </button>
        </div>
      </form>
    </dialog>
  );
}
