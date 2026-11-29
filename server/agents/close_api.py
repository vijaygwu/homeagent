"""The close desk's one read endpoint: an association's earliest open
month with what stops it from closing, the bank's lines by their places
and the figures after the prepared steps, and every preparation of the
close agent with its steps and what it has come to
(docs/specs/m4-5-1-close-desk.md). Nothing here changes a row, writes an
audit entry or takes a lock.

What a preparation has come to is worked out, not stored, and has one
rule, `preparation_state`: `needs_person`; `closed` when every step is
approved; `not_used` when a step is rejected; and, while a step is
pending, `changed` when what is left of it is no longer what the runner
would prepare now, and `waiting` when it is.

It sends no word on whether a statement is reconciled but the close's own
condition: the page words nothing else.
"""

import datetime
from collections.abc import Sequence
from typing import Any, Literal
from uuid import UUID

from ninja import Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from actions.models import Proposal
from agents.close_sheet import (
    BY_RULE,
    MATCH_COMMAND,
    MATCHED,
    RECONCILE_COMMAND,
    RECORD_COMMAND,
    TO_RECORD,
    UNPLACED,
    Sheet,
    SheetAccount,
    SheetLine,
    close_sheet,
    close_steps,
    month_label,
)
from agents.models import ClosePreparation
from audit.api import iso_utc
from ledger.api import (
    MAX_SAFE_CENTS,
    AssociationRef,
    BankAccountRef,
    BankLineOut,
    DetailOut,
    largest_magnitude,
)
from ledger.commands.approve_vendor_bill import database_date
from ledger.models import BankLine, BankStatement, Fund, Period
from tenancy.models import Association

router = Router()

_NOT_FOUND = {"detail": "not found"}

# What a preparation has come to.
NEEDS_PERSON = "needs_person"
CLOSED = "closed"
NOT_USED = "not_used"
CHANGED = "changed"
WAITING = "waiting"

Readiness = Literal[
    "not_ended",
    "no_statement",
    "prior_year_open",
    "not_tied",
    "unplaced_line",
    "out_of_balance",
    "ready",
]
ConditionCode = Literal[
    "earlier_period_open", "prior_year_open", "not_tied", "not_reconciled"
]
StepCommand = Literal[
    "match_bank_statement",
    "record_bank_item",
    "reconcile_bank_account",
    "close_period",
]


class CloseDeskPeriodOut(Schema):
    # The month, written YYYY-MM.
    label: str
    first_day: datetime.date
    last_day: datetime.date


class CloseConditionOut(Schema):
    """One thing the close checks, in the close's own order."""

    code: ConditionCode
    holds: bool
    # The first problem of the books for `not_tied` that does not hold, and
    # the bank account's name for `not_reconciled`; null otherwise.
    detail: str | None
    # The bank account a `not_reconciled` condition is about.
    bank_account: BankAccountRef | None


class CloseStatementOut(Schema):
    opening_balance_cents: int
    closing_balance_cents: int
    line_count: int


class CloseLineCountsOut(Schema):
    """How many lines of the statement are in each of the four places."""

    matched: int
    by_rule: int
    to_record: int
    unplaced: int


class CloseAfterOut(Schema):
    """The figures as they will stand once the prepared steps are carried
    out. They are not yet in the books."""

    ledger_balance_cents: int
    deposits_in_transit_cents: int
    outstanding_payments_cents: int
    # The statement's closing balance, less the books' balance, plus the
    # deposits in transit, less the outstanding payments; signed.
    difference_cents: int


class CloseAccountOut(Schema):
    bank_account: BankAccountRef
    # Null when the account has no statement of the month.
    statement: CloseStatementOut | None
    lines: CloseLineCountsOut
    # The fee and interest lines to record, and the lines no rule places,
    # each as the bank's page gets a line.
    to_record: list[BankLineOut]
    unplaced: list[BankLineOut]
    # Null with no statement.
    after: CloseAfterOut | None


class CloseMonthOut(Schema):
    """The association's earliest open month."""

    period: CloseDeskPeriodOut
    readiness: Readiness
    # The journal entries dated by the month's last day that are no bank's
    # item.
    entries: int
    conditions: list[CloseConditionOut]
    accounts: list[CloseAccountOut]


class CloseStepLineOut(Schema):
    """The fee or interest line a `record_bank_item` step records."""

    line_no: int
    kind: Literal["deposit", "check", "ach", "transfer", "fee", "interest"]
    amount_cents: int


