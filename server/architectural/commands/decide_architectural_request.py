"""decide_architectural_request: record what was decided of an architectural
request, or put such a record right
(docs/specs/m2-3-architectural-requests.md).

The association's committee or its board decides, outside the product, and
a person records it here. An approval and a denial name who decided, the day
and one section in force of that association's documents. A call for more
information, a closing with no decision and `not_decided` name none of
them. A correction is the same command: it names in `replaces_id` the record
the person was shown as the one that stands, and takes its place, and both
stay.

Only a person records one: an agent may propose it and no more, whatever
level is set, and the system actor is refused. Nothing is sent to anyone:
the owner's page shows it.
"""

import datetime
from typing import Annotated, Self
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from agents import papers
from architectural.commands import association_of_request, lock_login, no_nul, person
from architectural.models import (
    DECISIONS,
    MAX_DECISION_TEXT_LENGTH,
    NOT_DECIDED,
    WITHOUT_TEXT,
    ArchitecturalDecision,
    ArchitecturalRequest,
    DecidedBy,
    Outcome,
)
from architectural.status import records_of
from documents.models import MAX_NUMBER_LENGTH, Document
from portal import ownership

ONE_DAY = datetime.timedelta(days=1)

# Measured after the white space at the two ends is removed, which
# CommandPayload does for every string.
DecisionText = Annotated[
    str,
    Field(min_length=1, max_length=MAX_DECISION_TEXT_LENGTH),
    AfterValidator(no_nul),
]
SectionNumber = Annotated[
    str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH), AfterValidator(no_nul)
]


class DecideArchitecturalRequestPayload(CommandPayload):
    request_id: UUID
    # The record shown as the one that stands, or null where there was none.
    replaces_id: UUID | None
    outcome: Outcome
    # The four a decision names, and no other outcome.
    decided_by: DecidedBy | None = None
    decided_on: IsoDate | None = None
    document_id: UUID | None = None
    section_number: SectionNumber | None = None
    # The conditions, the reason or what is needed, as the owner reads it.
    text: DecisionText | None = None

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        decided = self.outcome in DECISIONS
        named = (
            self.decided_by,
            self.decided_on,
            self.document_id,
            self.section_number,
        )
        if (
            any((field is not None) != decided for field in named)
            or (self.text is None) != (self.outcome in WITHOUT_TEXT)
            # A first record cannot say that nothing was decided.
            or (self.outcome == NOT_DECIDED and self.replaces_id is None)
        ):
            raise PydanticCustomError(
                "fields_and_outcome", "the fields must be those of the outcome"
            )
        return self


class DecideArchitecturalRequestResult(BaseModel):
    decision_id: UUID


@register
class DecideArchitecturalRequest(Command):
    name = "decide_architectural_request"
    Payload = DecideArchitecturalRequestPayload
    Result = DecideArchitecturalRequestResult
    permission_roles = ADMIN_MANAGER
    agent_may_execute = False

    @staticmethod
    def references(
        payload: DecideArchitecturalRequestPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (ArchitecturalRequest, payload.request_id)
        ]
        if payload.replaces_id is not None:
            named.append((ArchitecturalDecision, payload.replaces_id))
        if payload.document_id is not None:
            named.append((Document, payload.document_id))
        return named

    @staticmethod
    def association_of(payload: DecideArchitecturalRequestPayload) -> UUID | None:
        return association_of_request(payload.request_id)

    @staticmethod
    def handle(
        payload: DecideArchitecturalRequestPayload, ctx: CommandContext
    ) -> DecideArchitecturalRequestResult:
        staff_id = person(ctx)
        request = ArchitecturalRequest.objects.get(pk=payload.request_id)
        lock_login(request.portal_user_id)
        standing = records_of([request.id])[request.id].standing
        if payload.replaces_id != (None if standing is None else standing.id):
            raise CommandError("already_decided")
        # A request that was put back already is not put back a second time.
        if standing is not None and standing.outcome == payload.outcome == NOT_DECIDED:
            raise CommandError("already_decided")
        # Once the owner has sent it again, the later request is decided.
        if ArchitecturalRequest.objects.filter(follows_id=request.id).exists():
            raise CommandError("already_followed")
        if payload.decided_on is not None:
            # A day of room on each side is for a reader whose own date is
            # not UTC's.
            if payload.decided_on > ownership.database_date() + ONE_DAY:
                raise CommandError("decided_in_the_future")
            if payload.decided_on < request.sent_on - ONE_DAY:
                raise CommandError("decided_before_sent")
        if payload.document_id is not None and payload.section_number is not None:
            _refuse_unless_in_force(
                request.association_id, payload.document_id, payload.section_number
            )
        row = ArchitecturalDecision.objects.create(
            company_id=ctx.company_id,
            request_id=request.id,
            association_id=request.association_id,
            replaces_id=payload.replaces_id,
            outcome=payload.outcome,
            decided_by=payload.decided_by,
            decided_on=payload.decided_on,
            document_id=payload.document_id,
            section_number=payload.section_number,
            text=payload.text,
            staff_user_id=staff_id,
        )
        return DecideArchitecturalRequestResult(decision_id=row.id)


def _refuse_unless_in_force(
    association_id: UUID, document_id: UUID, number: str
) -> None:
    """Refuse a section that is none of the association's, and one an
    amendment has replaced."""
    document = papers.read(document_id)
    section = (
        None
        if document is None or document.association_id != association_id
        else document.section(number)
    )
    if section is None:
        raise CommandError("unknown_source")
    if section.is_replaced:
        raise CommandError("replaced_source")
