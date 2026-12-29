"""The agent's runs of the queue: one at a time, each with a to-do list."""

import json
import sqlite3

from fastapi import APIRouter, HTTPException

from backend import db
from backend.models import NewRun, Run, RunEnd, TodoList

router = APIRouter(prefix="/api/runs")


def to_run(row: sqlite3.Row) -> Run:
    return Run.model_validate({**dict(row), "todos": json.loads(row["todos"])})


def running(row: sqlite3.Row | None, run_id: int) -> Run:
    """Return the run that was just changed, or refuse if there was none running."""
    if row is None:
        raise HTTPException(409, f"Run {run_id} isn't running.")
    return to_run(row)


@router.post("", operation_id="start_run")
def start_run(new_run: NewRun) -> Run:
    """Start a run, stopping any unfinished one and requeuing its claim in progress."""
    with db.write() as connection:
        connection.execute(
            "UPDATE runs SET status = 'stopped', finished_at = ? "
            "WHERE status = 'running'",
            (db.now(),),
        )
        connection.execute(
            "UPDATE claims SET status = 'waiting' WHERE status = 'in_progress'"
        )
        row = connection.execute(
            "INSERT INTO runs (cap, status, todos, started_at) "
            "VALUES (?, 'running', '[]', ?) RETURNING *",
            (new_run.cap, db.now()),
        ).fetchone()
        return to_run(row)


@router.get("/current", operation_id="get_current_run")
def get_current_run() -> Run | None:
    """Get the latest run with its to-do list, or null if there hasn't been one."""
    with db.connect() as connection:
        row = connection.execute(
            "SELECT * FROM runs ORDER BY run_id DESC LIMIT 1"
        ).fetchone()
    return to_run(row) if row else None


@router.put("/{run_id}/todos", operation_id="save_todos")
def save_todos(run_id: int, todo_list: TodoList) -> Run:
    """Replace a run's to-do list."""
    todos = json.dumps(todo_list.model_dump()["todos"])
    with db.write() as connection:
        row = connection.execute(
            "UPDATE runs SET todos = ? WHERE run_id = ? AND status = 'running' "
            "RETURNING *",
            (todos, run_id),
        ).fetchone()
        return running(row, run_id)


@router.post("/{run_id}/finish", operation_id="finish_run")
def finish_run(run_id: int, end: RunEnd) -> Run:
    """Finish a run with its summary."""
    with db.write() as connection:
        row = connection.execute(
            "UPDATE runs SET status = ?, summary = ?, finished_at = ? "
            "WHERE run_id = ? AND status = 'running' RETURNING *",
            (end.status, end.summary, db.now(), run_id),
        ).fetchone()
        return running(row, run_id)
