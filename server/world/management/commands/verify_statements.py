"""manage.py verify_statements: check the four statements of one month of
one association against what the world's two files say they should show."""

import re
from argparse import ArgumentParser
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ledger import statements
from ledger.checks import budget_problems
from ledger.models import Account, BudgetLine
from tenancy.context import set_company
from world.generator import EVENTS_FILE
from world.loader import ID_MAP_FILE
from world.management.commands.verify_world import Check
from world.oracle import read_events
from world.oracle_statements import (
    FUNDS,
    INCOME_ROLES,
    POSITION_ROLES,
    REVENUE_ROLES,
    Aged,
    ExpectedStatements,
    expected_statements,
    month_span,
)
from world.oracle_statements import budget as oracle_budget
from world.replay import ReplayError, Target, read_target

# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")

# The five figures of a row of the income statement and the four age
# columns, written out here in the order the oracle's dataclasses hold them
# and not taken from the code that builds the statements.
INCOME_FIGURES = (
    "month_actual_cents",
    "month_budget_cents",
    "ytd_actual_cents",
    "ytd_budget_cents",
    "annual_budget_cents",
)
AGE_COLUMNS = (
    "days_0_30_cents",
    "days_31_60_cents",
    "days_61_90_cents",
    "days_over_90_cents",
)
# The statements, in the order they are computed and checked.
STATEMENTS = (
    ("balance sheet", statements.balance_sheet),
    ("income statement", statements.income_statement),
    ("owners' balances by age", statements.receivables_aging),
    ("vendors' bills by age", statements.payables_aging),
)
# The payable account of each fund, by the fund's code.
PAYABLE_ROLE_OF = {"operating": "operating_payable", "reserve": "reserve_payable"}

Figures = tuple[int, ...]


def _equal(name: str, wanted: object, found: object) -> Check:
    """`found` is `wanted`, and of the same type: True is not 1."""
    holds = type(found) is type(wanted) and found == wanted
    return Check(name, holds, str(wanted), str(found))


def _same_list(name: str, wanted: Sequence[Any], found: Sequence[Any]) -> Check:
    """Two sorted lists are equal, row for row. A failure shows the first
    row that differs and not the whole lists."""
    if list(wanted) == list(found):
        return Check(name, True, f"{len(wanted)} rows", f"{len(found)} rows")
    at = next(
        (
            index
            for index, (one, other) in enumerate(zip(wanted, found, strict=False))
            if one != other
        ),
        min(len(wanted), len(found)),
    )
    return Check(
        name,
        False,
        f"{len(wanted)} rows, row {at + 1} being "
        f"{wanted[at] if at < len(wanted) else 'absent'}",
        f"{len(found)} rows, row {at + 1} being "
        f"{found[at] if at < len(found) else 'absent'}",
    )


def _same_rows(
    name: str, wanted: Mapping[str, Figures], found: Mapping[str, Figures]
) -> Check:
    """Two sets of rows by id are equal: the same ids on both sides, each
    with the same figures. A row on one side only fails, whatever it
    holds. A failure shows the first id that differs."""
    different = sorted(
        key for key in {*wanted, *found} if wanted.get(key) != found.get(key)
    )
    if not different:
        return Check(name, True, f"{len(wanted)} rows", f"{len(found)} rows agree")
    first = different[0]
    return Check(
        name,
        False,
        f"{first}: {wanted.get(first, 'no row')}",
        f"{first}: {found.get(first, 'no row')}, and {len(different) - 1} more differ",
    )


def _five(row: Mapping[str, Any]) -> Figures:
    return tuple(row[name] for name in INCOME_FIGURES)


def _ages(row: Mapping[str, Any]) -> Figures:
    """The four age columns of a row of a statement, and their sum as the
    statement gives it."""
    return (*(row[name] for name in AGE_COLUMNS), row["owed_cents"])


def _aged(aged: Aged) -> Figures:
    """The same five figures from the oracle's four: the oracle returns no
    total, so what is owed is summed here."""
    four = (
        aged.days_0_30_cents,
        aged.days_31_60_cents,
        aged.days_61_90_cents,
        aged.days_over_90_cents,
    )
    return (*four, sum(four))


def _sum(rows: Sequence[Figures], width: int) -> Figures:
    """Column by column."""
    return tuple(sum(row[index] for row in rows) for index in range(width))


