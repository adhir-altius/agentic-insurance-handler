"""The claims backend."""

import json
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException

from backend import db, runs, seed
from backend.models import (
    Claim,
    ClaimSummary,
    CustomerHistory,
    Failure,
    Handler,
    NewDecision,
    NewStep,
    Payment,
    Policy,
    SignOff,
    Step,
    Text,
)

INSTRUCTIONS = Path(__file__).resolve().parent / "instructions.md"
LABELS = {
    "waiting": "waiting",
    "in_progress": "in progress",
    "waiting_for_sign_off": "waiting for sign-off",
    "left_for_handler": "left for a handler",
    "decided": "decided",
}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if not db.path().exists():
        print(seed.seed())
    yield


MAX_FAILURES = 2

app = FastAPI(title="Agentic Insurance Handler", lifespan=lifespan)
app.include_router(runs.router)


FIND = {
    "claims": "SELECT * FROM claims WHERE claim_id = ?",
    "policies": "SELECT * FROM policies WHERE policy_id = ?",
    "customers": "SELECT * FROM customers WHERE customer_id = ?",
    "handlers": "SELECT * FROM handlers WHERE handler_id = ?",
}


def find(connection: sqlite3.Connection, table: str, value: str) -> sqlite3.Row:
    """Return one row of a table by its id, or raise a 404."""
    row = connection.execute(FIND[table], (value,)).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no {value}.")
    return row


def payout_limit() -> float:
    """Return the payout above which a handler must sign off, from data/company.json."""
    company = json.loads((db.DATA / "company.json").read_text(encoding="utf-8"))
    return company["payout_approval_limit"]


def money(amount: float) -> str:
    return f"${amount:,.2f}"


def refuse(claim: sqlite3.Row, action: str) -> HTTPException:
    """A 409 saying the claim's status rules out the action."""
    status = LABELS[claim["status"]]
    return HTTPException(409, f"{claim['claim_id']} is {status}, so {action}.")


def payment_refusal(claim: sqlite3.Row, amount: float) -> str | None:
    """Say why a payment can't be made, or return None when it can."""
    if claim["decision"] != "approve":
        return f"{claim['claim_id']} hasn't been approved, so it can't be paid."
    if claim["paid_amount"] is not None:
        return f"{claim['claim_id']} has already been paid."
    if amount != claim["payout"]:
        return f"The payment must be the approved payout of {money(claim['payout'])}."
    limit = payout_limit()
    if claim["payout"] > limit and claim["signed_off_by"] is None:
        return (
            f"A payout over {money(limit)} needs a handler's sign-off "
            "before it is paid."
        )
    return None


def pay(connection: sqlite3.Connection, claim_id: str, amount: float) -> None:
    connection.execute(
        "UPDATE claims SET paid_amount = ?, paid_at = ? WHERE claim_id = ?",
        (amount, db.now(), claim_id),
    )


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List every claim in the queue, in queue order."""
    with db.connect() as connection:
        rows = connection.execute("SELECT * FROM claims ORDER BY claim_id").fetchall()
    return [ClaimSummary.model_validate(db.unpack(row)) for row in rows]


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Get a claim in full: the story, items, documents, decision and payment."""
    with db.connect() as connection:
        row = find(connection, "claims", claim_id)
    return Claim.model_validate(db.unpack(row))


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str) -> Policy:
    """Get a policy: the plan, add-ons, trip and travelers."""
    with db.connect() as connection:
        row = find(connection, "policies", policy_id)
    return Policy.model_validate(db.unpack(row))


