"use client";

import { api } from "@/lib/client-api";

export function SignOut() {
  return (
    <button
      onClick={async () => {
        await api("/sign-out", { method: "POST" });
        window.location.assign("/login"); // a full load, so nothing of this person's stays in memory
      }}
    >
      Sign out
    </button>
  );
}
