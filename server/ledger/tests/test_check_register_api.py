"""The check register of one month
(docs/specs/b1-the-boards-monthly-list.md, B1-1, B1-2 and the register's
part of B1-4 to B1-7): the money that left an association's cash accounts,
every credit of a cash account whatever posted it, held to the trial
balance of the same month.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, TwoCompanies, executed
from ledger import api as ledger_api
from ledger.api import MAX_SAFE_CENTS, CheckRegisterRow, check_register_rows
from ledger.models import BankLine
from ledger.tests.banking import (
    import_statement,
    open_account,
    record_item,
    transfer,
)
from ledger.tests.books import (
    Books,
    insert_entry,
    insert_line,
    new_association,
    new_books,
    run_sql,
)
from ledger.tests.closing import close
from ledger.tests.documents import bill, invoice_payload, new_vendor, pay
from ledger.tests.payments import approve, pay_bill
from tenancy.context import set_company
from tenancy.models import Vendor

MISSING = UUID("01960000-0000-7000-8000-00000000dead")
NOT_FOUND = {"detail": "not found"}
TOO_LARGE = {"detail": "figure too large"}
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
BODY_FIELDS = {"association", "period", "complete", "max_lines", "accounts"}
ACCOUNT_FIELDS = {"fund", "account", "bank_account", "count", "total_cents", "lines"}
LINE_FIELDS = {
    "id",
    "entry_date",
    "kind",
    "method",
    "check_number",
    "reference",
    "payee",
    "invoice_number",
    "description",
    "memo",
    "amount_cents",
}
OPERATING = {"code": "operating", "name": "Operating fund"}
RESERVE = {"code": "reserve", "name": "Reserve fund"}
OPERATING_CASH = {"code": "1000", "name": "Operating cash"}
RESERVE_CASH = {"code": "1500", "name": "Reserve cash"}


def _url(association_id: UUID | str) -> str:
    return f"/api/associations/{association_id}/check-register"


def _register(client: ApiClient, association_id: UUID, period: str) -> dict[str, Any]:
    """The register of a month, which must be answered, with the fields of
    every part of it held to the spec's."""
    response = client.get(_url(association_id), {"period": period})
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == BODY_FIELDS
    for account in body["accounts"]:
        assert set(account) == ACCOUNT_FIELDS
        for line in account["lines"]:
            assert set(line) == LINE_FIELDS
    return body


def _shown(account: dict[str, Any]) -> list[tuple[Any, ...]]:
    """An account's lines as the tests write them out: the day, the kind,
    the method, the number, the reference, the payee's name, the invoice
    number, the description, the memo and the amount."""
    return [
        (
            line["entry_date"],
            line["kind"],
            line["method"],
            line["check_number"],
            line["reference"],
            None if line["payee"] is None else line["payee"]["name"],
            line["invoice_number"],
            line["description"],
            line["memo"],
            line["amount_cents"],
        )
        for line in account["lines"]
    ]


def _trial_balance(
    client: ApiClient, association_id: UUID, period: str
) -> dict[str, tuple[int, int]]:
    """(debits, credits) of every account for a month, by code, as the
    trial balance gives them."""
    response = client.get(
        f"/api/associations/{association_id}/trial-balance", {"period": period}
    )
    assert response.status_code == 200, response.content
    return {
        account["code"]: (account["debit_cents"], account["credit_cents"])
        for fund in response.json()["funds"]
        for account in fund["accounts"]
    }


def _entries(
    client: ApiClient, association_id: UUID, code: str, period: str
) -> list[dict[str, Any]]:
    """Every line the entries' endpoint gives an account for a month, all
    its pages together."""
    items: list[dict[str, Any]] = []
    cursor: str | None = None
    for _ in range(1_000):
        query: dict[str, Any] = {"period": period, "limit": 200}
        if cursor is not None:
            query["cursor"] = cursor
        response = client.get(
            f"/api/associations/{association_id}/accounts/{code}/entries", query
        )
        assert response.status_code == 200, response.content
        items += response.json()["items"]
        cursor = response.json()["next_cursor"]
        if cursor is None:
            return items
    raise AssertionError("the entries did not end")