class CloseStepOut(Schema):
    # From 1, in the order the steps are carried out.
    number: int
    command: StepCommand
    proposal_id: UUID
    status: Literal["pending", "approved", "rejected"]
    # The bank account the step is about; null for the close itself.
    bank_account: BankAccountRef | None
    # Set for `record_bank_item`, null for every other step.
    line: CloseStepLineOut | None


class ClosePreparationOut(Schema):
    id: UUID
    number: int
    period: CloseDeskPeriodOut
    outcome: Literal["prepared", "needs_person"]
    reason: (
        Literal["prior_year_open", "not_tied", "unplaced_line", "out_of_balance"] | None
    )
    # ISO 8601 in UTC with six microsecond digits.
    prepared_at: str
    state: Literal["needs_person", "closed", "not_used", "changed", "waiting"]
    steps: list[CloseStepOut]


class CloseDeskOut(Schema):
    association: AssociationRef
    # Null when the association has no open month.
    month: CloseMonthOut | None
    # Every preparation of the association, the newest first.
    preparations: list[ClosePreparationOut]


def preparation_state(
    outcome: str,
    period_id: UUID,
    figures_sha256: str | None,
    steps: Sequence[tuple[str, Any, str]],
    sheet: Sheet,
) -> str:
    """What a preparation has come to, the first that applies. `steps` are
    its steps in order, each as its command, its proposal's stored payload
    and its proposal's status; `sheet` is the association's sheet built
    now.

    `needs_person` for a month that was logged as needing one. `closed`
    when every step is approved. `not_used` when a step is rejected. And
    with a step pending: `changed` when the month is no longer the
    association's earliest open month, or the sheet built now is not
    `ready`, or its hash is not the stored one, or the steps it gives now
    are not the pending steps, by command and payload, in order; `waiting`
    otherwise, since what is left of it is what the runner would prepare
    now.

    A sheet that is not `ready` gives no step, so it is out of date by the
    last of the four comparisons, and needs none of its own: at least one
    step is pending here.
    """
    if outcome == "needs_person":
        return NEEDS_PERSON
    statuses = [status for _, _, status in steps]
    if all(status == "approved" for status in statuses):
        return CLOSED
    if "rejected" in statuses:
        return NOT_USED
    pending = [
        (command, payload) for command, payload, status in steps if status == "pending"
    ]
    now = [(step.command, step.payload) for step in close_steps(sheet)]
    if (
        sheet.period is None
        or sheet.period.id != period_id
        or sheet.figures_sha256 != figures_sha256
        or now != pending
    ):
        return CHANGED
    return WAITING


def _period_out(period: Period) -> dict[str, Any]:
    return {
        "label": month_label(period),
        "first_day": period.first_day,
        "last_day": period.last_day,
    }


def _line_out(line: SheetLine) -> dict[str, Any]:
    """A line as the bank's page gets one. A line shown here has no match."""
    return {
        "line_no": line.line_no,
        "posted_date": line.posted_date,
        "kind": line.kind,
        "direction": line.direction,
        "amount_cents": line.amount_cents,
        "reference": line.reference,
        "description": line.description,
        "matched": line.place == MATCHED,
    }


def _account_out(account: SheetAccount) -> dict[str, Any]:
    statement = None
    after = None
    if account.statement_id is not None and account.after is not None:
        statement = {
            "opening_balance_cents": account.opening_balance_cents,
            "closing_balance_cents": account.closing_balance_cents,
            "line_count": account.line_count,
        }
        after = {
            "ledger_balance_cents": account.after.ledger_balance_cents,
            "deposits_in_transit_cents": account.after.deposits_in_transit_cents,
            "outstanding_payments_cents": account.after.outstanding_payments_cents,
            "difference_cents": account.after.difference_cents,
        }
    return {
        "bank_account": {"id": account.bank_account_id, "name": account.name},
        "statement": statement,
        "lines": {
            "matched": len(account.placed(MATCHED)),
            "by_rule": len(account.placed(BY_RULE)),
            "to_record": len(account.placed(TO_RECORD)),
            "unplaced": len(account.placed(UNPLACED)),
        },
        "to_record": [_line_out(line) for line in account.placed(TO_RECORD)],
        "unplaced": [_line_out(line) for line in account.placed(UNPLACED)],
        "after": after,
    }


