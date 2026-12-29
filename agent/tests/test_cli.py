import pytest

from agent import __main__ as cli
from agent import claim, queue
from agent.tests.stub import decided, failing, stub


@pytest.fixture
def use(monkeypatch):
    """Give the agent scripted replies in place of the real model."""

    def use_replies(*replies):
        llm = stub(*replies)
        monkeypatch.setattr(claim, "model", lambda: llm)

    return use_replies


def current_run(backend):
    return backend.get("/api/runs/current").json()


def test_a_named_claim(backend, use, capsys):
    use(*decided("CLM-1007"))
    cli.cli(["CLM-1007"])
    line = "CLM-1007  approve  $420.00  decided"
    assert capsys.readouterr().out == f"{line}\n"
    run = current_run(backend)
    assert run["status"] == "finished"
    assert run["summary"] == line
    assert run["todos"] == [{"content": "Work CLM-1007", "status": "done"}]


def test_a_named_claim_that_fails_is_tried_again(backend, use, capsys):
    use(*failing(), *decided("CLM-1007"))
    cli.cli(["CLM-1007"])
    first, second = capsys.readouterr().out.splitlines()
    assert first.startswith("CLM-1007  failed, back in the queue")
    assert second == "CLM-1007  approve  $420.00  decided"


def test_a_named_claim_that_fails_twice_is_left_for_a_handler(backend, use, capsys):
    use(*failing(8))
    cli.cli(["CLM-1007"])
    assert "left for a handler" in capsys.readouterr().out.splitlines()[-1]
    claim_now = backend.get("/api/claims/CLM-1007").json()
    assert claim_now["status"] == "left_for_handler"
    assert current_run(backend)["todos"][0]["status"] == "left_for_handler"


def test_a_named_claim_that_isnt_waiting_is_an_error(backend, use, capsys):
    use(*decided("CLM-1007"))
    cli.cli(["CLM-1007"])
    with pytest.raises(SystemExit):
        cli.cli(["CLM-1007"])
    assert "Refused: CLM-1007 is decided" in capsys.readouterr().out
    assert current_run(backend)["status"] == "failed"


@pytest.mark.parametrize(("argv", "cap"), [([], None), (["--cap", "5"], 5)])
def test_the_queue_with_and_without_a_cap(monkeypatch, argv, cap):
    caps = []
    monkeypatch.setattr(queue, "work_queue", lambda cap: caps.append(cap) or True)
    cli.cli(argv)
    assert caps == [cap]


def test_a_run_that_fails_exits_with_an_error(monkeypatch):
    monkeypatch.setattr(queue, "work_queue", lambda _: False)
    with pytest.raises(SystemExit) as stopped:
        cli.cli([])
    assert stopped.value.code == 1


@pytest.mark.parametrize("argv", [["--cap", "0"], ["--cap", "5", "CLM-1001"]])
def test_arguments_that_make_no_sense_are_refused(argv, capsys):
    with pytest.raises(SystemExit):
        cli.cli(argv)
    assert capsys.readouterr().err
