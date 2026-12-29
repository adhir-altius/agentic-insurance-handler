"""The claims database, in SQLite."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"
DEFAULT_PATH = Path(__file__).resolve().parent / "claims.db"

SCHEMA = """
DROP TABLE IF EXISTS runs;
DROP TABLE IF EXISTS steps;
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS policies;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS handlers;

CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    record TEXT NOT NULL,
    status TEXT NOT NULL,
    failures INTEGER NOT NULL DEFAULT 0,
    decision TEXT,
    payout REAL,
    reason TEXT,
    policy_section TEXT,
    paid_amount REAL,
    paid_at TEXT,
    signed_off_by TEXT,
    signed_off_at TEXT
);
CREATE TABLE policies (policy_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE customers (customer_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE handlers (handler_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL REFERENCES claims (claim_id),
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    cap INTEGER,
    status TEXT NOT NULL,
    todos TEXT NOT NULL,
    summary TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
"""


def path() -> Path:
    """Return the database file: CLAIMS_DB if set, else backend/claims.db."""
    return Path(os.getenv("CLAIMS_DB") or DEFAULT_PATH)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open the database for one unit of work, committed when it succeeds."""
    connection = sqlite3.connect(path())
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


@contextmanager
def write() -> Iterator[sqlite3.Connection]:
    """Open the database holding the write lock, so a check and its change are one."""
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        yield connection


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def add_step(
    connection: sqlite3.Connection, claim_id: str, kind: str, content: str
) -> sqlite3.Row:
    """Add a step to a claim and return its row."""
    return connection.execute(
        "INSERT INTO steps (claim_id, kind, content, created_at) "
        "VALUES (?, ?, ?, ?) RETURNING *",
        (claim_id, kind, content, now()),
    ).fetchone()


def unpack(row: sqlite3.Row) -> dict[str, Any]:
    """Merge a row's stored JSON record with its other columns."""
    data = dict(row)
    return {**json.loads(data.pop("record")), **data}
