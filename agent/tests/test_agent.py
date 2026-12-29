from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main
from backend import main as backend_main


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def calls(*tool_calls):
    """A scripted reply that calls tools, each given as (name, args)."""
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": f"call-{n}"}
            for n, (name, args) in enumerate(tool_calls)
        ],
    )


def stub(*replies):
    return StubModel(messages=iter(replies))


READ_EVERYTHING = calls(
    ("get_claim", {"claim_id": "CLM-1001"}),
    ("get_policy", {"policy_id": "POL-2001"}),
    ("get_customer_history", {"customer_id": "CUS-3001"}),
    ("get_policy_wording", {}),
)


def decision(claim_id, payout):
    return (
        "record_decision",
        {
            "claim_id": claim_id,
            "decision": "approve",
            "payout": payout,
            "reason": "The policy covers it.",
            "policy_section": "3. Trip Delay",
        },
    )


def test_run_decides_and_pays_a_claim(backend):
    reply = main.run(
        "CLM-1001",
        "thread-1",
        stub(
            READ_EVERYTHING,
            calls(decision("CLM-1001", 420)),
            calls(("pay_claim", {"claim_id": "CLM-1001", "amount": 420})),
            AIMessage(content="Approved and paid $420.00."),
        ),
    )
    assert reply == "Approved and paid $420.00."
    claim = backend.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["decision"] == "approve"
    assert claim["paid_amount"] == 420
    steps = backend.get("/api/claims/CLM-1001/steps").json()
    assert [s["kind"] for s in steps] == [
        *["tool_call"] * 4,
        *["tool_result"] * 4,
        "tool_call",
        "tool_result",
        "tool_call",
        "tool_result",
        "message",
    ]
    assert steps[0]["content"] == 'get_claim(claim_id="CLM-1001")'
    assert steps[3]["content"] == "get_policy_wording()"
    results = [s["content"] for s in steps[4:8]]
    assert any('"name":"Maya Patel"' in result for result in results)
    assert any(r.startswith("# Acme Travel Insurance") for r in results)
    assert steps[-2]["content"] == (
        "Done. CLM-1001 is decided, with a payout of 420.0 and 420.0 paid."
    )
    assert steps[-1]["content"] == "Approved and paid $420.00."


def test_the_agent_cant_pay_over_the_limit_without_a_sign_off(backend):
    main.run(
        "CLM-1002",
        "thread-2",
        stub(
            calls(decision("CLM-1002", 1150)),
            calls(("pay_claim", {"claim_id": "CLM-1002", "amount": 1150})),
            AIMessage(content="Approved; the payment waits for a sign-off."),
        ),
    )
    claim = backend.get("/api/claims/CLM-1002").json()
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["paid_amount"] is None
    results = [
        s["content"]
        for s in backend.get("/api/claims/CLM-1002/steps").json()
        if s["kind"] == "tool_result"
    ]
    assert results[-1] == (
        "Refused: A payout over $1,000.00 needs a handler's sign-off before it is paid."
    )


def test_the_agent_has_six_tools_and_none_to_sign_off():
    assert [t.name for t in main.TOOLS] == [
        "get_claim",
        "get_policy",
        "get_customer_history",
        "get_policy_wording",
        "record_decision",
        "pay_claim",
    ]


def test_the_instructions_come_from_the_backend(monkeypatch, tmp_path):
    instructions = tmp_path / "instructions.md"
    instructions.write_text("Decide carefully.", encoding="utf-8")
    monkeypatch.setattr(backend_main, "INSTRUCTIONS", instructions)
    given = {}
    real = main.create_agent

    def spy(llm, **kwargs):
        given.update(kwargs)
        return real(llm, **kwargs)

    monkeypatch.setattr(main, "create_agent", spy)
    main.run("CLM-1001", "thread-3", stub(AIMessage(content="Done.")))
    assert given["system_prompt"] == "Decide carefully."


def test_a_refusal_comes_back_to_the_model_as_text():
    reply = main.pay_claim.invoke({"claim_id": "CLM-1001", "amount": 420})
    assert reply == "Refused: CLM-1001 hasn't been approved, so it can't be paid."


def test_a_message_with_text_and_tool_calls_makes_several_steps():
    message = AIMessage(
        content="Let me look.",
        tool_calls=[{"name": "get_claim", "args": {"claim_id": "CLM-1"}, "id": "1"}],
    )
    assert main.steps(message) == [
        ("message", "Let me look."),
        ("tool_call", 'get_claim(claim_id="CLM-1")'),
    ]


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
