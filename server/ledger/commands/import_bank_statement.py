"""import_bank_statement: take in one month of one bank account, whole, as
the bank reports it. It posts nothing: matching and reconciling are other
commands. Statements are taken in month by month, in order, and each must
continue from the last and add up."""

import datetime
from typing import Annotated, Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    Cents,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.commands.close_period import first_day_of
from ledger.models import (
    MAX_BANK_DESCRIPTION_LENGTH,
    MAX_BANK_REFERENCE_LENGTH,
    BankAccount,
    BankLine,
    BankStatement,
    Period,
)
from ledger.types import Month, PositiveCents
from tenancy.models import Association

BankLineKind = Literal["deposit", "check", "ach", "transfer", "fee", "interest"]
BankLineDirection = Literal["in", "out"]
BankReference = Annotated[
    str, Field(min_length=1, max_length=MAX_BANK_REFERENCE_LENGTH)
]
BankDescription = Annotated[
    str, Field(min_length=1, max_length=MAX_BANK_DESCRIPTION_LENGTH)
]

# The most lines one statement may hold.
MAX_STATEMENT_LINES = 500

# The way the money goes for each kind of line. A transfer may go either way.
DIRECTION_OF_KIND = {
    "deposit": "in",
    "interest": "in",
    "check": "out",
    "ach": "out",
    "fee": "out",
}


class ImportBankStatementLinePayload(CommandPayload):
    """One line of the statement, as the bank lists it."""

    posted_date: IsoDate
    kind: BankLineKind
    direction: BankLineDirection
    amount_cents: PositiveCents
    reference: BankReference
    description: BankDescription


class ImportBankStatementPayload(CommandPayload):
    bank_account_id: UUID
    period: Month
    opening_balance_cents: Cents
    closing_balance_cents: Cents
    lines: Annotated[
        list[ImportBankStatementLinePayload], Field(max_length=MAX_STATEMENT_LINES)
    ]


class ImportBankStatementResult(BaseModel):
    statement_id: UUID
    # The number of lines stored.
    line_count: int


def association_of_bank_account(bank_account_id: UUID) -> UUID:
    """The association a bank account belongs to."""
    association_id: UUID = BankAccount.objects.values_list(
        "association_id", flat=True
    ).get(pk=bank_account_id)
    return association_id


def month_before(first_day: datetime.date) -> datetime.date:
    """The first day of the month before the one that starts on `first_day`."""
    return (first_day - datetime.timedelta(days=1)).replace(day=1)


@register
class ImportBankStatement(Command):
    name = "import_bank_statement"
    Payload = ImportBankStatementPayload
    Result = ImportBankStatementResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: ImportBankStatementPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(BankAccount, payload.bank_account_id)]

    @staticmethod
    def association_of(payload: ImportBankStatementPayload) -> UUID | None:
        return association_of_bank_account(payload.bank_account_id)

    @staticmethod
    def handle(
        payload: ImportBankStatementPayload, ctx: CommandContext
    ) -> ImportBankStatementResult:
        account = BankAccount.objects.get(pk=payload.bank_account_id)
        association_id = account.association_id
        # 1. Lock the association, so that two imports for one account and
        # month take turns and the second finds the first. The month must be
        # one of the ledger's, and the account must not have its statement.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        period = Period.objects.filter(
            association_id=association_id, first_day=first_day_of(payload.period)
        ).first()
        if period is None:
            raise CommandError("no_period")
        statements = BankStatement.objects.filter(bank_account_id=account.id)
        if statements.filter(period_id=period.id).exists():
            raise CommandError("already_imported")

        # 2. In order: the month the account opened in, or the month after
        # one the account has a statement for.
        before = statements.filter(
            period__first_day=month_before(period.first_day)
        ).first()
        opens_here = account.opened_on.replace(day=1) == period.first_day
        if before is None and not opens_here:
            raise CommandError("statement_out_of_order")

        # 3. It continues from the statement before, or from the balance the
        # account opened with.
        carried = (
            before.closing_balance_cents
            if before is not None
            else account.opening_balance_cents
        )
        if payload.opening_balance_cents != carried:
            raise CommandError("opening_mismatch")

        # 4. Every line is dated in the month and goes the way of its kind.
        if any(
            not period.first_day <= line.posted_date <= period.last_day
            for line in payload.lines
        ):
            raise CommandError("line_outside_period")
        if any(
            DIRECTION_OF_KIND.get(line.kind, line.direction) != line.direction
            for line in payload.lines
        ):
            raise CommandError("direction_mismatch")

        # 5. The opening balance, plus what came in, less what went out, is
        # the closing balance.
        moved = sum(
            line.amount_cents if line.direction == "in" else -line.amount_cents
            for line in payload.lines
        )
        if payload.opening_balance_cents + moved != payload.closing_balance_cents:
            raise CommandError("does_not_add_up")

        # 6. The statement, and its lines numbered from 1 in payload order.
        statement = BankStatement.objects.create(
            company_id=ctx.company_id,
            association_id=association_id,
            bank_account=account,
            period=period,
            opening_balance_cents=payload.opening_balance_cents,
            closing_balance_cents=payload.closing_balance_cents,
            line_count=len(payload.lines),
        )
        lines = BankLine.objects.bulk_create(
            BankLine(
                company_id=ctx.company_id,
                association_id=association_id,
                statement=statement,
                line_no=line_no,
                posted_date=line.posted_date,
                kind=line.kind,
                direction=line.direction,
                amount_cents=line.amount_cents,
                reference=line.reference,
                description=line.description,
            )
            for line_no, line in enumerate(payload.lines, start=1)
        )
        return ImportBankStatementResult(
            statement_id=statement.id, line_count=len(lines)
        )
