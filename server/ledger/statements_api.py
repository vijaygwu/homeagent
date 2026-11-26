"""Read endpoints for the four statements: an association's balance sheet,
its income statement against the budget, its owners' balances by age and
its vendors' bills by age, each for one month. Nothing here changes a row.

The figures are computed by `ledger/statements.py`, one SQL statement per
statement. What this module adds is the request, the response shapes, and
the check that no figure is larger than a browser reads exactly.
"""

import datetime
from collections.abc import Callable
from typing import Any
from uuid import UUID

from ninja import Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from ledger import statements
from ledger.api import (
    MAX_SAFE_CENTS,
    AssociationRef,
    DetailOut,
    FigureTooLarge,
    PeriodOut,
    largest_magnitude,
)
from ledger.types import Month

router = Router()

_NOT_FOUND = {"detail": "not found"}
_TOO_LARGE = {"detail": "figure too large"}

# Every figure below is a signed whole number of cents on the natural side
# of its section: a negative one is a real thing, such as a loss.


class StatementParams(Schema):
    period: Month


class FiscalYearOut(Schema):
    # Both written YYYY-MM. A fiscal year is named by its first month.
    first_month: str
    last_month: str


# --- Income statement ----------------------------------------------------------


class AdoptedBudgetOut(Schema):
    # The fiscal year the budget is for, written YYYY-MM.
    first_month: str
    adopted_on: datetime.date


class IncomeFiguresOut(Schema):
    month_actual_cents: int
    month_budget_cents: int
    ytd_actual_cents: int
    ytd_budget_cents: int
    annual_budget_cents: int


class IncomeAccountOut(IncomeFiguresOut):
    code: str
    name: str


class IncomeFundOut(Schema):
    code: str
    name: str
    revenue_accounts: list[IncomeAccountOut]
    expense_accounts: list[IncomeAccountOut]
    revenue: IncomeFiguresOut
    expenses: IncomeFiguresOut
    # Revenue less expenses.
    net: IncomeFiguresOut


class IncomeStatementOut(Schema):
    association: AssociationRef
    period: PeriodOut
    fiscal_year: FiscalYearOut
    # The budget adopted for that fiscal year, or null when there is none:
    # every budget figure is then zero.
    budget: AdoptedBudgetOut | None
    funds: list[IncomeFundOut]


# --- Balance sheet -------------------------------------------------------------


class BalanceSheetAccountOut(Schema):
    code: str
    name: str
    amount_cents: int


class FundBalanceOut(Schema):
    accounts: list[BalanceSheetAccountOut]
    # Revenue less expenses of every month before the fiscal year, and of
    # the year so far. Nothing is closed into the accounts at year end yet.
    prior_years_net_cents: int
    net_income_ytd_cents: int
    # The accounts and the two figures above, together.
    end_cents: int


class BalanceSheetFundOut(Schema):
    code: str
    name: str
    assets: list[BalanceSheetAccountOut]
    total_assets_cents: int
    liabilities: list[BalanceSheetAccountOut]
    total_liabilities_cents: int
    fund_balance: FundBalanceOut
    # Equal to total_assets_cents while each fund balances on its own.
    total_liabilities_and_fund_balance_cents: int


class BalanceSheetOut(Schema):
    association: AssociationRef
    period: PeriodOut
    fiscal_year: FiscalYearOut
    funds: list[BalanceSheetFundOut]


# --- Owners' balances by age ---------------------------------------------------


class AgedOut(Schema):
    # By the days from a charge's due date, or a bill's invoice date, to the
    # month's last day.
    days_0_30_cents: int
    days_31_60_cents: int
    days_61_90_cents: int
    days_over_90_cents: int
    # The four together.
    owed_cents: int


class ReceivablesFiguresOut(AgedOut):
    # Money received and not yet applied to a charge.
    prepaid_cents: int


class StatementUnitOut(Schema):
    id: UUID
    label: str


class ReceivablesItemOut(ReceivablesFiguresOut):
    unit: StatementUnitOut


