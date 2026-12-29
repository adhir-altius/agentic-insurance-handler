"""The shapes of the API's requests and responses."""

from typing import Literal

from pydantic import BaseModel, Field

Status = Literal[
    "waiting", "in_progress", "waiting_for_sign_off", "left_for_handler", "decided"
]
Decision = Literal["approve", "decline", "refer"]
StepKind = Literal["tool_call", "tool_result", "message", "problem"]
TodoStatus = Literal["to_do", "in_progress", "done", "left_for_handler"]
RunStatus = Literal["running", "finished", "failed", "stopped"]


class ClaimSummary(BaseModel):
    claim_id: str
    summary: str
    claim_type: str
    amount_claimed: float
    submitted_on: str
    status: Status
    decision: Decision | None
    payout: float | None


class Item(BaseModel):
    description: str
    category: str
    amount: float


class ClaimDocument(BaseModel):
    name: str
    type: str
    content: str


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    amount_claimed: float
    documents: list[ClaimDocument]
    status: Status
    decision: Decision | None
    payout: float | None
    reason: str | None
    policy_section: str | None
    paid_amount: float | None
    paid_at: str | None
    signed_off_by: str | None
    signed_off_at: str | None


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    plan: str
    add_ons: list[str]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class CustomerHistory(BaseModel):
    customer_id: str
    name: str
    previous_claims: list[PreviousClaim]


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    email: str
    can_approve_over_limit: bool


class Instructions(BaseModel):
    queue: str
    claim: str


class SectionTitle(BaseModel):
    document: str
    number: int
    title: str
    topics: list[str]


class Section(BaseModel):
    document: str
    number: int
    title: str
    text: str


class Step(BaseModel):
    step_id: int
    claim_id: str
    kind: StepKind
    content: str
    created_at: str


class NewStep(BaseModel):
    kind: StepKind
    content: str


class NewDecision(BaseModel):
    decision: Decision
    payout: float = Field(ge=0)
    reason: str
    policy_section: str


class Payment(BaseModel):
    amount: float = Field(gt=0)


class SignOff(BaseModel):
    handler_id: str


class Failure(BaseModel):
    reason: str


class Todo(BaseModel):
    content: str
    status: TodoStatus


class TodoList(BaseModel):
    todos: list[Todo]


class Run(BaseModel):
    run_id: int
    cap: int | None
    status: RunStatus
    todos: list[Todo]
    summary: str | None
    started_at: str
    finished_at: str | None


class NewRun(BaseModel):
    cap: int | None = Field(ge=1)


class RunEnd(BaseModel):
    status: Literal["finished", "failed"]
    summary: str
