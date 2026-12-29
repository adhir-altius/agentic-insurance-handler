"""A run's record in the backend: its to-do list, its status and its summary."""

import uuid
from typing import Literal

from langchain_core.language_models import BaseChatModel

from agent import claim
from agent.api import fetch


def start(cap: int | None) -> int:
    """Start a run and return its id."""
    return fetch("POST", "/api/runs", {"cap": cap})["run_id"]


def finish(run_id: int, status: Literal["finished", "failed"], summary: str) -> None:
    body = {"status": status, "summary": summary}
    fetch("POST", f"/api/runs/{run_id}/finish", body)


def save_todo(run_id: int, claim_id: str, status: str) -> None:
    todos = [{"content": f"Work {claim_id}", "status": status}]
    fetch("PUT", f"/api/runs/{run_id}/todos", {"todos": todos})


def work_one(claim_id: str, llm: BaseChatModel | None = None) -> bool:
    """Run on one named claim, trying again if it fails, and return if it was worked."""
    run_id = start(1)
    save_todo(run_id, claim_id, "in_progress")
    worked = claim.Worked("waiting", "")
    while worked.status == "waiting":
        worked = claim.work(claim_id, uuid.uuid4().hex, llm)
        print(worked.line, flush=True)
    if worked.status is None:
        save_todo(run_id, claim_id, "to_do")
        finish(run_id, "failed", worked.line)
        return False
    left = worked.status == "left_for_handler"
    save_todo(run_id, claim_id, "left_for_handler" if left else "done")
    finish(run_id, "finished", worked.line)
    return True
