import { expect, test } from "vitest";
import { errorMessage } from "./client-api";
import { addDays, halfHours, isDay, longDay, today } from "./time";

test("days follow the calendar, also when the clocks change", () => {
  expect(addDays("2026-03-07", 1)).toBe("2026-03-08");
  expect(addDays("2026-03-08", 1)).toBe("2026-03-09");
  expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
  expect(longDay("2026-07-04")).toBe("Saturday, July 4");
});

test("today depends on where the company is", () => {
  const now = new Date("2026-07-04T02:00:00Z");
  expect(today("America/New_York", now)).toBe("2026-07-03");
  expect(today("Europe/Paris", now)).toBe("2026-07-04");
});

test("only real days are accepted from the address", () => {
  expect(isDay("2026-02-28")).toBe(true);
  for (const bad of ["2026-02-30", "2026-13-01", "tomorrow", "", undefined, ["2026-02-28"]]) expect(isDay(bad)).toBe(false);
});

test("the grid runs from the first opening to the last closing", () => {
  const rooms = [
    { opens: "09:00", closes: "10:00" },
    { opens: "08:30", closes: "09:30" },
  ];
  expect(halfHours(rooms)).toEqual(["08:30", "09:00", "09:30"]);
});

test("errors from the API become readable text", () => {
  expect(errorMessage({ detail: "Taken" })).toBe("Taken");
  expect(errorMessage({ detail: [{ msg: "Value error, Too late." }] })).toBe("Too late.");
});
