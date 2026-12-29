import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend import main

SIGN_OFF_MESSAGE = (
    "A payout over $1,000.00 needs a handler's sign-off before it is paid."
)


def start(client, claim_id):
    response = client.post(f"/api/claims/{claim_id}/start")
    assert response.status_code == 200
    return response.json()


def decide(client, claim_id, decision, payout):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": "The policy covers it.",
            "policy_section": "3. Trip Delay",
        },
    )


def fail(client, claim_id, reason="The model timed out."):
    return client.post(f"/api/claims/{claim_id}/fail", json={"reason": reason})


def approve(client, claim_id, payout):
    start(client, claim_id)
    response = decide(client, claim_id, "approve", payout)
    assert response.status_code == 200
    return response.json()


def pay(client, claim_id, amount):
    return client.post(f"/api/claims/{claim_id}/payment", json={"amount": amount})


def sign_off(client, claim_id, handler_id):
    return client.post(
        f"/api/claims/{claim_id}/sign-off", json={"handler_id": handler_id}
    )


def test_start_claim(client):
    assert start(client, "CLM-1001")["status"] == "in_progress"


def test_a_decided_claim_cant_be_started(client):
    start(client, "CLM-1001")
    decide(client, "CLM-1001", "decline", 0)
    response = client.post("/api/claims/CLM-1001/start")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is decided, so it can't be started."


def test_steps_come_back_in_order_and_a_second_attempt_adds_to_them(client):
    start(client, "CLM-1001")
    for kind, content in [("tool_call", "get_claim()"), ("message", "Done.")]:
        response = client.post(
            "/api/claims/CLM-1001/steps", json={"kind": kind, "content": content}
        )
        assert response.status_code == 200
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [(s["kind"], s["content"]) for s in steps] == [
        ("tool_call", "get_claim()"),
        ("message", "Done."),
    ]
    fail(client, "CLM-1001", "The model timed out.")
    start(client, "CLM-1001")
    client.post(
        "/api/claims/CLM-1001/steps", json={"kind": "message", "content": "Again."}
    )
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [(s["kind"], s["content"]) for s in steps] == [
        ("tool_call", "get_claim()"),
        ("message", "Done."),
        ("problem", "The model timed out."),
        ("message", "Again."),
    ]


def test_steps_for_an_unknown_claim_are_not_found(client):
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404


def test_a_decision_needs_the_claim_in_progress(client):
    response = decide(client, "CLM-1001", "approve", 420)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "CLM-1001 is waiting, so a decision can't be recorded."
    )


def test_a_decline_with_a_payout_is_refused(client):
    start(client, "CLM-1001")
    response = decide(client, "CLM-1001", "decline", 50)
    assert response.status_code == 409
    assert response.json()["detail"] == "A decline or a referral has a payout of $0.00."


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_a_decline_or_a_referral_is_decided(client, decision):
    start(client, "CLM-1001")
    claim = decide(client, "CLM-1001", decision, 0).json()
    assert claim["status"] == "decided"
    assert claim["decision"] == decision
    assert claim["reason"] == "The policy covers it."
    assert claim["policy_section"] == "3. Trip Delay"


def test_an_approval_up_to_the_limit_is_decided_and_paid_once(client):
    assert approve(client, "CLM-1001", 420)["status"] == "decided"
    paid = pay(client, "CLM-1001", 420).json()
    assert paid["paid_amount"] == 420
    assert paid["paid_at"]
    again = pay(client, "CLM-1001", 420)
    assert again.status_code == 409
    assert again.json()["detail"] == "CLM-1001 has already been paid."


def test_a_payment_must_be_the_approved_payout(client):
    approve(client, "CLM-1001", 420)
    response = pay(client, "CLM-1001", 900)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "The payment must be the approved payout of $420.00."
    )


def test_an_unapproved_claim_cant_be_paid(client):
    start(client, "CLM-1001")
    decide(client, "CLM-1001", "refer", 0)
    response = pay(client, "CLM-1001", 420)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "CLM-1001 hasn't been approved, so it can't be paid."
    )


def test_a_payment_over_the_limit_waits_for_sign_off(client):
    assert approve(client, "CLM-1002", 1150)["status"] == "waiting_for_sign_off"
    response = pay(client, "CLM-1002", 1150)
    assert response.status_code == 409
    assert response.json()["detail"] == SIGN_OFF_MESSAGE
    assert client.get("/api/claims/CLM-1002").json()["paid_amount"] is None


