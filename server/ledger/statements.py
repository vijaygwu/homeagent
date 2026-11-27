"""The four statements a board reads: a balance sheet and an income
statement by fund against the budget, owners' balances by age, and vendors'
bills by age.

This module holds the SQL, returns each statement as a plain dictionary,
and holds no endpoint: the endpoints of `statements_api.py` and
`manage.py verify_statements` call the same four functions. Each takes an
association and the first day of a month, runs exactly one SQL statement,
so that a statement is one moment of the database even at READ COMMITTED,
and returns the body, or None when the association has no period for that
month. Nothing here changes a row, and nothing here checks that a figure
is small enough to send: that is the endpoint's check, on the body.

In what follows `P` is the month asked for, `D` its last day and `S` the
first day of `P`'s fiscal year: the latest month, not after `P`, whose
number is the association's `fiscal_year_start_month`. `S` is calendar
arithmetic and may be before the ledger's first month. A line counts on its
entry's `entry_date`.

One kind of entry is the exception: `year_end`, the entry that closes a
fiscal year. It is dated the first day of the next fiscal year, since
nothing posts into the closed months of the year it closes, and it carries
that year's revenue less its expenses into the fund balance accounts. A
line of a `year_end` entry counts as before the fiscal year it is dated in.
So the income statement leaves it out of every figure, and the balance
sheet counts it, once the month's last day has reached its date, with the
lines dated before the fiscal year. Closing a year therefore changes no
statement of that year or of an earlier one, and in a later one it moves
the earlier years' result out of "results of earlier years" and into the
fund balance account. No total moves.

A figure is a signed whole number of cents on the natural side of its
section: debits less credits for an asset or an expense, credits less
debits for a liability, a fund balance or revenue. A negative figure is a
real thing the reader must see, such as a loss.

Funds are in code order and accounts in code order, and every account of
the chart of the kinds a statement lists is in it, with zeros when it has
no line. Units are in label order and vendors in name order, both by code
point, and then by id.
"""

import datetime
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from django.db import connection

from ledger.api import period_out

# The months of a fiscal year.
FISCAL_YEAR_MONTHS = 12

# The five figures of a row of the income statement, and the columns of the
# two aging statements, in the order the statements below return them.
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

# The association and the period every statement starts with, and `S`. No
# row means no such association, ledger or period: every statement below
# starts from this one row, so it then returns no row at all.
_HEAD_SQL = """
WITH head AS (
  SELECT s.id AS association_id, s.name AS association_name,
         p.first_day, p.last_day, p.status, p.closed_at,
         make_date(
           EXTRACT(YEAR FROM p.first_day)::int
             - CASE WHEN EXTRACT(MONTH FROM p.first_day)
                         < s.fiscal_year_start_month
                    THEN 1 ELSE 0 END,
           s.fiscal_year_start_month, 1) AS year_start
  FROM ledger_period p
  JOIN association s ON s.id = p.association_id
  WHERE p.association_id = %s AND p.first_day = %s
)"""
_HEAD_COLUMNS = (
    "h.association_id, h.association_name, h.first_day, h.last_day, h.status, "
    "h.closed_at"
)
# How many columns of every row are the head's.
_HEAD_WIDTH = 6

