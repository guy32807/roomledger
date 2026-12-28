"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

/** Listens for changes, then asks the server to draw the page again. The message carries no data, so nothing leaks. */
export function Live() {
  const router = useRouter();
  const [connected, setConnected] = useState(true);

  useEffect(() => {
    const source = new EventSource("/api/live");
    source.addEventListener("changed", () => router.refresh());
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false); // the browser keeps trying by itself
    return () => source.close();
  }, [router]);

  return (
    <p role="status" className="muted small">
      {connected ? "Changes appear by themselves." : "Reconnecting. The calendar may be out of date."}
    </p>
  );
}
