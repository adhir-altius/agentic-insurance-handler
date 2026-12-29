import re

import pytest

from backend import db, documents


def test_list_sections(client):
    listed = client.get("/api/sections").json()
    numbers = {
        name: [s["number"] for s in listed if s["document"] == name]
        for name in documents.DOCUMENTS
    }
    assert numbers == {
        "policy_wording": list(range(1, 13)),
        "claims_manual": list(range(1, 15)),
    }
    notes = next(s for s in listed if s["title"] == "Interpretation notes")
    assert notes["number"] == 7
    assert "Wild animals" in notes["topics"]
    assert "text" not in notes


def test_read_section(client):
    section = client.get("/api/documents/claims_manual/sections/9").json()
    assert section["title"] == "Repeat claims"
    assert section["text"].startswith("Before deciding any claim")
    assert section["text"].endswith("look harder at the later one.")
    assert "Meals without receipts" not in section["text"]


@pytest.mark.parametrize("path", ["claims_manual/sections/99", "decisions/sections/1"])
def test_an_unknown_section_is_not_found(client, path):
    assert client.get(f"/api/documents/{path}").status_code == 404


@pytest.mark.parametrize("name", documents.DOCUMENTS)
def test_no_text_is_lost_between_sections(name):
    text = (db.DATA / f"{name}.md").read_text(encoding="utf-8")
    joined = "\n".join(
        f"## {s.number}. {s.title}\n{s.text}" for s in documents.sections(name)
    )
    assert re.sub(r"\s+", " ", joined) in re.sub(r"\s+", " ", text)
    assert joined.split()[-5:] == text.split()[-5:]
