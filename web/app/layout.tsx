import type { Metadata } from "next";
import { type ReactNode, Suspense } from "react";
import { Nav } from "@/components/nav";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "RoomLedger", template: "%s | RoomLedger" },
  description: "Room booking for several companies. All data is invented.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="bar">
          <Suspense fallback={<nav />}>
            <Nav />
          </Suspense>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
