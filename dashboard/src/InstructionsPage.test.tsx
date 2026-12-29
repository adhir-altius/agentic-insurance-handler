import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { InstructionsPage } from "./InstructionsPage";
import { stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the instructions, read only", async () => {
  stubApi({
    "GET /api/instructions": { text: "# The Claims Agent\n\nDecide." },
  });
  render(<InstructionsPage />);
  expect(await screen.findByText(/Decide\./)).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

it("says it is loading until the instructions arrive", () => {
  stubApi({});
  render(<InstructionsPage />);
  expect(screen.getByText("Loading the instructions")).toBeDefined();
});
