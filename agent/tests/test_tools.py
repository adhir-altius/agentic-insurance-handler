from agent import tools


def test_a_helper_has_seven_tools_and_none_to_sign_off():
    assert [t.name for t in tools.TOOLS] == [
        "get_claim",
        "get_policy",
        "get_customer_history",
        "list_sections",
        "read_section",
        "record_decision",
        "pay_claim",
    ]


def test_a_refusal_comes_back_to_the_model_as_text():
    reply = tools.pay_claim.invoke({"claim_id": "CLM-1001", "amount": 420})
    assert reply == "Refused: CLM-1001 hasn't been approved, so it can't be paid."


def test_list_sections_shows_titles_and_topics():
    lines = tools.list_sections.invoke({}).splitlines()
    assert "policy_wording 3. Trip Delay" in lines
    assert any("Interpretation notes" in x and "Wild animals" in x for x in lines)


def test_an_unknown_section_is_refused():
    args = {"document": "claims_manual", "number": 99}
    assert tools.read_section.invoke(args) == (
        "Refused: There is no section 99 in claims_manual."
    )