def income_checks(
    body: Mapping[str, Any], want: ExpectedStatements, codes: Mapping[str, str]
) -> list[Check]:
    """The income statement against the oracle: the fiscal year, every
    account's five figures with no account on one side only, and each
    fund's revenue, expenses and net income."""
    year = body["period"]["label"][:4]
    checks = [
        _equal(
            "income statement fiscal year",
            {"first_month": f"{year}-01", "last_month": f"{year}-12"},
            body["fiscal_year"],
        )
    ]
    wanted = {
        f"{codes.get(role, 'no account')} {role}": (
            figures.month_actual_cents,
            figures.month_budget_cents,
            figures.ytd_actual_cents,
            figures.ytd_budget_cents,
            figures.annual_budget_cents,
        )
        for role, figures in want.income.items()
    }
    role_of = {code: role for role, code in codes.items()}
    found: dict[str, Figures] = {}
    for fund in body["funds"]:
        for account in (*fund["revenue_accounts"], *fund["expense_accounts"]):
            found[f"{account['code']} {role_of.get(account['code'], 'no role')}"] = (
                _five(account)
            )
    checks.append(_same_rows("income statement accounts", wanted, found))
    funds = {fund["code"]: fund for fund in body["funds"]}
    checks.append(_equal("income statement funds", list(FUNDS), list(funds)))
    for fund_code in FUNDS:
        revenue = _sum(
            [
                wanted[f"{codes.get(role, 'no account')} {role}"]
                for role, of_fund in INCOME_ROLES.items()
                if of_fund == fund_code and role in REVENUE_ROLES
            ],
            len(INCOME_FIGURES),
        )
        expenses = _sum(
            [
                wanted[f"{codes.get(role, 'no account')} {role}"]
                for role, of_fund in INCOME_ROLES.items()
                if of_fund == fund_code and role not in REVENUE_ROLES
            ],
            len(INCOME_FIGURES),
        )
        net = tuple(
            earned - spent for earned, spent in zip(revenue, expenses, strict=True)
        )
        fund = funds.get(fund_code)
        for row, figures in (
            ("revenue", revenue),
            ("expenses", expenses),
            ("net", net),
        ):
            checks.append(
                _equal(
                    f"{fund_code} {row}",
                    figures,
                    "no such fund" if fund is None else _five(fund[row]),
                )
            )
    return checks


def position_checks(
    body: Mapping[str, Any], want: ExpectedStatements, codes: Mapping[str, str]
) -> list[Check]:
    """The balance sheet against the oracle: every asset, liability and
    equity account with no account on one side only, each fund's two
    results, its totals, and that it is in balance."""
    wanted = {
        f"{codes.get(role, 'no account')} {role}": (cents,)
        for role, cents in want.position.balances.items()
    }
    role_of = {code: role for role, code in codes.items()}
    found: dict[str, Figures] = {}
    for fund in body["funds"]:
        for account in (
            *fund["assets"],
            *fund["liabilities"],
            *fund["fund_balance"]["accounts"],
        ):
            found[f"{account['code']} {role_of.get(account['code'], 'no role')}"] = (
                account["amount_cents"],
            )
    checks = [_same_rows("balance sheet accounts", wanted, found)]
    funds = {fund["code"]: fund for fund in body["funds"]}
    checks.append(_equal("balance sheet funds", list(FUNDS), list(funds)))
    for fund_code in FUNDS:
        of_fund = {
            role: want.position.balances[role]
            for role, (code, _) in POSITION_ROLES.items()
            if code == fund_code
        }
        # An asset is the first oracle's balance as it is; the fund balance
        # accounts are the two roles that end in `fund_balance`.
        assets = sum(
            cents for role, cents in of_fund.items() if POSITION_ROLES[role][1] == 1
        )
        equity = sum(
            cents for role, cents in of_fund.items() if role.endswith("fund_balance")
        )
        liabilities = sum(of_fund.values()) - assets - equity
        prior = want.position.prior_years_net[fund_code]
        this_year = want.position.net_income_ytd[fund_code]
        end = equity + prior + this_year
        fund = funds.get(fund_code)
        checks.append(
            _equal(
                f"{fund_code} balance sheet",
                {
                    "total_assets_cents": assets,
                    "total_liabilities_cents": liabilities,
                    "prior_years_net_cents": prior,
                    "net_income_ytd_cents": this_year,
                    "end_cents": end,
                    "total_liabilities_and_fund_balance_cents": liabilities + end,
                },
                "no such fund"
                if fund is None
                else {
                    "total_assets_cents": fund["total_assets_cents"],
                    "total_liabilities_cents": fund["total_liabilities_cents"],
                    "prior_years_net_cents": fund["fund_balance"][
                        "prior_years_net_cents"
                    ],
                    "net_income_ytd_cents": fund["fund_balance"][
                        "net_income_ytd_cents"
                    ],
                    "end_cents": fund["fund_balance"]["end_cents"],
                    "total_liabilities_and_fund_balance_cents": fund[
                        "total_liabilities_and_fund_balance_cents"
                    ],
                },
            )
        )
        # In balance by the statement's own two totals, whatever the oracle
        # says: this is ledger rule 2 as the page shows it.
        checks.append(
            Check(
                f"{fund_code} fund in balance",
                fund is not None
                and fund["total_assets_cents"]
                == fund["total_liabilities_and_fund_balance_cents"],
                "total assets equal to total liabilities and fund balance",
                "no such fund"
                if fund is None
                else (
                    f"{fund['total_assets_cents']} and "
                    f"{fund['total_liabilities_and_fund_balance_cents']}"
                ),
            )
        )
    return checks


