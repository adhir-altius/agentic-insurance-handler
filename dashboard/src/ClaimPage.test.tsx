import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import type { Claim, Step } from "./api";
import { ClaimPage } from "./ClaimPage";
import { CLAIM, HANDLERS, HISTORY, POLICY, STEPS, stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const APPROVED: Claim = {
  ...CLAIM,
  status: "decided",
  decision: "approve",
  payout: 420,
  reason: "The carrier canceled the flight. The costs are covered.",
  policy_section: "3. Trip Delay",
  paid_amount: 420,
  paid_at: "2026-12-24T10:00:03+00:00",
};

const OVER_LIMIT: Claim = {
  ...APPROVED,
  status: "waiting_for_sign_off",
  payout: 1200,
  paid_amount: null,
  paid_at: null,
};

function routes(claim: Claim, steps: Step[] = []): Record<string, unknown> {
  return {
    "GET /api/claims/CLM-1001": claim,
    "GET /api/claims/CLM-1001/steps": steps,
    "GET /api/handlers": HANDLERS,
    "GET /api/policies/POL-2001": POLICY,
    "GET /api/customers/CUS-3001/history": HISTORY,
  };
}

function renderClaim() {
  render(
    <MemoryRouter initialEntries={["/claims/CLM-1001"]}>
      <Routes>
        <Route path="/claims/:claimId" element={<ClaimPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

function panel(name: string) {
  return within(screen.getByRole("region", { name }));
}

it("shows a waiting claim in full, with its policy and history", async () => {
  stubApi(routes(CLAIM));
  renderClaim();
  expect(
    await screen.findByText("My flight home from Rome was canceled."),
  ).toBeDefined();
  expect(screen.getByText("Waiting")).toBeDefined();
  expect(
    panel("The claim").getByText("Airport hotel, one night"),
  ).toBeDefined();
  expect(
    panel("The claim").getByText("Hotel Aurelia. Total paid: $245.00."),
  ).toBeDefined();
  expect(panel("Decision").getByText("No decision yet.")).toBeDefined();
  expect(
    panel("The agent's work").getByText(
      "The agent hasn't worked this claim yet.",
    ),
  ).toBeDefined();
  expect(await panel("Policy").findByText("Premium")).toBeDefined();
  expect(panel("Policy").getByText("Electronics plus")).toBeDefined();
  expect(
    panel("Policy").getByText("Jun 10, 2026 to Jun 18, 2026"),
  ).toBeDefined();
  expect(
    await panel("Customer").findByText("Maya Patel", { exact: false }),
  ).toBeDefined();
  expect(panel("Customer").getByText("CLM-0412")).toBeDefined();
});

it("shows a decided claim's decision, payment and steps", async () => {
  stubApi(routes(APPROVED, STEPS));
  renderClaim();
  const decision = within(
    await screen.findByRole("region", { name: "Decision" }),
  );
  expect(await decision.findByText("Approve")).toBeDefined();
  expect(decision.getByText("$420.00", { selector: ".payout" })).toBeDefined();
  expect(decision.getByText(APPROVED.reason ?? "")).toBeDefined();
  expect(decision.getByText("Policy section: 3. Trip Delay")).toBeDefined();
  expect(decision.getByText("Paid")).toBeDefined();
  const work = panel("The agent's work");
  expect(await work.findByText('get_claim(claim_id="CLM-1001")')).toBeDefined();
  expect(work.getByText("Approved under section 3.")).toBeDefined();
  expect(work.getAllByText("Tool call")).toHaveLength(2);
  const folded = work.getByText("Claims manual, section 9. Repeat claims");
  expect(folded.tagName).toBe("SUMMARY");
  expect(work.getByText(/^record_decision\(/).tagName).toBe("PRE");
});

it("shows a referral without a payment", async () => {
  stubApi(
    routes({ ...APPROVED, decision: "refer", payout: 0, paid_amount: null }),
  );
  renderClaim();
  const decision = within(
    await screen.findByRole("region", { name: "Decision" }),
  );
  expect(await decision.findByText("Refer")).toBeDefined();
  expect(decision.queryByText("Paid")).toBeNull();
  expect(decision.queryByText("Not paid")).toBeNull();
});

it("says an approved claim the agent didn't pay is not paid", async () => {
  stubApi(routes({ ...APPROVED, paid_amount: null, paid_at: null }));
  renderClaim();
  const decision = within(
    await screen.findByRole("region", { name: "Decision" }),
  );
  expect(await decision.findByText("Not paid")).toBeDefined();
});

it("shows a claim left for a handler, with the problems", async () => {
  const problem: Step = {
    step_id: 5,
    kind: "problem",
    content: "The model timed out.",
    created_at: "2026-12-24T10:00:03+00:00",
  };
  stubApi(routes({ ...CLAIM, status: "left_for_handler" }, [problem]));
  renderClaim();
  expect(await screen.findByText("Left for a handler")).toBeDefined();
  expect(
    panel("Decision").getByText(/couldn't finish this claim in two attempts/),
  ).toBeDefined();
  const work = panel("The agent's work");
  expect(await work.findByText("Problem")).toBeDefined();
  expect(work.getByText("The model timed out.").tagName).toBe("P");
});

it("says when the agent is working on the claim", async () => {
  stubApi(routes({ ...CLAIM, status: "in_progress" }, STEPS.slice(0, 1)));
  renderClaim();
  expect(
    await screen.findByText("The agent is working on this claim."),
  ).toBeDefined();
  expect(await screen.findByText("Working…")).toBeDefined();
});

it("signs off a payout over the limit as the chosen handler", async () => {
  const answers = routes(OVER_LIMIT);
  answers["POST /api/claims/CLM-1001/sign-off"] = {
    ...OVER_LIMIT,
    status: "decided",
  };
  const fetchStub = stubApi(answers);
  renderClaim();
  const button = await screen.findByRole("button", {
    name: "Sign off and pay $1,200.00",
  });
  expect(screen.getByText("Not paid.")).toBeDefined();
  expect(button.hasAttribute("disabled")).toBe(true);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.change(screen.getByRole("combobox", { name: "Handler" }), {
    target: { value: "HND-01" },
  });
  fireEvent.click(button);
  answers["GET /api/claims/CLM-1001"] = {
    ...OVER_LIMIT,
    status: "decided",
    paid_amount: 1200,
    signed_off_by: "HND-01",
  };
  expect(await screen.findByText("Signed off by Dana Whitfield")).toBeDefined();
  expect(fetchStub).toHaveBeenCalledWith("/api/claims/CLM-1001/sign-off", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ handler_id: "HND-01" }),
  });
});

it("says when a sign-off fails", async () => {
  stubApi(routes(OVER_LIMIT));
  renderClaim();
  await screen.findByRole("option", { name: "Marcus Oyelaran" });
  fireEvent.change(screen.getByRole("combobox", { name: "Handler" }), {
    target: { value: "HND-02" },
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Sign off and pay $1,200.00" }),
  );
  expect(await screen.findByRole("alert")).toBeDefined();
});

it("says it is loading until the claim arrives", () => {
  stubApi({});
  renderClaim();
  expect(screen.getByText("Loading CLM-1001")).toBeDefined();
});
