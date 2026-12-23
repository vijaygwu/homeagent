"""`make_board_packet`, in process and over HTTP (P2-1 to P2-5, P2-8 and
the replay of P2-6): what a packet holds, that its summary follows its
parts, that a newer version leaves the old one as it was, what is refused,
who may make one, and that making one changes nothing in the books.

Two calls at the same time are in test_real_commit.py, the table itself in
test_tables.py and the two read endpoints in test_api.py.
"""

import copy
import datetime
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.execute import autonomy_level
from actions.models import Proposal
from actions.registry import CONTROL_COMMANDS, registered_commands
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    fenced_tables,
    post_command,
    table_counts,
)
from agents.tests.check_rows import one_of_each as one_of_each_of_checks
from architectural.tests.raw_rows import (
    one_of_each as one_of_each_of_architectural_requests,
)
from assistant.tests.raw_rows import one_of_each as one_of_each_of_questions
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from correspondence.tests.raw_rows import one_of_each as one_of_each_of_owner_mail
from inspections.tests.raw_rows import one_of_each
from ledger import statements
from ledger.api import (
    MAX_SAFE_CENTS,
    FigureTooLarge,
    ReconciliationView,
    build_reconciliation,
    reconciliation_body,
)
from ledger.bank import Figures
from ledger.cash import CASH_ROLES
from ledger.tests.banking import insert_bank_account, reconcile
from ledger.tests.books import books_of, new_association, new_books, run_sql
from ledger.tests.documents import assert_ties
from onboarding.tests.raw_rows import one_of_each as one_of_each_of_rule_sheet
from packets import content as content_module
from packets.content import PacketContentError, plain, summarize
from packets.models import BoardPacket
from packets.tests.support import (
    CASH_ROLE_OF_FUND,
    CONTENT_KEYS,
    LEFT_OUT,
    adopt_packet_budget,
    as_json,
    cash_only_books,
    expected_summary,
    fund_of,
    make_packet,
    one_bank_books,
    packet_books,
    packet_payload,
    packet_rows,
)
from reserves.tests.raw_rows import one_of_each as one_of_each_of_reserve_plans
from tenancy.context import set_company
from tenancy.models import Vendor
from vendorportal.tests.raw_rows import one_of_each as one_of_each_of_vendor_portal
from vendors.tests.raw_rows import one_of_each as one_of_each_of_insurance

MISSING = "01960000-0000-7000-8000-00000000dead"
FEBRUARY = datetime.date(2025, 2, 1)
OPERATING = {"code": "operating", "name": "Operating fund"}
RESERVE = {"code": "reserve", "name": "Reserve fund"}
# The four statements a packet holds, each with the function that computes
# it, written out here and not imported.
STATEMENT_FUNCTIONS = {
    "balance_sheet": "balance_sheet",
    "income_statement": "income_statement",
    "receivables_aging": "receivables_aging",
    "payables_aging": "payables_aging",
}


@pytest.fixture
def clients(world: World) -> dict[str, ApiClient]:
    """One signed-in client per staff role."""
    return {role: world.client(role) for role in ROLES}


