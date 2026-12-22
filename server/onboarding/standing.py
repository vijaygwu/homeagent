"""What stands of an association's rule sheet, read from its rows
(docs/specs/m5-1-association-onboarding.md, "Tables and commands"): the row
of each rule that stands, the last request, the documents there are, and
whether a proposal can still be confirmed.

Each of these is written once, here, for the three commands, the runner and
the page. In which state a rule is, and where it stands on the page, is
`onboarding/sheet.py`, which asks this module.

The company must be set.
"""

import datetime
from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models.functions import Now

from actions.models import Proposal
from agents.model import STAND_IN_MODEL
from documents.models import Document
from onboarding.models import READ, AssociationRule, SheetReading, SheetRequest
from onboarding.rules import Value, same_value
from tenancy.models import Association

# The command a group's proposal is of. Its level is the agent's level for
# everything it does: at `off` nothing is read.
RULES_COMMAND = "record_association_rules"
# How long a request with no answer keeps another from being made. A call is
# tried three times at most, each within 300 seconds, so none runs longer.
ASKED_FOR = datetime.timedelta(minutes=20)
# What a request is asked of while the stand-in is off: a reader that is not
# built yet. The third build puts its model and its prompt's version here.
NO_READER = "no-reader-yet"


def lock_association(association_id: UUID) -> Association:
    """Lock an association and give it as it then is.

    Every command of the sheet and the runner's writing take this lock before
    they read what stands, and so does `record_document`: two presses at one
    moment take turns, the second reads what the first left, and no document
    is added between the look and the writing. It is the no-key kind, which
    blocks no insert that references the row."""
    return Association.objects.select_for_update(no_key=True).get(pk=association_id)


def asked_of() -> tuple[str, str]:
    """The reader a request is asked of now, and its prompt's version. The
    stand-in is sent no fixed text and goes by its own name."""
    if settings.ONBOARDING_STAND_IN:
        return STAND_IN_MODEL, STAND_IN_MODEL
    return NO_READER, NO_READER


def document_ids(association_id: UUID) -> list[str]:
    """The ids of an association's documents, in order. A document is never
    changed and never deleted, so the same ids are the same texts, and the
    same sections in force."""
    return [
        str(document_id)
        for document_id in Document.objects.filter(association_id=association_id)
        .order_by("id")
        .values_list("id", flat=True)
    ]


# --- The rows of the rules -------------------------------------------------------


def value_of(row: AssociationRule) -> Value:
    return Value(row.kind, number=row.number, choice=row.choice, text=row.text)


def was_typed(row: AssociationRule) -> bool:
    """Whether a person typed or changed the value: such a row names no
    reading."""
    return row.reading_id is None


def standing_rows(association_id: UUID) -> dict[str, AssociationRule]:
    """The row that stands for each rule that has one: the greatest id."""
    return {
        row.rule: row
        for row in AssociationRule.objects.filter(association_id=association_id)
        .order_by("rule", "-id")
        .distinct("rule")
    }


def left_to_propose(value: Value, standing: AssociationRule | None) -> bool:
    """Whether a value that was read is proposed beside the one that stands:
    not where that is the same, and not where a person typed or changed it,
    so that no press undoes a person's correction unseen."""
    if standing is None:
        return True
    return not was_typed(standing) and not same_value(value, value_of(standing))


# --- The last request and its proposals -------------------------------------------


def last_request(association_id: UUID) -> SheetRequest | None:
    return (
        SheetRequest.objects.filter(association_id=association_id)
        .order_by("-id")
        .first()
    )


def reading_that_counts(association_id: UUID) -> SheetReading | None:
    """The reading whose values can be recorded: that of the association's
    last request, where its documents were read. Once a later request is
    stored an earlier reading counts no more, whether or not that one was
    answered."""
    last = last_request(association_id)
    if last is None:
        return None
    return (
        SheetReading.objects.select_related("request")
        .filter(request_id=last.id, outcome=READ)
        .first()
    )


def waits_for_an_answer(association_id: UUID) -> bool:
    """Whether a request of the last twenty minutes has no reading, by the
    database's clock."""
    return SheetRequest.objects.filter(
        association_id=association_id,
        created_at__gt=Now() - ASKED_FOR,
        sheetreading__isnull=True,
    ).exists()


def carried_ids(payload: Any) -> dict[str, UUID | None]:
    """For each rule of a stored payload of `record_association_rules`, the
    id it carries of the row that stood when it was made."""
    return {
        rule["rule"]: None if rule["stands_id"] is None else UUID(rule["stands_id"])
        for rule in payload["rules"]
    }


def still_stands(
    proposal: Proposal, standing: Mapping[str, AssociationRule | None]
) -> bool:
    """Whether a group's proposal can still be confirmed: it waits, and every
    id it carries is the row that stands."""
    if proposal.status != "pending":
        return False
    for rule, stood in carried_ids(proposal.payload).items():
        row = standing.get(rule)
        if stood != (None if row is None else row.id):
            return False
    return True


def proposals_of(readings: Iterable[SheetReading]) -> dict[UUID, Proposal]:
    """The proposals these readings made, by id, with one statement."""
    return Proposal.objects.select_related("decided_by_staff").in_bulk(
        [
            UUID(proposal_id)
            for reading in readings
            for proposal_id in reading.proposals.values()
        ]
    )


def is_read_already(association_id: UUID) -> bool:
    """Whether another reading would give what the last one gave, and nothing
    of that was lost: the last reading read the documents there are now, by
    the same reader and prompt's version, and each of its proposals was
    approved or can still be confirmed."""
    last = (
        SheetReading.objects.select_related("request")
        .filter(association_id=association_id)
        .order_by("-id")
        .first()
    )
    if last is None or last.outcome != READ:
        return False
    request = last.request
    if (request.model, request.prompt_version) != asked_of():
        return False
    if request.document_ids != document_ids(association_id):
        return False
    standing = standing_rows(association_id)
    return all(
        proposal.status == "approved" or still_stands(proposal, standing)
        for proposal in proposals_of([last]).values()
    )