# One row per revenue and expense account. `actual` is each account's lines
# dated in the fiscal year up to `D`, and of those the lines dated in `P`,
# without the lines of a `year_end` entry, which are in no figure;
# `plan` is each account's amounts in the budget whose first month is `S`:
# for `P`, for the months from `S` to `P`, and for all twelve. The budget
# itself is on every row, or null when there is none for that year.
_INCOME_STATEMENT_SQL = (
    _HEAD_SQL
    + """,
actual AS (
  SELECT l.account_id,
         SUM(l.amount_cents) FILTER (
           WHERE e.entry_date >= h.first_day) AS month_cents,
         SUM(l.amount_cents) AS year_cents
  FROM head h
  JOIN journal_line l ON l.association_id = h.association_id
  JOIN journal_entry e ON e.id = l.entry_id
  WHERE e.entry_date BETWEEN h.year_start AND h.last_day
    AND e.kind <> 'year_end'
  GROUP BY l.account_id
),
plan AS (
  SELECT bl.account_id,
         SUM(bl.amount_cents) FILTER (
           WHERE bl.month = h.first_day) AS month_cents,
         SUM(bl.amount_cents) FILTER (
           WHERE bl.month <= h.first_day) AS year_cents,
         SUM(bl.amount_cents) AS annual_cents
  FROM head h
  JOIN ledger_budget b
    ON b.association_id = h.association_id AND b.first_month = h.year_start
  JOIN ledger_budget_line bl ON bl.budget_id = b.id
  GROUP BY bl.account_id
)
SELECT """
    + _HEAD_COLUMNS
    + """,
       h.year_start, b.first_month, b.adopted_on,
       f.code, f.name, a.code, a.name, a.type,
       (CASE a.type WHEN 'revenue' THEN -1 ELSE 1 END
         * COALESCE(x.month_cents, 0))::bigint,
       COALESCE(y.month_cents, 0)::bigint,
       (CASE a.type WHEN 'revenue' THEN -1 ELSE 1 END
         * COALESCE(x.year_cents, 0))::bigint,
       COALESCE(y.year_cents, 0)::bigint,
       COALESCE(y.annual_cents, 0)::bigint
FROM head h
LEFT JOIN ledger_budget b
  ON b.association_id = h.association_id AND b.first_month = h.year_start
LEFT JOIN ledger_fund f ON f.association_id = h.association_id
LEFT JOIN ledger_account a
  ON a.fund_id = f.id AND a.type IN ('revenue', 'expense')
LEFT JOIN actual x ON x.account_id = a.id
LEFT JOIN plan y ON y.account_id = a.id
ORDER BY f.code, a.code
"""
)

# One row per account of the chart, with the signed sum of its lines dated
# before `S`, and of its lines dated from `S` to `D`. Together they are its
# balance as of `D`. A line of a `year_end` entry dated by `D` is in the
# first sum, whatever its date, and never in the second.
_BALANCE_SHEET_SQL = (
    _HEAD_SQL
    + """
SELECT """
    + _HEAD_COLUMNS
    + """,
       h.year_start, f.code, f.name, a.code, a.name, a.type,
       COALESCE(SUM(l.amount_cents) FILTER (
         WHERE e.entry_date < h.year_start
            OR (e.kind = 'year_end' AND e.entry_date <= h.last_day)), 0)::bigint,
       COALESCE(SUM(l.amount_cents) FILTER (
         WHERE e.entry_date BETWEEN h.year_start AND h.last_day
           AND e.kind <> 'year_end'), 0)::bigint
FROM head h
LEFT JOIN ledger_fund f ON f.association_id = h.association_id
LEFT JOIN ledger_account a ON a.fund_id = f.id
LEFT JOIN journal_line l
  ON l.association_id = a.association_id AND l.account_id = a.id
LEFT JOIN journal_entry e ON e.id = l.entry_id
GROUP BY """
    + _HEAD_COLUMNS
    + """,
         h.year_start, f.code, f.name, a.code, a.name, a.type
ORDER BY f.code, a.code
"""
)