def _general(
    actor: Actor, books: Books, entry_date: str, memo: str, side: str, cents: int
) -> str:
    """A general entry of two lines, one of them on operating cash on
    `side`, which must succeed. Returns the entry's id."""
    other = "debit" if side == "credit" else "credit"
    entry_id: str = executed(
        "post_journal_entry",
        books.entry(
            ("expense_plumbing", other, cents),
            ("operating_cash", side, cents),
            entry_date=entry_date,
            memo=memo,
        ),
        actor,
    )["entry_id"]
    return entry_id


def _reverse(actor: Actor, entry_id: str, entry_date: str, memo: str) -> None:
    executed(
        "reverse_journal_entry",
        {"entry_id": entry_id, "entry_date": entry_date, "memo": memo},
        actor,
    )


def _paid_bill(
    world: World,
    books: Books,
    vendor_id: UUID,
    role: str,
    cents: int,
    number: str,
    description: str,
    paid_date: str,
    **method: Any,
) -> None:
    """A vendor's bill with a number and a description of its own, dated
    the first of its payment's month, approved by the manager the day after
    and paid by the accountant on `paid_date`."""
    month = paid_date[:7]
    payload = invoice_payload(books, vendor_id, role, f"{month}-01", cents, number)
    payload["description"] = description
    bill_id = UUID(executed("record_vendor_invoice", payload, world.admin)["bill_id"])
    approve(world.actors["manager"], bill_id, f"{month}-02")
    pay_bill(world.actors["accountant"], bill_id, paid_date, cents, **method)


def _owes_reserve(world: World, books: Books, period: str, reserve_cents: int) -> UUID:
    """A unit billed for a month with a reserve share: the operating fund
    then owes the reserve fund that share from the month's first day.
    Returns the unit."""
    unit_id = world.fresh_unit(books.association_id)
    bill(
        world.admin,
        unit_id,
        period,
        f"{period}-01",
        4 * reserve_cents,
        reserve_cents,
    )
    return unit_id


# --- B1-1: what is in the register -----------------------------------------------


