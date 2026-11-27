"""What a board packet holds: the value saved as `board_packet.content`.

`build_content` reads a closed month and returns a JSON object of eight
keys, the shape `content_version` 1 names:

- `balance_sheet`, `income_statement`, `receivables_aging` and
  `payables_aging`: what the function of that name in
  `ledger/statements.py` returns for the month, unchanged;
- `cash_accounts`: the cash account of each fund;
- `bank_accounts`: each bank account opened by the month's last day, with
  its reconciliation for the month as the reconciliation endpoint answers
  it, less the statement's lines, the association and the period;
- `payments`: the payments made to vendors in the month;
- `summary`: worked out from the seven above and from nothing else, so that
  it cannot disagree with them.

Every amount is a whole number of cents, signed as the statement it comes
from signs it. An id is lowercase text, a date is YYYY-MM-DD and a time is
ISO 8601 in UTC with six microsecond digits, as the endpoints write them.

The month is closed, so no amount of any part can change, and the parts are
read by separate statements and still give the amounts of one state of the
books. Nothing here changes a row.

A packet says "In balance" for every bank account. So this module refuses
to build one on trust: a bank account with no statement or no
reconciliation, a difference that is not zero, a reconciliation that the
books have moved away from, a fund with no cash account, and a figure too
large for a browser to read each raise `PacketContentError`. A closed month
has none of them. Raised inside the command, it ends the call as `failed`
and no packet is stored.
"""

import datetime
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from django.db import connection

from ledger import statements
from ledger.api import (
    MAX_SAFE_CENTS,
    largest_magnitude,
    reconciliation_body,
    reconciliation_view,
)
from ledger.cash import CASH_ROLES
from ledger.models import Account, BankAccount, Fund, Period

# The four statements a packet holds, each under the name of the function
# of `ledger/statements.py` that computes it.
STATEMENT_KEYS = (
    "balance_sheet",
    "income_statement",
    "receivables_aging",
    "payables_aging",
)
# Every key of the content, in the order the packet shows its parts.
CONTENT_KEYS = (
    *STATEMENT_KEYS,
    "cash_accounts",
    "bank_accounts",
    "payments",
    "summary",
)


class PacketContentError(Exception):
    """A closed month's content is not what a packet may hold."""


def plain(value: Any) -> Any:
    """`value` as plain JSON data: an id as lowercase text and a date as
    YYYY-MM-DD, the way the endpoints write them. Anything that is not an
    id, a date, text, a whole number, a boolean, null, a list or an object
    is refused: money is never a float, and a time is already text."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    raise TypeError(f"not JSON data: {type(value).__name__}")


def cash_accounts(association_id: UUID) -> list[dict[str, Any]]:
    """The cash account of each fund of the association, by the roles of
    `CASH_ROLES`, in fund code order."""
    items = []
    for fund in Fund.objects.filter(association_id=association_id).order_by("code"):
        role = CASH_ROLES.get(fund.code)
        account = (
            None
            if role is None
            else Account.objects.filter(fund_id=fund.id, role=role).first()
        )
        if account is None:
            raise PacketContentError(f"the {fund.code} fund has no cash account")
        items.append(
            {
                "fund": {"code": fund.code, "name": fund.name},
                "account": {"code": account.code, "name": account.name},
            }
        )
    return items


def bank_accounts(association_id: UUID, period: Period) -> list[dict[str, Any]]:
    """Each bank account of the association opened on or before the month's
    last day, in the order of their cash accounts' codes, with its
    reconciliation for the month.

    The account and the fund are read here, by this query, and the rest is
    what the reconciliation endpoint answers for the account and the month,
    built by the function that endpoint builds its answer with.
    """
    accounts = (
        BankAccount.objects.filter(
            association_id=association_id, opened_on__lte=period.last_day
        )
        .select_related("association", "cash_account__fund")
        .order_by("cash_account__code", "id")
    )
    items = []
    for account in accounts:
        body = reconciliation_body(reconciliation_view(account, period))
        statement = body["statement"]
        difference = body["difference_cents"]
        reconciliation = body["reconciliation"]
        # A closed month has all three, a difference of zero and a
        # reconciliation the books still agree with. The packet prints "In
        # balance" for the account, so each is required here and not taken
        # on trust.
        if statement is None or difference is None or reconciliation is None:
            raise PacketContentError(f"{account.name} is not reconciled for the month")
        if difference != 0:
            raise PacketContentError(f"{account.name} is out of balance")
        if reconciliation["current"] is not True:
            raise PacketContentError(f"{account.name} needs reconciling again")
        cash_account = account.cash_account
        items.append(
            {
                "bank_account": body["bank_account"],
                "account": {"code": cash_account.code, "name": cash_account.name},
                "fund": {
                    "code": cash_account.fund.code,
                    "name": cash_account.fund.name,
                },
                "statement": {
                    "opening_balance_cents": statement["opening_balance_cents"],
                    "closing_balance_cents": statement["closing_balance_cents"],
                },
                "ledger_balance_cents": body["ledger_balance_cents"],
                "deposits_in_transit": body["deposits_in_transit"],
                "outstanding_payments": body["outstanding_payments"],
                "difference_cents": difference,
                "reconciliation": reconciliation,
            }
        )
    return items


# The payments made to vendors in the month, oldest first; on one day by the
# vendor's name and then the bill's invoice number, both by code point as
# the statements order names, and then by the payment's id. The fund is the
# fund of the cash account the payment left.
_PAYMENTS_SQL = """
SELECT p.paid_date, v.id, v.name, b.invoice_number, f.code, f.name,
       p.method, p.check_number, p.reference, p.amount_cents