# One row per unit that owes or is in credit as of `D`, or one row with no
# unit when none does. A charge counts if it is due by `D`, for its amount
# less its applications effective by `D`, at the age of its due date. A
# payment counts if it was received by `D`, for its amount less its
# applications effective by `D`. `control` is the natural balance as of `D`
# of the receivable and of the prepaid account, on every row.
_RECEIVABLES_AGING_SQL = (
    _HEAD_SQL
    + """,
control AS (
  SELECT COALESCE(SUM(l.amount_cents) FILTER (
           WHERE a.role = 'assessments_receivable'), 0)::bigint
           AS receivable_cents,
         COALESCE(-SUM(l.amount_cents) FILTER (
           WHERE a.role = 'prepaid_assessments'), 0)::bigint AS prepaid_cents
  FROM head h
  JOIN ledger_account a ON a.association_id = h.association_id
    AND a.role IN ('assessments_receivable', 'prepaid_assessments')
  JOIN journal_line l
    ON l.association_id = a.association_id AND l.account_id = a.id
  JOIN journal_entry e ON e.id = l.entry_id
  WHERE e.entry_date <= h.last_day
),
charge_applied AS (
  SELECT x.charge_id, SUM(x.amount_cents) AS cents
  FROM head h
  JOIN owner_application x ON x.association_id = h.association_id
  WHERE x.effective_date <= h.last_day
  GROUP BY x.charge_id
),
payment_applied AS (
  SELECT x.payment_id, SUM(x.amount_cents) AS cents
  FROM head h
  JOIN owner_application x ON x.association_id = h.association_id
  WHERE x.effective_date <= h.last_day
  GROUP BY x.payment_id
),
owed AS (
  SELECT c.unit_id,
         SUM(c.amount_cents - COALESCE(ca.cents, 0)) FILTER (
           WHERE h.last_day - c.due_date <= 30) AS days_0_30,
         SUM(c.amount_cents - COALESCE(ca.cents, 0)) FILTER (
           WHERE h.last_day - c.due_date BETWEEN 31 AND 60) AS days_31_60,
         SUM(c.amount_cents - COALESCE(ca.cents, 0)) FILTER (
           WHERE h.last_day - c.due_date BETWEEN 61 AND 90) AS days_61_90,
         SUM(c.amount_cents - COALESCE(ca.cents, 0)) FILTER (
           WHERE h.last_day - c.due_date > 90) AS days_over_90
  FROM head h
  JOIN owner_charge c ON c.association_id = h.association_id
  LEFT JOIN charge_applied ca ON ca.charge_id = c.id
  WHERE c.due_date <= h.last_day
  GROUP BY c.unit_id
),
credit AS (
  SELECT y.unit_id,
         SUM(y.amount_cents - COALESCE(pa.cents, 0)) AS cents
  FROM head h
  JOIN owner_payment y ON y.association_id = h.association_id
  LEFT JOIN payment_applied pa ON pa.payment_id = y.id
  WHERE y.received_date <= h.last_day
  GROUP BY y.unit_id
),
units AS (
  SELECT u.id, u.label,
         COALESCE(o.days_0_30, 0)::bigint AS days_0_30,
         COALESCE(o.days_31_60, 0)::bigint AS days_31_60,
         COALESCE(o.days_61_90, 0)::bigint AS days_61_90,
         COALESCE(o.days_over_90, 0)::bigint AS days_over_90,
         COALESCE(c.cents, 0)::bigint AS prepaid
  FROM head h
  JOIN unit u ON u.association_id = h.association_id
  LEFT JOIN owed o ON o.unit_id = u.id
  LEFT JOIN credit c ON c.unit_id = u.id
  WHERE COALESCE(o.days_0_30, 0) <> 0 OR COALESCE(o.days_31_60, 0) <> 0
     OR COALESCE(o.days_61_90, 0) <> 0 OR COALESCE(o.days_over_90, 0) <> 0
     OR COALESCE(c.cents, 0) <> 0
)
SELECT """
    + _HEAD_COLUMNS
    + """,
       k.receivable_cents, k.prepaid_cents,
       u.id, u.label, u.days_0_30, u.days_31_60, u.days_61_90,
       u.days_over_90, u.prepaid
FROM head h
CROSS JOIN control k
LEFT JOIN units u ON true
ORDER BY u.label COLLATE "C", u.id
"""
)