@app.get("/api/customers/{customer_id}/history", operation_id="get_customer_history")
def get_customer_history(customer_id: str) -> CustomerHistory:
    """Get a customer's name and earlier claims, without their contact details."""
    with db.connect() as connection:
        row = find(connection, "customers", customer_id)
    return CustomerHistory.model_validate(db.unpack(row))


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the claims handlers."""
    with db.connect() as connection:
        rows = connection.execute("SELECT * FROM handlers ORDER BY handler_id")
        return [Handler.model_validate(db.unpack(row)) for row in rows]


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Get the policy wording, the contract that decisions follow."""
    return Text(text=(db.DATA / "policy_wording.md").read_text(encoding="utf-8"))


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Get the Claims Agent's instructions."""
    return Text(text=INSTRUCTIONS.read_text(encoding="utf-8"))


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> Claim:
    """Start work on a waiting claim."""
    with db.write() as connection:
        claim = find(connection, "claims", claim_id)
        if claim["status"] != "waiting":
            raise refuse(claim, "it can't be started")
        connection.execute(
            "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?", (claim_id,)
        )
    return get_claim(claim_id)


@app.post("/api/claims/{claim_id}/fail", operation_id="fail_claim")
def fail_claim(claim_id: str, failure: Failure) -> Claim:
    """Requeue a claim the agent couldn't finish, or leave it for a handler."""
    with db.write() as connection:
        claim = find(connection, "claims", claim_id)
        if claim["status"] != "in_progress":
            raise refuse(claim, "it can't be marked as failed")
        failures = claim["failures"] + 1
        status = "left_for_handler" if failures >= MAX_FAILURES else "waiting"
        connection.execute(
            "UPDATE claims SET status = ?, failures = ? WHERE claim_id = ?",
            (status, failures, claim_id),
        )
        db.add_step(connection, claim_id, "problem", failure.reason)
    return get_claim(claim_id)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str) -> list[Step]:
    """List the steps of the agent's work on a claim, in order."""
    with db.connect() as connection:
        find(connection, "claims", claim_id)
        rows = connection.execute(
            "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", (claim_id,)
        )
        return [Step.model_validate(dict(row)) for row in rows]


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: NewStep) -> Step:
    """Add a step to the record of the agent's work on a claim."""
    with db.write() as connection:
        find(connection, "claims", claim_id)
        row = db.add_step(connection, claim_id, step.kind, step.content)
        return Step.model_validate(dict(row))


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, decision: NewDecision) -> Claim:
    """Record the decision on a claim in progress: approve, decline or refer."""
    with db.write() as connection:
        claim = find(connection, "claims", claim_id)
        if claim["status"] != "in_progress":
            raise refuse(claim, "a decision can't be recorded")
        if decision.decision != "approve" and decision.payout != 0:
            raise HTTPException(409, "A decline or a referral has a payout of $0.00.")
        if decision.decision == "approve" and decision.payout == 0:
            raise HTTPException(
                409, "An approval has a payout; decline a claim with nothing to pay."
            )
        over_limit = decision.decision == "approve" and decision.payout > payout_limit()
        connection.execute(
            "UPDATE claims SET status = ?, decision = ?, payout = ?, reason = ?, "
            "policy_section = ? WHERE claim_id = ?",
            (
                "waiting_for_sign_off" if over_limit else "decided",
                decision.decision,
                decision.payout,
                decision.reason,
                decision.policy_section,
                claim_id,
            ),
        )
    return get_claim(claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: Payment) -> Claim:
    """Pay an approved claim its payout; a payout over the limit needs a sign-off."""
    with db.write() as connection:
        claim = find(connection, "claims", claim_id)
        refusal = payment_refusal(claim, payment.amount)
        if refusal:
            raise HTTPException(409, refusal)
        pay(connection, claim_id, payment.amount)
    return get_claim(claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOff) -> Claim:
    """Sign off a payout over the limit as a handler, which releases the payment."""
    with db.write() as connection:
        claim = find(connection, "claims", claim_id)
        handler = Handler.model_validate(
            db.unpack(find(connection, "handlers", sign_off.handler_id))
        )
        if claim["status"] != "waiting_for_sign_off":
            raise refuse(claim, "there's nothing to sign off")
        if not handler.can_approve_over_limit:
            raise HTTPException(403, f"{handler.name} can't sign off this payout.")
        connection.execute(
            "UPDATE claims SET status = 'decided', signed_off_by = ?, "
            "signed_off_at = ? WHERE claim_id = ?",
            (handler.handler_id, db.now(), claim_id),
        )
        pay(connection, claim_id, claim["payout"])
    return get_claim(claim_id)
