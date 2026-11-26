"""adopt_budget: adopt an association's budget for one fiscal year. A budget
is a plan kept beside the books: the command posts nothing, so the state of
the months does not matter and the adoption may carry any date."""

import datetime
from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, Field
from pydantic_core import PydanticCustomError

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
from ledger.commands.set_up_ledger import month_spans
from ledger.models import BUDGET_MONTHS, Account, Budget, BudgetLine, Fund
from ledger.types import Month
from tenancy.models import Association

# The most accounts one budget may name.
MAX_BUDGET_ACCOUNTS = 100
# The types of account a budget may name: what is earned and what is spent.
BUDGETABLE_TYPES = ("revenue", "expense")


class AdoptBudgetLinePayload(CommandPayload):
    """One account's amounts for the year: the first is for the fiscal
    year's first month and the twelfth for the eleventh month after it."""

    account_id: UUID
    monthly_cents: Annotated[
        list[Cents], Field(min_length=BUDGET_MONTHS, max_length=BUDGET_MONTHS)
    ]


def _no_account_twice(
    lines: list[AdoptBudgetLinePayload],
) -> list[AdoptBudgetLinePayload]:
    """Field validator: a budget names an account once."""
    if len({line.account_id for line in lines}) != len(lines):
        raise PydanticCustomError("repeated_account", "must not name an account twice")
    return lines


class AdoptBudgetPayload(CommandPayload):
    association_id: UUID
    # The fiscal year, named by its first month.
    first_month: Month
    # The day the adoption counts from.
    adopted_on: IsoDate
    lines: Annotated[
        list[AdoptBudgetLinePayload],
        Field(min_length=1, max_length=MAX_BUDGET_ACCOUNTS),
        AfterValidator(_no_account_twice),
    ]


class AdoptBudgetResult(BaseModel):
    budget_id: UUID


@register
class AdoptBudget(Command):
    name = "adopt_budget"
    Payload = AdoptBudgetPayload
    Result = AdoptBudgetResult
    permission_roles = ADMIN_ACCOUNTANT
    # Adopting a budget is a decision only a person may make: the board
    # adopts it. An agent may propose a budget and nothing more, whatever
    # level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: AdoptBudgetPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (Association, payload.association_id),
            *((Account, line.account_id) for line in payload.lines),
        ]

    @staticmethod
    def association_of(payload: AdoptBudgetPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: AdoptBudgetPayload, ctx: CommandContext) -> AdoptBudgetResult:
        association_id = payload.association_id
        # 1. Two adoptions for one association take turns: the second waits
        # here, then finds the first one's budget. The lock is the no-key
        # kind, so it does not block inserts that reference the row.
        association = Association.objects.select_for_update(no_key=True).get(
            pk=association_id
        )
        # 2. No fund: the association has no ledger.
        if not Fund.objects.filter(association_id=association_id).exists():
            raise CommandError("not_set_up")
        # 3. A fiscal year starts in the association's own first month.
        months = [
            first_day
            for first_day, _ in month_spans(payload.first_month, BUDGET_MONTHS)
        ]
        first_month = months[0]
        if first_month.month != association.fiscal_year_start_month:
            raise CommandError("not_fiscal_year_start")
        # 4. Every account is the association's own, and only then: every
        # account is one that earns or spends.
        accounts = Account.objects.in_bulk([line.account_id for line in payload.lines])
        if any(
            account.association_id != association_id for account in accounts.values()
        ):
            raise CommandError("wrong_association")
        if any(account.type not in BUDGETABLE_TYPES for account in accounts.values()):
            raise CommandError("not_budgetable")
        # 5. One budget for a fiscal year, and it is never changed.
        if Budget.objects.filter(
            association_id=association_id, first_month=first_month
        ).exists():
            raise CommandError("already_adopted")
        # 6. The budget, with the caller as the one who adopted it.
        budget = insert_budget(payload, ctx, months)
        return AdoptBudgetResult(budget_id=budget.id)


def insert_budget(
    payload: AdoptBudgetPayload, ctx: CommandContext, months: list[datetime.date]
) -> Budget:
    """Insert the budget and, for each account, one line per month of
    `months`: each amount in the month its place in the list gives it."""
    budget = Budget.objects.create(
        company_id=ctx.company_id,
        association_id=payload.association_id,
        first_month=months[0],
        adopted_on=payload.adopted_on,
        adopted_by_type=ctx.actor.type,
        adopted_by_id=ctx.actor.id,
    )
    BudgetLine.objects.bulk_create(
        BudgetLine(
            company_id=ctx.company_id,
            association_id=payload.association_id,
            budget=budget,
            first_month=months[0],
            account_id=line.account_id,
            month=month,
            amount_cents=amount_cents,
        )
        for line in payload.lines
        for month, amount_cents in zip(months, line.monthly_cents, strict=True)
    )
    return budget
