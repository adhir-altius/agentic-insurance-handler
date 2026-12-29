"""Reset the database to Acme's records in data/: uv run -m backend.seed"""

import json
from typing import Any

from backend import db

SOURCES = {
    "claims": "claims.json",
    "policies": "policies.json",
    "customers": "customers.json",
    "handlers": "handlers.json",
}


def load(name: str) -> list[dict[str, Any]]:
    """Read one of the JSON files in data/."""
    return json.loads((db.DATA / name).read_text(encoding="utf-8"))


def seed() -> str:
    """Recreate the tables, load the records with every claim waiting, and report."""
    records = {table: load(name) for table, name in SOURCES.items()}
    with db.connect() as connection:
        connection.executescript(db.SCHEMA)
        connection.executemany(
            "INSERT INTO claims (claim_id, record, status) VALUES (?, ?, 'waiting')",
            [(claim["claim_id"], json.dumps(claim)) for claim in records["claims"]],
        )
        connection.executemany(
            "INSERT INTO policies VALUES (?, ?)",
            [(p["policy_id"], json.dumps(p)) for p in records["policies"]],
        )
        connection.executemany(
            "INSERT INTO customers VALUES (?, ?)",
            [(c["customer_id"], json.dumps(c)) for c in records["customers"]],
        )
        connection.executemany(
            "INSERT INTO handlers VALUES (?, ?)",
            [(h["handler_id"], json.dumps(h)) for h in records["handlers"]],
        )
    counts = {table: len(rows) for table, rows in records.items()}
    return (
        f"Seeded {counts['claims']} claims, {counts['policies']} policies, "
        f"{counts['customers']} customers and {counts['handlers']} handlers."
    )


if __name__ == "__main__":
    print(seed())
