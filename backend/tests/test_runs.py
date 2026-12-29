import pytest

TODOS = [
    {"content": "Work CLM-1001", "status": "done"},
    {"content": "Work CLM-1002", "status": "left_for_handler"},
    {"content": "Work CLM-1003", "status": "in_progress"},
    {"content": "Check for missed claims", "status": "to_do"},
]


def start_run(client, cap=None):
    response = client.post("/api/runs", json={"cap": cap})
    assert response.status_code == 200
    return response.json()


def current(client):
    return client.get("/api/runs/current").json()


def test_there_is_no_run_at_first(client):
    assert current(client) is None


def test_start_run(client):
    run = start_run(client, 5)
    assert run["cap"] == 5
    assert run["status"] == "running"
    assert run["todos"] == []
    assert current(client) == run


def test_a_cap_is_at_least_one(client):
    assert client.post("/api/runs", json={"cap": 0}).status_code == 422


def test_saving_the_to_do_list_replaces_it(client):
    url = f"/api/runs/{start_run(client)['run_id']}/todos"
    assert client.put(url, json={"todos": TODOS}).json()["todos"] == TODOS
    client.put(url, json={"todos": TODOS[:1]})
    assert current(client)["todos"] == TODOS[:1]


@pytest.mark.parametrize("status", ["finished", "failed"])
def test_finish_run(client, status):
    url = f"/api/runs/{start_run(client)['run_id']}"
    end = {"status": status, "summary": "Worked five claims."}
    assert client.post(f"{url}/finish", json=end).status_code == 200
    run = current(client)
    assert run["status"] == status
    assert run["summary"] == "Worked five claims."
    assert run["finished_at"]
    assert client.post(f"{url}/finish", json=end).status_code == 409
    assert client.put(f"{url}/todos", json={"todos": []}).status_code == 409


def test_a_new_run_stops_the_last_and_requeues_its_claim(client):
    first = start_run(client)
    client.post("/api/claims/CLM-1001/start")
    second = start_run(client)
    assert client.get("/api/claims/CLM-1001").json()["status"] == "waiting"
    assert current(client) == second
    late = client.put(f"/api/runs/{first['run_id']}/todos", json={"todos": []})
    assert late.status_code == 409
    assert late.json()["detail"] == f"Run {first['run_id']} isn't running."
    # The interruption wasn't a failure, so the claim still has two attempts.
    client.post("/api/claims/CLM-1001/start")
    failed = client.post("/api/claims/CLM-1001/fail", json={"reason": "Timed out."})
    assert failed.json()["status"] == "waiting"
