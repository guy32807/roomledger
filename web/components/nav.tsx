import { cookies } from "next/headers";
import Link from "next/link";
import { getMe } from "@/lib/server-api";
import { SignOut } from "./sign-out";

/** A Server Component, so it can ask who is signed in. Hiding a link is a courtesy: the API does the real check. */
export async function Nav() {
  if (!(await cookies()).has("session"))
    return (
      <nav aria-label="Main">
        <span className="brand">RoomLedger</span>
      </nav>
    );
  const me = await getMe();
  return (
    <nav aria-label="Main">
      <span className="brand">RoomLedger</span>
      <Link href="/">Calendar</Link>
      <Link href="/messages">Messages</Link>
      {me.role === "manager" && <Link href="/reports">Reports</Link>}
      <span className="muted small">
        {me.name}, {me.org}
      </span>
      <SignOut />
    </nav>
  );
}
