import "server-only"; // importing this from a Client Component is a build error
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { Me } from "./types";

const API = process.env.API_URL ?? "http://127.0.0.1:8500";

/** Passes the visitor's cookie on, so the API knows who is asking. Never cached: the answer is different for everyone. */
export async function get<T>(path: string): Promise<T> {
  const session = (await cookies()).get("session")?.value;
  if (!session) redirect("/login");
  const res = await fetch(`${API}/api${path}`, { headers: { Cookie: `session=${session}` } });
  if (res.status === 401) redirect("/login");
  if (!res.ok) throw new Error(`API returned ${res.status} for ${path}`);
  return res.json();
}

export const getMe = () => get<Me>("/me");
