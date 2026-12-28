/** Local times such as "09:30", as minutes after midnight. The API has already converted them to the company's zone. */
export const toMinutes = (time: string) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));
export const toTime = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;

/** Half hours from the earliest opening to the latest closing. */
export function halfHours(rooms: { opens: string; closes: string }[]): string[] {
  const first = Math.min(...rooms.map((r) => toMinutes(r.opens)));
  const last = Math.max(...rooms.map((r) => toMinutes(r.closes)));
  return Array.from({ length: Math.max(0, (last - first) / 30) }, (_, i) => toTime(first + i * 30));
}

/** A calendar day is not a moment. Doing the sums in UTC keeps every day 24 hours long, whatever the clocks do. */
export function addDays(day: string, days: number): string {
  const d = new Date(`${day}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export const isDay = (text: unknown): text is string =>
  typeof text === "string" && /^\d{4}-\d{2}-\d{2}$/.test(text) && !Number.isNaN(Date.parse(text)) && addDays(text, 0) === text;

/** Today where the company is, which may already be tomorrow where the server is. */
export const today = (timezone: string, now = new Date()) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: timezone, dateStyle: "short" }).format(now);

export const longDay = (day: string) =>
  new Intl.DateTimeFormat("en-US", { weekday: "long", month: "long", day: "numeric", timeZone: "UTC" }).format(
    new Date(`${day}T00:00:00Z`),
  );
