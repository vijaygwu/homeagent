"""An answer's parts as a page shows them, and what stands in the way of a
draft (docs/specs/m4-3-homeowner-assistant.md, "What the owner sees" and
"What the staff see").

Both read the documents and the account as they are now. A posted answer's
own words and figures are the stored ones: what is read beside them is the
section's whole text and whether an amendment has replaced it since. A
draft's figures are the ones it was made with, and beside them the ones of
now, so that a person sees what changed.

Nothing here writes, and no text is worked on: each is sent as it stands.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from agents import papers
from assistant.figures import FIGURE_GROUPS
from assistant.models import OwnerQuestion
from assistant.status import Standing
from correspondence import sheet
from portal import ownership

# Why a draft can no longer be approved, in the order they are asked.
ANSWERED = "answered"
REPLIED = "replied"
CLOSED = "closed"
NOT_THE_ASKERS_HOME = "not_the_askers_home"
REPLACED_SOURCE = "replaced_source"


class Papers:
    """The documents of one request, each read once."""

    def __init__(self) -> None:
        self._read: dict[UUID, papers.DocumentRead | None] = {}

    def section(
        self, document_id: UUID, number: str
    ) -> tuple[papers.DocumentRead, papers.SectionRead] | None:
        if document_id not in self._read:
            self._read[document_id] = papers.read(document_id)
        document = self._read[document_id]
        section = None if document is None else document.section(number)
        if document is None or section is None:
            return None
        return document, section


def posted_parts(parts: list[dict[str, Any]], read: Papers) -> list[dict[str, Any]]:
    """A posted answer's parts, each section with its whole text and whether
    it has been replaced since."""
    shown = []
    for part in parts:
        if part["kind"] != "section":
            shown.append({"kind": "figures", "figures": part["figures"]})
            continue
        found = read.section(UUID(part["document_id"]), part["section_number"])
        shown.append(
            {
                "kind": "section",
                "title": part["title"],
                "section_number": part["section_number"],
                "heading": part["heading"],
                "quotation": part["quotation"],
                "section_text": "" if found is None else found[1].body,
                "replaced": found is not None and found[1].is_replaced,
            }
        )
    return shown


@dataclass(frozen=True)
class Draft:
    """A proposal of an answer that waits, as the staff's page shows it."""

    proposal_id: UUID
    # As the agent drafted it, and as it would read with the account of now.
    parts: list[dict[str, Any]]
    parts_now: list[dict[str, Any]]
    # The picks of now, as `post_assistant_answer` takes them.
    picks_now: list[dict[str, Any]]
    figures_changed: bool
    # The day the figures of now are of.
    as_of: datetime.date
    # Why it can no longer be approved, or None.
    stopped_by: str | None


def _group(group: str, values: list[str]) -> dict[str, Any]:
    return {
        "kind": "figures",
        "figures": [
            {"name": name, "text": sheet.FIGURE_TEXTS[name], "value": value}
            for name, value in zip(FIGURE_GROUPS[group], values, strict=True)
        ],
    }


def draft_of(question: OwnerQuestion, standing: Standing, read: Papers) -> Draft | None:
    """The question's draft where its proposal waits, or None."""
    reading = standing.reading
    if reading is None or reading.proposal is None:
        return None
    if reading.proposal.status != "pending":
        return None
    picks: list[dict[str, Any]] = reading.proposal.payload["picks"]
    owned = ownership.units_owned_today(question.portal_user.person_id)
    today = ownership.database_date()
    is_owned = question.unit_id in owned
    figures = None
    if is_owned and any(pick["kind"] == "figures" for pick in picks):
        figures = sheet.home_sheet(question.unit_id, owned[question.unit_id], today)
    now = {figure.name: figure.value for figure in figures or []}
    parts: list[dict[str, Any]] = []
    parts_now: list[dict[str, Any]] = []
    picks_now: list[dict[str, Any]] = []
    replaced = False
    for pick in picks:
        if pick["kind"] == "figures":
            values = [
                now.get(name, shown)
                for name, shown in zip(
                    FIGURE_GROUPS[pick["group"]], pick["values"], strict=True
                )
            ]
            parts.append(_group(pick["group"], pick["values"]))
            parts_now.append(_group(pick["group"], values))
            picks_now.append({**pick, "values": values})
            continue
        found = read.section(UUID(pick["document_id"]), pick["section_number"])
        replaced = replaced or found is None or found[1].is_replaced
        part = {
            "kind": "section",
            "title": "" if found is None else found[0].title,
            "section_number": pick["section_number"],
            "heading": "" if found is None else found[1].heading,
            "quotation": pick["quotation"],
            "section_text": "" if found is None else found[1].body,
            "replaced": found is None or found[1].is_replaced,
        }
        parts.append(part)
        parts_now.append(part)
        picks_now.append(pick)
    stopped_by = None
    if standing.handling is not None:
        stopped_by = REPLIED if standing.handling.kind == "replied" else CLOSED
    elif standing.answer is not None:
        stopped_by = ANSWERED
    elif not is_owned:
        stopped_by = NOT_THE_ASKERS_HOME
    elif replaced:
        stopped_by = REPLACED_SOURCE
    return Draft(
        proposal_id=reading.proposal.id,
        parts=parts,
        parts_now=parts_now,
        picks_now=picks_now,
        figures_changed=picks_now != picks,
        as_of=today,
        stopped_by=stopped_by,
    )


def why_a_person(standing: Standing) -> list[str]:
    """Why a person is needed, by the table of the spec, as names a page
    puts in words. A question can have more than one."""
    why: list[str] = []
    if standing.person_asked:
        why.append("person_asked")
    reading = standing.reading
    if reading is None:
        return why if standing.answer is not None else [*why, "not_read"]
    why += reading.codes
    if reading.disposition == "nothing_picked":
        if not reading.codes:
            why.append("not_answered")
    elif reading.disposition not in ("usable", "nothing_usable"):
        why.append(reading.disposition)
    if reading.left_out or reading.disposition == "nothing_usable":
        why.append("part_left_out")
    if standing.answer is None and standing.proposal_status == "rejected":
        why.append("proposal_rejected")
    return list(dict.fromkeys(why))
