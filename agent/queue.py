"""The agent that runs the queue, handing each claim to a helper of its own."""

import uuid
from threading import Lock
from typing import Any, Literal, TypedDict

from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    hook_config,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool, tool

from agent import claim, runs
from agent.api import call, fetch
from agent.model import model, retry_model, retry_tools

REMINDERS = 3


class Todo(TypedDict):
    content: str
    status: Literal["to_do", "in_progress", "done", "left_for_handler"]


class QueueRun:
    """One run of the queue: its cap, the claims it has started and its to-do list."""

    def __init__(self, run_id: int, cap: int | None) -> None:
        self.run_id = run_id
        self.cap = cap
        self.started: set[str] = set()
        self.todos: list[Todo] = []
        self.reminders = 0
        self.lock = Lock()

    def room(self, waiting: int) -> int:
        """Return how many more claims this run may start, given how many wait."""
        return waiting if self.cap is None else self.cap - len(self.started)

    def left(self) -> list[dict[str, Any]]:
        """Return the waiting claims this run should still work, within its cap."""
        claims = fetch("GET", "/api/claims")
        waiting = [c for c in claims if c["status"] == "waiting"]
        again = [c for c in waiting if c["claim_id"] in self.started]
        new = [c for c in waiting if c["claim_id"] not in self.started]
        return again + new[: self.room(len(new))]

    def work(self, claim_id: str) -> str:
        """Work a claim, one at a time and within the cap, and return its line."""
        with self.lock:
            if claim_id not in self.started and self.room(1) < 1:
                return f"Refused: this run has reached its cap of {self.cap} claims."
            worked = claim.work(claim_id, uuid.uuid4().hex)
            if worked.status is not None:
                self.started.add(claim_id)
                self.reminders = 0
                print(worked.line, flush=True)
            return worked.line


def queue_tools(run: QueueRun) -> list[BaseTool]:
    """Return the tools for running the queue, tied to one run."""

    @tool
    def list_waiting_claims() -> str:
        """List the waiting claims, and how many more this run may start."""
        claims = fetch("GET", "/api/claims")
        waiting = [c for c in claims if c["status"] == "waiting"]
        new = [c for c in waiting if c["claim_id"] not in run.started]
        lines = [
            f"{len(waiting)} claims are waiting. This run may start "
            f"{min(len(new), run.room(len(new)))} more."
        ]
        for c in waiting:
            note = "" if c in new else "  (failed once, to try again)"
            lines.append(
                f"{c['claim_id']}  submitted {c['submitted_on']}  "
                f"${c['amount_claimed']:,.2f}  {c['summary']}{note}"
            )
        return "\n".join(lines)

    @tool
    def write_todos(todos: list[Todo]) -> str:
        """Save the whole to-do list, which the claims team watches."""
        reply = call("PUT", f"/api/runs/{run.run_id}/todos", {"todos": todos})
        if reply.startswith("Refused"):
            return reply
        run.todos = todos
        return "Saved."

    @tool
    def work_claim(claim_id: str) -> str:
        """Hand one waiting claim to a helper, and get back a line on how it ended."""
        return run.work(claim_id)

    return [list_waiting_claims, write_todos, work_claim]


class CheckForMissedClaims(AgentMiddleware[AgentState[Any], None, Any]):
    """Send the agent back to work if it stops with claims or to-dos left."""

    def __init__(self, run: QueueRun) -> None:
        super().__init__()
        self.run = run

    @hook_config(can_jump_to=["model"])
    def after_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        missed = ", ".join(c["claim_id"] for c in self.run.left())
        still_open = ", ".join(
            todo["content"]
            for todo in self.run.todos
            if todo["status"] in ("to_do", "in_progress")
        )
        if not (missed or still_open) or self.run.reminders == REMINDERS:
            return None
        self.run.reminders += 1
        reminder = "You haven't finished."
        if missed:
            reminder += f" These claims are waiting for you to work: {missed}."
        if still_open:
            reminder += f" These items are open on your to-do list: {still_open}."
        reminder += " Deal with them, then finish with your summary for the handlers."
        return {"messages": [HumanMessage(reminder)], "jump_to": "model"}


def run_agent(run: QueueRun, llm: BaseChatModel) -> str:
    """Run the queue agent until it has no work left, and return its summary."""
    tools = queue_tools(run)
    # Far more calls than a run needs, so only an agent going in circles meets it.
    model_calls = 20 + 10 * len(run.left())
    middleware: list[AgentMiddleware[Any, Any, Any]] = [
        CheckForMissedClaims(run),
        ModelCallLimitMiddleware(run_limit=model_calls, exit_behavior="error"),
        retry_model(),
        retry_tools(tools[:2]),  # work_claim deals with its own failures
    ]
    agent = create_agent(
        llm,
        tools=tools,
        system_prompt=fetch("GET", "/api/instructions")["queue"],
        middleware=middleware,
    )
    limit = "every waiting claim" if run.cap is None else f"up to {run.cap} claims"
    task = {"role": "user", "content": f"Please work the queue: {limit}."}
    return str(agent.invoke({"messages": [task]})["messages"][-1].text)


def work_queue(cap: int | None, llm: BaseChatModel | None = None) -> bool:
    """Work the queue in one run, and return whether it finished."""
    run = QueueRun(runs.start(cap), cap)
    try:
        summary = run_agent(run, llm or model())
        missed = ", ".join(c["claim_id"] for c in run.left())
        if missed:
            summary = f"{summary}\n\nThe run ended without working {missed}.".strip()
    except Exception as error:
        missed = True
        summary = (
            f"The run stopped early: {claim.explain(error)} "
            "The claims it didn't work are still waiting."
        )
    runs.finish(run.run_id, "failed" if missed else "finished", summary)
    print(f"\n{summary}", flush=True)
    return not missed
