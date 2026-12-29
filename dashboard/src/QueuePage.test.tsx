import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { QueuePage } from "./QueuePage";
import { SUMMARIES, stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderQueue() {
  render(
    <MemoryRouter>
      <QueuePage />
    </MemoryRouter>,
  );
}

function row(claimId: string) {
  const link = screen.getByRole("link", { name: claimId });
  const tr = link.closest("tr");
  if (!tr) throw new Error(`no row for ${claimId}`);
  return within(tr);
}

it("shows how many claims are in each status", async () => {
  stubApi({ "GET /api/claims": SUMMARIES });
  renderQueue();
  const counts = await screen.findByRole("list", { name: "Claims by status" });
  expect(
    within(counts)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual([
    "1Waiting",
    "1In progress",
    "1Waiting for sign-off",
    "1Left for a handler",
    "2Decided",
  ]);
});

it("lists each claim with its status, decision and payout", async () => {
  stubApi({ "GET /api/claims": SUMMARIES });
  renderQueue();
  expect(await screen.findAllByRole("row")).toHaveLength(7);
  expect(row("CLM-1006").getByText("Left for a handler")).toBeDefined();
  expect(row("CLM-1001").getByText("$420.00")).toBeDefined();
  expect(row("CLM-1002").getByText("Waiting for sign-off")).toBeDefined();
  expect(row("CLM-1002").getByText("$1,150.00")).toBeDefined();
  expect(row("CLM-1002").getByText("Approve")).toBeDefined();
  expect(row("CLM-1004").getByText("Trip delay")).toBeDefined();
  expect(row("CLM-1004").getByText("$1,250.00")).toBeDefined();
  expect(row("CLM-1004").getByText("Jun 24, 2026")).toBeDefined();
  expect(row("CLM-1005").getByText("Decline")).toBeDefined();
  expect(row("CLM-1005").queryByText("$0.00")).toBeNull();
});

it("links each claim to its page", async () => {
  stubApi({ "GET /api/claims": SUMMARIES });
  renderQueue();
  const link = await screen.findByRole("link", { name: "CLM-1003" });
  expect(link.getAttribute("href")).toBe("/claims/CLM-1003");
});

it("says it is loading until the queue arrives", () => {
  stubApi({});
  renderQueue();
  expect(screen.getByText("Loading the queue")).toBeDefined();
});