def _month_out(sheet: Sheet) -> dict[str, Any] | None:
    if sheet.period is None:
        return None
    return {
        "period": _period_out(sheet.period),
        "readiness": sheet.readiness,
        "entries": sheet.entries,
        "conditions": [
            {
                "code": condition.code,
                "holds": condition.holds,
                "detail": condition.detail,
                "bank_account": (
                    None
                    if condition.bank_account_id is None
                    else {
                        "id": condition.bank_account_id,
                        "name": condition.bank_account_name,
                    }
                ),
            }
            for condition in sheet.conditions
        ],
        "accounts": [_account_out(account) for account in sheet.accounts],
    }


def _preparations_out(association_id: UUID, sheet: Sheet) -> list[dict[str, Any]]:
    """Every preparation of an association, the newest month first and in
    a month the latest number first, each with its steps and its state.
    The proposals, the statements and the bank lines the steps name are
    read once each, for all the preparations together."""
    preparations = list(
        ClosePreparation.objects.filter(association_id=association_id)
        .select_related("period")
        .order_by("-period__first_day", "-number")
    )
    proposals = {
        str(proposal.id): proposal
        for proposal in Proposal.objects.filter(
            pk__in=[
                step["proposal_id"]
                for preparation in preparations
                for step in preparation.steps
            ]
        )
    }
    payloads = [
        proposal.payload
        for proposal in proposals.values()
        if isinstance(proposal.payload, dict)
    ]
    statements = {
        str(statement.id): statement.bank_account
        for statement in BankStatement.objects.filter(
            pk__in=[
                payload["statement_id"]
                for payload in payloads
                if "statement_id" in payload
            ]
        ).select_related("bank_account")
    }
    lines = {
        str(line.id): line
        for line in BankLine.objects.filter(
            pk__in=[
                payload["bank_line_id"]
                for payload in payloads
                if "bank_line_id" in payload
            ]
        ).select_related("statement__bank_account")
    }

    items = []
    for preparation in preparations:
        steps = []
        for number, step in enumerate(preparation.steps, start=1):
            proposal = proposals[step["proposal_id"]]
            payload = proposal.payload if isinstance(proposal.payload, dict) else {}
            account = None
            line = None
            if step["command"] in (MATCH_COMMAND, RECONCILE_COMMAND):
                account = statements.get(payload.get("statement_id", ""))
            elif step["command"] == RECORD_COMMAND:
                bank_line = lines.get(payload.get("bank_line_id", ""))
                if bank_line is not None:
                    account = bank_line.statement.bank_account
                    line = {
                        "line_no": bank_line.line_no,
                        "kind": bank_line.kind,
                        "amount_cents": bank_line.amount_cents,
                    }
            steps.append(
                {
                    "number": number,
                    "command": step["command"],
                    "proposal_id": proposal.id,
                    "status": proposal.status,
                    "bank_account": (
                        None
                        if account is None
                        else {"id": account.id, "name": account.name}
                    ),
                    "line": line,
                }
            )
        items.append(
            {
                "id": preparation.id,
                "number": preparation.number,
                "period": _period_out(preparation.period),
                "outcome": preparation.outcome,
                "reason": preparation.reason,
                "prepared_at": iso_utc(preparation.created_at),
                "state": preparation_state(
                    preparation.outcome,
                    preparation.period_id,
                    preparation.figures_sha256,
                    [
                        (
                            step["command"],
                            proposals[step["proposal_id"]].payload,
                            proposals[step["proposal_id"]].status,
                        )
                        for step in preparation.steps
                    ],
                    sheet,
                ),
                "steps": steps,
            }
        )
    return items


@router.get(
    "/associations/{association_id}/close-desk",
    auth=StaffSessionAuth(),
    response={200: CloseDeskOut, 404: DetailOut, 500: DetailOut},
)
def close_desk(request: StaffRequest, association_id: UUID) -> Status[dict[str, Any]]:
    """The close desk of one association: its earliest open month, with
    what the close checks, each bank account's lines by their places and
    its figures after the prepared steps; and every preparation, the newest
    first. An association that is not the company's, or has no ledger,
    answers 404. Nothing is written and no lock is taken."""
    found = Association.objects.values("id", "name").filter(pk=association_id).first()
    if found is None or not Fund.objects.filter(association_id=association_id).exists():
        return Status(404, _NOT_FOUND)
    # One sheet for the month that is shown and for every preparation's
    # state, as of the database's date.
    sheet = close_sheet(association_id, database_date())
    month = _month_out(sheet)
    # As the bank's endpoint: a figure a browser cannot read exactly is not
    # sent.
    if largest_magnitude(month) > MAX_SAFE_CENTS:
        return Status(500, {"detail": "figure too large"})
    return Status(
        200,
        {
            "association": found,
            "month": month,
            "preparations": _preparations_out(association_id, sheet),
        },
    )
