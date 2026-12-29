"""The tools a helper works a claim with, each one an operation of the backend."""

import json
from typing import Literal

from langchain_core.tools import tool

from agent.api import call


def outcome(reply: str) -> str:
    """Sum up the claim the backend returns after a change, or pass on a refusal."""
    if reply.startswith("Refused"):
        return reply
    claim = json.loads(reply)
    status = claim["status"].replace("_", " ")
    return (
        f"Done. {claim['claim_id']} is {status}, with a payout of "
        f"{claim['payout']} and {claim['paid_amount'] or 'nothing'} paid."
    )


@tool
def get_claim(claim_id: str) -> str:
    """Get a claim: the customer's story, the items claimed and the documents."""
    return call("GET", f"/api/claims/{claim_id}")


@tool
def get_policy(policy_id: str) -> str:
    """Get a policy: the plan, add-ons, trip dates, trip cost and travelers."""
    return call("GET", f"/api/policies/{policy_id}")


@tool
def get_customer_history(customer_id: str) -> str:
    """Get a customer's name and earlier claims."""
    return call("GET", f"/api/customers/{customer_id}/history")


@tool
def list_sections() -> str:
    """List the sections of the policy wording and the claims manual, with topics."""
    lines = ["Sections of the policy wording and the claims manual"]
    for section in json.loads(call("GET", "/api/sections")):
        topics = f" ({', '.join(section['topics'])})" if section["topics"] else ""
        lines.append(
            f"{section['document']} {section['number']}. {section['title']}{topics}"
        )
    return "\n".join(lines)


@tool
def read_section(
    document: Literal["policy_wording", "claims_manual"], number: int
) -> str:
    """Read one section of the policy wording or the claims manual by its number."""
    reply = call("GET", f"/api/documents/{document}/sections/{number}")
    if reply.startswith("Refused"):
        return reply
    section = json.loads(reply)
    name = document.replace("_", " ").capitalize()
    return f"{name}, section {number}. {section['title']}\n\n{section['text']}"


@tool
def record_decision(
    claim_id: str,
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    reason: str,
    policy_section: str,
) -> str:
    """Record the decision on a claim with its payout, reason and policy section."""
    body = {
        "decision": decision,
        "payout": payout,
        "reason": reason,
        "policy_section": policy_section,
    }
    return outcome(call("POST", f"/api/claims/{claim_id}/decision", body))


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay an approved claim its payout."""
    return outcome(call("POST", f"/api/claims/{claim_id}/payment", {"amount": amount}))


TOOLS = [
    get_claim,
    get_policy,
    get_customer_history,
    list_sections,
    read_section,
    record_decision,
    pay_claim,
]
