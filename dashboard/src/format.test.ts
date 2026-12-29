import { expect, it } from "vitest";
import { STATUSES, day, money, time, words } from "./format";

it("writes money in US dollars", () => {
  expect(money(1250)).toBe("$1,250.00");
  expect(money(0.5)).toBe("$0.50");
});

it("writes a date as month, day and year", () => {
  expect(day("2026-06-24")).toBe("Jun 24, 2026");
});

it("writes a time of day", () => {
  expect(time("2026-12-24T10:00:00+00:00")).toMatch(
    /^\d{1,2}:\d{2}:\d{2} [AP]M$/,
  );
});

it("turns a code into words", () => {
  expect(words("trip_delay")).toBe("Trip delay");
  expect(words("passport")).toBe("Passport");
});

it("lists the statuses in the order the queue shows them", () => {
  expect(STATUSES).toEqual([
    "waiting",
    "in_progress",
    "waiting_for_sign_off",
    "left_for_handler",
    "decided",
  ]);
});
