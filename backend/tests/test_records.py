import json

import pytest
from fastapi.testclient import TestClient

from backend import db, seed
from backend.main import app


def test_seed_reports_what_it_loaded():
    assert seed.seed() == (
        "Seeded 25 claims, 50 policies, 49 customers and 3 handlers."
    )


def test_seed_reads_only_the_records_and_never_the_evals(monkeypatch):
    read = []
    original = seed.load

    def spy(name):
        read.append(name)
        return original(name)

    monkeypatch.setattr(seed, "load", spy)
    seed.seed()
    assert sorted(read) == [
        "claims.json",
        "customers.json",
        "handlers.json",
        "policies.json",
    ]


def test_the_queue_is_exactly_the_claims_in_the_data(client):
    queue = [claim["claim_id"] for claim in client.get("/api/claims").json()]
    data = json.loads((db.DATA / "claims.json").read_text(encoding="utf-8"))
    assert queue == [claim["claim_id"] for claim in data]


def test_list_claims(client):
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert [c["claim_id"] for c in claims] == [f"CLM-{n}" for n in range(1001, 1026)]
    assert {c["status"] for c in claims} == {"waiting"}
    assert claims[0] == {
        "claim_id": "CLM-1001",
        "summary": "Flight home canceled by the airline, rebooked the next morning",
        "claim_type": "trip_delay",
        "amount_claimed": 420.0,
        "submitted_on": "2026-06-24",
        "status": "waiting",
        "decision": None,
        "payout": None,
    }


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["amount_claimed"] == 420.0
    assert claim["status"] == "waiting"
    assert claim["decision"] is None
    assert claim["paid_amount"] is None


def test_get_policy(client):
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"] == "premium"
    assert policy["add_ons"] == []
    assert policy["trip"]["destination"] == "Rome, Italy"
    assert policy["trip"]["departs_on"] == "2026-06-10"
    assert policy["trip"]["returns_on"] == "2026-06-18"


def test_customer_history_leaves_out_contact_details(client):
    history = client.get("/api/customers/CUS-3001/history").json()
    assert history["name"] == "Maya Patel"
    assert [c["claim_id"] for c in history["previous_claims"]] == ["CLM-0412"]
    assert set(history) == {"customer_id", "name", "previous_claims"}


def test_list_handlers(client):
    handlers = client.get("/api/handlers").json()
    assert [h["name"] for h in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]


def test_policy_wording(client):
    text = (db.DATA / "policy_wording.md").read_text(encoding="utf-8")
    assert client.get("/api/policy-wording").json() == {"text": text}


def test_instructions(client):
    text = client.get("/api/instructions").json()["text"]
    assert text.startswith("You are the Claims Agent.")


@pytest.mark.parametrize(
    "path",
    [
        "/api/claims/CLM-9999",
        "/api/policies/POL-9999",
        "/api/customers/CUS-9999/history",
    ],
)
def test_unknown_ids_are_not_found(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json() == {"detail": f"There is no {path.split('/')[3]}."}


def test_every_operation_follows_the_api_rules(client):
    schema = client.get("/openapi.json").json()
    models = schema["components"]["schemas"]
    operations = [op for methods in schema["paths"].values() for op in methods.values()]
    for operation in operations:
        assert operation["operationId"]
        assert operation["description"]
        assert "\n" not in operation["description"]
        assert all(p["required"] for p in operation.get("parameters", []))
        if "requestBody" in operation:
            body = operation["requestBody"]
            model = models[
                body["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
            ]
            assert body["required"]
            assert set(model["required"]) == set(model["properties"])


def test_startup_seeds_a_missing_database(database):
    database.unlink()
    with TestClient(app) as client:
        claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert database.exists()