@pytest.mark.django_db
def test_the_register_lists_every_credit_of_a_cash_account_and_nothing_else(
    world: World,
) -> None:
    """protects=B1-1 and ledger rule 8: the check register is the money
    that left the association's cash accounts in the month: a payment to a
    vendor by check or by bank transfer, a transfer to reserve, a bank's
    fee, and a general entry or a reversal that credits cash, each under
    its cash account with what the books hold of it, and nothing of
    another association's books;
    fails_when=a credit of a cash account of the month is missing or
    stands under the other account, an owner's payment, interest, the
    reserve side of a transfer, the opening entry, another debit or a line
    of another account is listed, an amount is not above zero, a payment's
    line lacks its method, its number or reference, its vendor or its
    bill's invoice number and description, another line holds one of
    those, the accounts are not operating first with their fund, cash
    account and bank account, a ledger with no bank account does not read
    null, an account with no line does not read an empty list, 0 and 0, or
    a line of a second association of the same company is in the first's
    register;
    no_claim=one month of two associations of one company, built by
    commands; another company's books are held by the test of who reads.
    """
    admin = world.admin
    books = new_books(admin, operating=500_000, reserve=300_000)
    association_id = books.association_id
    operating_bank = open_account(admin, books, "operating_cash", 500_000)
    reserve_bank = open_account(admin, books, "reserve_cash", 300_000)
    unit_id = _owes_reserve(world, books, "2025-01", 10_000)
    pay(admin, unit_id, "2025-01-10", 40_000)
    plumber, landscaper, roofer = (new_vendor(admin) for _ in range(3))
    names = {
        vendor_id: Vendor.objects.get(pk=vendor_id).name
        for vendor_id in (plumber, landscaper, roofer)
    }
    _paid_bill(
        world,
        books,
        plumber,
        "expense_plumbing",
        12_500,
        "PL-1",
        "A burst pipe, mended",
        "2025-01-12",
        check_number=1001,
    )
    _paid_bill(
        world,
        books,
        landscaper,
        "expense_landscaping",
        7_000,
        "LS-9",
        "Mowing, January",
        "2025-01-15",
        method="ach",
        reference="ACH-77",
    )
    _paid_bill(
        world,
        books,
        roofer,
        "expense_roofing",
        20_000,
        "RF-3",
        "Roof of building two",
        "2025-01-20",
        check_number=5001,
    )
    taken = _general(admin, books, "2025-01-18", "Petty cash out", "credit", 900)
    given = _general(admin, books, "2025-01-19", "Refund in", "debit", 400)
    _reverse(admin, taken, "2025-01-21", "Petty cash, reversed")
    _reverse(admin, given, "2025-01-22", "Refund, reversed")
    transfer(admin, books, "2025-01-25", 10_000)
    # The bank's fee and its interest, recorded from the lines of the two
    # statements of the month.
    fee_statement = import_statement(
        admin,
        operating_bank,
        "2025-01",
        500_000,
        [("2025-01-31", "fee", 1_500, "FEE-2025-01", None, "Monthly service fee")],
    )
    interest_statement = import_statement(
        admin,
        reserve_bank,
        "2025-01",
        300_000,
        [("2025-01-31", "interest", 250, "INT-2025-01", None, "Interest earned")],
    )
    for statement_id in (fee_statement, interest_statement):
        record_item(admin, BankLine.objects.get(statement_id=statement_id).id)

    # A second association of the same company, with books of its own: a
    # bill paid by check and a transfer to reserve in the same month.
    other = new_books(admin, operating=90_000)
    _owes_reserve(world, other, "2025-01", 2_000)
    _paid_bill(
        world,
        other,
        plumber,
        "expense_plumbing",
        3_300,
        "PL-OTHER",
        "The other association's pipe",
        "2025-01-12",
        check_number=1001,
    )
    transfer(admin, other, "2025-01-25", 2_000)

    client = world.client("read_only")
    body = _register(client, association_id, "2025-01")
    assert body["association"]["id"] == str(association_id)
    assert body["period"]["label"] == "2025-01"
    assert body["period"]["status"] == "open"
    assert body["complete"] is True
    assert body["max_lines"] == 10_000
    operating, reserve = body["accounts"]
    assert (operating["fund"], operating["account"]) == (OPERATING, OPERATING_CASH)
    assert (reserve["fund"], reserve["account"]) == (RESERVE, RESERVE_CASH)
    assert operating["bank_account"] == {
        "id": str(operating_bank),
        "name": "Bank account behind operating_cash",
    }
    assert reserve["bank_account"] == {
        "id": str(reserve_bank),
        "name": "Bank account behind reserve_cash",
    }
    # Under operating cash: the two payments, the general entry that
    # credited cash, the reversal that credited it, the transfer and the
    # fee, oldest first. No owner's payment, no opening entry, no debit.
    assert _shown(operating) == [
        (
            "2025-01-12",
            "vendor_payment",
            "check",
            1001,
            None,
            names[plumber],
            "PL-1",
            "A burst pipe, mended",
            "Payment of invoice PL-1",
            12_500,
        ),
        (
            "2025-01-15",
            "vendor_payment",
            "ach",
            None,
            "ACH-77",
            names[landscaper],
            "LS-9",
            "Mowing, January",
            "Payment of invoice LS-9",
            7_000,
        ),
        (
            "2025-01-18",
            "general",
            None,
            None,
            None,
            None,
            None,
            None,
            "Petty cash out",
            900,
        ),
        (
            "2025-01-22",
            "reversal",
            None,
            None,
            None,
            None,
            None,
            None,
            "Refund, reversed",
            400,
        ),
        (
            "2025-01-25",
            "interfund_transfer",
            None,
            None,
            None,
            None,
            None,
            None,
            "Transfer to reserve",
            10_000,
        ),
        (
            "2025-01-31",
            "bank_item",
            None,
            None,
            None,
            None,
            None,
            None,
            "Monthly service fee",
            1_500,
        ),
    ]
    assert (operating["count"], operating["total_cents"]) == (6, 32_300)
    # Under reserve cash: the one payment. No interest, and no reserve
    # side of the transfer.
    assert _shown(reserve) == [
        (
            "2025-01-20",
            "vendor_payment",
            "check",
            5001,
            None,
            names[roofer],
            "RF-3",
            "Roof of building two",
            "Payment of invoice RF-3",
            20_000,
        ),
    ]
    assert (reserve["count"], reserve["total_cents"]) == (1, 20_000)
    assert operating["lines"][0]["payee"] == {
        "id": str(plumber),
        "name": names[plumber],
    }
    for account in (operating, reserve):
        for line in account["lines"]:
            assert line["amount_cents"] > 0
            UUID(line["id"])

    # The second association's register holds its own two lines, and none
    # of them is in the first's.
    theirs = _register(client, other.association_id, "2025-01")
    assert [account["bank_account"] for account in theirs["accounts"]] == [None, None]
    assert [account["account"] for account in theirs["accounts"]] == [
        OPERATING_CASH,
        RESERVE_CASH,
    ]
    assert _shown(theirs["accounts"][0]) == [
        (
            "2025-01-12",
            "vendor_payment",
            "check",
            1001,
            None,
            names[plumber],
            "PL-OTHER",
            "The other association's pipe",
            "Payment of invoice PL-OTHER",
            3_300,
        ),
        (
            "2025-01-25",
            "interfund_transfer",
            None,
            None,
            None,
            None,
            None,
            None,
            "Transfer to reserve",
            2_000,
        ),
    ]
    assert (theirs["accounts"][0]["count"], theirs["accounts"][0]["total_cents"]) == (
        2,
        5_300,
    )
    # An account with no line: an empty list, a count of 0 and a total of 0.
    assert theirs["accounts"][1]["lines"] == []
    assert (theirs["accounts"][1]["count"], theirs["accounts"][1]["total_cents"]) == (
        0,
        0,
    )
    their_ids = {
        line["id"] for account in theirs["accounts"] for line in account["lines"]
    }
    our_ids = {line["id"] for account in body["accounts"] for line in account["lines"]}
    assert len(their_ids) == 2 and len(our_ids) == 7
    assert their_ids.isdisjoint(our_ids)


