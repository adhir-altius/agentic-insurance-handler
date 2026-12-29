"""The policy wording and the claims manual, split into their numbered sections."""

import re

from fastapi import APIRouter, HTTPException

from backend import db
from backend.models import Section, SectionTitle

DOCUMENTS = ("policy_wording", "claims_manual")
HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)
TOPIC = re.compile(r"^\*\*(.+?)\.\*\*", re.MULTILINE)

router = APIRouter(prefix="/api")


def sections(document: str) -> list[Section]:
    """Split a document at its numbered headings, leaving out its introduction."""
    text = (db.DATA / f"{document}.md").read_text(encoding="utf-8")
    _, *parts = HEADING.split(text)
    return [
        Section(document=document, number=int(number), title=title, text=body.strip())
        for number, title, body in zip(
            parts[::3], parts[1::3], parts[2::3], strict=True
        )
    ]


@router.get("/sections", operation_id="list_sections")
def list_sections() -> list[SectionTitle]:
    """List the sections of the policy wording and the claims manual."""
    return [
        SectionTitle(
            document=section.document,
            number=section.number,
            title=section.title,
            topics=TOPIC.findall(section.text),
        )
        for document in DOCUMENTS
        for section in sections(document)
    ]


@router.get("/documents/{document}/sections/{number}", operation_id="read_section")
def read_section(document: str, number: int) -> Section:
    """Read one section of the policy wording or the claims manual."""
    if document in DOCUMENTS:
        for section in sections(document):
            if section.number == number:
                return section
    raise HTTPException(404, f"There is no section {number} in {document}.")
