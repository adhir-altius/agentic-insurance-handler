"""A stub model with scripted replies, and the replies the tests share."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies, or raises scripted errors."""

    seen: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(messages)
        reply = next(self.messages)
        if isinstance(reply, Exception):
            raise reply
        self.messages = iter([reply, *self.messages])
        return super()._generate(messages, stop, run_manager, **kwargs)


def stub(*replies):
    return StubModel(messages=iter(replies))


def calls(*tool_calls):
    """A scripted reply that calls tools, each given as (name, args)."""
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": f"call-{n}"}
            for n, (name, args) in enumerate(tool_calls)
        ],
    )


def approve(claim_id, payout):
    return calls(
        (
            "record_decision",
            {
                "claim_id": claim_id,
                "decision": "approve",
                "payout": payout,
                "reason": "The policy covers it.",
                "policy_section": "3. Trip Delay",
            },
        )
    )


def pay(claim_id, amount):
    return calls(("pay_claim", {"claim_id": claim_id, "amount": amount}))


def decided(claim_id, payout=420):
    """The replies of a helper that approves a claim and pays it."""
    return [approve(claim_id, payout), pay(claim_id, payout), AIMessage("Approved.")]


def work(claim_id):
    return calls(("work_claim", {"claim_id": claim_id}))


def todos(**statuses):
    """Save a to-do list, given as CLM_1001="done"."""
    items = [
        {"content": f"Work {claim_id.replace('_', '-')}", "status": status}
        for claim_id, status in statuses.items()
    ]
    return calls(("write_todos", {"todos": items}))


def failing(times=4):
    """Enough errors in a row to use up a model call's retries."""
    return [TimeoutError("The model timed out.")] * times
