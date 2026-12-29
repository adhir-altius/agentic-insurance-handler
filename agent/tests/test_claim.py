import httpx
from langchain_core.messages import AIMessage

from agent import api, claim
from agent.tests.stub import approve, calls, decided, failing, pay, stub
from backend import main as backend_main

READ_EVERYTHING = calls(
    ("get_claim", {"claim_id": "CLM-1001"}),
    ("get_policy", {"policy_id": "POL-2001"}),
    ("get_customer_history", {"customer_id": "CUS-3001"}),
    ("read_section", {"document": "policy_wording", "number": 3}),
    ("read_section", {"document": "claims_manual", "number": 9}),
)


def work(claim_id, *replies):
    return claim.work(claim_id, "thread-1", stub(*replies))


def get(backend, claim_id):
    return backend.get(f"/api/claims/{claim_id}").json()


def steps(backend, claim_id, kind):
    found = backend.get(f"/api/claims/{claim_id}/steps").json()
    return [s["content"] for s in found if s["kind"] == kind]


def test_a_helper_decides_and_pays_a_claim(backend):
    worked = work("CLM-1001", READ_EVERYTHING, *decided("CLM-1001"))
    assert worked == ("decided", "CLM-1001  approve  $420.00  decided")
    assert get(backend, "CLM-1001")["paid_amount"] == 420
    tool_calls = steps(backend, "CLM-1001", "tool_call")
    assert tool_calls[0] == 'get_claim(claim_id="CLM-1001")'
    assert tool_calls[3] == 'read_section(document="policy_wording", number=3)'
    assert len(tool_calls) == 7
    results = steps(backend, "CLM-1001", "tool_result")
    assert any('"name":"Maya Patel"' in r for r in results)
    assert any(r.startswith("Policy wording, section 3. Trip Delay\n") for r in results)
    assert any(r.startswith("Claims manual, section 9. Repeat") for r in results)
    assert results[-1] == (
        "Done. CLM-1001 is decided, with a payout of 420.0 and 420.0 paid."
    )
    assert steps(backend, "CLM-1001", "message") == ["Approved."]
    assert steps(backend, "CLM-1001", "problem") == []


def test_a_helper_cant_pay_over_the_limit_without_a_sign_off(backend):
    worked = work("CLM-1002", *decided("CLM-1002", 1150))
    assert worked.status == "waiting_for_sign_off"
    assert get(backend, "CLM-1002")["paid_amount"] is None
    assert steps(backend, "CLM-1002", "tool_result")[-1] == (
        "Refused: A payout over $1,000.00 needs a handler's sign-off before it is paid."
    )


def test_the_instructions_come_from_the_backend(monkeypatch, tmp_path):
    for name in ("queue", "claim"):
        (tmp_path / f"{name}.md").write_text(f"Do the {name}.", encoding="utf-8")
    monkeypatch.setattr(backend_main, "INSTRUCTIONS", tmp_path)
    given = {}
    real = claim.create_agent

    def spy(llm, **kwargs):
        given.update(kwargs)
        return real(llm, **kwargs)

    monkeypatch.setattr(claim, "create_agent", spy)
    work("CLM-1001", *decided("CLM-1001"))
    assert given["system_prompt"] == "Do the claim."


def test_a_message_with_text_and_tool_calls_makes_several_steps():
    message = AIMessage(
        content="Let me look.",
        tool_calls=[{"name": "get_claim", "args": {"claim_id": "CLM-1"}, "id": "1"}],
    )
    assert claim.steps(message) == [
        ("message", "Let me look."),
        ("tool_call", 'get_claim(claim_id="CLM-1")'),
    ]


def test_a_claim_that_isnt_waiting_is_refused(backend):
    work("CLM-1001", *decided("CLM-1001"))
    assert work("CLM-1001") == (
        None,
        "Refused: CLM-1001 is decided, so it can't be started.",
    )


def test_a_model_error_is_retried(backend):
    assert work("CLM-1001", *failing(1), *decided("CLM-1001")).status == "decided"
    assert steps(backend, "CLM-1001", "problem") == []


def test_a_connection_error_in_a_tool_is_retried(backend, monkeypatch):
    real = api.backend
    failures = []

    class Flaky:
        def __enter__(self):
            self.client = real().__enter__()
            return self

        def __exit__(self, *args):
            self.client.__exit__(*args)

        def request(self, method, path, json=None):
            if path.endswith("/decision") and not failures:
                failures.append(path)
                raise httpx.ConnectError("The connection dropped.")
            return self.client.request(method, path, json=json)

    monkeypatch.setattr(api, "backend", Flaky)
    assert work("CLM-1001", *decided("CLM-1001")).status == "decided"
    assert failures == ["/api/claims/CLM-1001/decision"]
    assert steps(backend, "CLM-1001", "problem") == []


def test_a_model_that_keeps_failing_puts_the_claim_back(backend):
    worked = work("CLM-1001", *failing())
    problem = "TimeoutError: The model timed out."
    assert worked == ("waiting", f"CLM-1001  failed, back in the queue  {problem}")
    assert get(backend, "CLM-1001")["status"] == "waiting"
    assert steps(backend, "CLM-1001", "problem") == [problem]


def test_stopping_without_a_decision_is_a_failure(backend):
    assert work("CLM-1001", AIMessage("I give up.")).status == "waiting"
    assert steps(backend, "CLM-1001", "problem") == [claim.NO_DECISION]


def test_a_helper_that_never_stops_is_a_failure(backend):
    look = calls(("get_claim", {"claim_id": "CLM-1001"}))
    assert work("CLM-1001", *[look] * 41).status == "waiting"
    assert len(steps(backend, "CLM-1001", "tool_call")) == claim.MODEL_CALLS
    assert "limit" in steps(backend, "CLM-1001", "problem")[0]


def test_a_failure_after_the_decision_still_pays_once(backend):
    worked = work("CLM-1001", approve("CLM-1001", 420), *failing())
    assert worked.status == "decided"
    assert get(backend, "CLM-1001")["paid_amount"] == 420
    again = backend.post("/api/claims/CLM-1001/payment", json={"amount": 420})
    assert again.status_code == 409


def test_a_failure_after_paying_changes_nothing(backend):
    replies = [approve("CLM-1001", 420), pay("CLM-1001", 420), *failing()]
    assert work("CLM-1001", *replies).status == "decided"
    assert steps(backend, "CLM-1001", "problem") == []


def test_a_failure_after_a_decision_over_the_limit_still_waits(backend):
    worked = work("CLM-1002", approve("CLM-1002", 1150), *failing())
    assert worked.status == "waiting_for_sign_off"
    assert get(backend, "CLM-1002")["paid_amount"] is None
