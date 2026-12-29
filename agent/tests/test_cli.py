import pytest

from agent import __main__ as cli
from agent import main


@pytest.fixture
def worked(backend, monkeypatch):
    """Replace the agent with one that approves each claim for $420.00."""
    claim_ids = []

    def fake_run(claim_id, thread_id):
        claim_ids.append(claim_id)
        backend.post(f"/api/claims/{claim_id}/start")
        backend.post(
            f"/api/claims/{claim_id}/decision",
            json={
                "decision": "approve",
                "payout": 420,
                "reason": "Covered.",
                "policy_section": "3. Trip Delay",
            },
        )

    monkeypatch.setattr(main, "run", fake_run)
    return claim_ids


def test_with_no_argument_it_works_the_waiting_claims_in_order(worked, capsys):
    cli.cli(["CLM-1003"])
    cli.cli([])
    assert worked == ["CLM-1003"] + [f"CLM-{n}" for n in range(1001, 1026) if n != 1003]
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 25
    assert lines[0] == "CLM-1003  approve  $420.00  decided"


def test_with_a_claim_id_it_works_that_claim(worked, capsys):
    cli.cli(["CLM-1007"])
    assert worked == ["CLM-1007"]
    assert capsys.readouterr().out == "CLM-1007  approve  $420.00  decided\n"


def test_a_claim_left_without_a_decision_says_so(backend, monkeypatch, capsys):
    monkeypatch.setattr(
        main, "run", lambda claim_id, _: backend.post(f"/api/claims/{claim_id}/start")
    )
    cli.cli(["CLM-1001"])
    assert capsys.readouterr().out == "CLM-1001  no decision  -  in progress\n"
