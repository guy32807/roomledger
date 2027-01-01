import { host } from "../host";

/** Each screen has its own session, kept by the page around it. */
export async function cookies() {
  const value = host().session(window.name);
  return { has: () => Boolean(value), get: () => (value ? { value } : undefined) };
}