def receivables_checks(
    body: Mapping[str, Any], want: ExpectedStatements, unit_ids: Mapping[str, str]
) -> list[Check]:
    """Owners' balances by age against the oracle: every unit's four ages,
    their sum and what it has paid ahead, with no unit on one side only;
    the totals and the two counts; and that the statement agrees with the
    books."""
    wanted = {
        unit_ids[unit]: (*_aged(row.owed), row.prepaid_cents)
        for unit, row in want.receivables.items()
    }
    found = {
        str(item["unit"]["id"]): (*_ages(item), item["prepaid_cents"])
        for item in body["items"]
    }
    # Each row: the four ages, what is owed, which is their sum, and what
    # is prepaid. The totals and the two counts are worked out from them.
    totals = _sum(list(wanted.values()), len(AGE_COLUMNS) + 2)
    owed, prepaid = len(AGE_COLUMNS), len(AGE_COLUMNS) + 1
    return [
        _same_rows("owners' balances by unit", wanted, found),
        _equal(
            "owners' balances totals",
            totals,
            (*_ages(body["totals"]), body["totals"]["prepaid_cents"]),
        ),
        _equal(
            "units owing and in credit",
            (
                sum(1 for row in wanted.values() if row[owed] > 0),
                sum(1 for row in wanted.values() if row[prepaid] > 0),
            ),
            (body["units_owing"], body["units_in_credit"]),
        ),
        _equal(
            "receivable and prepaid accounts",
            (
                want.position.balances["assessments_receivable"],
                want.position.balances["prepaid_assessments"],
            ),
            (body["receivable_account_cents"], body["prepaid_account_cents"]),
        ),
        # Agreement with the books by the statement's own figures, as the
        # page shows it.
        Check(
            "owners' balances agree with the books",
            body["totals"]["owed_cents"] == body["receivable_account_cents"]
            and body["totals"]["prepaid_cents"] == body["prepaid_account_cents"],
            "the totals owed and prepaid equal to the two control accounts",
            f"owed {body['totals']['owed_cents']} against "
            f"{body['receivable_account_cents']}, prepaid "
            f"{body['totals']['prepaid_cents']} against "
            f"{body['prepaid_account_cents']}",
        ),
    ]


def payables_checks(
    body: Mapping[str, Any], want: ExpectedStatements, vendor_ids: Mapping[str, str]
) -> list[Check]:
    """Vendors' bills by age against the oracle, fund by fund: every
    vendor's four ages and their sum, with no vendor on one side only; the
    fund's totals and its payable account; and that the fund agrees with
    the books."""
    funds = {fund["code"]: fund for fund in body["funds"]}
    checks = [_equal("vendors' bills funds", list(FUNDS), list(funds))]
    for fund_code in FUNDS:
        wanted = {
            vendor_ids[vendor]: _aged(aged)
            for vendor, aged in want.payables[fund_code].items()
        }
        fund = funds.get(fund_code)
        if fund is None:
            checks.append(
                Check(f"{fund_code} vendors' bills", False, "a fund", "no such fund")
            )
            continue
        found = {str(item["vendor"]["id"]): _ages(item) for item in fund["items"]}
        checks += [
            _same_rows(f"{fund_code} vendors' bills by vendor", wanted, found),
            _equal(
                f"{fund_code} vendors' bills totals",
                _sum(list(wanted.values()), len(AGE_COLUMNS) + 1),
                _ages(fund["totals"]),
            ),
            _equal(
                f"{fund_code} payable account",
                want.position.balances[PAYABLE_ROLE_OF[fund_code]],
                fund["payable_account_cents"],
            ),
            Check(
                f"{fund_code} vendors' bills agree with the books",
                fund["totals"]["owed_cents"] == fund["payable_account_cents"],
                "the total owed equal to the payable account",
                f"{fund['totals']['owed_cents']} against "
                f"{fund['payable_account_cents']}",
            ),
        ]
    return checks


