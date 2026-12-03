"""Test support for the Owner reply agent: the documents of a made-up
association as a request is built from them, a home's sheet, an email, and
replies written out.

The sections' bodies are the first wordings of the world's own templates,
with a fact's clause written in as the world's documents write one, so
that what a quotation is held to is a body of the world. Nothing here
reads a database.

Not a test module.
"""

import dataclasses
import datetime
from pathlib import Path
from typing import Any

from agents.owner_reply import (
    CheckedPart,
    CheckedSource,
    DocumentGiven,
    SectionGiven,
    build_request,
)
from agents.owner_reply_model import (
    QUOTATION_MARKS,
    DraftPart,
    EmailSent,
    OwnerReply,
    OwnerReplyDraft,
    OwnerReplyRequest,
    SourceRef,
)
from correspondence.sheet import FIGURE_TEXTS, Figure

TEMPLATES = Path(__file__).resolve().parents[2] / "world" / "templates" / "documents"


def wording(name: str, **values: str) -> str:
    """The first wording of one of the world's templates of a section,
    with its facts' clauses written in."""
    first = TEMPLATES.joinpath(f"{name}.txt").read_text().splitlines()[0]
    return first.format(**values)


# The bodies, each a wording of the world with a clause as the world's
# documents write one.
ROOFS_CLAUSE = "the roofs are maintained by the Association"
LATE_FEE_CLAUSE = "a late fee of $35.00"
ROOFS = wording("declaration_roofs", maintenance_roofs=ROOFS_CLAUSE)
GRACE = wording(
    "declaration_grace_period", late_fee_grace_days="a grace period of 15 days"
)
LATE = wording("declaration_late_fees", late_fee="a late fee of $25.00")
AMENDED = wording("amendment_late_fee", section="4.3", late_fee=LATE_FEE_CLAUSE)
PETS = wording(
    "rules_pets",
    pet_limit="limit the number of pets kept in a home to 2",
    pet_weight_limit_lbs="set no rule on the weight of a pet",
)

# The sentences of those bodies, written out.
ROOFS_FIRST = "Under this Declaration, the roofs are maintained by the Association."
ROOFS_SECOND = "That duty covers repair and replacement as well as routine care."
GRACE_FIRST = (
    "An owner has a grace period of 15 days after the due date to pay an assessment."
)
GRACE_SECOND = "A payment received within that time is treated as paid on time."
LATE_SECOND = "The Association adds a late fee of $25.00 to each overdue assessment."
AMENDED_FIRST = "Section 4.3 of the Declaration is replaced in full."
AMENDED_TEXT = (
    "The Association adds a late fee of $35.00 to each assessment that is "
    "still unpaid when the grace period ends."
)
PETS_FIRST = "These Rules limit the number of pets kept in a home to 2."
PETS_SECOND = "These Rules set no rule on the weight of a pet."
PETS_THIRD = (
    "A pet must be on a leash in the common areas, and the resident who keeps "
    "it must clean up after it."
)

DECLARATION_ID = "01960000-0000-7000-8000-0000000000d1"
RULES_ID = "01960000-0000-7000-8000-0000000000d2"
AMENDMENT_ID = "01960000-0000-7000-8000-0000000000d3"
DECLARATION_TITLE = "Declaration of Covenants of Alder Court"
RULES_TITLE = "Rules and Regulations of Alder Court"
AMENDMENT_TITLE = "First Amendment to the Declaration of Alder Court"
ROOFS_HEADING = "Maintenance: Roofs"

# The documents of a made-up association as they were read, in the order
# they are handed in: D1, D2 and D3 of a request. The declaration's own
# section on late fees is replaced by the amendment's.
DOCUMENTS = (
    DocumentGiven(
        DECLARATION_ID,
        "declaration",
        DECLARATION_TITLE,
        (
            SectionGiven("4.2", "Assessments: Grace Period", GRACE),
            SectionGiven("4.3", "Assessments: Late Fees", LATE, is_replaced=True),
            SectionGiven("5.1", ROOFS_HEADING, ROOFS),
        ),
    ),
    DocumentGiven(
        RULES_ID,
        "rules",
        RULES_TITLE,
        (SectionGiven("2", "Pets", PETS),),
    ),
    DocumentGiven(
        AMENDMENT_ID,
        "amendment",
        AMENDMENT_TITLE,
        (SectionGiven("4.3", "Assessments: Late Fees", AMENDED),),
    ),
)

VALUES = {
    "owed": "$245.00",
    "paid_ahead": "$0.00",
    "latest_payment": "$50.00",
    "latest_payment_day": "March 5, 2025",
    "latest_charge": "$295.00",
    "latest_charge_day": "March 1, 2025",
}
SHEET = tuple(Figure(name, text, VALUES[name]) for name, text in FIGURE_TEXTS.items())
# A home with no payment: two of its values are "none".
NO_PAYMENT = tuple(
    dataclasses.replace(figure, value="none")
    if figure.name.startswith("latest_payment")
    else figure
    for figure in SHEET
)

EMAIL = EmailSent(
    datetime.date(2025, 3, 5),
    "Roof and late fee",
    "Who repairs my roof, and what is the late fee?\n\nA resident",
)

STRAIGHT, LEFT, RIGHT = QUOTATION_MARKS
# A word between guillemets, which are no quotation marks, and a space
# that is no plain space, each written by its number.
GUILLEMETS = f"{chr(0xAB)}word{chr(0xBB)}"
NO_BREAK_SPACE = chr(0xA0)
POINT = "Who repairs the roof"


def request(
    figures: tuple[Figure, ...] | None = SHEET, email: EmailSent = EMAIL
) -> OwnerReplyRequest:
    return build_request(email, DOCUMENTS, figures, purpose={"email": "an-email"})


def section(document: Any = "D1", number: Any = "5.1") -> SourceRef:
    return SourceRef.model_construct(
        kind="section", document=document, section=number, figure=None
    )


def figure(name: Any) -> SourceRef:
    return SourceRef.model_construct(
        kind="figure", document=None, section=None, figure=name
    )


def quoted(sentence: str) -> str:
    return f"{STRAIGHT}{sentence}{STRAIGHT}"


def part(answer: Any, *sources: Any, point: Any = POINT) -> DraftPart:
    """A part as a reply holds it. It is built with no validation, so that
    a reply written out in a test can hold what the schema would not."""
    return DraftPart.model_construct(point=point, answer=answer, sources=list(sources))


# A part that every check passes: one whole sentence of the section it
# cites, between quotation marks.
GOOD = part(quoted(ROOFS_FIRST), section())
ROOFS_SOURCE = CheckedSource(
    kind="section",
    document_id=DECLARATION_ID,
    reference="D1",
    section="5.1",
    body=ROOFS,
)


def good_at(place: int) -> CheckedPart:
    """What the check makes of `GOOD` at a place of a reply."""
    return CheckedPart(
        place=place, point=POINT, answer=quoted(ROOFS_FIRST), sources=(ROOFS_SOURCE,)
    )


def reply(*parts: DraftPart, left_open: Any = ()) -> OwnerReply:
    """A reply that is a draft, as a model that is scripted returns it."""
    return OwnerReply(
        draft=OwnerReplyDraft.model_construct(
            parts=list(parts), left_open=list(left_open)
        ),
        no_draft=None,
        model="scripted",
        prompt_version="v1",
    )