class ReceivablesAgingOut(Schema):
    association: AssociationRef
    period: PeriodOut
    # One per unit that owes or is in credit, in label order.
    items: list[ReceivablesItemOut]
    totals: ReceivablesFiguresOut
    # A unit that owes and is in credit counts in both.
    units_owing: int
    units_in_credit: int
    # The two control accounts as of the month's last day. The statement
    # agrees with the books when the total owed equals the first and the
    # total prepaid the second.
    receivable_account_cents: int
    prepaid_account_cents: int


# --- Vendors' bills by age -----------------------------------------------------


class StatementVendorOut(Schema):
    id: UUID
    name: str


class PayablesItemOut(AgedOut):
    vendor: StatementVendorOut


class PayablesFundOut(Schema):
    code: str
    name: str
    # One per vendor with an unpaid bill of this fund, in name order.
    items: list[PayablesItemOut]
    totals: AgedOut
    # The fund's payable account as of the month's last day, which the
    # total owed equals when the statement agrees with the books.
    payable_account_cents: int


class PayablesAgingOut(Schema):
    association: AssociationRef
    period: PeriodOut
    funds: list[PayablesFundOut]


# --- The endpoints -------------------------------------------------------------

Statement = Callable[[UUID, datetime.date], dict[str, Any] | None]


def readable(body: dict[str, Any]) -> dict[str, Any]:
    """The body, if a browser reads every figure of it exactly. Raises
    FigureTooLarge if the absolute value of any figure, a total included,
    is above MAX_SAFE_CENTS: the absolute value, because a statement's
    figures are signed."""
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        raise FigureTooLarge
    return body


def _answer(
    statement: Statement, association_id: UUID, period: str
) -> Status[dict[str, Any]]:
    """The response for one statement of one month, written YYYY-MM."""
    year, month = (int(part) for part in period.split("-"))
    body = statement(association_id, datetime.date(year, month, 1))
    # No body: the association is not this company's, it has no ledger, or
    # its ledger has no period for that month.
    if body is None:
        return Status(404, _NOT_FOUND)
    try:
        return Status(200, readable(body))
    except FigureTooLarge:
        return Status(500, _TOO_LARGE)


@router.get(
    "/associations/{association_id}/balance-sheet",
    auth=StaffSessionAuth(),
    response={200: BalanceSheetOut, 404: DetailOut, 500: DetailOut},
)
def balance_sheet(
    request: StaffRequest, association_id: UUID, params: Query[StatementParams]
) -> Status[dict[str, Any]]:
    """The balance sheet by fund of one association as of the last day of
    one month."""
    return _answer(statements.balance_sheet, association_id, params.period)


@router.get(
    "/associations/{association_id}/income-statement",
    auth=StaffSessionAuth(),
    response={200: IncomeStatementOut, 404: DetailOut, 500: DetailOut},
)
def income_statement(
    request: StaffRequest, association_id: UUID, params: Query[StatementParams]
) -> Status[dict[str, Any]]:
    """The income statement by fund of one association for one month and
    its fiscal year so far, against the budget adopted for that year."""
    return _answer(statements.income_statement, association_id, params.period)


@router.get(
    "/associations/{association_id}/receivables-aging",
    auth=StaffSessionAuth(),
    response={200: ReceivablesAgingOut, 404: DetailOut, 500: DetailOut},
)
def receivables_aging(
    request: StaffRequest, association_id: UUID, params: Query[StatementParams]
) -> Status[dict[str, Any]]:
    """What each unit of one association owes, by age, and what it has paid
    ahead, as of the last day of one month."""
    return _answer(statements.receivables_aging, association_id, params.period)


@router.get(
    "/associations/{association_id}/payables-aging",
    auth=StaffSessionAuth(),
    response={200: PayablesAgingOut, 404: DetailOut, 500: DetailOut},
)
def payables_aging(
    request: StaffRequest, association_id: UUID, params: Query[StatementParams]
) -> Status[dict[str, Any]]:
    """What one association owes each vendor, by fund and by age, as of the
    last day of one month."""
    return _answer(statements.payables_aging, association_id, params.period)
