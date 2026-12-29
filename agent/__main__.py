"""Work the claims queue: uv run -m agent, or uv run -m agent CLM-1001 for one claim."""

import argparse
import sys
import uuid

from agent import claim, runs
from agent.api import fetch


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    claims = fetch("GET", "/api/claims")
    return [c["claim_id"] for c in claims if c["status"] == "waiting"]


def cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="uv run -m agent",
        description="Work the waiting claims in the queue with the Claims Agent.",
    )
    parser.add_argument("claim_id", nargs="?", help="work only this claim")
    args = parser.parse_args(argv)
    if args.claim_id:
        if not runs.work_one(args.claim_id):
            sys.exit(1)
        return
    for claim_id in waiting_claims():
        print(claim.work(claim_id, uuid.uuid4().hex).line, flush=True)


if __name__ == "__main__":
    cli()