# --- B1-2: the register and the trial balance ------------------------------------


@pytest.mark.django_db
def test_the_register_is_the_credits_of_cash_on_the_trial_balance(
    world: World,
) -> None:
    """protects=B1-2: for each cash account the register's total is that
    account's Credits on the trial balance of the month, its count is the
    number of the account's entries of the month with a credit, and its
    lines are those entries, in their order: so a board that reads the
    register and an accountant who reads the trial balance read one
    figure; and each payment keeps its own number, vendor and invoice;
    fails_when=in a closed month, an open month or a month with no
    payment, for either cash account, the total differs from the trial
    balance's credits, the count from the number of the account's entries
    with a credit, or the ids of the lines from the ids of those entries
    in their order; a debit is set off against a credit; the two accounts
    share a total; or a payment's line holds another payment's number,
    vendor or invoice, where two vendors are paid and one vendor is paid
    twice;
    no_claim=one association with no bank account, three months; the
    trial balance and the entries are the endpoints' own, whose figures
    their own tests hold.
    """
    admin = world.admin
    books = new_books(admin, operating=500_000, reserve=300_000)
    association_id = books.association_id
    first, second, third = (new_vendor(admin) for _ in range(3))
    names = {
        vendor_id: Vendor.objects.get(pk=vendor_id).name
        for vendor_id in (first, second, third)
    }
    _owes_reserve(world, books, "2025-01", 5_000)
    # January: two vendors paid on one day, the first of them twice in the
    # month, a payment from the reserve account, a transfer, and a general
    # entry that took cash out and was reversed in the same month.
    _paid_bill(
        world,
        books,
        first,
        "expense_plumbing",
        1_100,
        "A-1",
        "First, one",
        "2025-01-10",
        check_number=2001,
    )
    _paid_bill(
        world,
        books,
        second,
        "expense_pool",
        2_200,
        "B-1",
        "Second, one",
        "2025-01-10",
        method="ach",
        reference="ACH-B1",
    )
    _paid_bill(
        world,
        books,
        first,
        "expense_plumbing",
        3_300,
        "A-2",
        "First, two",
        "2025-01-20",
        check_number=2002,
    )
    _paid_bill(
        world,
        books,
        third,
        "expense_roofing",
        4_400,
        "C-1",
        "Third, one",
        "2025-01-15",
        check_number=6001,
    )
    transfer(admin, books, "2025-01-25", 5_000)
    taken = _general(admin, books, "2025-01-27", "Taken out", "credit", 700)
    _reverse(admin, taken, "2025-01-28", "Put back")
    close(admin, association_id, "2025-01")
    # February, open: one payment from each account.
    _paid_bill(
        world,
        books,
        second,
        "expense_pool",
        5_500,
        "B-2",
        "Second, two",
        "2025-02-11",
        check_number=2003,
    )
    _paid_bill(
        world,
        books,
        third,
        "expense_painting",
        6_600,
        "C-2",
        "Third, two",
        "2025-02-12",
        method="ach",
        reference="ACH-C2",
    )
    # March: an owner's payment, a debit, and nothing that leaves cash.
    unit_id = world.fresh_unit(association_id)
    bill(admin, unit_id, "2025-03", "2025-03-01", 9_000)
    pay(admin, unit_id, "2025-03-05", 9_000)

    client = world.client("accountant")
    statuses = {"2025-01": "closed", "2025-02": "open", "2025-03": "open"}
    counts: dict[str, list[int]] = {}
    for period, status in statuses.items():
        body = _register(client, association_id, period)
        assert body["period"]["status"] == status
        balance = _trial_balance(client, association_id, period)
        for account in body["accounts"]:
            code = account["account"]["code"]
            with_credit = [
                entry
                for entry in _entries(client, association_id, code, period)
                if entry["credit_cents"] > 0
            ]
            assert account["total_cents"] == balance[code][1], (period, code)
            assert account["count"] == len(with_credit), (period, code)
            assert [line["id"] for line in account["lines"]] == [
                entry["id"] for entry in with_credit
            ], (period, code)
            assert [line["amount_cents"] for line in account["lines"]] == [
                entry["credit_cents"] for entry in with_credit
            ], (period, code)
        counts[period] = [account["count"] for account in body["accounts"]]
    # Every month was looked at with what the test gave it: January's five
    # credits of operating cash and one of reserve cash, February's one of
    # each, and March's none.
    assert counts == {"2025-01": [5, 1], "2025-02": [1, 1], "2025-03": [0, 0]}
    march = _register(client, association_id, "2025-03")
    assert [account["total_cents"] for account in march["accounts"]] == [0, 0]
    # The reversal put cash back and is not taken off: January's total is
    # the five credits.
    january = _register(client, association_id, "2025-01")
    assert january["accounts"][0]["total_cents"] == 1_100 + 2_200 + 3_300 + 5_000 + 700

    # Each payment keeps its own number or reference, its own vendor and
    # its own bill's invoice number and description.
    paid = {
        line["invoice_number"]: (
            line["method"],
            line["check_number"],
            line["reference"],
            line["payee"]["name"],
            line["description"],
            line["amount_cents"],
        )
        for period in statuses
        for account in _register(client, association_id, period)["accounts"]
        for line in account["lines"]
        if line["payee"] is not None
    }
    assert paid == {
        "A-1": ("check", 2001, None, names[first], "First, one", 1_100),
        "B-1": ("ach", None, "ACH-B1", names[second], "Second, one", 2_200),
        "A-2": ("check", 2002, None, names[first], "First, two", 3_300),
        "C-1": ("check", 6001, None, names[third], "Third, one", 4_400),
        "B-2": ("check", 2003, None, names[second], "Second, two", 5_500),
        "C-2": ("ach", None, "ACH-C2", names[third], "Third, two", 6_600),
    }