# One row per fund and vendor with an unpaid bill of that fund as of `D`,
# or one row with no vendor for a fund that owes nothing. A bill is unpaid
# if it is dated by `D` and has no payment dated by `D`; its fund is the
# fund of its expense account, and its age is counted from its invoice
# date. `payable` is the natural balance as of `D` of each fund's payable
# account.
_PAYABLES_AGING_SQL = (
    _HEAD_SQL
    + """,
payable AS (
  SELECT a.fund_id, COALESCE(-SUM(l.amount_cents), 0)::bigint AS cents
  FROM head h
  JOIN ledger_account a ON a.association_id = h.association_id
    AND a.role IN ('operating_payable', 'reserve_payable')
  JOIN journal_line l
    ON l.association_id = a.association_id AND l.account_id = a.id
  JOIN journal_entry e ON e.id = l.entry_id
  WHERE e.entry_date <= h.last_day
  GROUP BY a.fund_id
),
unpaid AS (
  SELECT x.fund_id, b.vendor_id,
         SUM(b.amount_cents) FILTER (
           WHERE h.last_day - b.invoice_date <= 30) AS days_0_30,
         SUM(b.amount_cents) FILTER (
           WHERE h.last_day - b.invoice_date BETWEEN 31 AND 60) AS days_31_60,
         SUM(b.amount_cents) FILTER (
           WHERE h.last_day - b.invoice_date BETWEEN 61 AND 90) AS days_61_90,
         SUM(b.amount_cents) FILTER (
           WHERE h.last_day - b.invoice_date > 90) AS days_over_90
  FROM head h
  JOIN vendor_bill b ON b.association_id = h.association_id
  JOIN ledger_account x ON x.id = b.expense_account_id
  WHERE b.invoice_date <= h.last_day
    AND NOT EXISTS (
      SELECT 1 FROM vendor_payment vp
      WHERE vp.bill_id = b.id AND vp.paid_date <= h.last_day)
  GROUP BY x.fund_id, b.vendor_id
)
SELECT """
    + _HEAD_COLUMNS
    + """,
       f.code, f.name, COALESCE(k.cents, 0)::bigint,
       v.id, v.name,
       COALESCE(u.days_0_30, 0)::bigint, COALESCE(u.days_31_60, 0)::bigint,
       COALESCE(u.days_61_90, 0)::bigint, COALESCE(u.days_over_90, 0)::bigint
FROM head h
LEFT JOIN ledger_fund f ON f.association_id = h.association_id
LEFT JOIN payable k ON k.fund_id = f.id
LEFT JOIN unpaid u ON u.fund_id = f.id
LEFT JOIN vendor v ON v.id = u.vendor_id
ORDER BY f.code, v.name COLLATE "C", v.id
"""
)


def _rows(
    sql: str, association_id: UUID, first_day: datetime.date
) -> list[tuple[Any, ...]]:
    """Run the one statement of a statement of account."""
    with connection.cursor() as cursor:
        cursor.execute(sql, [association_id, first_day])
        return list(cursor.fetchall())


def _head(row: Sequence[Any]) -> dict[str, Any]:
    """What every body starts with: the association and the period, the
    same object the trial balance returns."""
    association_id, association_name, first_day, last_day, status, closed_at = row[
        :_HEAD_WIDTH
    ]
    return {
        "association": {"id": association_id, "name": association_name},
        "period": period_out(first_day, last_day, status, closed_at),
    }


def _month_label(day: datetime.date) -> str:
    """A month written YYYY-MM."""
    return day.isoformat()[:7]


