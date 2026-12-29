"""Work the claims queue with the Claims Agent.

uv run -m agent            works every waiting claim
uv run -m agent --cap 5    works at most five claims
uv run -m agent CLM-1001   works one claim
"""

import argparse
import sys

from agent import queue, runs


def cap(text: str) -> int:
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("the cap must be at least 1")
    return number


def cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="uv run -m agent",
        description="Work the waiting claims in the queue with the Claims Agent.",
    )
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("claim_id", nargs="?", help="work only this claim")
    choice.add_argument("--cap", type=cap, help="work at most this many claims")
    args = parser.parse_args(argv)
    if args.claim_id:
        finished = runs.work_one(args.claim_id)
    else:
        finished = queue.work_queue(args.cap)
    if not finished:
        sys.exit(1)


if __name__ == "__main__":
    cli()
