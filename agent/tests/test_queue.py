import time

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from agent import claim, queue
from agent.tests.stub import calls, decided, failing, stub, todos, work

SUMMARY = AIMessage("Two claims approved.")


@pytest.fixture
def helpers(monkeypatch):
    """Script the helpers' replies, one claim after another."""

    def use_replies(*replies):
        llm = stub(*replies)
        monkeypatch.setattr(claim, "model", lambda: llm)

    return use_replies


def statuses(backend):
    return {c["claim_id"]: c["status"] for c in backend.get("/api/claims").json()}


def waiting(backend):
    return [c for c, status in statuses(backend).items() if status == "waiting"]


def current_run(backend):
    return backend.get("/api/runs/current").json()


def test_a_capped_run_plans_works_and_sums_up(backend, helpers, capsys):
    helpers(*decided("CLM-1003"), *decided("CLM-1001"))
    agent = stub(
        calls(("list_waiting_claims", {})),
        todos(CLM_1003="in_progress", CLM_1001="to_do"),
        work("CLM-1003"),
        work("CLM-1001"),
        todos(CLM_1003="done", CLM_1001="done"),
        SUMMARY,
    )
    assert queue.work_queue(2, agent)
    assert len(waiting(backend)) == 23
    run = current_run(backend)
    assert run["status"] == "finished"
    assert run["cap"] == 2
    assert run["summary"] == "Two claims approved."
    assert [t["status"] for t in run["todos"]] == ["done", "done"]
    assert capsys.readouterr().out.splitlines() == [
        "CLM-1003  approve  $420.00  decided",
        "CLM-1001  approve  $420.00  decided",
        "",
        "Two claims approved.",
    ]


def test_a_claim_over_the_cap_is_refused(backend, helpers):
    helpers(*decided("CLM-1001"))
    agent = stub(work("CLM-1001"), work("CLM-1002"), SUMMARY)
    assert queue.work_queue(1, agent)
    assert agent.seen[-1][-1].text == (
        "Refused: this run has reached its cap of 1 claims."
    )
    assert statuses(backend)["CLM-1002"] == "waiting"


def test_two_claims_handed_over_at_once_are_worked_in_turn(monkeypatch):
    events = []

    def slow_work(claim_id, thread_id):
        events.append("start")
        time.sleep(0.05)
        events.append("end")
        return claim.Worked("decided", claim_id)

    monkeypatch.setattr(claim, "work", slow_work)
    both = calls(
        ("work_claim", {"claim_id": "CLM-1001"}),
        ("work_claim", {"claim_id": "CLM-1002"}),
    )
    queue.work_queue(2, stub(both, SUMMARY))
    assert events == ["start", "end", "start", "end"]


def test_a_failed_claim_is_tried_again_and_doesnt_stop_the_run(backend, helpers):
    helpers(
        *decided("CLM-1001"),
        *failing(),
        *decided("CLM-1003"),
        *decided("CLM-1002"),
    )
    agent = stub(
        *[work(f"CLM-{n}") for n in (1001, 1002, 1003)],
        calls(("list_waiting_claims", {})),
        work("CLM-1002"),
        SUMMARY,
    )
    assert queue.work_queue(3, agent)
    listed = agent.seen[-2][-1].text
    assert listed.startswith("23 claims are waiting. This run may start 0 more.")
    assert "(failed once, to try again)" in listed
    now = statuses(backend)
    assert {now[f"CLM-{n}"] for n in (1001, 1002, 1003)} == {"decided"}
    assert len(waiting(backend)) == 22


def test_a_claim_that_fails_twice_is_left_and_the_run_finishes(backend, helpers):
    helpers(*failing(), *failing(), *decided("CLM-1002"))
    agent = stub(work("CLM-1001"), work("CLM-1001"), work("CLM-1002"), SUMMARY)
    assert queue.work_queue(2, agent)
    now = statuses(backend)
    assert now["CLM-1001"] == "left_for_handler"
    assert now["CLM-1002"] == "decided"
    assert current_run(backend)["status"] == "finished"


def test_an_agent_that_misses_a_claim_is_sent_back(backend, helpers):
    helpers(*decided("CLM-1001"), *failing(), *decided("CLM-1002"))
    agent = stub(
        work("CLM-1001"),
        work("CLM-1002"),
        AIMessage("All done."),
        work("CLM-1002"),
        SUMMARY,
    )
    assert queue.work_queue(2, agent)
    reminder = agent.seen[3][-1].text
    assert "These claims are waiting for you to work: CLM-1002." in reminder
    assert statuses(backend)["CLM-1002"] == "decided"
    assert current_run(backend)["summary"] == "Two claims approved."


def test_an_agent_that_leaves_a_to_do_open_is_sent_back(backend, helpers):
    helpers(*decided("CLM-1001"))
    agent = stub(
        todos(CLM_1001="in_progress"),
        work("CLM-1001"),
        AIMessage("All done."),
        todos(CLM_1001="done"),
        SUMMARY,
    )
    assert queue.work_queue(1, agent)
    assert "open on your to-do list: Work CLM-1001." in agent.seen[3][-1].text
    assert current_run(backend)["todos"][0]["status"] == "done"


def test_an_agent_that_ignores_its_reminders_fails_the_run(backend):
    agent = stub(*[AIMessage("I'd rather not.") for _ in range(4)])
    assert not queue.work_queue(2, agent)
    run = current_run(backend)
    assert run["status"] == "failed"
    assert run["summary"] == (
        "I'd rather not.\n\nThe run ended without working CLM-1001, CLM-1002."
    )


def test_a_run_whose_model_keeps_failing_stops(backend, helpers):
    helpers(*decided("CLM-1001"))
    assert not queue.work_queue(None, stub(work("CLM-1001"), *failing()))
    run = current_run(backend)
    assert run["status"] == "failed"
    assert "TimeoutError: The model timed out." in run["summary"]
    assert "in_progress" not in statuses(backend).values()
    assert len(waiting(backend)) == 24


def test_the_agents_conversation_holds_a_line_for_each_claim(helpers):
    read = calls(
        ("get_claim", {"claim_id": "CLM-1001"}),
        ("read_section", {"document": "claims_manual", "number": 9}),
    )
    helpers(read, *decided("CLM-1001"), read, *decided("CLM-1002"))
    agent = stub(work("CLM-1001"), work("CLM-1002"), SUMMARY)
    queue.work_queue(2, agent)
    results = [m.text for m in agent.seen[-1] if isinstance(m, ToolMessage)]
    assert results == [
        "CLM-1001  approve  $420.00  decided",
        "CLM-1002  approve  $420.00  decided",
    ]
