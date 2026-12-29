export type Status =
  | "waiting"
  | "in_progress"
  | "waiting_for_sign_off"
  | "left_for_handler"
  | "decided";
export type Decision = "approve" | "decline" | "refer";
export type StepKind = "tool_call" | "tool_result" | "message" | "problem";
export type TodoStatus = "to_do" | "in_progress" | "done" | "left_for_handler";
export type RunStatus = "running" | "finished" | "failed" | "stopped";

export interface ClaimSummary {
  claim_id: string;
  summary: string;
  claim_type: string;
  amount_claimed: number;
  submitted_on: string;
  status: Status;
  decision: Decision | null;
  payout: number | null;
}

export interface Item {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface Claim extends ClaimSummary {
  policy_id: string;
  customer_id: string;
  incident_date: string;
  incident_location: string;
  story: string;
  items: Item[];
  documents: ClaimDocument[];
  reason: string | null;
  policy_section: string | null;
  paid_amount: number | null;
  paid_at: string | null;
  signed_off_by: string | null;
  signed_off_at: string | null;
}

export interface Policy {
  policy_id: string;
  plan: string;
  add_ons: string[];
  purchased_on: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface CustomerHistory {
  customer_id: string;
  name: string;
  previous_claims: PreviousClaim[];
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  can_approve_over_limit: boolean;
}

export interface Step {
  step_id: number;
  kind: StepKind;
  content: string;
  created_at: string;
}

export interface Todo {
  content: string;
  status: TodoStatus;
}

export interface Run {
  run_id: number;
  cap: number | null;
  status: RunStatus;
  todos: Todo[];
  summary: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface Instructions {
  queue: string;
  claim: string;
}

async function reply<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new Error(`${response.url} ${String(response.status)}`);
  }
  return (await response.json()) as T;
}

export async function getJson<T>(path: string): Promise<T> {
  return reply<T>(await fetch(path));
}

export async function postJson<T>(path: string, body: unknown): Promise<T> {
  return reply<T>(
    await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  );
}
