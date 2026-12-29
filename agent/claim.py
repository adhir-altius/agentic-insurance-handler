"""A helper that works one claim from a clean start."""

import json
from collections.abc import Iterator
from typing import Any, NamedTuple

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolCall, ToolMessage

from agent.api import call, fetch
from agent.model import model, retry_model, retry_tools
from agent.tools import TOOLS

MODEL_CALLS = 40
NO_DECISION = "The helper stopped without recording a decision."


class Worked(NamedTuple):
    """Where a claim ended up: its status, or None if it wasn't worked, and a line."""

    status: str | None
    line: str


def describe(tool_call: ToolCall) -> str:
    """Write a tool call as it would look in code, such as get_claim(claim_id="...")."""
    args = ", ".join(
        f"{key}={json.dumps(value, ensure_ascii=False)}"
        for key, value in tool_call["args"].items()
    )
    return f"{tool_call['name']}({args})"


def steps(message: BaseMessage) -> list[tuple[str, str]]:
    """Turn one of the agent's messages into the steps the dashboard shows."""
    if isinstance(message, ToolMessage):
        return [("tool_result", str(message.text))]
    found = [("message", str(message.text))] if message.text else []
    if isinstance(message, AIMessage):
        found += [
            ("tool_call", describe(tool_call)) for tool_call in message.tool_calls
        ]
    return found


def messages(updates: Iterator[dict[str, Any]]) -> Iterator[BaseMessage]:
    """Yield each new message from the agent's stream of updates."""
    for update in updates:
        for node in update.values():
            yield from (node or {}).get("messages", [])


def explain(error: Exception) -> str:
    """Put an error on one line, cut short if it's long."""
    return " ".join(f"{type(error).__name__}: {error}".split())[:300]


def add_step(claim_id: str, kind: str, content: str) -> None:
    body = {"kind": kind, "content": content}
    fetch("POST", f"/api/claims/{claim_id}/steps", body)


def run(claim_id: str, thread_id: str, llm: BaseChatModel) -> None:
    """Run a new helper on a started claim, recording each step with the backend."""
    middleware: list[AgentMiddleware[Any, Any, Any]] = [
        ModelCallLimitMiddleware(run_limit=MODEL_CALLS, exit_behavior="error"),
        retry_model(),
        retry_tools(TOOLS),
    ]
    agent = create_agent(
        llm,
        tools=TOOLS,
        system_prompt=fetch("GET", "/api/instructions")["claim"],
        middleware=middleware,
    )
    updates = agent.stream(
        {"messages": [{"role": "user", "content": f"Please decide {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    )
    for message in messages(updates):
        for kind, content in steps(message):
            add_step(claim_id, kind, content)


def settle(claim_id: str, problem: str) -> Worked:
    """Leave nothing half done: requeue an undecided claim, pay an unpaid approval."""
    claim = fetch("GET", f"/api/claims/{claim_id}")
    if claim["status"] == "in_progress":
        failed = fetch("POST", f"/api/claims/{claim_id}/fail", {"reason": problem})
        left = failed["status"] == "left_for_handler"
        place = "left for a handler" if left else "back in the queue"
        return Worked(failed["status"], f"{claim_id}  failed, {place}  {problem}")
    if (
        claim["status"] == "decided"
        and claim["decision"] == "approve"
        and claim["paid_amount"] is None
    ):
        add_step(claim_id, "problem", "The helper stopped before paying the claim.")
        payment = {"amount": claim["payout"]}
        fetch("POST", f"/api/claims/{claim_id}/payment", payment)
    status = claim["status"].replace("_", " ")
    return Worked(
        claim["status"],
        f"{claim_id}  {claim['decision']}  ${claim['payout']:,.2f}  {status}",
    )


def work(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> Worked:
    """Work one waiting claim, whatever goes wrong, and say where it ended up."""
    started = call("POST", f"/api/claims/{claim_id}/start")
    if started.startswith("Refused"):
        return Worked(None, started)
    problem = NO_DECISION
    try:
        run(claim_id, thread_id, llm or model())
    except Exception as error:
        problem = explain(error)
    return settle(claim_id, problem)
