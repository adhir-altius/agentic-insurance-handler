import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { RunPanel } from "./RunPanel";
import { RUN, stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderRun(run: unknown) {
  const fetchStub = stubApi({ "GET /api/runs/current": run });
  render(<RunPanel />);
  return fetchStub;
}

async function panel() {
  return within(await screen.findByRole("region", { name: "The agent's run" }));
}

it("shows a running run's to-do list with each item's status", async () => {
  renderRun(RUN);
  const run = await panel();
  expect(run.getByText("Running")).toBeDefined();
  expect(run.getByText(/up to 3 claims/)).toBeDefined();
  expect(run.getByText("2 of 4")).toBeDefined();
  expect(run.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    "Work CLM-1001Done",
    "Work CLM-1002Left for a handler",
    "Work CLM-1003In progress",
    "Check for missed claimsTo do",
  ]);
});

it.each([
  ["finished", "Finished"],
  ["failed", "Failed"],
])("shows a %s run with its summary", async (status, label) => {
  renderRun({ ...RUN, status, cap: null, summary: "Two claims approved." });
  const run = await panel();
  expect(run.getByText(label)).toBeDefined();
  expect(run.getByText(/the whole queue/)).toBeDefined();
  expect(run.getByText("Two claims approved.")).toBeDefined();
});

it("shows a stopped run", async () => {
  renderRun({ ...RUN, status: "stopped", cap: 1 });
  const run = await panel();
  expect(run.getByText("Stopped")).toBeDefined();
  expect(run.getByText(/working 1 claim$/)).toBeDefined();
});

it("says the agent is planning until there's a list", async () => {
  renderRun({ ...RUN, todos: [] });
  const run = await panel();
  expect(run.getByText("The agent is planning its work.")).toBeDefined();
});

it("shows nothing before the first run", async () => {
  const fetchStub = renderRun(null);
  await vi.waitFor(() => {
    expect(fetchStub).toHaveBeenCalled();
  });
  expect(screen.queryByRole("region")).toBeNull();
});
