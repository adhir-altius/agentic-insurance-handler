import { vi } from "vitest";
import type {
  Claim,
  ClaimSummary,
  CustomerHistory,
  Handler,
  Policy,
  Run,
  Step,
} from "./api";

/** Stub fetch so that each "METHOD /path" in routes answers with its JSON. */
export function stubApi(routes: Record<string, unknown>) {
  const fetchStub = vi.fn((path: string, init?: RequestInit) => {
    const body = routes[`${init?.method ?? "GET"} ${path}`];
    return Promise.resolve(
      body === undefined
        ? new Response("{}", { status: 404 })
        : new Response(JSON.stringify(body)),
    );
  });
  vi.stubGlobal("fetch", fetchStub);
  return fetchStub;
}

function summary(
  claim_id: string,
  status: ClaimSummary["status"],
  decision: ClaimSummary["decision"] = null,
  payout: number | null = null,
): ClaimSummary {
  return {
    claim_id,
    summary: `Summary of ${claim_id}`,
    claim_type: "trip_delay",
    amount_claimed: 1250,
    submitted_on: "2026-06-24",
    status,
    decision,
    payout,
  };
}

export const SUMMARIES: ClaimSummary[] = [
  summary("CLM-1001", "decided", "approve", 420),
  summary("CLM-1002", "waiting_for_sign_off", "approve", 1150),
  summary("CLM-1003", "in_progress"),
  summary("CLM-1004", "waiting"),
  summary("CLM-1005", "decided", "decline", 0),
  summary("CLM-1006", "left_for_handler"),
];

export const RUN: Run = {
  run_id: 1,
  cap: 3,
  status: "running",
  todos: [
    { content: "Work CLM-1001", status: "done" },
    { content: "Work CLM-1002", status: "left_for_handler" },
    { content: "Work CLM-1003", status: "in_progress" },
    { content: "Check for missed claims", status: "to_do" },
  ],
  summary: null,
  started_at: "2026-12-24T10:00:00+00:00",
  finished_at: null,
};

export const CLAIM: Claim = {
  ...summary("CLM-1001", "waiting"),
  summary: "Flight home canceled by the airline",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  story: "My flight home from Rome was canceled.",
  items: [
    {
      description: "Airport hotel, one night",
      category: "accommodation",
      amount: 245,
    },
  ],
  amount_claimed: 245,
  documents: [
    {
      name: "Hotel receipt",
      type: "receipt",
      content: "Hotel Aurelia. Total paid: $245.00.",
    },
  ],
  reason: null,
  policy_section: null,
  paid_amount: null,
  paid_at: null,
  signed_off_by: null,
  signed_off_at: null,
};

export const POLICY: Policy = {
  policy_id: "POL-2001",
  plan: "premium",
  add_ons: ["electronics_plus"],
  purchased_on: "2026-04-22",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
};

export const HISTORY: CustomerHistory = {
  customer_id: "CUS-3001",
  name: "Maya Patel",
  previous_claims: [
    {
      claim_id: "CLM-0412",
      filed_on: "2024-08-19",
      claim_type: "baggage_delay",
      summary: "Checked bag arrived 30 hours late in Lisbon",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

export const HANDLERS: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
    can_approve_over_limit: true,
  },
  {
    handler_id: "HND-02",
    name: "Marcus Oyelaran",
    role: "Claims Handler",
    can_approve_over_limit: true,
  },
];

export const STEPS: Step[] = [
  {
    step_id: 1,
    kind: "tool_call",
    content: 'get_claim(claim_id="CLM-1001")',
    created_at: "2026-12-24T10:00:00+00:00",
  },
  {
    step_id: 2,
    kind: "tool_result",
    content: `Claims manual, section 9. Repeat claims\n\n${"Check. ".repeat(80)}`,
    created_at: "2026-12-24T10:00:01+00:00",
  },
  {
    step_id: 3,
    kind: "tool_call",
    content: `record_decision(claim_id="CLM-1001", reason="${"Covered. ".repeat(40)}")`,
    created_at: "2026-12-24T10:00:02+00:00",
  },
  {
    step_id: 4,
    kind: "message",
    content: "Approved under section 3.",
    created_at: "2026-12-24T10:00:02+00:00",
  },
];
