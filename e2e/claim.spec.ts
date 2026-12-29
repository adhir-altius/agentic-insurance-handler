import { expect, test } from "@playwright/test";
import type { APIRequestContext } from "@playwright/test";

async function approve(
  request: APIRequestContext,
  claimId: string,
  payout: number,
) {
  expect((await request.post(`/api/claims/${claimId}/start`)).ok()).toBe(true);
  const decision = await request.post(`/api/claims/${claimId}/decision`, {
    data: {
      decision: "approve",
      payout,
      reason: "The policy covers this claim in full.",
      policy_section: "3. Trip Delay",
    },
  });
  expect(decision.ok()).toBe(true);
}

test("a decided claim shows its decision, payment and steps", async ({
  page,
  request,
}) => {
  await approve(request, "CLM-1001", 420);
  await request.post("/api/claims/CLM-1001/steps", {
    data: { kind: "tool_call", content: 'get_claim(claim_id="CLM-1001")' },
  });
  await request.post("/api/claims/CLM-1001/steps", {
    data: { kind: "message", content: "CLM-1001 is approved for $420.00." },
  });
  await request.post("/api/claims/CLM-1001/payment", {
    data: { amount: 420 },
  });

  await page.goto("/claims/CLM-1001");
  const decision = page.getByRole("region", { name: "Decision" });
  await expect(page.getByText("Decided", { exact: true })).toBeVisible();
  await expect(decision.getByText("Approve")).toBeVisible();
  await expect(decision.locator(".payout")).toHaveText("$420.00");
  await expect(decision.getByText("Paid", { exact: true })).toBeVisible();
  await expect(
    decision.getByText("The policy covers this claim in full."),
  ).toBeVisible();
  await expect(
    decision.getByText("Policy section: 3. Trip Delay"),
  ).toBeVisible();
  const work = page.getByRole("region", { name: "The agent's work" });
  await expect(work.getByText('get_claim(claim_id="CLM-1001")')).toBeVisible();
  await expect(
    work.getByText("CLM-1001 is approved for $420.00."),
  ).toBeVisible();
});

test("a payout over the limit waits until a handler signs off", async ({
  page,
  request,
}) => {
  await approve(request, "CLM-1011", 1200);
  const payment = await request.post("/api/claims/CLM-1011/payment", {
    data: { amount: 1200 },
  });
  expect(payment.status()).toBe(409);

  await page.goto("/claims/CLM-1011");
  await expect(page.getByText("Waiting for sign-off")).toBeVisible();
  await expect(page.getByText("Not paid.")).toBeVisible();
  await page.getByLabel("Handler").selectOption({ label: "Dana Whitfield" });
  await page
    .getByRole("button", { name: "Sign off and pay $1,200.00" })
    .click();

  const decision = page.getByRole("region", { name: "Decision" });
  await expect(page.getByText("Decided", { exact: true })).toBeVisible();
  await expect(decision.locator(".payment")).toHaveText(
    "Paid $1,200.00Signed off by Dana Whitfield",
  );
});

test("steps appear while the page is open", async ({ page, request }) => {
  await request.post("/api/claims/CLM-1002/start");
  await page.goto("/claims/CLM-1002");
  await expect(
    page.getByText("The agent is working on this claim."),
  ).toBeVisible();
  await request.post("/api/claims/CLM-1002/steps", {
    data: { kind: "tool_call", content: 'get_claim(claim_id="CLM-1002")' },
  });
  await expect(page.getByText('get_claim(claim_id="CLM-1002")')).toBeVisible();
});

test("a claim that fails twice is left for a handler", async ({
  page,
  request,
}) => {
  for (const reason of ["The model timed out.", "No decision was recorded."]) {
    await request.post("/api/claims/CLM-1006/start");
    await request.post("/api/claims/CLM-1006/fail", { data: { reason } });
  }
  await page.goto("/");
  const row = page.getByRole("row", { name: /CLM-1006/ });
  await expect(row.getByText("Left for a handler")).toBeVisible();
  await row.getByRole("link").click();
  await expect(page.locator(".claim-title")).toContainText(
    "Left for a handler",
  );
  const work = page.getByRole("region", { name: "The agent's work" });
  await expect(work.getByText("Problem", { exact: true })).toHaveCount(2);
  await expect(work.getByText("The model timed out.")).toBeVisible();
  await expect(work.getByText("No decision was recorded.")).toBeVisible();
});