FROM vendor_payment p
JOIN vendor v ON v.id = p.vendor_id
JOIN vendor_bill b ON b.id = p.bill_id
JOIN ledger_account a ON a.id = p.cash_account_id
JOIN ledger_fund f ON f.id = a.fund_id
WHERE p.association_id = %s AND p.paid_date BETWEEN %s AND %s
ORDER BY p.paid_date, v.name COLLATE "C", b.invoice_number COLLATE "C", p.id
"""


def payments(association_id: UUID, period: Period) -> list[dict[str, Any]]:
    """The vendor payments of the association whose `paid_date` is in the
    month."""
    with connection.cursor() as cursor:
        cursor.execute(
            _PAYMENTS_SQL, [association_id, period.first_day, period.last_day]
        )
        rows = cursor.fetchall()
    return [
        {
            "paid_date": paid_date,
            "vendor": {"id": vendor_id, "name": vendor_name},
            "invoice_number": invoice_number,
            "fund": {"code": fund_code, "name": fund_name},
            "method": method,
            "check_number": check_number,
            "reference": reference,
            "amount_cents": amount_cents,
        }
        for (
            paid_date,
            vendor_id,
            vendor_name,
            invoice_number,
            fund_code,
            fund_name,
            method,
            check_number,
            reference,
            amount_cents,
        ) in rows
    ]


def summarize(parts: Mapping[str, Any]) -> dict[str, Any]:
    """The summary on top of a packet, worked out from the other seven keys
    of its content and from nothing else.

    For each fund of the balance sheet, in its order: its cash, which is
    the amount, among the fund's assets, of the account `cash_accounts`
    names for it, whether or not a bank account stands behind it; its
    result of the month and of the year so far, and the budgeted result of
    the year so far, which are the fund's `net` of the income statement,
    the last being null when no budget was adopted; and its fund balance at
    the month's end. Then what owners owe and have paid ahead, what vendors
    are owed, with a vendor owed in two funds counted once, the payments
    made, and how many bank accounts the packet lists.
    """
    cash_codes = {
        item["fund"]["code"]: item["account"]["code"] for item in parts["cash_accounts"]
    }
    income = parts["income_statement"]
    budgeted = income["budget"] is not None
    results = {fund["code"]: fund["net"] for fund in income["funds"]}
    funds = []
    for fund in parts["balance_sheet"]["funds"]:
        code = fund["code"]
        if code not in cash_codes or code not in results:
            raise PacketContentError(
                f"the {code} fund has no cash account or no result"
            )
        cash = [
            account["amount_cents"]
            for account in fund["assets"]
            if account["code"] == cash_codes[code]
        ]
        if len(cash) != 1:
            raise PacketContentError(
                f"the {code} fund's cash is not on its balance sheet"
            )
        net = results[code]
        funds.append(
            {
                "code": code,
                "name": fund["name"],
                "cash_cents": cash[0],
                "net_income_month_cents": net["month_actual_cents"],
                "net_income_ytd_cents": net["ytd_actual_cents"],
                "budget_net_ytd_cents": net["ytd_budget_cents"] if budgeted else None,
                "fund_balance_cents": fund["fund_balance"]["end_cents"],
            }
        )
    receivables = parts["receivables_aging"]
    owed_to = parts["payables_aging"]["funds"]
    paid = parts["payments"]
    return {
        "funds": funds,
        "owners": {
            "units_owing": receivables["units_owing"],
            "owed_cents": receivables["totals"]["owed_cents"],
            "over_90_cents": receivables["totals"]["days_over_90_cents"],
            "units_in_credit": receivables["units_in_credit"],
            "prepaid_cents": receivables["totals"]["prepaid_cents"],
        },
        "vendors": {
            "vendors_owed": len(
                {item["vendor"]["id"] for fund in owed_to for item in fund["items"]}
            ),
            "owed_cents": sum(fund["totals"]["owed_cents"] for fund in owed_to),
            "over_90_cents": sum(
                fund["totals"]["days_over_90_cents"] for fund in owed_to
            ),
        },
        "payments": {
            "count": len(paid),
            "total_cents": sum(payment["amount_cents"] for payment in paid),
        },
        "bank": {"accounts": len(parts["bank_accounts"])},
    }


def build_content(association_id: UUID, period: Period) -> dict[str, Any]:
    """The content of a packet for `period`, a closed month of the
    association: the eight keys, as plain JSON data.

    Raises `PacketContentError` for a month a packet cannot be made of, and
    when the absolute value of a whole number anywhere in the content is
    above `MAX_SAFE_CENTS`, so that a packet nobody could open is never
    saved.
    """
    parts: dict[str, Any] = {}
    for key in STATEMENT_KEYS:
        # Looked up on each call, as the statements' endpoints do.
        body = getattr(statements, key)(association_id, period.first_day)
        if body is None:
            raise PacketContentError(f"the books have no {key} for the month")
        parts[key] = body
    parts["cash_accounts"] = cash_accounts(association_id)
    parts["bank_accounts"] = bank_accounts(association_id, period)
    parts["payments"] = payments(association_id, period)
    content: dict[str, Any] = plain(parts)
    content["summary"] = summarize(content)
    if largest_magnitude(content) > MAX_SAFE_CENTS:
        raise PacketContentError("a figure is too large")
    return content
