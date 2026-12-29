"""Work the claims queue: uv run -m agent, or uv run -m agent CLM-1001 for one claim."""

import argparse
import uuid

from agent import main


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    with main.backend() as client:
        claims = client.get("/api/claims").raise_for_status().json()
    return [claim["claim_id"] for claim in claims if claim["status"] == "waiting"]


def work(claim_id: str) -> str:
    """Work one claim and return a line that says where it ended up."""
    main.run(claim_id, uuid.uuid4().hex)
    with main.backend() as client:
        claim = client.get(f"/api/claims/{claim_id}").raise_for_status().json()
    payout = "-" if claim["payout"] is None else f"${claim['payout']:,.2f}"
    decision = claim["decision"] or "no decision"
    status = claim["status"].replace("_", " ")
    return f"{claim_id}  {decision}  {payout}  {status}"


def cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="uv run -m agent",
        description="Work the waiting claims in the queue with the Claims Agent.",
    )
    parser.add_argument("claim_id", nargs="?", help="work only this claim")
    args = parser.parse_args(argv)
    for claim_id in [args.claim_id] if args.claim_id else waiting_claims():
        print(work(claim_id), flush=True)


if __name__ == "__main__":
    cli()
