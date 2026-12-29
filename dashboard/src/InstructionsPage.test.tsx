import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { InstructionsPage } from "./InstructionsPage";
import { stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows both sets of instructions, read only", async () => {
  stubApi({
    "GET /api/instructions": { queue: "Plan the work.", claim: "Decide." },
  });
  render(<InstructionsPage />);
  const queue = await screen.findByRole("region", {
    name: "Running the queue",
  });
  expect(queue.textContent).toContain("Plan the work.");
  const claim = screen.getByRole("region", { name: "Working a claim" });
  expect(claim.textContent).toContain("Decide.");
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

it("says it is loading until the instructions arrive", () => {
  stubApi({});
  render(<InstructionsPage />);
  expect(screen.getByText("Loading the instructions")).toBeDefined();
});
