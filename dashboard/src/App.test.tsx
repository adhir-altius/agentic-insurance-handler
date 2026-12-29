import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { SUMMARIES, stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

it("shows the queue at the root, with links to each page", async () => {
  stubApi({ "GET /api/claims": SUMMARIES });
  renderAt("/");
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();
  expect(screen.getByRole("link", { name: "Queue" })).toBeDefined();
  expect(screen.getByRole("link", { name: "Instructions" })).toBeDefined();
  expect(screen.getByText("Claims desk")).toBeDefined();
});

it("shows the instructions at /instructions", async () => {
  stubApi({
    "GET /api/instructions": { queue: "Plan.", claim: "Decide carefully." },
  });
  renderAt("/instructions");
  expect(await screen.findByText("Decide carefully.")).toBeDefined();
});