# --- B1-4: one rule for a month, and its edges -----------------------------------


@pytest.mark.django_db
def test_a_line_is_in_a_months_register_by_the_one_rule(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=B1-4 and Bills page rule 6: a line is in a month's register
    by the rule the trial balance and an account's entries have, so that
    the register's total is the month's Credits at its edges too, and
    whoever changes that rule changes the register with it;
    fails_when=a credit of cash dated the day before the month's first day
    or the day after its last is listed in the month, one dated on its
    first or its last day is not, or the register still lists a line after
    `ledger.api.LINE_IN_PERIOD_SQL` is replaced by a condition no line
    meets: its statement was built when the module was loaded, or holds a
    rule of its own;
    no_claim=four general entries of one association around February
    2025; the rule is replaced for the length of the test.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000)
    association_id = books.association_id
    _general(admin, books, "2025-01-31", "The day before February", "credit", 101)
    _general(admin, books, "2025-02-01", "The first of February", "credit", 102)
    _general(admin, books, "2025-02-28", "The last of February", "credit", 103)
    _general(admin, books, "2025-03-01", "The day after February", "credit", 104)
    client = world.client("read_only")

    def memos(period: str) -> list[str]:
        operating, reserve = _register(client, association_id, period)["accounts"]
        assert reserve["lines"] == []
        return [line["memo"] for line in operating["lines"]]

    assert memos("2025-01") == ["The day before February"]
    assert memos("2025-02") == ["The first of February", "The last of February"]
    assert memos("2025-03") == ["The day after February"]
    february = _register(client, association_id, "2025-02")["accounts"][0]
    assert (february["count"], february["total_cents"]) == (2, 205)
    assert (
        february["total_cents"]
        == _trial_balance(client, association_id, "2025-02")["1000"][1]
    )

    # The rule replaced by a condition no line meets, as
    # work/tests/test_one_rule.py replaces a rule: the register lists
    # nothing, in any month.
    monkeypatch.setattr(
        ledger_api, "LINE_IN_PERIOD_SQL", "e.entry_date < p.first_day AND FALSE"
    )
    for period in ("2025-01", "2025-02", "2025-03"):
        body = _register(client, association_id, period)
        assert [account["lines"] for account in body["accounts"]] == [[], []], period
        assert [account["count"] for account in body["accounts"]] == [0, 0], period
        assert body["complete"] is True