def budget_checks(
    association_id: UUID,
    income: Mapping[str, Any],
    monthly: Mapping[str, int],
    year: int,
) -> list[Check]:
    """The budget stored for the period's fiscal year has exactly the
    sixteen accounts and twelve months of the oracle's own copy of the
    rule, with its amounts, which are `monthly`, and was adopted on the
    year's first day. And the ledger's own check of its budgets reports
    nothing."""
    first_month = date(year, 1, 1)
    wanted = sorted(
        (role, f"{year}-{month:02d}", cents)
        for role, cents in monthly.items()
        for month in range(1, 13)
    )
    found = sorted(
        (role, month.isoformat()[:7], cents)
        for role, month, cents in BudgetLine.objects.filter(
            association_id=association_id, budget__first_month=first_month
        ).values_list("account__role", "month", "amount_cents")
    )
    problems = budget_problems(association_id)
    return [
        _equal(
            f"budget adopted for {year}",
            {"first_month": f"{year}-01", "adopted_on": first_month},
            "no budget" if income["budget"] is None else income["budget"],
        ),
        _same_list(f"budget lines of {year}", wanted, found),
        Check(
            "budget_problems",
            not problems,
            "no problem",
            f"{len(problems)} problems, the first: {problems[0]}"
            if problems
            else "no problem",
        ),
    ]


def statement_checks(
    target: Target, period: str, want: ExpectedStatements, monthly: Mapping[str, int]
) -> tuple[list[Check], float]:
    """Every check of the four statements of the association for the
    month, for the company that is set, and the seconds computing the four
    took. `want` is the oracle's leaves and `monthly` the oracle's own copy
    of the budget for the period's year."""
    association_id = UUID(target.association_id)
    first_day, _ = month_span(period)
    started = monotonic()
    bodies = {
        name: statement(association_id, first_day) for name, statement in STATEMENTS
    }
    elapsed = monotonic() - started

    checks = [
        Check(
            f"{name} of {period}",
            bodies[name] is not None,
            "a statement",
            "a statement" if bodies[name] is not None else "no period for that month",
        )
        for name, _ in STATEMENTS
    ]
    position, income, receivables, payables = (bodies[name] for name, _ in STATEMENTS)
    if position is None or income is None or receivables is None or payables is None:
        return checks, elapsed
    codes = dict(
        Account.objects.filter(association_id=association_id).values_list(
            "role", "code"
        )
    )
    ids = target.id_map
    checks += income_checks(income, want, codes)
    checks += position_checks(position, want, codes)
    checks += receivables_checks(receivables, want, ids["units"])
    checks += payables_checks(payables, want, ids["vendors"])
    checks += budget_checks(association_id, income, monthly, first_day.year)
    return checks, elapsed


class Command(BaseCommand):
    help = (
        "Check the four statements of one month of one association of the "
        "world in a folder: every figure of the balance sheet, the income "
        "statement against the budget, owners' balances by age and "
        "vendors' bills by age is what world.json and events.jsonl alone "
        "give, with no account, unit or vendor on one side only, and every "
        "total is the sum of those figures; every fund is in balance; both "
        "aging statements agree with the books; the budget stored for the "
        "period's fiscal year is the one the same two files give; and the "
        "ledger's check of its budgets reports nothing. "
        "--max-seconds also checks that computing the four statements took "
        "less than that. Prints every check and exits 1 if one fails."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)
        parser.add_argument("--max-seconds", type=float, default=None)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        period: str = options["period"]
        if not _MONTH.fullmatch(period):
            raise CommandError(f"{period!r} is not a month written YYYY-MM")
        events_path = folder / EVENTS_FILE
        try:
            target = read_target(folder, options["association"])
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        if not events_path.exists():
            raise CommandError(f"{events_path} does not exist; run generate_world")

        try:
            # A list, and only this association's events: the oracle reads
            # them for more than one date.
            events = [
                event
                for event in read_events(events_path)
                if event["association"] == target.association_key
            ]
            want = expected_statements(
                target.world, events, target.association_key, period
            )
            monthly = oracle_budget(
                target.world, target.association_key, int(period[:4])
            )
        except ValueError as exc:
            raise CommandError(f"{events_path} does not parse: {exc}") from exc
        except KeyError as exc:
            raise CommandError(
                f"{folder} holds no {exc.args[0]} for {target.association_key}: the "
                f"statements of {period} cannot be worked out"
            ) from exc
        try:
            with transaction.atomic():
                set_company(target.company_id)
                checks, elapsed = statement_checks(target, period, want, monthly)
        except KeyError as exc:
            # A unit or a vendor of the events that the loader never made.
            raise CommandError(
                f"{exc.args[0]} is not in {folder / ID_MAP_FILE}; run load_world"
            ) from exc
        if options["max_seconds"] is not None:
            max_seconds: float = options["max_seconds"]
            checks.append(
                Check(
                    "statements elapsed_seconds",
                    elapsed < max_seconds,
                    f"below {max_seconds:g}",
                    f"{elapsed:.3f}",
                )
            )

        for check in checks:
            self.stdout.write(check.line())
        failed = sum(1 for check in checks if not check.holds)
        name = f"{target.association_key} {period}"
        if failed:
            raise CommandError(f"{name}: {failed} of {len(checks)} checks failed")
        self.stdout.write(f"{name}: all {len(checks)} checks hold")
