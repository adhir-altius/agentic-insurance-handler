"""The Claims Agent."""

import json
import os
from collections.abc import Iterator
from typing import Any, Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolCall, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"


def backend() -> httpx.Client:
    """Return a client for the claims backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def call(method: str, path: str, body: dict[str, Any] | None = None) -> str:
    """Call the backend and return its reply, or its reason for refusing, as text."""
    with backend() as client:
        response = client.request(method, path, json=body)
    if response.is_client_error:
        return f"Refused: {response.json()['detail']}"
    return response.raise_for_status().text


def outcome(reply: str) -> str:
    """Sum up the claim the backend returns after a change, or pass on a refusal."""
    if reply.startswith("Refused"):
        return reply
    claim = json.loads(reply)
    status = claim["status"].replace("_", " ")
    return (
        f"Done. {claim['claim_id']} is {status}, with a payout of "
        f"{claim['payout']} and {claim['paid_amount'] or 'nothing'} paid."
    )


@tool
def get_claim(claim_id: str) -> str:
    """Get a claim: the customer's story, the items claimed and the documents."""
    return call("GET", f"/api/claims/{claim_id}")


@tool
def get_policy(policy_id: str) -> str:
    """Get a policy: the plan, add-ons, trip dates, trip cost and travelers."""
    return call("GET", f"/api/policies/{policy_id}")


@tool
def get_customer_history(customer_id: str) -> str:
    """Get a customer's name and earlier claims."""
    return call("GET", f"/api/customers/{customer_id}/history")


@tool
def list_sections() -> str:
    """List the sections of the policy wording and the claims manual, with topics."""
    lines = ["Sections of the policy wording and the claims manual"]
    for section in json.loads(call("GET", "/api/sections")):
        topics = f" ({', '.join(section['topics'])})" if section["topics"] else ""
        lines.append(
            f"{section['document']} {section['number']}. {section['title']}{topics}"
        )
    return "\n".join(lines)


@tool
def read_section(
    document: Literal["policy_wording", "claims_manual"], number: int
) -> str:
    """Read one section of the policy wording or the claims manual by its number."""
    reply = call("GET", f"/api/documents/{document}/sections/{number}")
    if reply.startswith("Refused"):
        return reply
    section = json.loads(reply)
    name = document.replace("_", " ").capitalize()
    return f"{name}, section {number}. {section['title']}\n\n{section['text']}"


@tool
def record_decision(
    claim_id: str,
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    reason: str,
    policy_section: str,
) -> str:
    """Record the decision on a claim with its payout, reason and policy section."""
    body = {
        "decision": decision,
        "payout": payout,
        "reason": reason,
        "policy_section": policy_section,
    }
    return outcome(call("POST", f"/api/claims/{claim_id}/decision", body))


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay an approved claim its payout."""
    return outcome(call("POST", f"/api/claims/{claim_id}/payment", {"amount": amount}))


TOOLS = [
    get_claim,
    get_policy,
    get_customer_history,
    list_sections,
    read_section,
    record_decision,
    pay_claim,
]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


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
            yield from node["messages"]


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Work one claim, recording each step with the backend, and return the reply."""
    reply = ""
    with backend() as client:
        client.post(f"/api/claims/{claim_id}/start").raise_for_status()
        instructions = client.get("/api/instructions").raise_for_status().json()
        agent = create_agent(
            llm or model(), tools=TOOLS, system_prompt=instructions["claim"]
        )
        updates = agent.stream(
            {"messages": [{"role": "user", "content": f"Please decide {claim_id}."}]},
            config={"configurable": {"thread_id": thread_id}},
            stream_mode="updates",
        )
        for message in messages(updates):
            for kind, content in steps(message):
                client.post(
                    f"/api/claims/{claim_id}/steps",
                    json={"kind": kind, "content": content},
                ).raise_for_status()
            if isinstance(message, AIMessage):
                reply = str(message.text)
    return reply