def _fiscal_year(year_start: datetime.date) -> dict[str, str]:
    """A fiscal year, named by its first month, with its twelfth."""
    months = year_start.year * 12 + (year_start.month - 1) + FISCAL_YEAR_MONTHS - 1
    last = datetime.date(months // 12, months % 12 + 1, 1)
    return {"first_month": _month_label(year_start), "last_month": _month_label(last)}


def _figures(names: Sequence[str]) -> dict[str, int]:
    return dict.fromkeys(names, 0)


def _add(total: dict[str, int], figures: dict[str, int]) -> None:
    """Add each figure of `figures` into the figure of the same name."""
    for name in total:
        total[name] += figures[name]


def income_statement(
    association_id: UUID, first_day: datetime.date
) -> dict[str, Any] | None:
    """The income statement by fund for the month that starts on
    `first_day`: for each revenue account and then each expense account,
    the month and the year so far against the budget whose first month is
    `S`, with each fund's revenue, expenses and their difference."""
    rows = _rows(_INCOME_STATEMENT_SQL, association_id, first_day)
    if not rows:
        return None
    year_start, budget_first_month, adopted_on = rows[0][_HEAD_WIDTH : _HEAD_WIDTH + 3]
    funds: dict[str, dict[str, Any]] = {}
    for row in rows:
        fund_code, fund_name, code, name, account_type, *five = row[_HEAD_WIDTH + 3 :]
        if fund_code is None:
            continue
        fund = funds.setdefault(
            fund_code,
            {
                "code": fund_code,
                "name": fund_name,
                "revenue_accounts": [],
                "expense_accounts": [],
                "revenue": _figures(INCOME_FIGURES),
                "expenses": _figures(INCOME_FIGURES),
                "net": _figures(INCOME_FIGURES),
            },
        )
        if code is None:
            continue
        figures = dict(zip(INCOME_FIGURES, five, strict=True))
        accounts, total = (
            ("revenue_accounts", "revenue")
            if account_type == "revenue"
            else ("expense_accounts", "expenses")
        )
        fund[accounts].append({"code": code, "name": name, **figures})
        _add(fund[total], figures)
    for fund in funds.values():
        # Net income is revenue less expenses, figure by figure.
        fund["net"] = {
            name: fund["revenue"][name] - fund["expenses"][name]
            for name in INCOME_FIGURES
        }
    return {
        **_head(rows[0]),
        "fiscal_year": _fiscal_year(year_start),
        "budget": (
            None
            if budget_first_month is None
            else {
                "first_month": _month_label(budget_first_month),
                "adopted_on": adopted_on,
            }
        ),
        "funds": list(funds.values()),
    }


def balance_sheet(
    association_id: UUID, first_day: datetime.date
) -> dict[str, Any] | None:
    """The balance sheet by fund as of the last day of the month that
    starts on `first_day`: each fund's assets, its liabilities, and its
    fund balance in three parts: the fund balance accounts, revenue less
    expenses of every month before the fiscal year, and revenue less
    expenses of the year so far.

    A line of a `year_end` entry, which closes a fiscal year and is dated
    the first day of the next, counts as before the fiscal year it is dated
    in, once the month's last day has reached its date. So in a month of
    the year after a closed one the second part is zero and the fund
    balance accounts hold the earlier years' result; while an earlier year
    is not closed, its result stays in the second part. The three parts add
    up to the same figure either way."""
    rows = _rows(_BALANCE_SHEET_SQL, association_id, first_day)
    if not rows:
        return None
    year_start = rows[0][_HEAD_WIDTH]
    funds: dict[str, dict[str, Any]] = {}
    for row in rows:
        (
            fund_code,
            fund_name,
            code,
            name,
            account_type,
            before_year,
            in_year,
        ) = row[_HEAD_WIDTH + 1 :]
        if fund_code is None:
            continue
        fund = funds.setdefault(
            fund_code,
            {
                "code": fund_code,
                "name": fund_name,
                "assets": [],
                "total_assets_cents": 0,
                "liabilities": [],
                "total_liabilities_cents": 0,
                "fund_balance": {
                    "accounts": [],
                    "prior_years_net_cents": 0,
                    "net_income_ytd_cents": 0,
                    "end_cents": 0,
                },
                "total_liabilities_and_fund_balance_cents": 0,
            },
        )
        if code is None:
            continue
        fund_balance = fund["fund_balance"]
        if account_type == "asset":
            # Debits less credits.
            amount = before_year + in_year
            fund["assets"].append({"code": code, "name": name, "amount_cents": amount})
            fund["total_assets_cents"] += amount
        elif account_type == "liability":
            # Credits less debits, here and below.
            amount = -(before_year + in_year)
            fund["liabilities"].append(
                {"code": code, "name": name, "amount_cents": amount}
            )
            fund["total_liabilities_cents"] += amount
        elif account_type == "equity":
            amount = -(before_year + in_year)
            fund_balance["accounts"].append(
                {"code": code, "name": name, "amount_cents": amount}
            )
            fund_balance["end_cents"] += amount
        else:
            # Revenue less expenses is the credits less the debits of both
            # kinds of account: before the year, and in it so far. A year
            # that is closed has left nothing in the first: its closing
            # entry's lines are counted there and bring it to zero.
            fund_balance["prior_years_net_cents"] -= before_year
            fund_balance["net_income_ytd_cents"] -= in_year
            fund_balance["end_cents"] -= before_year + in_year
    for fund in funds.values():
        fund["total_liabilities_and_fund_balance_cents"] = (
            fund["total_liabilities_cents"] + fund["fund_balance"]["end_cents"]
        )
    return {
        **_head(rows[0]),
        "fiscal_year": _fiscal_year(year_start),
        "funds": list(funds.values()),
    }


def _aged(ages: Sequence[int]) -> dict[str, int]:
    """The four age columns and their sum."""
    return {**dict(zip(AGE_COLUMNS, ages, strict=True)), "owed_cents": sum(ages)}


def receivables_aging(
    association_id: UUID, first_day: datetime.date
) -> dict[str, Any] | None:
    """Owners' balances by age as of the last day of the month that starts
    on `first_day`: one row for each unit that has an open charge or
    unapplied money, the totals, how many units owe and how many are in
    credit, and the two control accounts the totals should equal."""
    rows = _rows(_RECEIVABLES_AGING_SQL, association_id, first_day)
    if not rows:
        return None
    receivable_cents, prepaid_cents = rows[0][_HEAD_WIDTH : _HEAD_WIDTH + 2]
    columns = (*AGE_COLUMNS, "owed_cents", "prepaid_cents")
    items = []
    totals = _figures(columns)
    for row in rows:
        unit_id, label, *ages, prepaid = row[_HEAD_WIDTH + 2 :]
        if unit_id is None:
            continue
        figures = {**_aged(ages), "prepaid_cents": prepaid}
        items.append({"unit": {"id": unit_id, "label": label}, **figures})
        _add(totals, figures)
    return {
        **_head(rows[0]),
        "items": items,
        "totals": totals,
        "units_owing": sum(1 for item in items if item["owed_cents"] > 0),
        "units_in_credit": sum(1 for item in items if item["prepaid_cents"] > 0),
        "receivable_account_cents": receivable_cents,
        "prepaid_account_cents": prepaid_cents,
    }


def payables_aging(
    association_id: UUID, first_day: datetime.date
) -> dict[str, Any] | None:
    """Vendors' bills by age as of the last day of the month that starts
    on `first_day`: for each fund, one row for each vendor with an unpaid
    bill of that fund, the fund's totals, and the fund's payable account,
    which the total owed should equal."""
    rows = _rows(_PAYABLES_AGING_SQL, association_id, first_day)
    if not rows:
        return None
    columns = (*AGE_COLUMNS, "owed_cents")
    funds: dict[str, dict[str, Any]] = {}
    for row in rows:
        fund_code, fund_name, payable_cents, vendor_id, vendor_name, *ages = row[
            _HEAD_WIDTH:
        ]
        if fund_code is None:
            continue
        fund = funds.setdefault(
            fund_code,
            {
                "code": fund_code,
                "name": fund_name,
                "items": [],
                "totals": _figures(columns),
                "payable_account_cents": payable_cents,
            },
        )
        if vendor_id is None:
            continue
        figures = _aged(ages)
        fund["items"].append(
            {"vendor": {"id": vendor_id, "name": vendor_name}, **figures}
        )
        _add(fund["totals"], figures)
    return {**_head(rows[0]), "funds": list(funds.values())}