def _state() -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: every packet of the
    company, and the row counts of every table but the audit log."""
    counts = table_counts()
    del counts["audit_entry"]
    return packet_rows(), counts


def _refused(
    world: World,
    clients: dict[str, ApiClient],
    payload: dict[str, Any],
    code: str,
    status: int = 409,
    role: str = "admin",
) -> None:
    """`make_board_packet`, called by the staff member with `role`, ends
    `rejected_invalid` with `code`, in process and over HTTP with `status`,
    and each time writes one audit entry and nothing else."""
    before = _state()
    audits = AuditEntry.objects.count()
    outcome = run_command("make_board_packet", payload, world.actors[role])
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert audit_entry_of(outcome).error_code == code
    response = post_command(clients[role], "make_board_packet", payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    set_company(world.company.id)
    assert _state() == before
    assert AuditEntry.objects.count() == audits + 2


def _reconciliations(
    client: ApiClient, association_id: UUID, period: str
) -> list[dict[str, Any]]:
    """What a packet's `bank_accounts` must be, read from the two bank
    endpoints: each account of the bank accounts endpoint, in its order,
    with the reconciliation endpoint's answer for the month less the four
    keys a packet leaves out: the association, the month, the statement's
    lines and `review`, which is no part of what a packet saves."""
    listed = client.get(f"/api/associations/{association_id}/bank-accounts")
    assert listed.status_code == 200, listed.content
    items = []
    for account in listed.json()["items"]:
        answered = client.get(
            f"/api/bank-accounts/{account['id']}/reconciliation", {"period": period}
        )
        assert answered.status_code == 200, answered.content
        body = answered.json()
        del (
            body["association"],
            body["period"],
            body["statement"]["lines"],
            body["review"],
        )
        items.append({**body, "account": account["account"], "fund": account["fund"]})
    return items


# --- P2-1: what a packet holds --------------------------------------------------


@pytest.mark.django_db
def test_packet_holds_the_months_figures(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a packet holds the month's statements, reconciliations and
    payments exactly as the books give them;
    fails_when=a part differs from its source, or a payment of another
    month is in it;
    no_claim=hand-built books of one association.
    """
    made = packet_books(world)
    association_id = made.association_id
    counts = table_counts()
    note = 'Dues are up to date.\nTwo roofs were patched; "Zeta" did the work.'

    outcome = run_command(
        "make_board_packet",
        packet_payload(association_id, "2025-02", note),
        world.actors["manager"],
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"board_packet_id", "version"}
    assert outcome.result["version"] == 1
    packet = BoardPacket.objects.get(pk=outcome.result["board_packet_id"])
    assert (
        packet.company_id,
        packet.association_id,
        packet.period_id,
        packet.version,
        packet.note,
        packet.content_version,
        packet.made_by_type,
        packet.made_by_id,
    ) == (
        world.company.id,
        association_id,
        made.books.periods["2025-02"].id,
        1,
        note,
        1,
        "staff",
        world.staff_ids["manager"],
    )
    # One packet, one stored result and one audit entry, and nothing else.
    assert table_counts() == {
        **counts,
        "board_packet": counts["board_packet"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.association_id) == (
        "make_board_packet",
        "executed",
        association_id,
    )

    content = packet.content
    assert set(content) == CONTENT_KEYS and len(content) == 8
    # The four statements: what each function returns for the month.
    for key, function in STATEMENT_FUNCTIONS.items():
        computed = getattr(statements, function)(association_id, FEBRUARY)
        assert computed is not None
        assert content[key] == as_json(computed), key
        assert content[key]["period"]["label"] == "2025-02", key
        assert content[key]["period"]["status"] == "closed", key
    # The cash account of each fund.
    assert content["cash_accounts"] == [
        {"fund": OPERATING, "account": {"code": "1000", "name": "Operating cash"}},
        {"fund": RESERVE, "account": {"code": "1500", "name": "Reserve cash"}},
    ]
    # The bank accounts: what the two bank endpoints answer, item by item.
    expected_bank = _reconciliations(clients["read_only"], association_id, "2025-02")
    set_company(world.company.id)
    assert content["bank_accounts"] == expected_bank
    operating, reserve = content["bank_accounts"]
    assert set(operating) == {
        "bank_account",
        "account",
        "fund",
        "statement",
        "ledger_balance_cents",
        "deposits_in_transit",
        "outstanding_payments",
        "difference_cents",
        "reconciliation",
    }
    assert operating["bank_account"] == {
        "id": str(made.bank_accounts["operating"]),
        "name": "Bank account behind operating_cash",
    }
    assert (operating["account"], operating["fund"]) == (
        {"code": "1000", "name": "Operating cash"},
        OPERATING,
    )
    assert (reserve["account"], reserve["fund"]) == (
        {"code": "1500", "name": "Reserve cash"},
        RESERVE,
    )
    # The figures of the builder's docstring: the payment of the 28th has
    # not reached the bank, and the reserve account's check has not left it.
    assert operating["statement"] == {
        "opening_balance_cents": 556_000,
        "closing_balance_cents": 628_500,
    }
    assert operating["ledger_balance_cents"] == 633_500
    assert operating["deposits_in_transit"]["total_cents"] == 5_000
    assert [
        (item["entry_date"], item["amount_cents"])
        for item in operating["deposits_in_transit"]["items"]
    ] == [("2025-02-28", 5_000)]
    assert operating["outstanding_payments"] == {"total_cents": 0, "items": []}
    assert reserve["statement"] == {
        "opening_balance_cents": 300_000,
        "closing_balance_cents": 300_000,
    }
    assert reserve["ledger_balance_cents"] == 291_000
    assert reserve["deposits_in_transit"] == {"total_cents": 0, "items": []}
    assert [
        (item["entry_date"], item["amount_cents"])
        for item in reserve["outstanding_payments"]["items"]
    ] == [("2025-02-15", 9_000)]
    for item in content["bank_accounts"]:
        assert item["difference_cents"] == 0
        assert item["reconciliation"]["current"] is True
        assert item["reconciliation"]["by"] == {
            "type": "staff",
            "id": str(world.staff_ids["admin"]),
            "email": world.emails["admin"],
        }
    # The two payments of February, and neither January's nor March's. On
    # one day the vendor's name decides, not the order they were made in:
    # Zeta was paid first.
    zeta = Vendor.objects.get(pk=made.vendors["zeta"])
    assert content["payments"] == [
        {
            "paid_date": "2025-02-15",
            "vendor": {"id": str(made.vendors["alder"]), "name": "Alder Landscaping"},
            "invoice_number": "AL-200",
            "fund": OPERATING,
            "method": "ach",
            "check_number": None,
            "reference": "ACH-FEB-1",
            "amount_cents": 2_500,
        },
        {
            "paid_date": "2025-02-15",
            "vendor": {"id": str(zeta.id), "name": zeta.name},
            "invoice_number": "ZR-001",
            "fund": RESERVE,
            "method": "check",
            "check_number": 2001,
            "reference": None,
            "amount_cents": 9_000,
        },
    ]
    assert content["summary"] == expected_summary(content)

    # Over HTTP, as the accountant, with no note: January of the same
    # association starts again at version 1 and holds January's one payment.
    response = post_command(
        clients["accountant"],
        "make_board_packet",
        packet_payload(association_id, "2025-01"),
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["outcome"] == "executed"
    assert set(body["result"]) == {"board_packet_id", "version"}
    assert body["result"]["version"] == 1
    set_company(world.company.id)
    january = BoardPacket.objects.get(pk=body["result"]["board_packet_id"])
    assert (
        january.period_id,
        january.note,
        january.made_by_type,
        january.made_by_id,
    ) == (
        made.books.periods["2025-01"].id,
        None,
        "staff",
        world.staff_ids["accountant"],
    )
    assert [
        (
            payment["paid_date"],
            payment["invoice_number"],
            payment["method"],
            payment["check_number"],
            payment["amount_cents"],
        )
        for payment in january.content["payments"]
    ] == [("2025-01-20", "AL-001", "check", 1001, 4_000)]
    assert january.content["balance_sheet"]["period"]["label"] == "2025-01"
    assert january.content["bank_accounts"] == _reconciliations(
        clients["read_only"], association_id, "2025-01"
    )
    set_company(world.company.id)
    assert_ties(association_id)


@pytest.mark.django_db
def test_payments_are_in_the_order_the_packet_states(world: World) -> None:
    """Three payments of one day are listed by the vendor's name and then
    by the bill's invoice number, whatever order they were made in: Zeta
    was paid first and Alder's AL-100 last."""
    made = packet_books(world, third_payment=True)
    packet = make_packet(world.admin, made.association_id)
    assert [
        (payment["vendor"]["name"][:5], payment["invoice_number"], payment["fund"])
        for payment in packet.content["payments"]
    ] == [
        ("Alder", "AL-100", OPERATING),
        ("Alder", "AL-200", OPERATING),
        ("Zeta ", "ZR-001", RESERVE),
    ]
    # The order they were made in, which is the order of their ids, is not
    # that order, and the day comes before the name: a payment of Alder
    # made on a later day of the month would be last.
    made_in = [
        number
        for (number,) in run_sql(
            "SELECT b.invoice_number FROM vendor_payment p "
            "JOIN vendor_bill b ON b.id = p.bill_id "
            "WHERE p.association_id = %s AND p.paid_date = '2025-02-15' "
            "ORDER BY p.id",
            [made.association_id],
        )
    ]
    assert made_in == ["ZR-001", "AL-200", "AL-100"]
    assert packet.content["summary"]["payments"] == {"count": 3, "total_cents": 13_200}
    # Names and invoice numbers are ordered by code point, as the
    # statements order names. This database's own order of text is by code
    # point as well, so an order of rows cannot show the difference: the
    # words of the statement are held here instead.
    assert (
        'ORDER BY p.paid_date, v.name COLLATE "C", b.invoice_number COLLATE "C", p.id'
        in content_module._PAYMENTS_SQL
    )


# --- P2-2: the summary -----------------------------------------------------------


@pytest.mark.django_db
def test_summary_follows_the_parts(world: World) -> None:
    """protects=the summary can never disagree with what is under it;
    fails_when=a summary figure differs from the sum of its part;
    no_claim=five shapes of books.
    """
    admin = world.admin
    # 1 and 2. Both funds, a loss in one and a vendor owed in both, first
    # with no budget and then with one.
    full = packet_books(world, budget=False)
    without = make_packet(admin, full.association_id)
    adopt_packet_budget(admin, full.books)
    budgeted = make_packet(admin, full.association_id)
    # 3. One bank account, behind the reserve cash.
    one_bank, bank_account_id = one_bank_books(world)
    single = make_packet(admin, one_bank.association_id, "2025-01")
    # 4. Opening cash and no bank account, no unit and no vendor.
    cash_only = cash_only_books(world, operating=40_000, reserve=90_000)
    bare = make_packet(admin, cash_only.association_id, "2025-01")
    # 5. The fixture's packet: no opening cash and no budget.
    fixture = BoardPacket.objects.get(pk=world.company.board_packet_id)

    for packet in (without, budgeted, single, bare, fixture):
        content = packet.content
        assert set(content) == CONTENT_KEYS
        assert content["summary"] == expected_summary(content), packet.id
        assert set(content["summary"]) == {
            "funds",
            "owners",
            "vendors",
            "payments",
            "bank",
        }

    # The figures of the builder's docstring, written out. The reserve
    # fund's February is a loss.
    assert without.content["summary"] == {
        "funds": [
            {
                **OPERATING,
                "cash_cents": 633_500,
                "net_income_month_cents": 43_500,
                "net_income_ytd_cents": 87_500,
                "budget_net_ytd_cents": None,
                "fund_balance_cents": 587_500,
            },
            {
                **RESERVE,
                "cash_cents": 291_000,
                "net_income_month_cents": -300,
                "net_income_ytd_cents": 11_700,
                "budget_net_ytd_cents": None,
                "fund_balance_cents": 311_700,
            },
        ],
        "owners": {
            "units_owing": 1,
            "owed_cents": 25_000,
            "over_90_cents": 0,
            "units_in_credit": 1,
            "prepaid_cents": 45_000,
        },
        # Beta is owed in both funds and counts once, beside Alpha.
        "vendors": {"vendors_owed": 2, "owed_cents": 5_300, "over_90_cents": 0},
        "payments": {"count": 2, "total_cents": 11_500},
        "bank": {"accounts": 2},
    }
    payables = without.content["payables_aging"]["funds"]
    assert [len(fund["items"]) for fund in payables] == [2, 1]
    assert fund_of(payables, "reserve")["items"][0]["vendor"]["id"] == str(
        full.vendors["beta"]
    )
    assert without.content["income_statement"]["budget"] is None
    # With the budget: two months of 45,000 and of 2,000, and nothing else
    # of the summary moves.
    assert budgeted.content["income_statement"]["budget"] == {
        "first_month": "2025-01",
        "adopted_on": "2025-01-01",
    }
    assert [
        fund["budget_net_ytd_cents"] for fund in budgeted.content["summary"]["funds"]
    ] == [90_000, 4_000]
    unbudgeted = copy.deepcopy(budgeted.content["summary"])
    for fund in unbudgeted["funds"]:
        fund["budget_net_ytd_cents"] = None
    assert unbudgeted == without.content["summary"]

    # One bank account: the fund without one still shows its cash.
    assert [
        (fund["code"], fund["cash_cents"])
        for fund in single.content["summary"]["funds"]
    ] == [("operating", 70_000), ("reserve", 400)]
    assert single.content["summary"]["bank"] == {"accounts": 1}
    assert [item["bank_account"]["id"] for item in single.content["bank_accounts"]] == [
        str(bank_account_id)
    ]
    assert [item["fund"] for item in single.content["bank_accounts"]] == [RESERVE]
    assert len(single.content["cash_accounts"]) == 2

    # No bank account: none is listed, and both funds show their cash. No
    # unit owes or is in credit, no vendor is owed and nothing was paid.
    assert bare.content["bank_accounts"] == []
    assert bare.content["summary"] == {
        "funds": [
            {
                **OPERATING,
                "cash_cents": 40_000,
                "net_income_month_cents": 0,
                "net_income_ytd_cents": 0,
                "budget_net_ytd_cents": None,
                "fund_balance_cents": 40_000,
            },
            {
                **RESERVE,
                "cash_cents": 90_000,
                "net_income_month_cents": 0,
                "net_income_ytd_cents": 0,
                "budget_net_ytd_cents": None,
                "fund_balance_cents": 90_000,
            },
        ],
        "owners": {
            "units_owing": 0,
            "owed_cents": 0,
            "over_90_cents": 0,
            "units_in_credit": 0,
            "prepaid_cents": 0,
        },
        "vendors": {"vendors_owed": 0, "owed_cents": 0, "over_90_cents": 0},
        "payments": {"count": 0, "total_cents": 0},
        "bank": {"accounts": 0},
    }
    assert bare.content["receivables_aging"]["items"] == []
    assert bare.content["payments"] == []
    # The fixture's: one bank account, 300 of interest in the reserve fund.
    assert fixture.content["summary"]["bank"] == {"accounts": 1}
    assert [fund["cash_cents"] for fund in fixture.content["summary"]["funds"]] == [
        0,
        300,
    ]


@pytest.mark.django_db
def test_summary_is_worked_out_from_the_parts_alone(world: World) -> None:
    """`summarize` reads the seven other keys and nothing else: given parts
    that were changed by hand it gives the summary of those parts, with the
    amounts over 90 days and a vendor owed in two funds counted once; and
    it refuses a fund that `cash_accounts` does not name, or whose cash is
    not on its balance sheet."""
    made = packet_books(world)
    packet = make_packet(world.admin, made.association_id)
    parts = copy.deepcopy(packet.content)
    del parts["summary"]
    assert summarize(parts) == packet.content["summary"]

    # Amounts over 90 days, in both aging statements, in both funds.
    parts["receivables_aging"]["totals"]["days_over_90_cents"] = 7_100
    parts["receivables_aging"]["units_owing"] = 9
    parts["receivables_aging"]["units_in_credit"] = 4
    operating, reserve = parts["payables_aging"]["funds"]
    operating["totals"]["days_over_90_cents"] = 600
    reserve["totals"]["days_over_90_cents"] = 45
    # A third row in the operating fund, for a vendor no fund lists yet.
    operating["items"].append(
        {
            **copy.deepcopy(operating["items"][0]),
            "vendor": {"id": MISSING, "name": "New"},
        }
    )
    parts["payments"].append({**parts["payments"][0], "amount_cents": 1})
    parts["bank_accounts"].pop()
    changed = summarize(parts)
    assert changed == expected_summary(parts)
    assert changed["owners"] == {
        "units_owing": 9,
        "owed_cents": 25_000,
        "over_90_cents": 7_100,
        "units_in_credit": 4,
        "prepaid_cents": 45_000,
    }
    assert changed["vendors"] == {
        "vendors_owed": 3,
        "owed_cents": 5_300,
        "over_90_cents": 645,
    }
    assert changed["payments"] == {"count": 3, "total_cents": 11_501}
    assert changed["bank"] == {"accounts": 1}

    # The cash of a fund is the amount of the account `cash_accounts` names
    # for it: with the receivable account named, the receivable.
    renamed = copy.deepcopy(parts)
    renamed["cash_accounts"][0]["account"]["code"] = "1200"
    assert summarize(renamed)["funds"][0]["cash_cents"] == 25_000
    # A fund `cash_accounts` does not name, and one whose cash account is
    # not among its assets.
    unnamed = copy.deepcopy(parts)
    unnamed["cash_accounts"].pop()
    with pytest.raises(PacketContentError):
        summarize(unnamed)
    absent = copy.deepcopy(parts)
    absent["cash_accounts"][1]["account"]["code"] = "9999"
    with pytest.raises(PacketContentError):
        summarize(absent)


def _body_changer(
    account_id: UUID, change: Callable[[dict[str, Any]], None]
) -> Callable[[Any], dict[str, Any]]:
    """A stand-in for the reconciliation's body: the real body, changed for
    the one bank account named."""
    real = reconciliation_body

    def stub(view: Any) -> dict[str, Any]:
        body = real(view)
        if view.bank_account_id == account_id:
            change(body)
        return body

    return stub


def _no_statement(body: dict[str, Any]) -> None:
    body["statement"] = None


def _no_difference(body: dict[str, Any]) -> None:
    body["difference_cents"] = None


def _no_reconciliation(body: dict[str, Any]) -> None:
    body["reconciliation"] = None


def _one_cent_over(body: dict[str, Any]) -> None:
    body["difference_cents"] = 1


def _one_cent_under(body: dict[str, Any]) -> None:
    body["difference_cents"] = -1


def _not_current(body: dict[str, Any]) -> None:
    body["reconciliation"]["current"] = False


BODY_CASES: dict[str, Callable[[dict[str, Any]], None]] = {
    "a statement that is null": _no_statement,
    "a difference that is null": _no_difference,
    "a reconciliation that is null": _no_reconciliation,
    "a difference of one cent": _one_cent_over,
    "a difference of minus one cent": _one_cent_under,
    "a reconciliation that is not current": _not_current,
}


def _fails(
    world: World, clients: dict[str, ApiClient], payload: dict[str, Any]
) -> None:
    """The call ends `failed` with `internal_error`, in process and with
    500 over HTTP, and stores no packet: each time one audit entry, which
    names the exception's class, and nothing else."""
    before = _state()
    audits = AuditEntry.objects.count()
    outcome = run_command("make_board_packet", payload, world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "failed",
        "internal_error",
        "internal error",
    ), outcome
    assert audit_entry_of(outcome).error_detail == "PacketContentError"
    response = post_command(clients["admin"], "make_board_packet", payload)
    assert response.status_code == 500, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("failed", "internal_error")
    set_company(world.company.id)
    assert _state() == before
    assert AuditEntry.objects.count() == audits + 2


@pytest.mark.parametrize("case", list(BODY_CASES))
@pytest.mark.parametrize("fund", ["operating", "reserve"])
@pytest.mark.django_db
def test_a_packet_never_says_in_balance_on_trust(
    world: World,
    clients: dict[str, ApiClient],
    monkeypatch: pytest.MonkeyPatch,
    case: str,
    fund: str,
) -> None:
    """With a stub in place of the reconciliation's body, a statement that
    is null, a difference of one cent either way, a reconciliation that is
    not current, and a difference or a reconciliation that is null each end
    the call `failed` with `internal_error` and store no packet, whichever
    of the two bank accounts it is."""
    made = packet_books(world)
    payload = packet_payload(made.association_id, "2025-02", "A note")
    monkeypatch.setattr(
        content_module,
        "reconciliation_body",
        _body_changer(made.bank_accounts[fund], BODY_CASES[case]),
    )
    _fails(world, clients, payload)
    monkeypatch.undo()
    # With the real body the same call is carried out.
    assert (
        make_packet(world.admin, made.association_id, "2025-02", "A note").version == 1
    )


@pytest.mark.django_db
def test_a_packet_needs_a_cash_account_for_every_fund_and_figures_that_fit(
    world: World, clients: dict[str, ApiClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """With `CASH_ROLES` stubbed to lack one fund, and with a statement
    function stubbed to give a figure above `MAX_SAFE_CENTS`, positive or
    negative, the call ends `failed` with `internal_error` and stores no
    packet. A figure of exactly `MAX_SAFE_CENTS` is stored."""
    made = packet_books(world)
    association_id = made.association_id
    payload = packet_payload(association_id)
    assert CASH_ROLES == CASH_ROLE_OF_FUND
    for fund in CASH_ROLE_OF_FUND:
        monkeypatch.setattr(
            content_module,
            "CASH_ROLES",
            {code: role for code, role in CASH_ROLE_OF_FUND.items() if code != fund},
        )
        _fails(world, clients, payload)
        # The list of cash accounts itself refuses the fund, before the
        # summary is asked for it; and names every fund once it has a role.
        with pytest.raises(PacketContentError, match=f"the {fund} fund"):
            content_module.cash_accounts(association_id)
        monkeypatch.undo()
    assert [
        item["fund"]["code"] for item in content_module.cash_accounts(association_id)
    ] == ["operating", "reserve"]

    # A statement the books do not have is not saved as nothing.
    for key in STATEMENT_FUNCTIONS:
        monkeypatch.setattr(statements, key, lambda *arguments: None)
        _fails(world, clients, payload)
        monkeypatch.undo()

    real = statements.payables_aging

    def with_figure(figure: int) -> Callable[..., dict[str, Any] | None]:
        """The vendors' statement with `figure` three levels down, in the
        first row of the operating fund."""

        def stub(*arguments: Any) -> dict[str, Any] | None:
            body = real(*arguments)
            assert body is not None
            body["funds"][0]["items"][0]["days_61_90_cents"] = figure
            return body

        return stub

    assert MAX_SAFE_CENTS == 9_007_199_254_740_991
    for sign in (1, -1):
        monkeypatch.setattr(
            statements, "payables_aging", with_figure(sign * (MAX_SAFE_CENTS + 1))
        )
        _fails(world, clients, payload)
        monkeypatch.setattr(
            statements, "payables_aging", with_figure(sign * MAX_SAFE_CENTS)
        )
        stored = make_packet(world.admin, association_id)
        row = stored.content["payables_aging"]["funds"][0]["items"][0]
        assert row["days_61_90_cents"] == sign * MAX_SAFE_CENTS
        monkeypatch.undo()
    assert BoardPacket.objects.filter(association_id=association_id).count() == 2


@pytest.mark.django_db
def test_a_bank_account_opened_after_the_month_is_not_in_its_packet(
    world: World,
) -> None:
    """A packet lists the bank accounts opened on or before its month's
    last day. No command opens one later, so the test writes one by raw
    SQL: opened on the first of February, it is no part of January's
    packet, which is made without it."""
    books = cash_only_books(world, operating=40_000, reserve=90_000)
    insert_bank_account(books, "operating_cash", 40_000, opened_on="2025-02-01")
    packet = make_packet(world.admin, books.association_id, "2025-01")
    assert packet.content["bank_accounts"] == []
    assert packet.content["summary"]["bank"] == {"accounts": 0}
    # Opened on the month's last day it is in, and then it has no
    # statement: the packet is refused, not made on trust.
    other = cash_only_books(world, operating=40_000, reserve=90_000)
    insert_bank_account(other, "operating_cash", 40_000, opened_on="2025-01-31")
    outcome = run_command(
        "make_board_packet",
        packet_payload(other.association_id, "2025-01"),
        world.admin,
    )
    assert (outcome.outcome, outcome.error_code) == ("failed", "internal_error")
    assert audit_entry_of(outcome).error_detail == "PacketContentError"
    assert not BoardPacket.objects.filter(association_id=other.association_id).exists()


def test_content_is_plain_json() -> None:
    """What is saved is plain JSON data: an id is lowercase text, a date is
    YYYY-MM-DD, a tuple is a list and a key is text. A float, a time, a set
    and bytes are refused: money is never a float, and a time is written
    as text before it gets here."""
    day = datetime.date(2025, 2, 28)
    assert plain(
        {
            "id": UUID(MISSING.upper()),
            "day": day,
            "rows": (1, "a", None, True, -5),
            5: [{"days": (day,)}],
        }
    ) == {
        "id": MISSING,
        "day": "2025-02-28",
        "rows": [1, "a", None, True, -5],
        "5": [{"days": ["2025-02-28"]}],
    }
    moment = datetime.datetime(2025, 2, 28, 12, 0, tzinfo=datetime.UTC)
    for value in (1.5, 0.0, moment, {1, 2}, b"bytes", object()):
        with pytest.raises(TypeError, match="not JSON data"):
            plain({"content": [value]})


def test_the_reconciliation_body_has_no_check_of_its_size() -> None:
    """`reconciliation_body` builds the body whatever its figures are, and
    `build_reconciliation` builds the same body and refuses one a browser
    cannot read: a packet checks the size of its whole content itself."""

    def view(ledger_cents: int) -> ReconciliationView:
        return ReconciliationView(
            bank_account_id=UUID(MISSING),
            bank_account_name="Operating account",
            association_id=UUID(MISSING),
            association_name="An association",
            first_day=datetime.date(2025, 1, 1),
            last_day=datetime.date(2025, 1, 31),
            status="closed",
            closed_at=None,
            statement=(0, ledger_cents),
            lines=[],
            books=Figures(ledger_cents, (), ()),
            reconciliation=None,
        )

    fits = view(MAX_SAFE_CENTS)
    assert reconciliation_body(fits) == build_reconciliation(fits)
    assert reconciliation_body(fits)["ledger_balance_cents"] == MAX_SAFE_CENTS
    too_large = view(MAX_SAFE_CENTS + 1)
    body = reconciliation_body(too_large)
    assert body["ledger_balance_cents"] == MAX_SAFE_CENTS + 1
    assert body["statement"]["closing_balance_cents"] == MAX_SAFE_CENTS + 1
    assert body["difference_cents"] == 0
    with pytest.raises(FigureTooLarge):
        build_reconciliation(too_large)


# --- P2-3: versions ---------------------------------------------------------------


def _amounts(content: dict[str, Any]) -> dict[str, Any]:
    """Every amount of a packet's content, with each vendor's under the
    vendor's id and not at its place in a list, and without what is not an
    amount: a vendor's name, and who reconciled a bank account and when."""
    payables = {
        (fund["code"], item["vendor"]["id"]): {
            key: value for key, value in item.items() if key != "vendor"
        }
        for fund in content["payables_aging"]["funds"]
        for item in fund["items"]
    }
    payable_totals = [
        (fund["code"], fund["totals"], fund["payable_account_cents"])
        for fund in content["payables_aging"]["funds"]
    ]
    paid = {
        (payment["vendor"]["id"], payment["invoice_number"]): {
            key: value for key, value in payment.items() if key != "vendor"
        }
        for payment in content["payments"]
    }
    bank = [
        {key: value for key, value in item.items() if key != "reconciliation"}
        for item in content["bank_accounts"]
    ]
    return {
        "balance_sheet": content["balance_sheet"],
        "income_statement": content["income_statement"],
        "receivables_aging": content["receivables_aging"],
        "payables": payables,
        "payable_totals": payable_totals,
        "payments": paid,
        "bank_accounts": bank,
        "cash_accounts": content["cash_accounts"],
        "summary": content["summary"],
    }


@pytest.mark.django_db
def test_versions_keep_the_old_packet(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a packet given to a board stays as it was when a newer one
    is made;
    fails_when=version 1 changes, or version 2 replaces it;
    no_claim=one association, two months.
    """
    admin = world.admin
    made = packet_books(world, budget=False)
    association_id = made.association_id
    first = make_packet(admin, association_id, "2025-02", "The first.")
    assert first.version == 1
    first_row = packet_rows(association_id)
    assert len(first_row) == 1

    # A budget is adopted, and the packet is made again.
    adopt_packet_budget(admin, made.books)
    second = make_packet(world.actors["manager"], association_id, "2025-02")
    assert (second.version, second.note) == (2, None)
    assert second.id != first.id
    # Version 1's row is as it was, byte for byte, and both are there.
    assert packet_rows(association_id)[:1] == first_row
    assert [row[5] for row in packet_rows(association_id)] == [1, 2]
    again = BoardPacket.objects.get(pk=first.id)
    assert again.content == first.content
    # Version 1 still shows no budget, and version 2 shows it.
    assert again.content["income_statement"]["budget"] is None
    assert [
        fund["budget_net_ytd_cents"] for fund in again.content["summary"]["funds"]
    ] == [None, None]
    assert second.content["income_statement"]["budget"] is not None
    assert [
        fund["budget_net_ytd_cents"] for fund in second.content["summary"]["funds"]
    ] == [90_000, 4_000]
    assert (
        fund_of(second.content["income_statement"]["funds"], "operating")["revenue"][
            "annual_budget_cents"
        ]
        == 600_000
    )
    # Nothing but the budget's figures differs between the two.
    for key in ("balance_sheet", "receivables_aging", "payables_aging"):
        assert second.content[key] == first.content[key], key
    for key in ("cash_accounts", "bank_accounts", "payments"):
        assert second.content[key] == first.content[key], key

    # The operating statement is reconciled again by the accountant, and
    # Beta, which is owed in both funds, and Zeta, which was paid, are
    # renamed. Beta's new name sorts after Alpha's and Zeta's before
    # Alder's, so the order of the rows changes with the names.
    reconcile(world.actors["accountant"], made.statements[("operating", "2025-02")])
    old_names = {
        key: Vendor.objects.get(pk=made.vendors[key]).name for key in ("beta", "zeta")
    }
    new_names = {"beta": "Omega Services", "zeta": "Aardvark Roofing"}
    for key, name in new_names.items():
        executed(
            "update_vendor", {"vendor_id": str(made.vendors[key]), "name": name}, admin
        )
    third = make_packet(admin, association_id, "2025-02", "The third.")
    assert third.version == 3
    rows = packet_rows(association_id)
    assert rows[:1] == first_row and [row[5] for row in rows] == [1, 2, 3]
    kept = BoardPacket.objects.get(pk=second.id)
    assert kept.content == second.content

    # Version 2 keeps the first reconciler and the old names; version 3
    # has the new ones.
    def reconciler(packet: BoardPacket, fund: int) -> dict[str, Any]:
        by: dict[str, Any] = packet.content["bank_accounts"][fund]["reconciliation"][
            "by"
        ]
        return by

    def names(packet: BoardPacket) -> dict[str, str]:
        found = {}
        for fund in packet.content["payables_aging"]["funds"]:
            for item in fund["items"]:
                found[item["vendor"]["id"]] = item["vendor"]["name"]
        for payment in packet.content["payments"]:
            found[payment["vendor"]["id"]] = payment["vendor"]["name"]
        return found

    assert reconciler(kept, 0)["id"] == str(world.staff_ids["admin"])
    assert reconciler(third, 0) == {
        "type": "staff",
        "id": str(world.staff_ids["accountant"]),
        "email": world.emails["accountant"],
    }
    # The reserve account was not reconciled again.
    assert reconciler(third, 1)["id"] == str(world.staff_ids["admin"])
    assert (
        third.content["bank_accounts"][0]["reconciliation"]["reconciled_at"]
        > kept.content["bank_accounts"][0]["reconciliation"]["reconciled_at"]
    )
    for key in ("beta", "zeta"):
        vendor_id = str(made.vendors[key])
        assert names(kept)[vendor_id] == old_names[key]
        assert names(third)[vendor_id] == new_names[key]
    # The rows moved with the names: in version 3 the paid vendor is first
    # among the payments and the vendor owed in both funds last of its fund.
    assert [payment["invoice_number"] for payment in kept.content["payments"]] == [
        "AL-200",
        "ZR-001",
    ]
    assert [payment["invoice_number"] for payment in third.content["payments"]] == [
        "ZR-001",
        "AL-200",
    ]
    assert [
        item["vendor"]["id"]
        for item in fund_of(kept.content["payables_aging"]["funds"], "operating")[
            "items"
        ]
    ] == [str(made.vendors["alpha"]), str(made.vendors["beta"])]
    assert [
        item["vendor"]["id"]
        for item in fund_of(third.content["payables_aging"]["funds"], "operating")[
            "items"
        ]
    ] == [str(made.vendors["alpha"]), str(made.vendors["beta"])]
    # And every amount of the two is equal, vendor by vendor by id.
    assert _amounts(third.content) == _amounts(kept.content)
    assert third.content != kept.content

    # Another month of the same association starts again at version 1,
    # over HTTP as well as in process, and February's versions stay.
    response = post_command(
        clients["manager"],
        "make_board_packet",
        packet_payload(association_id, "2025-01"),
    )
    assert response.status_code == 200, response.content
    assert response.json()["result"]["version"] == 1
    set_company(world.company.id)
    assert make_packet(admin, association_id, "2025-01").version == 2
    assert make_packet(admin, association_id, "2025-02").version == 4
    assert packet_rows(association_id)[:1] == first_row
    # Another association's packets are numbered apart: the fixture's.
    assert BoardPacket.objects.get(pk=world.company.board_packet_id).version == 1
    other = books_of(world.company.association_ids[1])
    assert make_packet(admin, other.association_id, "2025-01").version == 2


# --- P2-4: what is refused --------------------------------------------------------


@pytest.mark.django_db
def test_make_packet_refusals(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=a packet is made only for a closed month, and a note is
    real text;
    fails_when=a packet is stored for an open month, or an empty note is
    kept;
    no_claim=one association per case.
    """
    made = packet_books(world)
    association_id = made.association_id
    no_ledger = new_association(world.admin)
    all_open = new_books(world.admin, operating=10_000)

    # An association with no ledger, whatever the month.
    for period in ("2025-01", "2099-12"):
        _refused(world, clients, packet_payload(no_ledger, period), "not_set_up")
    # A month the ledger does not have: before its first and after its last.
    for period in ("2024-12", "2026-01", "2000-01"):
        _refused(world, clients, packet_payload(association_id, period), "no_period")
    # An open month: March, after two closed months; every month of books
    # with nothing closed; and the fixture's first association.
    _refused(world, clients, packet_payload(association_id, "2025-03"), "period_open")
    for period in ("2025-01", "2025-12"):
        _refused(
            world,
            clients,
            packet_payload(all_open.association_id, period, "A note"),
            "period_open",
        )
    _refused(
        world, clients, packet_payload(world.association_id, "2025-01"), "period_open"
    )
    # An unknown association, and one of another company, which has a
    # closed January and a packet of its own.
    for unknown in (MISSING, two_companies.b.association_ids[1]):
        _refused(world, clients, packet_payload(unknown, "2025-01"), "not_found", 404)
    # A month that is not a Month, and a field the payload does not have.
    for period in ("2025-13", "2025-2", "February 2025", ""):
        _refused(
            world,
            clients,
            packet_payload(association_id, period),
            "validation_error",
            422,
        )
    _refused(
        world,
        clients,
        {**packet_payload(association_id), "content": {}},
        "validation_error",
        422,
    )
    # A note of no character, of spaces and line breaks only, and of 5,001
    # letters.
    for note in ("", " ", " \n\t \r\n ", "x" * 5_001, 5, ["A note"]):
        _refused(
            world,
            clients,
            packet_payload(association_id, "2025-02", note),
            "validation_error",
            422,
        )
    assert not BoardPacket.objects.filter(
        association_id__in=(association_id, no_ledger, all_open.association_id)
    ).exists()
    # The same payload with the one fault taken out is carried out.
    assert make_packet(world.admin, association_id, "2025-02", "x" * 5_000).version == 1


NOTE_OF_5000 = (
    'Line one.\n\n  "Quoted", and <script>alert("x")</script> & <b>bold</b>.\r\n'
    "\tLast line: "
).ljust(4_999, "y") + "."


@pytest.mark.parametrize(
    ("given", "stored"),
    [
        # 5,000 characters with line breaks, a quotation mark and a script
        # tag inside it: as given.
        (NOTE_OF_5000, NOTE_OF_5000),
        # A space before it and a line break after it: without them. What
        # is inside is kept, spaces and line breaks included.
        (" Roof repairs.\n", "Roof repairs."),
        ("\n\n  Two  spaces,\n\n a blank line. \t", "Two  spaces,\n\n a blank line."),
        # 5,000 characters once the white space around them is taken off.
        ("  " + "z" * 5_000 + "\n", "z" * 5_000),
        ("x", "x"),
        # No note: left out, and null.
        (LEFT_OUT, None),
        (None, None),
    ],
    ids=[
        "5,000 characters",
        "a space before and a line break after",
        "white space inside",
        "5,000 after stripping",
        "one character",
        "left out",
        "null",
    ],
)
@pytest.mark.django_db
def test_a_note_is_stored_as_text(
    world: World, clients: dict[str, ApiClient], given: Any, stored: str | None
) -> None:
    """A note is stored as the text it was given as, without the white
    space around it, in process and over HTTP; a missing note and a null
    note are both stored as no note."""
    assert len(NOTE_OF_5000) == 5_000
    association_id = world.company.association_ids[1]
    payload = packet_payload(association_id, "2025-01", given)
    in_process = executed("make_board_packet", payload, world.admin)
    response = post_command(clients["manager"], "make_board_packet", payload)
    assert response.status_code == 200, response.content
    set_company(world.company.id)
    for packet_id in (
        in_process["board_packet_id"],
        response.json()["result"]["board_packet_id"],
    ):
        assert BoardPacket.objects.get(pk=packet_id).note == stored
    # The fixture's packet is version 1 and keeps its own note.
    assert list(
        BoardPacket.objects.filter(association_id=association_id)
        .order_by("version")
        .values_list("version", "note")
    ) == [(1, "For the board."), (2, stored), (3, stored)]


# --- P2-5: who may make one -------------------------------------------------------


@pytest.mark.django_db
def test_packet_roles_and_agent(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=staff who run the association make packets, and an agent
    only at the level set;
    fails_when=`read_only` makes one, or an agent's call runs at the
    default level;
    no_claim=one agent.
    """
    association_id = world.company.association_ids[1]
    payload = packet_payload(association_id, "2025-01")
    packets = BoardPacket.objects.filter(association_id=association_id)
    assert packets.count() == 1

    # Staff: in process and over HTTP, role by role.
    version = 1
    for role in ROLES:
        allowed = role in ("admin", "accountant", "manager")
        before = _state()
        outcome = run_command("make_board_packet", payload, world.actors[role])
        response = post_command(clients[role], "make_board_packet", payload)
        set_company(world.company.id)
        if not allowed:
            assert role == "read_only"
            assert (outcome.outcome, outcome.error_code) == (
                "denied_permission",
                "forbidden",
            )
            assert response.status_code == 403
            assert response.json()["outcome"] == "denied_permission"
            assert _state() == before
            continue
        assert (outcome.outcome, outcome.error_code) == ("executed", None), role
        assert response.status_code == 200, role
        made = [outcome.result, response.json()["result"]]
        for result in made:
            version += 1
            assert result is not None and result["version"] == version
            packet = packets.get(pk=result["board_packet_id"])
            assert (packet.made_by_type, packet.made_by_id) == (
                "staff",
                world.staff_ids[role],
            )
    assert packets.count() == 7

    # An agent, at the default level: the call is proposed and no packet
    # is stored.
    agent = world.agent
    assert autonomy_level(association_id, "make_board_packet") == "suggest"
    before = _state()
    proposed = run_command(
        "make_board_packet",
        packet_payload(association_id, "2025-01", "Drafted."),
        agent,
    )
    assert proposed.outcome == "proposed", proposed
    after = _state()
    assert after[0] == before[0]
    assert after[1] == {
        **before[1],
        "proposal": before[1]["proposal"] + 1,
        "command_result": before[1]["command_result"] + 1,
    }
    assert proposed.result is not None
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    assert (proposal.command_name, proposal.reason, proposal.status) == (
        "make_board_packet",
        "suggest",
        "pending",
    )
    # A read-only user may not approve it. When the manager approves it,
    # the packet is stored with the manager as its maker.
    denied = run_command(
        "approve_proposal",
        {"proposal_id": str(proposal.id)},
        world.actors["read_only"],
    )
    assert denied.outcome == "denied_permission", denied
    assert packets.count() == 7
    approved = executed(
        "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors["manager"]
    )
    assert approved["result"]["version"] == 8
    packet = packets.get(pk=approved["result"]["board_packet_id"])
    assert (packet.made_by_type, packet.made_by_id, packet.note) == (
        "staff",
        world.staff_ids["manager"],
        "Drafted.",
    )

    # At the level `auto`, which the command allows, the agent's call is
    # carried out with the agent as the maker.
    command = registered_commands()["make_board_packet"]
    assert command.agent_may_execute is True
    executed(
        "set_autonomy_level",
        {
            "association_id": str(association_id),
            "command_name": "make_board_packet",
            "level": "auto",
        },
        world.admin,
    )
    carried_out = run_command("make_board_packet", payload, agent)
    assert (carried_out.outcome, carried_out.error_code) == ("executed", None)
    assert carried_out.result is not None and carried_out.result["version"] == 9
    packet = packets.get(pk=carried_out.result["board_packet_id"])
    assert (packet.made_by_type, packet.made_by_id) == ("agent", world.company.agent_id)
    # It moves no money, so no spend cap is asked: none is set for it.
    assert command.moves_money is False
    assert run_sql(
        "SELECT count(*) FROM spend_cap WHERE command_name = 'make_board_packet'"
    ) == [(0,)]
    # At `off` the agent's call is blocked and stores nothing.
    executed(
        "set_autonomy_level",
        {
            "association_id": str(association_id),
            "command_name": "make_board_packet",
            "level": "off",
        },
        world.admin,
    )
    blocked = run_command("make_board_packet", payload, agent)
    assert blocked.outcome == "blocked_off", blocked
    assert packets.count() == 9
    # The system actor, which passes the permission step.
    assert [packet.version for packet in packets.order_by("version")] == list(
        range(1, 10)
    )


@pytest.mark.django_db
def test_the_registry_holds_the_packet_command() -> None:
    """P2-17: the registry holds `make_board_packet` for an admin, an
    accountant and a manager, open to agents, not moving money, from the
    package `packets.commands.`, and it is the one command of that
    package."""
    commands = {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("packets.commands.")
    }
    assert set(commands) == {"make_board_packet"}
    command = commands["make_board_packet"]
    assert command.name == "make_board_packet"
    assert command.__module__ == "packets.commands.make_board_packet"
    assert command.permission_roles == frozenset({"admin", "accountant", "manager"})
    assert command.agent_may_execute is True
    assert command.moves_money is False
    assert command.amount_cents(None) == 0
    assert "make_board_packet" not in CONTROL_COMMANDS
    assert command.Payload.__name__ == "MakeBoardPacketPayload"
    assert command.Result.__name__ == "MakeBoardPacketResult"
    assert set(command.Result.model_fields) == {"board_packet_id", "version"}
    assert set(command.Payload.model_fields) == {"association_id", "period", "note"}


# --- P2-6: a replayed call --------------------------------------------------------


@pytest.mark.django_db
def test_a_replayed_packet_call_inserts_nothing(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """The same `make_board_packet` call under the same key returns the
    stored result and inserts nothing, in process and over HTTP; a call
    with the note left out and one with a null note are the same call; a
    different payload under that key is refused; and without the key the
    same payload makes the next version."""
    association_id = world.company.association_ids[1]
    payload = packet_payload(association_id, "2025-01", "Once.")
    key = uuid4().hex
    first = run_command("make_board_packet", payload, world.admin, key)
    assert (first.outcome, first.replayed) == ("executed", False), first
    assert first.result is not None and first.result["version"] == 2
    stored = _state()
    audits = AuditEntry.objects.count()
    again = run_command("make_board_packet", payload, world.admin, key)
    assert (again.outcome, again.replayed, again.result, again.audit_id) == (
        "executed",
        True,
        first.result,
        first.audit_id,
    )
    assert _state() == stored
    assert AuditEntry.objects.count() == audits
    # Another note under the same key is another call.
    other = run_command(
        "make_board_packet",
        packet_payload(association_id, "2025-01", "Twice."),
        world.admin,
        key,
    )
    assert (other.outcome, other.error_code) == (
        "rejected_invalid",
        "key_reuse_mismatch",
    )
    assert _state() == stored

    # Over HTTP: the second answer is the first, and one packet is stored.
    # The first call leaves the note out and the second sends null.
    http_key = uuid4().hex
    answers = [
        post_command(clients["manager"], "make_board_packet", body, http_key)
        for body in (
            packet_payload(association_id, "2025-01"),
            packet_payload(association_id, "2025-01", None),
        )
    ]
    assert [answer.status_code for answer in answers] == [200, 200]
    assert answers[0].json() == answers[1].json()
    assert answers[0].json()["result"]["version"] == 3
    set_company(world.company.id)
    assert BoardPacket.objects.filter(association_id=association_id).count() == 3
    # Without the key the same payload is the next version.
    assert make_packet(world.admin, association_id, "2025-01", "Once.").version == 4


# --- P2-8: nothing else changes ---------------------------------------------------


def _checksums() -> dict[str, tuple[int, str]]:
    """For every fenced table, how many rows the company that is set has in
    it and a checksum of them all, in id order."""
    sums = {}
    for table in fenced_tables():
        ((count, checksum),) = run_sql(
            "SELECT count(*), COALESCE(md5(string_agg(md5(t::text), '' "
            f"ORDER BY t.id)), '') FROM {table} t"
        )
        sums[table] = (int(count), str(checksum))
    return sums


@pytest.mark.django_db
def test_making_a_packet_changes_no_books(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=making a packet leaves every other table as it was;
    fails_when=any row of another table is added, changed or removed;
    no_claim=the fixture's tables.
    """
    made = packet_books(world)
    payload = packet_payload(made.association_id, "2025-02", "Nothing moves.")
    # The fixture holds no row of the inspections' ten tables
    # (docs/specs/m4-7-1-inspections.md, "Fixture"): it is given one of each.
    one_of_each(
        world.company.id,
        world.company.association_ids[0],
        world.company.unit_ids[0],
        world.company.document_id,
    )
    # Nor of the three tables of owners' emails
    # (docs/specs/m4-2-1-owner-emails.md, "Fixture"): it is given one of
    # each.
    one_of_each_of_owner_mail(
        world.company.id,
        world.company.association_ids[0],
        world.company.unit_ids[0],
    )
    # Nor of the two tables of owners' questions
    # (docs/specs/m4-3-homeowner-assistant.md): it is given one of each.
    one_of_each_of_questions(
        world.company.id,
        world.company.association_ids[0],
        world.company.unit_ids[0],
    )
    # Nor of the two tables of the vendor's portal
    # (docs/specs/m3-5-a-vendors-own-view.md, "Fixture"): it is given one
    # of each, for its own vendor.
    one_of_each_of_vendor_portal(world.company.id)
    # Nor of the four tables of architectural requests
    # (docs/specs/m2-3-architectural-requests.md): it is given one
    # of each.
    one_of_each_of_architectural_requests(
        world.company.id,
        world.company.association_ids[0],
        world.company.unit_ids[0],
    )
    # Nor of the two tables of what insurance a vendor must carry
    # (docs/specs/v3-insurance-required.md): it is given one of each.
    one_of_each_of_insurance(world.company.id)
    # Nor of the three tables of an association's rule sheet
    # (docs/specs/m5-1-association-onboarding.md): it is given one of each.
    one_of_each_of_rule_sheet(
        world.company.id,
        world.company.association_ids[0],
        world.company.document_id,
    )
    # Nor of the table of reserve plans
    # (docs/specs/f1-reserve-fund-planner.md): it is given one.
    one_of_each_of_reserve_plans(world.company.id)
    # Nor of the three tables of the invoice agent's track record
    # (docs/specs/a1-agent-track-record.md): it is given one of each.
    one_of_each_of_checks(world.company.id)
    before = _checksums()
    assert set(before) == set(fenced_tables()) and "journal_line" in before
    assert all(count > 0 for count, _ in before.values())
    # A checksum does move when a row does: one more audit entry.
    assert run_command(
        "make_board_packet", payload, world.actors["read_only"]
    ).outcome == ("denied_permission")
    denied = _checksums()
    assert {table for table in before if denied[table] != before[table]} == {
        "audit_entry"
    }

    # In process, with every statement the call runs written down.
    with CaptureQueriesContext(connection) as captured:
        outcome = run_command("make_board_packet", payload, world.admin)
    assert outcome.outcome == "executed", outcome
    after = _checksums()
    may_change = {"board_packet", "command_result", "audit_entry"}
    assert {table for table in denied if after[table] != denied[table]} == may_change
    for table in may_change:
        assert after[table][0] == denied[table][0] + 1, table
    # No statement of the call changes a row of any other table. The lock
    # on the association row changes nothing.
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "MERGE", "COPY")
    written = [
        query["sql"]
        for query in captured.captured_queries
        if query["sql"].lstrip().upper().startswith(changing)
    ]
    assert len(written) == 4, written
    targets = []
    for sql in written:
        words = sql.replace('"', "").split()
        targets.append(
            (words[0].upper(), words[2] if words[0].upper() == "INSERT" else words[1])
        )
    assert sorted(targets) == [
        ("INSERT", "audit_entry"),
        ("INSERT", "board_packet"),
        ("INSERT", "command_result"),
        ("UPDATE", "command_result"),
    ]
    assert not any(
        word in query["sql"].upper()
        for query in captured.captured_queries
        for word in (" FOR UPDATE", "FOR SHARE")
    )
    assert (
        sum(
            1
            for query in captured.captured_queries
            if "FOR NO KEY UPDATE" in query["sql"].upper()
        )
        == 1
    )

    # Over HTTP the same holds, version 2 included.
    response = post_command(clients["accountant"], "make_board_packet", payload)
    assert response.status_code == 200, response.content
    assert response.json()["result"]["version"] == 2
    set_company(world.company.id)
    last = _checksums()
    assert {table for table in after if last[table] != after[table]} == may_change
    for table in may_change:
        assert last[table][0] == after[table][0] + 1, table
    assert_ties(made.association_id)