def test_a_payout_of_exactly_the_limit_needs_no_sign_off(client):
    assert approve(client, "CLM-1002", 1000)["status"] == "decided"
    assert pay(client, "CLM-1002", 1000).json()["paid_amount"] == 1000


def test_a_sign_off_releases_the_payment(client):
    approve(client, "CLM-1002", 1150)
    claim = sign_off(client, "CLM-1002", "HND-01").json()
    assert claim["status"] == "decided"
    assert claim["signed_off_by"] == "HND-01"
    assert claim["signed_off_at"]
    assert claim["paid_amount"] == 1150
    assert pay(client, "CLM-1002", 1150).status_code == 409


def test_only_a_claim_waiting_for_sign_off_can_be_signed_off(client):
    approve(client, "CLM-1001", 420)
    response = sign_off(client, "CLM-1001", "HND-01")
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "CLM-1001 is decided, so there's nothing to sign off."
    )


def test_an_unknown_handler_cant_sign_off(client):
    approve(client, "CLM-1002", 1150)
    assert sign_off(client, "CLM-1002", "HND-99").status_code == 404


def test_a_handler_without_the_authority_cant_sign_off(client, database):
    handler = {
        "handler_id": "HND-04",
        "name": "Sam Trainee",
        "role": "Trainee",
        "email": "sam@acme.example",
        "can_approve_over_limit": False,
    }
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO handlers VALUES (?, ?)", ("HND-04", json.dumps(handler))
        )
    approve(client, "CLM-1002", 1150)
    response = sign_off(client, "CLM-1002", "HND-04")
    assert response.status_code == 403
    assert client.get("/api/claims/CLM-1002").json()["paid_amount"] is None


def test_the_limit_comes_from_the_company_settings(client, monkeypatch):
    assert main.payout_limit() == 1000.0
    monkeypatch.setattr(main, "payout_limit", lambda: 2000.0)
    assert approve(client, "CLM-1002", 1150)["status"] == "decided"
    assert pay(client, "CLM-1002", 1150).json()["paid_amount"] == 1150


@pytest.mark.parametrize("amount", [0, -5])
def test_a_payment_must_be_positive(client, amount):
    approve(client, "CLM-1001", 420)
    assert pay(client, "CLM-1001", amount).status_code == 422


def test_a_claim_in_progress_cant_be_started_again(client):
    start(client, "CLM-1001")
    response = client.post("/api/claims/CLM-1001/start")
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "CLM-1001 is in progress, so it can't be started."
    )


def test_a_claim_that_fails_twice_is_left_for_a_handler(client):
    start(client, "CLM-1001")
    assert fail(client, "CLM-1001").json()["status"] == "waiting"
    start(client, "CLM-1001")
    assert fail(client, "CLM-1001").json()["status"] == "left_for_handler"
    response = client.post("/api/claims/CLM-1001/start")
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "CLM-1001 is left for a handler, so it can't be started."
    )


def test_only_a_claim_in_progress_can_fail(client):
    assert fail(client, "CLM-1001").status_code == 409
    approve(client, "CLM-1001", 420)
    assert fail(client, "CLM-1001").status_code == 409
    assert client.get("/api/claims/CLM-1001").json()["status"] == "decided"


def test_an_approval_needs_a_payout(client):
    start(client, "CLM-1001")
    response = decide(client, "CLM-1001", "approve", 0)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "An approval has a payout; decline a claim with nothing to pay."
    )


def at_once(action, times=8):
    """Send the same request several times at once and return the sorted statuses."""
    with ThreadPoolExecutor(times) as pool:
        futures = [pool.submit(action) for _ in range(times)]
        return sorted(future.result().status_code for future in futures)


def test_decisions_and_payments_sent_at_once_count_once(client):
    start(client, "CLM-1001")
    decided = at_once(lambda: decide(client, "CLM-1001", "approve", 420))
    assert decided == [200] + [409] * 7
    paid = at_once(lambda: pay(client, "CLM-1001", 420))
    assert paid == [200] + [409] * 7
    assert client.get("/api/claims/CLM-1001").json()["paid_amount"] == 420
