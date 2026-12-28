import type { Metadata } from "next";
import { Suspense } from "react";
import { get } from "@/lib/server-api";
import type { Email } from "@/lib/types";

export const metadata: Metadata = { title: "Messages" };

export default function MessagesPage() {
  return (
    <>
      <div>
        <h1>Messages</h1>
        <p className="muted">What the app would send by email. Nothing really leaves this computer.</p>
      </div>
      <Suspense fallback={<p className="muted">Loading messages…</p>}>
        <Messages />
      </Suspense>
    </>
  );
}

async function Messages() {
  const emails = await get<Email[]>("/emails");
  if (emails.length === 0) return <p className="card">None yet. Book a room, and a message arrives a moment later.</p>;
  return (
    <section className="card stack tight">
      {emails.map((e) => (
        <p key={e.id}>
          {e.subject} <span className="muted small">{e.sent_at}</span>
        </p>
      ))}
    </section>
  );
}
