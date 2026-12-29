import type { Decision, Status } from "./api";

export const STATUS_LABELS: Record<Status, string> = {
  waiting: "Waiting",
  in_progress: "In progress",
  waiting_for_sign_off: "Waiting for sign-off",
  left_for_handler: "Left for a handler",
  decided: "Decided",
};

export const DECISION_LABELS: Record<Decision, string> = {
  approve: "Approve",
  decline: "Decline",
  refer: "Refer",
};

export const STATUSES = Object.keys(STATUS_LABELS) as Status[];

/** $1,250.00 */
export function money(amount: number): string {
  return amount.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

/** 2026-06-24 as Jun 24, 2026 */
export function day(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
}

/** A timestamp as the local time of day, such as 2:05:09 PM */
export function time(isoTimestamp: string): string {
  return new Date(isoTimestamp).toLocaleTimeString("en-US");
}

/** trip_delay as Trip delay */
export function words(code: string): string {
  const text = code.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
