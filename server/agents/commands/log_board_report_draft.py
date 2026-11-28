"""log_board_report_draft: record what the board report agent made of one
closed month of an association.

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level: the
agent calls only `make_board_packet`, which it can do no more than propose,
and the system records what the agent did.
"""

from typing import Annotated, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.models import Proposal
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from agents.models import (
    MAX_MODEL_LENGTH,
    MAX_REASON_LENGTH,
    MAX_STATEMENT_LENGTH,
    MAX_STATEMENTS,
    BoardReportDraft,
)
from ledger.models import Period
from ledger.types import Month
from packets.commands.make_board_packet import first_day_of
from packets.models import MAX_NOTE_LENGTH
from tenancy.models import Association

MAKE_COMMAND = "make_board_packet"

ReportOutcome = Literal["drafted", "needs_person"]
ReportDisposition = Literal[
    "invalid_report", "too_large", "refused", "truncated", "unparsed"
]
ReportKind = Literal["cash", "result", "over_budget", "owners", "bills_waiting"]
Reason = Annotated[str, Field(min_length=1, max_length=MAX_REASON_LENGTH)]
ModelName = Annotated[str, Field(min_length=1, max_length=MAX_MODEL_LENGTH)]
# A count of tokens: an integer, zero or more.
Tokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]
# A name, a text or a value of the sheet, as it was sent.
SheetText = Annotated[str, Field(min_length=1, max_length=500)]
# How many figures and bills one statement can rest on: the cash of a few
# funds, or the four of the result, and at most two bills.
MAX_FIGURES = 20
MAX_BILLS = 2
# What stands between two statements in a note: one empty line.
BETWEEN_STATEMENTS = "\n\n"


class ReportFigurePayload(CommandPayload):
    """One figure a statement rests on, as the sheet gave it."""

    name: SheetText
    text: SheetText
    value: SheetText


class ReportBillPayload(CommandPayload):
    """One bill a statement rests on."""

    vendor: SheetText
    invoice_number: SheetText
    invoice_date: IsoDate
    amount: SheetText


class ReportStatementPayload(CommandPayload):
    """One statement of a report: its kind, its sentence, and what the
    sentence rests on."""

    kind: ReportKind
    text: Annotated[str, Field(min_length=1, max_length=MAX_STATEMENT_LENGTH)]
    figures: Annotated[list[ReportFigurePayload], Field(max_length=MAX_FIGURES)]
    bills: Annotated[list[ReportBillPayload], Field(max_length=MAX_BILLS)]


class LogBoardReportDraftPayload(CommandPayload):
    association_id: UUID
    # The closed month the report is about.
    period: Month
    outcome: ReportOutcome
    disposition: ReportDisposition | None = None
    reason: Reason | None = None
    proposal_id: UUID | None = None
    note: Annotated[str, Field(min_length=1, max_length=MAX_NOTE_LENGTH)] | None = None
    # In the plan's order.
    statements: Annotated[
        list[ReportStatementPayload], Field(max_length=MAX_STATEMENTS)
    ]
    figures_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    model: ModelName
    prompt_version: ModelName
    input_tokens: Tokens
    output_tokens: Tokens
    cache_read_tokens: Tokens
    cache_write_tokens: Tokens

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        """A drafted month names a proposal and has a note and statements,
        and neither a disposition nor a reason; a month that needs a person
        has a disposition and a reason and none of the other three. The
        note is the statements' texts with one empty line between them."""
        drafted = self.outcome == "drafted"
        if drafted != (self.proposal_id is not None):
            raise PydanticCustomError(
                "proposal_not_of_outcome",
                "a proposal is named exactly when the outcome is drafted",
            )
        if drafted != (self.note is not None):
            raise PydanticCustomError(
                "note_not_of_outcome",
                "a note is given exactly when the outcome is drafted",
            )
        if drafted != bool(self.statements):
            raise PydanticCustomError(
                "statements_not_of_outcome",
                "statements are given exactly when the outcome is drafted",
            )
        if drafted == (self.disposition is not None):
            raise PydanticCustomError(
                "disposition_not_of_outcome",
                "a disposition is given exactly when the outcome is needs_person",
            )
        if drafted == (self.reason is not None):
            raise PydanticCustomError(
                "reason_not_of_outcome",
                "a reason is given exactly when the outcome is needs_person",
            )
        if drafted and self.note != BETWEEN_STATEMENTS.join(
            statement.text for statement in self.statements
        ):
            raise PydanticCustomError(
                "note_not_of_statements",
                "the note is the statements' texts with one empty line between",
            )
        return self


class LogBoardReportDraftResult(BaseModel):
    draft_id: UUID


@register
class LogBoardReportDraft(Command):
    name = "log_board_report_draft"
    Payload = LogBoardReportDraftPayload
    Result = LogBoardReportDraftResult
    # No staff role may call it. The system actor passes the permission
    # step whatever the roles are.
    permission_roles = frozenset()

    @staticmethod
    def references(
        payload: LogBoardReportDraftPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (Association, payload.association_id)
        ]
        if payload.proposal_id is not None:
            named.append((Proposal, payload.proposal_id))
        return named

    @staticmethod
    def association_of(payload: LogBoardReportDraftPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: LogBoardReportDraftPayload, ctx: CommandContext
    ) -> LogBoardReportDraftResult:
        association_id = payload.association_id
        # The month is one the ledger has, and closed: the figures of a
        # closed month cannot move.
        period = Period.objects.filter(
            association_id=association_id, first_day=first_day_of(payload.period)
        ).first()
        if period is None:
            raise CommandError("no_period")
        if period.status != "closed":
            raise CommandError("period_open")
        # A month is drafted once. Two logs of one month that overlap are
        # stopped by the unique key, and the second ends `duplicate`.
        if BoardReportDraft.objects.filter(
            association_id=association_id, period_id=period.id
        ).exists():
            raise CommandError("already_drafted")
        if payload.proposal_id is not None and not is_the_months_proposal(
            payload.proposal_id, association_id, payload.period, payload.note
        ):
            raise CommandError("proposal_mismatch")
        draft = BoardReportDraft.objects.create(
            company_id=ctx.company_id,
            association_id=association_id,
            period_id=period.id,
            outcome=payload.outcome,
            disposition=payload.disposition,
            reason=payload.reason,
            proposal_id=payload.proposal_id,
            note=payload.note,
            statements=[
                statement.model_dump(mode="json") for statement in payload.statements
            ],
            figures_sha256=payload.figures_sha256,
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
        )
        return LogBoardReportDraftResult(draft_id=draft.id)


def is_the_months_proposal(
    proposal_id: UUID, association_id: UUID, period: str, note: str | None
) -> bool:
    """Whether a proposal is a pending proposal of `make_board_packet` for
    that association and month, whose note is the draft's: what a person
    who approves it makes is then the packet the draft shows."""
    proposal = Proposal.objects.get(pk=proposal_id)
    stored = proposal.payload if isinstance(proposal.payload, dict) else {}
    return bool(
        proposal.command_name == MAKE_COMMAND
        and proposal.status == "pending"
        and stored.get("association_id") == str(association_id)
        and stored.get("period") == period
        and stored.get("note") == note
    )
