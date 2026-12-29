"""The claims backend."""

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException

from backend import db, seed
from backend.models import (
    Claim,
    ClaimSummary,
    CustomerHistory,
    Handler,
    Policy,
    Text,
)

INSTRUCTIONS = Path(__file__).resolve().parent / "instructions.md"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if not db.path().exists():
        print(seed.seed())
    yield


app = FastAPI(title="Agentic Insurance Handler", lifespan=lifespan)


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