# --- B1-5: who reads, and what is refused ----------------------------------------


@pytest.mark.django_db
def test_the_register_is_read_by_the_companys_staff_and_refuses_the_rest(
    world: World,
    two_companies: TwoCompanies,
    api_client: ApiClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=B1-5 and ledger rule 8: the check register is read by any
    staff member of the company and by nobody else, for a month the ledger
    has, and never with an amount a browser would misread;
    fails_when=the reading answers without a session or refuses a role,
    answers for another company's association, for one with no ledger, for
    one that does not exist or for a month with no period, accepts an id
    that is no id or a month that is missing or not well formed, accepts a
    POST, or sends an amount one cent above the largest a browser reads
    exactly;
    no_claim=the fixture's first association; no command records an
    amount above the limit, so the function that reads the lines is
    replaced.
    """
    association_id = world.association_id
    url = _url(association_id)
    february = {"period": "2025-02"}

    response = api_client.get(url, february)
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        body = _register(world.client(role), association_id, "2025-02")
        # The fixture's one bill, paid by check 1001 on 2025-02-05.
        assert _shown(body["accounts"][0]) == [
            (
                "2025-02-05",
                "vendor_payment",
                "check",
                1001,
                None,
                "Alder Landscaping",
                "Alder-0001",
                "Alder tree trimming, January",
                "Payment of invoice Alder-0001",
                12_500,
            )
        ], role

    client = world.client("read_only")
    set_company(world.company.id)
    no_ledger = new_association(world.admin)
    # Company B's first association has a ledger and a payment of its own.
    for other in (two_companies.b.association_ids[0], no_ledger, MISSING):
        response = client.get(_url(other), february)
        assert response.status_code == 404, other
        assert response.json() == NOT_FOUND
    for period in ("2030-01", "2026-01", "2024-12"):
        response = client.get(url, {"period": period})
        assert response.status_code == 404, period
        assert response.json() == NOT_FOUND

    assert client.get(_url("not-an-id"), february).status_code == 422
    assert client.get(url).status_code == 422
    for period in ("2025-13", "2025-1", "x", "", "2025-02-01", "1999-12"):
        response = client.get(url, {"period": period})
        assert response.status_code == 422, period
    assert client.post(url, {}).status_code == 405

    # An amount above the largest a browser reads exactly is not sent.
    def row(amount_cents: int) -> CheckRegisterRow:
        return CheckRegisterRow(
            id=MISSING,
            account_code="1000",
            entry_date=datetime.date(2025, 2, 10),
            kind="general",
            memo="Too large",
            amount_cents=amount_cents,
            method=None,
            check_number=None,
            reference=None,
            payee_id=None,
            payee_name=None,
            invoice_number=None,
            description=None,
        )

    rows = [row(MAX_SAFE_CENTS)]
    monkeypatch.setattr(
        ledger_api, "check_register_rows", lambda *args: (len(rows), rows)
    )
    body = _register(client, association_id, "2025-02")
    assert body["accounts"][0]["total_cents"] == 9007199254740991
    assert [line["amount_cents"] for line in body["accounts"][0]["lines"]] == [
        9007199254740991
    ]
    rows[:] = [row(5), row(MAX_SAFE_CENTS + 1)]
    response = client.get(url, february)
    assert response.status_code == 500
    assert response.json() == TOO_LARGE
    # Two amounts a browser reads, whose sum it does not.
    rows[:] = [row(MAX_SAFE_CENTS), row(1)]
    response = client.get(url, february)
    assert response.status_code == 500
    assert response.json() == TOO_LARGE


# --- B1-6: nothing is written, and the statements are counted --------------------


def _statements(client: ApiClient, association_id: UUID, period: str) -> list[str]:
    """Every statement one read of the register sends, held to this: none
    changes a row but the session's, and none names an audit entry or a
    date of today."""
    with CaptureQueriesContext(connection) as captured:
        _register(client, association_id, period)
    every = [entry["sql"] for entry in captured.captured_queries]
    written = [sql for sql in every if sql.lstrip().upper().startswith(CHANGING)]
    assert all("django_session" in sql for sql in written), written
    for sql in every:
        assert "audit_entry" not in sql, sql
        assert "current_date" not in sql.lower(), sql
    return every


def _reading_lines(every: list[str]) -> list[str]:
    return [sql for sql in every if "journal_line" in sql]


def _credit_pairs(books: Books, period: str, count: int) -> None:
    """`count` entries of two lines each, one of them a credit of
    operating cash, dated in `period`, written by raw SQL."""
    for number in range(count):
        entry_id = insert_entry(books, f"{period}-{number % 27 + 2:02d}", 2)
        insert_line(books, entry_id, 1, "expense_plumbing", 10)
        insert_line(books, entry_id, 2, "operating_cash", -10)


@pytest.mark.django_db
def test_the_register_changes_nothing_and_reads_the_journal_once(
    world: World,
) -> None:
    """protects=B1-6 and Bills page rule 7: reading the check register
    writes nothing, reads no audit entry and no date of today, and reads
    the journal once however long the month and however many payments it
    holds;
    fails_when=a read inserts, updates or deletes anything but the
    session, a table's row count moves, a statement names `audit_entry`
    or `CURRENT_DATE`, more than one statement names `journal_line`, the
    number of statements differs between a month of ten lines and of a
    thousand, or between three bills paid by `pay_vendor_bill` and
    thirty, each with a vendor and a bill of its own: a payment, its
    vendor or its bill is asked for once for each line;
    no_claim=the thousand lines are written by raw SQL in balanced pairs
    and hold no payment; the thirty payments are made by commands; how
    long the statement takes is not measured here.
    """
    admin = world.admin
    books = new_books(admin, operating=5_000_000)
    association_id = books.association_id
    client = world.client("read_only")
    set_company(world.company.id)

    # Ten lines in February, and then a thousand.
    _credit_pairs(books, "2025-02", 10)
    counts = table_counts()
    few = _statements(client, association_id, "2025-02")
    assert len(_reading_lines(few)) == 1
    body = _register(client, association_id, "2025-02")
    assert (body["accounts"][0]["count"], body["accounts"][0]["total_cents"]) == (
        10,
        100,
    )
    set_company(world.company.id)
    assert table_counts() == counts
    _credit_pairs(books, "2025-02", 990)
    counts = table_counts()
    many = _statements(client, association_id, "2025-02")
    assert len(_reading_lines(many)) == 1
    assert len(many) == len(few)
    body = _register(client, association_id, "2025-02")
    assert (body["accounts"][0]["count"], body["accounts"][0]["total_cents"]) == (
        1_000,
        10_000,
    )
    set_company(world.company.id)
    assert table_counts() == counts

    # Payments: three bills paid in March, each with a vendor and a bill
    # of its own, and then thirty.
    def pay_bills(count: int, start: int) -> None:
        for number in range(start, start + count):
            _paid_bill(
                world,
                books,
                new_vendor(admin),
                "expense_plumbing",
                1_000 + number,
                f"BILL-{number}",
                f"Work {number}",
                f"2025-03-{number % 20 + 3:02d}",
                check_number=3_000 + number,
            )

    pay_bills(3, 0)
    three = _statements(client, association_id, "2025-03")
    assert len(_reading_lines(three)) == 1
    assert len(three) == len(few)
    pay_bills(27, 3)
    thirty = _statements(client, association_id, "2025-03")
    assert len(_reading_lines(thirty)) == 1
    assert len(thirty) == len(three)
    body = _register(client, association_id, "2025-03")
    lines = body["accounts"][0]["lines"]
    assert body["accounts"][0]["count"] == 30
    assert len({line["payee"]["id"] for line in lines}) == 30
    assert sorted(line["invoice_number"] for line in lines) == sorted(
        f"BILL-{number}" for number in range(30)
    )
    assert {line["description"] for line in lines} == {
        f"Work {number}" for number in range(30)
    }
    assert sorted(line["check_number"] for line in lines) == list(range(3_000, 3_030))


# --- B1-7: the limit --------------------------------------------------------------


@pytest.mark.django_db
def test_the_register_holds_no_more_lines_than_its_limit(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=B1-7: a month of more lines than the limit is not sent cut
    off as if it were whole, and is not read whole to be dropped: the
    reading says that the month is past the limit, and its statement
    looks at no more than one line past it;
    fails_when=a month of as many lines as the limit is not answered
    whole, a month of one more is answered with a line, with `complete`
    true or with a count or a total, `max_lines` is not the limit,
    `check_register_rows` returns a line past the limit, or the statement
    that names `journal_line` holds no `LIMIT` of one past the limit, or
    returns more than one row when it is run again for a month past it;
    no_claim=the limit is replaced by 5 for the length of the test; the
    lines are written by raw SQL; the real limit, 10,000 lines, is not
    reached.
    """
    admin = world.admin
    books = new_books(admin, operating=5_000_000)
    association_id = books.association_id
    client = world.client("read_only")
    assert ledger_api.MAX_REPORT_LINES == 10_000
    assert _register(client, association_id, "2025-02")["max_lines"] == 10_000
    monkeypatch.setattr(ledger_api, "MAX_REPORT_LINES", 5)
    set_company(world.company.id)
    periods = {label: period.id for label, period in books.periods.items()}

    # A month of five lines is answered whole.
    _credit_pairs(books, "2025-02", 5)
    body = _register(client, association_id, "2025-02")
    assert (body["complete"], body["max_lines"]) == (True, 5)
    assert (body["accounts"][0]["count"], body["accounts"][0]["total_cents"]) == (5, 50)
    assert len(body["accounts"][0]["lines"]) == 5
    set_company(world.company.id)
    found, rows = check_register_rows(association_id, periods["2025-02"], 5)
    assert (found, len(rows)) == (5, 5)

    # A month of six: no line, and no count and no total.
    _credit_pairs(books, "2025-03", 6)
    body = _register(client, association_id, "2025-03")
    assert (body["complete"], body["max_lines"]) == (False, 5)
    assert [account["lines"] for account in body["accounts"]] == [[], []]
    assert [account["count"] for account in body["accounts"]] == [None, None]
    assert [account["total_cents"] for account in body["accounts"]] == [None, None]
    set_company(world.company.id)
    found, rows = check_register_rows(association_id, periods["2025-03"], 5)
    assert (found, rows) == (6, [])

    # The limit is the statement's: for a month of a thousand lines the
    # one statement that names `journal_line` holds a LIMIT of 6, and run
    # again it returns one row, which holds the number alone.
    _credit_pairs(books, "2025-04", 1_000)
    with CaptureQueriesContext(connection) as captured:
        body = _register(client, association_id, "2025-04")
    assert body["complete"] is False
    (statement,) = [
        entry["sql"]
        for entry in captured.captured_queries
        if "journal_line" in entry["sql"]
    ]
    assert "LIMIT 6" in statement
    set_company(world.company.id)
    again = run_sql(statement)
    assert len(again) == 1
    assert again[0][0] == 6
    assert all(value is None for value in again[0][1:])
    found, rows = check_register_rows(association_id, periods["2025-04"], 5)
    assert (found, rows) == (6, [])
