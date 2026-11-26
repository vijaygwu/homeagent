"""The seven bank commands, in process and over HTTP: the two new accounts
of the chart, moving the reserve share, opening a bank account, taking in a
statement, matching, recording a fee and interest, and reconciling (L7-1 to
L7-9, L7-11 and L7-11b, with the roles of the seven commands).

Every test here ends with the books sound: see `every_scenario_ties`. The
refusals of a reconciliation that need rows written by raw SQL are in
test_bank_reconcile.py, and the close in test_bank_close.py.
"""

import datetime
import json
from collections.abc import Iterator
from typing import Any
from uuid import UUID

import pytest

from actions.execute import autonomy_level
from actions.models import Proposal, SpendCap
from actions.registry import registered_commands
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import ApiClient, executed, run_command
from ledger.balances import account_balances, fund_totals
from ledger.checks import bank_problems
from ledger.models import (
    Account,
    BankAccount,
    BankLine,
    BankMatch,
    BankReconciliation,
    BankStatement,
    Fund,
    JournalEntry,
    Period,
)
from ledger.tests.banking import (
    FEBRUARY_FIGURES,
    JANUARY_FIGURES,
    bank_rows,
    cash_balance,
    cash_line,
    import_statement,
    line_ids,
    line_payload,
    lines_of,
    match_line,
    match_line_payload,
    match_statement,
    matched_to,
    matches_of,
    open_account,
    open_payload,
    reconcile,
    reconcile_february,
    reconcile_january,
    reconciliations_of,
    record_item,
    statement_payload,
    transfer,
    transfer_payload,
    two_months,
)
from ledger.tests.books import (
    Books,
    close_period,
    journal,
    new_association,
    new_books,
    run_sql,
    stored_lines,
)
from ledger.tests.closing import close, close_payload
from ledger.tests.documents import (
    assert_ties,
    bill,
    day,
    document_rows,
    no_problems,
    pay,
    payment_payload,
    problems,
)
from ledger.tests.payments import (
    FAR_FUTURE,
    approve,
    new_bill,
    pay_bill,
    pay_payload,
    payment_rows,
)
from tenancy.context import set_company

MISSING = "01960000-0000-7000-8000-00000000dead"
# The seven commands of this child.
BANK_COMMANDS = (
    "open_bank_account",
    "import_bank_statement",
    "match_bank_statement",
    "match_bank_line",
    "record_bank_item",
    "transfer_between_funds",
    "reconcile_bank_account",
)


@pytest.fixture(autouse=True)
def every_scenario_ties(world: World) -> Iterator[None]:
    """After every scenario in this module, in every association of the
    company that has a ledger, the five check functions return no problem
    and every fund sums to zero, as of every date from the earliest entry
    to the latest, and as of a date after everything."""
    yield
    set_company(world.company.id)
    for association_id in set(Fund.objects.values_list("association_id", flat=True)):
        assert_ties(association_id)
        assert problems(association_id, FAR_FUTURE) == no_problems()
        assert set(fund_totals(association_id, day(FAR_FUTURE)).values()) == {0}


@pytest.fixture
def clients(world: World) -> dict[str, ApiClient]:
    """One signed-in client per staff role."""
    return {role: world.client(role) for role in ROLES}


def _state(association_id: UUID) -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: the journal, the
    documents, the approvals and payments of bills and the five bank tables
    of an association, and the row counts of every table."""
    counts = table_counts()
    del counts["audit_entry"]
    return (
        journal(association_id),
        document_rows(association_id),
        payment_rows(association_id),
        bank_rows(association_id),
        counts,
    )


def _refused(
    world: World,
    clients: dict[str, ApiClient],
    name: str,
    payload: dict[str, Any],
    code: str,
    status: int = 409,
    role: str = "admin",
    detail: str | None = None,
) -> None:
    """The call, made by the staff member with `role`, ends
    `rejected_invalid` with `code`, in process and over HTTP with `status`,
    with `detail` if one is named, and each time writes one audit entry."""
    audits = AuditEntry.objects.count()
    outcome = run_command(name, payload, world.actors[role])
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert audit_entry_of(outcome).error_code == code
    response = post_command(clients[role], name, payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    if detail is not None:
        assert (outcome.detail, body["detail"]) == (detail, detail)
    set_company(world.company.id)
    assert AuditEntry.objects.count() == audits + 2


def _owing(world: World, books: Books, reserve_cents: int) -> UUID:
    """A unit billed for January with a reserve share: the operating fund
    then owes the reserve fund `reserve_cents` from January 1. Returns the
    unit."""
    unit_id = world.fresh_unit(books.association_id)
    bill(
        world.admin, unit_id, "2025-01", "2025-01-01", 4 * reserve_cents, reserve_cents
    )
    return unit_id


def _balances(books: Books, as_of: str) -> dict[str, int]:
    """Every account's signed balance as of a date, by role, without the
    zeros."""
    balances = account_balances(books.association_id, day(as_of))
    return {
        role: balances[account.id]
        for role, account in books.accounts.items()
        if balances[account.id]
    }


# --- L7-1: the chart ----------------------------------------------------------


@pytest.mark.django_db
def test_set_up_ledger_creates_26_accounts_with_bank_fees_and_interest_income(
    world: World,
) -> None:
    """`set_up_ledger` creates 26 accounts, 17 in the operating fund and 9
    in the reserve fund, and the two new rows are exactly those of the
    spec's table."""
    books = new_books(world.admin)
    chart = list(
        Account.objects.filter(association_id=books.association_id)
        .order_by("fund__code", "code")
        .values_list("fund__code", "code", "role", "name", "type", "subledger")
    )
    assert len(chart) == 26
    assert [row[0] for row in chart].count("operating") == 17
    assert [row[0] for row in chart].count("reserve") == 9
    assert [row for row in chart if row[1] in ("6300", "4600")] == [
        ("operating", "6300", "expense_bank_fees", "Bank fees", "expense", "none"),
        (
            "reserve",
            "4600",
            "reserve_interest_income",
            "Interest income",
            "revenue",
            "none",
        ),
    ]


# --- L7-2: moving the reserve share -------------------------------------------


@pytest.mark.django_db
def test_transfer_settles_the_funds(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=moving the reserve share clears what one fund owes the other
    and leaves each fund in balance;
    fails_when=a line's account, side or amount differs, more than is owed
    or held can be moved, or an interfund account is not zero afterwards;
    no_claim=one association.
    """
    books = new_books(world.admin, operating=100_000)
    association_id = books.association_id
    _owing(world, books, 23_596)
    assert _balances(books, "2025-01-25")["due_to_reserve"] == -23_596

    # One cent more than is owed changes nothing.
    before = _state(association_id)
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(books, "2025-01-25", 23_597),
        "exceeds_owed",
    )
    assert _state(association_id) == before

    counts = table_counts()
    response = post_command(
        clients["accountant"],
        "transfer_between_funds",
        transfer_payload(books, "2025-01-25", 23_596),
    )

    assert response.status_code == 200, response.content
    body = response.json()
    set_company(world.company.id)
    assert set(body["result"]) == {"entry_id"}
    entry = JournalEntry.objects.get(pk=body["result"]["entry_id"])
    assert (
        entry.kind,
        entry.memo,
        entry.entry_date,
        entry.line_count,
        entry.actor_type,
        entry.actor_id,
        entry.command_name,
    ) == (
        "interfund_transfer",
        "Transfer to reserve",
        datetime.date(2025, 1, 25),
        4,
        "staff",
        world.staff_ids["accountant"],
        "transfer_between_funds",
    )
    # One entry of four lines, with exactly these accounts and sides.
    assert stored_lines(entry.id) == [
        (1, "due_to_reserve", "operating", 23_596),
        (2, "operating_cash", "operating", -23_596),
        (3, "reserve_cash", "reserve", 23_596),
        (4, "due_from_operating", "reserve", -23_596),
    ]
    assert table_counts() == {
        **counts,
        "journal_entry": counts["journal_entry"] + 1,
        "journal_line": counts["journal_line"] + 4,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    # Both interfund accounts are zero, the cash has moved, and each fund
    # still balances.
    after = _balances(books, "2025-01-25")
    assert "due_to_reserve" not in after and "due_from_operating" not in after
    assert (after["operating_cash"], after["reserve_cash"]) == (76_404, 23_596)
    assert set(fund_totals(association_id, day("2025-01-25")).values()) == {0}
    # The day before, the debt is still there.
    assert _balances(books, "2025-01-24")["due_to_reserve"] == -23_596
    # Nothing is owed now: one cent is refused.
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(books, "2025-01-26", 1),
        "exceeds_owed",
    )
    # What is billed on a day is owed on that day: a share of 500 billed on
    # February 1 cannot be moved the day before, and can be moved that day.
    other = world.fresh_unit(association_id)
    bill(world.admin, other, "2025-02", "2025-02-01", 2_000, 500)
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(books, "2025-01-31", 500),
        "exceeds_owed",
    )
    transfer(world.admin, books, "2025-02-01", 500)
    assert "due_to_reserve" not in _balances(books, "2025-02-01")


@pytest.mark.django_db
def test_transfer_refusals_change_nothing(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """A transfer of one cent more than the operating account holds on its
    date ends `insufficient_cash` and one of exactly what it holds ends
    `executed`; an association with no ledger ends `not_set_up`, a closed
    month `period_closed` and a date outside the ledger's months
    `no_period`. Each refusal changes nothing."""
    # 10,000 in cash and 23,596 owed: the cash is what limits the transfer.
    books = new_books(world.admin, operating=10_000)
    association_id = books.association_id
    _owing(world, books, 23_596)
    before = _state(association_id)
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(books, "2025-01-25", 10_001),
        "insufficient_cash",
    )
    # A month that is closed, and a date the ledger has no month for.
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(books, "2026-01-10", 100),
        "no_period",
    )
    for payload in (
        transfer_payload(books, "2025-01-25", 0),
        transfer_payload(books, "2025-01-25", 100.0),
        transfer_payload(books, "January 25", 100),
        {"association_id": str(association_id), "amount_cents": 100},
    ):
        _refused(
            world, clients, "transfer_between_funds", payload, "validation_error", 422
        )
    _refused(
        world,
        clients,
        "transfer_between_funds",
        {**transfer_payload(books, "2025-01-25", 100), "association_id": MISSING},
        "not_found",
        404,
    )
    assert _state(association_id) == before

    no_ledger = new_association(world.admin)
    _refused(
        world,
        clients,
        "transfer_between_funds",
        {
            "association_id": str(no_ledger),
            "transfer_date": "2025-01-25",
            "amount_cents": 100,
        },
        "not_set_up",
    )

    # Exactly what the account holds.
    transfer(world.admin, books, "2025-01-25", 10_000)
    assert cash_balance(books, "operating_cash", "2025-01-25") == 0
    assert _balances(books, "2025-01-25")["due_to_reserve"] == -13_596

    closed = new_books(world.admin, operating=50_000)
    _owing(world, closed, 1_000)
    close_period(closed.periods["2025-01"].id)
    before = _state(closed.association_id)
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(closed, "2025-01-25", 1_000),
        "period_closed",
    )
    assert _state(closed.association_id) == before
    # The same transfer dated in the open month after it goes through.
    transfer(world.admin, closed, "2025-02-01", 1_000)


@pytest.mark.django_db
def test_a_backdated_transfer_cannot_settle_the_same_debt_twice(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """With 100 owed from the 1st, a transfer of 100 dated the 25th ends
    `executed`, and a second transfer of 100 dated the 10th ends
    `exceeds_owed`, although 100 is owed on the 10th. A backdated transfer
    cannot take cash a later-dated payment already used either."""
    books = new_books(world.admin, operating=1_000)
    association_id = books.association_id
    _owing(world, books, 100)

    transfer(world.admin, books, "2025-01-25", 100)
    assert _balances(books, "2025-01-10")["due_to_reserve"] == -100
    before = _state(association_id)
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(books, "2025-01-10", 100),
        "exceeds_owed",
    )
    assert _state(association_id) == before

    # 250 more is owed from February 1, and the account holds 900 from
    # January 25. A payment of 800 dated February 20 leaves 100. A transfer
    # of 250 dated February 10 finds 900 on its own date and is refused:
    # the 20th would go below zero.
    unit_id = world.fresh_unit(association_id)
    bill(world.admin, unit_id, "2025-02", "2025-02-01", 1_000, 250)
    bill_id = new_bill(world.admin, books, world.company.vendor_id, 800, "2025-02-02")
    approve(world.actors["manager"], bill_id, "2025-02-03")
    pay_bill(world.admin, bill_id, "2025-02-20", 800)
    before = _state(association_id)
    _refused(
        world,
        clients,
        "transfer_between_funds",
        transfer_payload(books, "2025-02-10", 250),
        "insufficient_cash",
    )
    assert _state(association_id) == before
    transfer(world.admin, books, "2025-02-10", 100)
    assert cash_balance(books, "operating_cash", "2025-02-20") == 0


# --- L7-3: a transfer moves money ---------------------------------------------


@pytest.mark.django_db
def test_agent_transfer_is_held_to_level_and_cap(world: World) -> None:
    """`transfer_between_funds` moves money. At the default level an agent's
    transfer ends `proposed` and nothing is posted. Set to Auto with no cap
    it ends `held_over_cap`; with a cap of 10,000 cents a transfer of 10,000
    ends `executed` and one of 10,001 `held_over_cap`. `set_spend_cap`
    accepts the command, and a staff member who approves the held transfer
    makes it under their own name."""
    assert registered_commands()["transfer_between_funds"].moves_money is True
    books = new_books(world.admin, operating=100_000)
    association_id = books.association_id
    _owing(world, books, 30_000)
    agent, agent_id = world.agent, world.company.agent_id

    def nothing_posted(before: tuple[Any, ...], outcome: Any, reason: str) -> Proposal:
        assert outcome.result is not None
        after = _state(association_id)
        assert after[:4] == before[:4]
        assert after[4] == {
            **before[4],
            "proposal": before[4]["proposal"] + 1,
            "command_result": before[4]["command_result"] + 1,
        }
        proposal = Proposal.objects.get(pk=outcome.result["proposal_id"])
        assert (proposal.command_name, proposal.status, proposal.reason) == (
            "transfer_between_funds",
            "pending",
            reason,
        )
        return proposal

    at_the_cap = transfer_payload(books, "2025-01-25", 10_000)
    assert autonomy_level(association_id, "transfer_between_funds") == "suggest"
    before = _state(association_id)
    outcome = run_command("transfer_between_funds", at_the_cap, agent)
    assert outcome.outcome == "proposed", outcome
    nothing_posted(before, outcome, "suggest")

    executed(
        "set_autonomy_level",
        {
            "association_id": str(association_id),
            "command_name": "transfer_between_funds",
            "level": "auto",
        },
        world.admin,
    )
    assert not SpendCap.objects.filter(command_name="transfer_between_funds").exists()
    before = _state(association_id)
    outcome = run_command("transfer_between_funds", at_the_cap, agent)
    assert outcome.outcome == "held_over_cap", outcome
    nothing_posted(before, outcome, "over_cap")

    executed(
        "set_spend_cap",
        {
            "association_id": str(association_id),
            "command_name": "transfer_between_funds",
            "cap_cents": 10_000,
        },
        world.admin,
    )
    outcome = run_command("transfer_between_funds", at_the_cap, agent)
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    entry = JournalEntry.objects.get(pk=outcome.result["entry_id"])
    assert (entry.kind, entry.actor_type, entry.actor_id) == (
        "interfund_transfer",
        "agent",
        agent_id,
    )

    before = _state(association_id)
    over_the_cap = transfer_payload(books, "2025-01-26", 10_001)
    outcome = run_command("transfer_between_funds", over_the_cap, agent)
    assert outcome.outcome == "held_over_cap", outcome
    held = nothing_posted(before, outcome, "over_cap")
    approval = run_command(
        "approve_proposal", {"proposal_id": str(held.id)}, world.actors["accountant"]
    )
    assert approval.outcome == "executed", approval
    by_staff = JournalEntry.objects.filter(
        association_id=association_id, kind="interfund_transfer"
    ).latest("id")
    assert (by_staff.actor_type, by_staff.actor_id, by_staff.entry_date) == (
        "staff",
        world.staff_ids["accountant"],
        datetime.date(2025, 1, 26),
    )
    assert _balances(books, "2025-01-31")["due_to_reserve"] == -9_999


# --- L7-4: opening a bank account ---------------------------------------------


@pytest.mark.django_db
def test_open_bank_account_stands_behind_each_cash_account(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """`open_bank_account` ends `executed` for each cash account with the
    opening entry's amount, and for a ledger set up with no opening cash
    with an opening balance of 0. It posts nothing."""
    books = new_books(world.admin, operating=141_576, reserve=802_264)
    association_id = books.association_id
    counts, entries = table_counts(), journal(association_id)

    response = post_command(
        clients["accountant"],
        "open_bank_account",
        open_payload(books, "operating_cash", 141_576, name="  Operating account "),
    )

    assert response.status_code == 200, response.content
    body = response.json()
    set_company(world.company.id)
    assert set(body["result"]) == {"bank_account_id"}
    account = BankAccount.objects.get(pk=body["result"]["bank_account_id"])
    assert (
        account.company_id,
        account.association_id,
        account.cash_account_id,
        account.name,
        account.opened_on,
        account.opening_balance_cents,
    ) == (
        world.company.id,
        association_id,
        books.accounts["operating_cash"].id,
        "Operating account",
        datetime.date(2025, 1, 1),
        141_576,
    )
    assert AuditEntry.objects.get(pk=body["audit_id"]).association_id == association_id
    reserve = open_account(world.admin, books, "reserve_cash", 802_264)
    assert BankAccount.objects.get(pk=reserve).cash_account_id == (
        books.accounts["reserve_cash"].id
    )
    # Two rows, their stored results and audit entries, and nothing else.
    assert journal(association_id) == entries
    assert table_counts() == {
        **counts,
        "bank_account": counts["bank_account"] + 2,
        "command_result": counts["command_result"] + 2,
        "audit_entry": counts["audit_entry"] + 2,
    }

    # No opening cash, and a ledger that starts in another month.
    empty = new_books(world.admin)
    for role in ("operating_cash", "reserve_cash"):
        open_account(world.admin, empty, role, 0)
    later = new_association(world.admin)
    executed(
        "set_up_ledger",
        {
            "association_id": str(later),
            "first_period": "2025-07",
            "opening_operating_cash_cents": 500,
            "opening_reserve_cash_cents": 0,
        },
        world.admin,
    )
    opened = executed(
        "open_bank_account",
        {
            "association_id": str(later),
            "account_role": "operating_cash",
            "name": "Opened in July",
            "opened_on": "2025-07-01",
            "opening_balance_cents": 500,
        },
        world.admin,
    )
    assert BankAccount.objects.get(pk=opened["bank_account_id"]).opened_on == (
        datetime.date(2025, 7, 1)
    )


@pytest.mark.django_db
def test_open_bank_account_refusals_change_nothing(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """`open_bank_account` ends `opening_mismatch` for one cent off and for
    any `opened_on` but the ledger's first day, `already_open` for a second
    account on the same cash account, `not_set_up` with no ledger, and
    `period_closed` once the ledger's first month is closed. Each changes
    nothing."""
    books = new_books(world.admin, operating=141_576, reserve=802_264)
    association_id = books.association_id
    before = _state(association_id)
    for payload in (
        open_payload(books, "operating_cash", 141_575),
        open_payload(books, "operating_cash", 141_577),
        open_payload(books, "operating_cash", 0),
        # The other account's opening cash.
        open_payload(books, "operating_cash", 802_264),
        open_payload(books, "operating_cash", 141_576, opened_on="2025-01-02"),
        open_payload(books, "operating_cash", 141_576, opened_on="2024-12-31"),
        open_payload(books, "reserve_cash", 802_264, opened_on="2025-02-01"),
    ):
        _refused(world, clients, "open_bank_account", payload, "opening_mismatch")
    for payload in (
        open_payload(books, "expense_bank_fees", 0),
        open_payload(books, "operating_cash", -1),
        open_payload(books, "operating_cash", 141_576, name=" "),
        open_payload(books, "operating_cash", 141_576, name="n" * 101),
        open_payload(books, "operating_cash", 141_576, opened_on="January 1"),
    ):
        _refused(world, clients, "open_bank_account", payload, "validation_error", 422)
    _refused(
        world,
        clients,
        "open_bank_account",
        {**open_payload(books, "operating_cash", 141_576), "association_id": MISSING},
        "not_found",
        404,
    )
    assert _state(association_id) == before
    no_ledger = new_association(world.admin)
    _refused(
        world,
        clients,
        "open_bank_account",
        {**open_payload(books), "association_id": str(no_ledger)},
        "not_set_up",
    )

    # A name of exactly 100 characters is accepted; a second account on the
    # same cash account is not, whatever it says.
    open_account(world.admin, books, "operating_cash", 141_576)
    before = _state(association_id)
    for payload in (
        open_payload(books, "operating_cash", 141_576),
        open_payload(books, "operating_cash", 1),
        open_payload(books, "operating_cash", 141_576, opened_on="2025-03-01"),
    ):
        _refused(world, clients, "open_bank_account", payload, "already_open")
    assert _state(association_id) == before

    # Once the ledger's first month is closed no bank account can appear
    # behind it, even one that names everything rightly. The month closes
    # only with its one bank account reconciled.
    statement = import_statement(
        world.admin,
        BankAccount.objects.get(association_id=association_id).id,
        "2025-01",
        141_576,
        [],
    )
    reconcile(world.admin, statement)
    close(world.admin, association_id, "2025-01")
    before = _state(association_id)
    _refused(
        world,
        clients,
        "open_bank_account",
        open_payload(books, "reserve_cash", 802_264),
        "period_closed",
    )
    assert _state(association_id) == before
    assert BankAccount.objects.filter(association_id=association_id).count() == 1


# --- L7-5: taking in a statement ----------------------------------------------


@pytest.mark.django_db
def test_statement_must_add_up_and_follow_on(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a statement that does not continue from the last or does not
    add up is not taken in;
    fails_when=a statement one cent off, out of order or with a line outside
    its month is stored;
    no_claim=figures written by hand.
    """
    books = new_books(world.admin, operating=100_000)
    association_id = books.association_id
    account = open_account(world.admin, books, "operating_cash", 100_000)
    january = [
        ("2025-01-01", "deposit", 30_000, "DEP-check-2024-12-30"),
        ("2025-01-24", "check", 12_500, "1001"),
        ("2025-01-25", "transfer", 4_000, "TRF-2025-01", "out"),
        ("2025-01-25", "transfer", 500, "TRF-BACK", "in"),
        ("2025-01-30", "ach", 2_000, "ACH-000001"),
        ("2025-01-31", "fee", 1_500, "FEE-2025-01"),
        ("2025-01-31", "interest", 10, "INT-2025-01"),
    ]
    good = statement_payload(account, "2025-01", 100_000, january)
    assert good["closing_balance_cents"] == 110_510

    # Out of order: February before January.
    before = _state(association_id)
    _refused(
        world,
        clients,
        "import_bank_statement",
        statement_payload(account, "2025-02", 100_000, []),
        "statement_out_of_order",
    )
    # The first statement opens with the account's opening balance.
    for cents in (99_999, 100_001, 0):
        _refused(
            world,
            clients,
            "import_bank_statement",
            statement_payload(account, "2025-01", cents, january),
            "opening_mismatch",
        )
    # A line dated the day before the month, and the day after.
    for outside in ("2024-12-31", "2025-02-01"):
        _refused(
            world,
            clients,
            "import_bank_statement",
            statement_payload(
                account,
                "2025-01",
                100_000,
                [*january, (outside, "deposit", 100, "DEP-ach-2025-01-30")],
            ),
            "line_outside_period",
        )
    # A fee that comes in, interest that goes out, a deposit that goes out
    # and a check that comes in.
    for kind, direction in (
        ("fee", "in"),
        ("interest", "out"),
        ("deposit", "out"),
        ("check", "in"),
        ("ach", "in"),
    ):
        wrong_way = statement_payload(
            account,
            "2025-01",
            100_000,
            [*january, ("2025-01-15", kind, 100, "WRONG-WAY", direction)],
        )
        _refused(
            world, clients, "import_bank_statement", wrong_way, "direction_mismatch"
        )
    # A closing balance one cent off, either way.
    for cents in (110_509, 110_511):
        _refused(
            world,
            clients,
            "import_bank_statement",
            statement_payload(account, "2025-01", 100_000, january, cents),
            "does_not_add_up",
        )
    # A month the ledger has no period for, and one it has before the
    # account opened.
    _refused(
        world,
        clients,
        "import_bank_statement",
        statement_payload(account, "2026-01", 100_000, []),
        "no_period",
    )
    _refused(
        world,
        clients,
        "import_bank_statement",
        {**good, "bank_account_id": MISSING},
        "not_found",
        404,
    )
    line = line_payload("2025-01-15", "deposit", 100, "DEP")
    for payload in (
        {**good, "period": "2025-1"},
        {**good, "opening_balance_cents": -1},
        {**good, "closing_balance_cents": 110_510.0},
        {**good, "lines": [{**line, "kind": "wire"}]},
        {**good, "lines": [{**line, "direction": "sideways"}]},
        {**good, "lines": [{**line, "amount_cents": 0}]},
        {**good, "lines": [{**line, "reference": ""}]},
        {**good, "lines": [{**line, "reference": "r" * 101}]},
        {**good, "lines": [{**line, "description": "d" * 201}]},
        {**good, "lines": [{**line, "posted_date": "2025-01-32"}]},
        {**good, "lines": [{**line, "note": "extra"}]},
        # 501 lines.
        statement_payload(
            account,
            "2025-01",
            100_000,
            [("2025-01-15", "deposit", 1, f"DEP-{n}") for n in range(501)],
        ),
    ):
        _refused(
            world, clients, "import_bank_statement", payload, "validation_error", 422
        )
    assert _state(association_id) == before
    assert not BankStatement.objects.filter(bank_account_id=account).exists()

    # The statement, and its lines in payload order, numbered from 1.
    counts = table_counts()
    response = post_command(clients["accountant"], "import_bank_statement", good)
    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    assert set(result) == {"statement_id", "line_count"}
    assert result["line_count"] == 7
    statement = BankStatement.objects.get(pk=result["statement_id"])
    assert (
        statement.association_id,
        statement.bank_account_id,
        statement.period_id,
        statement.opening_balance_cents,
        statement.closing_balance_cents,
        statement.line_count,
    ) == (
        association_id,
        account,
        books.periods["2025-01"].id,
        100_000,
        110_510,
        7,
    )
    assert [
        (
            line.line_no,
            line.posted_date.isoformat(),
            line.kind,
            line.amount_cents,
            line.reference,
            line.direction,
            line.description,
        )
        for line in lines_of(statement.id)
    ] == [
        (
            1,
            "2025-01-01",
            "deposit",
            30_000,
            "DEP-check-2024-12-30",
            "in",
            "deposit DEP-check-2024-12-30",
        ),
        (2, "2025-01-24", "check", 12_500, "1001", "out", "check 1001"),
        (
            3,
            "2025-01-25",
            "transfer",
            4_000,
            "TRF-2025-01",
            "out",
            "transfer TRF-2025-01",
        ),
        (4, "2025-01-25", "transfer", 500, "TRF-BACK", "in", "transfer TRF-BACK"),
        (5, "2025-01-30", "ach", 2_000, "ACH-000001", "out", "ach ACH-000001"),
        (6, "2025-01-31", "fee", 1_500, "FEE-2025-01", "out", "fee FEE-2025-01"),
        (7, "2025-01-31", "interest", 10, "INT-2025-01", "in", "interest INT-2025-01"),
    ]
    # It posts nothing: one statement, seven lines, the stored result and
    # the audit entry.
    assert table_counts() == {
        **counts,
        "bank_statement": counts["bank_statement"] + 1,
        "bank_line": counts["bank_line"] + 7,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }

    # January again, whatever it holds; March before February; and
    # February opening one cent off January's closing balance.
    before = _state(association_id)
    for again in (good, statement_payload(account, "2025-01", 100_000, [])):
        _refused(world, clients, "import_bank_statement", again, "already_imported")
    _refused(
        world,
        clients,
        "import_bank_statement",
        statement_payload(account, "2025-03", 110_510, []),
        "statement_out_of_order",
    )
    for cents in (110_509, 110_511, 100_000):
        _refused(
            world,
            clients,
            "import_bank_statement",
            statement_payload(account, "2025-02", cents, []),
            "opening_mismatch",
        )
    assert _state(association_id) == before

    # A statement with no line and equal balances is accepted, and March
    # then follows on from it.
    february = import_statement(world.admin, account, "2025-02", 110_510, [])
    assert (
        BankStatement.objects.get(pk=february).closing_balance_cents,
        BankLine.objects.filter(statement_id=february).count(),
    ) == (110_510, 0)
    import_statement(
        world.admin,
        account,
        "2025-03",
        110_510,
        [("2025-03-31", "fee", 10, "FEE-2025-03")],
    )


# A character that takes four bytes as itself and twelve as a JSON escape.
FOUR_BYTES = "\U0001f3e6"


@pytest.mark.django_db
def test_a_statement_of_500_full_lines_fits_and_a_larger_body_does_not(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """Over HTTP, a statement of 500 lines with every reference and
    description at full length in four-byte characters ends `executed`,
    sent once with the characters as themselves and once with every one of
    them escaped; and a body above 2,097,152 bytes is refused, with nothing
    written and no audit entry, as an oversized body is today."""
    assert len(FOUR_BYTES.encode()) == 4
    assert len(json.dumps(FOUR_BYTES)) == 2 + 12
    books = new_books(world.admin, operating=100_000)
    account = open_account(world.admin, books, "operating_cash", 100_000)
    client = clients["accountant"]

    def body(period: str, opening_cents: int, lines: int = 500) -> dict[str, Any]:
        payload = statement_payload(
            account,
            period,
            opening_cents,
            [(f"{period}-15", "deposit", 1, FOUR_BYTES * 100) for _ in range(lines)],
        )
        for line in payload["lines"]:
            line["description"] = FOUR_BYTES * 200
        return {"idempotency_key": f"full-{period}", "payload": payload}

    # As themselves: about 660,000 bytes.
    as_themselves = json.dumps(body("2025-01", 100_000), ensure_ascii=False)
    assert 600_000 < len(as_themselves.encode()) < 700_000
    response = client.post("/api/commands/import_bank_statement", as_themselves)
    assert response.status_code == 200, response.content[:500]
    assert response.json()["result"]["line_count"] == 500

    # Every one of them escaped: about 1,900,000 bytes, under the limit.
    escaped = json.dumps(body("2025-02", 100_500), ensure_ascii=True)
    assert FOUR_BYTES not in escaped
    assert 1_800_000 < len(escaped.encode()) < 2_097_152
    response = client.post("/api/commands/import_bank_statement", escaped)
    assert response.status_code == 200, response.content[:500]
    assert response.json()["result"]["line_count"] == 500

    set_company(world.company.id)
    stored = BankLine.objects.filter(statement__bank_account_id=account)
    assert stored.count() == 1_000
    assert set(stored.values_list("reference", "description")) == {
        (FOUR_BYTES * 100, FOUR_BYTES * 200)
    }

    # A body above the limit is refused whatever it holds: here a valid
    # statement of March, padded with spaces, which JSON allows.
    counts = table_counts()
    march = json.dumps(body("2025-03", 101_000, lines=1))
    oversized = march + " " * (2_097_153 - len(march))
    assert len(oversized.encode()) == 2_097_153
    response = client.post("/api/commands/import_bank_statement", oversized)
    assert response.status_code == 400
    set_company(world.company.id)
    assert table_counts() == counts
    # The same statement, one byte shorter, is taken in.
    response = client.post("/api/commands/import_bank_statement", oversized[:-1])
    assert response.status_code == 200, response.content[:500]


# --- L7-6: the matching rules -------------------------------------------------


@pytest.mark.django_db
def test_matching_rules(world: World) -> None:
    """protects=each kind of bank line is matched to exactly the entries it
    accounts for, and to nothing when the amounts differ;
    fails_when=a line is matched to the wrong lines, matched when the sum is
    off, or matched twice;
    no_claim=the reference forms of the made-up bank only.
    """
    admin, manager = world.admin, world.actors["manager"]
    books = new_books(admin, operating=1_000_000, reserve=2_000_000)
    association_id = books.association_id
    operating = open_account(admin, books, "operating_cash", 1_000_000)
    reserve = open_account(admin, books, "reserve_cash", 2_000_000)
    # 10,000 owed to the reserve fund from January 1.
    unit_id = _owing(world, books, 10_000)

    def received(received_date: str, cents: int, method: str) -> UUID:
        """An owner payment; returns the id of its cash line."""
        result = executed(
            "record_owner_payment",
            payment_payload(unit_id, received_date, cents, method),
            admin,
        )
        return cash_line(result["entry_id"])

    def paid(cents: int, paid_date: str, **method: Any) -> UUID:
        """A vendor payment from the operating account; returns the id of
        its cash line."""
        bill_id = new_bill(admin, books, world.company.vendor_id, cents, "2025-01-05")
        approve(manager, bill_id, "2025-01-06")
        result = pay_bill(admin, bill_id, paid_date, cents, **method)
        return cash_line(result["entry_id"])

    def moved(transfer_date: str, cents: int) -> tuple[UUID, UUID]:
        """A transfer; returns the ids of its two cash lines."""
        entry_id = transfer(admin, books, transfer_date, cents)
        return cash_line(entry_id), cash_line(entry_id, "reserve_cash")

    # Three payments by check on the 10th, which one deposit accounts for,
    # beside one by bank transfer on the same day, which it does not.
    by_check = [
        received("2025-01-10", cents, "check") for cents in (10_000, 20_000, 30_000)
    ]
    received("2025-01-10", 7_777, "ach")
    # One more by check two days later, which no line of the bank shows:
    # the deposit of the 10th is that day's payments and not every check.
    received("2025-01-12", 1_234, "check")
    # Two payments by bank transfer on the 11th: 9,000 in all.
    received("2025-01-11", 4_000, "ach")
    received("2025-01-11", 5_000, "ach")
    by_ach = paid(7_000, "2025-01-16", method="ach", reference="ACH-000001")
    # A second bank transfer, under another reference, which the bank does
    # not show: a line is matched by its reference and not to every one.
    paid(650, "2025-01-18", method="ach", reference="ACH-000002")
    check_1001 = paid(12_500, "2025-01-15", check_number=1001)
    # Paid the day after its line at the bank.
    paid(800, "2025-01-22", check_number=1002)
    alone = moved("2025-01-25", 5_000)
    of_300, of_400 = moved("2025-01-26", 300), moved("2025-01-26", 400)
    # Two transfers of one amount on one day.
    moved("2025-01-27", 250)
    moved("2025-01-27", 250)
    # A transfer of 300 again, two days after the first: each is matched to
    # the line of its own day.
    later_300 = moved("2025-01-28", 300)

    operating_statement = import_statement(
        admin,
        operating,
        "2025-01",
        1_000_000,
        [
            ("2025-01-12", "deposit", 60_000, "DEP-check-2025-01-10"),
            # One cent more than the two payments of the 11th.
            ("2025-01-13", "deposit", 9_001, "DEP-ach-2025-01-11"),
            ("2025-01-17", "ach", 7_000, "ACH-000001"),
            ("2025-01-20", "check", 12_500, "1001"),
            ("2025-01-21", "check", 800, "1002"),
            # A check number no payment has.
            ("2025-01-22", "check", 100, "9999"),
            ("2025-01-25", "transfer", 5_000, "TRF-2025-01", "out"),
            ("2025-01-26", "transfer", 300, "TRF-A", "out"),
            ("2025-01-26", "transfer", 400, "TRF-B", "out"),
            ("2025-01-27", "transfer", 250, "TRF-C", "out"),
            ("2025-01-28", "transfer", 300, "TRF-D", "out"),
            ("2025-01-31", "fee", 2_500, "FEE-2025-01"),
        ],
    )
    reserve_statement = import_statement(
        admin,
        reserve,
        "2025-01",
        2_000_000,
        [
            ("2025-01-25", "transfer", 5_000, "TRF-2025-01", "in"),
            ("2025-01-26", "transfer", 400, "TRF-B", "in"),
            ("2025-01-26", "transfer", 300, "TRF-A", "in"),
            ("2025-01-27", "transfer", 250, "TRF-C", "in"),
            ("2025-01-28", "transfer", 300, "TRF-D", "in"),
            ("2025-01-31", "interest", 300, "INT-2025-01"),
        ],
    )
    counts, entries = table_counts(), journal(association_id)

    assert match_statement(world.actors["accountant"], operating_statement) == {
        "matched": 7,
        "unmatched": 5,
    }
    # Each line to exactly the journal lines the rule of its kind names.
    assert matches_of(operating_statement) == {
        1: set(by_check),
        2: set(),
        3: {by_ach},
        4: {check_1001},
        5: set(),
        6: set(),
        7: {alone[0]},
        8: {of_300[0]},
        9: {of_400[0]},
        10: set(),
        11: {later_300[0]},
        12: set(),
    }
    assert match_statement(admin, reserve_statement) == {"matched": 4, "unmatched": 2}
    # The other side of each transfer, on its own account.
    assert matches_of(reserve_statement) == {
        1: {alone[1]},
        2: {of_400[1]},
        3: {of_300[1]},
        4: set(),
        5: {later_300[1]},
        6: set(),
    }
    # Matching posts nothing: 9 matches for the 7 lines of the first, 4 for
    # the second, and two stored results and audit entries.
    assert journal(association_id) == entries
    assert table_counts() == {
        **counts,
        "bank_match": counts["bank_match"] + 9 + 4,
        "command_result": counts["command_result"] + 2,
        "audit_entry": counts["audit_entry"] + 2,
    }

    # A second call matches nothing more and changes nothing.
    rows = bank_rows(association_id)
    assert match_statement(admin, operating_statement) == {"matched": 0, "unmatched": 5}
    assert match_statement(admin, reserve_statement) == {"matched": 0, "unmatched": 2}
    assert bank_rows(association_id) == rows

    # A statement that is not this company's or does not exist.
    outcome = run_command(
        "match_bank_statement", {"statement_id": MISSING}, world.admin
    )
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", "not_found")


@pytest.mark.django_db
def test_matching_leaves_what_it_cannot_place(world: World) -> None:
    """A deposit whose reference is not of the bank's form, a deposit on the
    reserve account, a deposit whose payments are already matched, a check
    of the other fund's cash account and a transfer on the other side are
    each left unmatched; a deposit is matched once every payment of its day
    is in the books, by a later call."""
    admin = world.admin
    books = new_books(admin, operating=50_000, reserve=50_000)
    operating = open_account(admin, books, "operating_cash", 50_000)
    reserve = open_account(admin, books, "reserve_cash", 50_000)
    unit_id = _owing(world, books, 1_000)
    first = pay(admin, unit_id, "2025-01-10", 600)
    entry_id = transfer(admin, books, "2025-01-25", 1_000)
    bill_id = new_bill(admin, books, world.company.vendor_id, 300, "2025-01-05")
    approve(world.actors["manager"], bill_id, "2025-01-06")
    check = pay_bill(admin, bill_id, "2025-01-15", 300, check_number=1001)

    statement = import_statement(
        admin,
        operating,
        "2025-01",
        50_000,
        [
            # The day's payments so far come to 600, not 1,000.
            ("2025-01-11", "deposit", 1_000, "DEP-ach-2025-01-10"),
            ("2025-01-11", "deposit", 600, "Deposit of 2025-01-10"),
            ("2025-01-11", "deposit", 600, "DEP-wire-2025-01-10"),
            ("2025-01-11", "deposit", 600, "DEP-ach-2025-02-30"),
            # The transfer left this account: a line that says it came in.
            ("2025-01-25", "transfer", 1_000, "TRF-2025-01", "in"),
            ("2025-01-20", "check", 300, "01001x"),
            # The bank shows the first deposit a second time.
            ("2025-01-12", "deposit", 1_000, "DEP-ach-2025-01-10"),
        ],
    )
    on_reserve = import_statement(
        admin,
        reserve,
        "2025-01",
        50_000,
        [
            # Owner payments and this check are on the operating account.
            ("2025-01-11", "deposit", 600, "DEP-ach-2025-01-10"),
            ("2025-01-20", "check", 300, "1001"),
            ("2025-01-25", "transfer", 1_000, "TRF-2025-01", "out"),
        ],
    )
    assert match_statement(admin, statement) == {"matched": 0, "unmatched": 7}
    assert match_statement(admin, on_reserve) == {"matched": 0, "unmatched": 3}

    # A second payment of the day arrives: the deposit of 1,000 is matched
    # by the next call, to both. The line that shows the same deposit again
    # finds the same two payments, which have their match, and is left.
    second = pay(admin, unit_id, "2025-01-10", 400)
    assert match_statement(admin, statement) == {"matched": 1, "unmatched": 6}
    assert matches_of(statement)[1] == {
        cash_line(first["entry_id"]),
        cash_line(second["entry_id"]),
    }
    assert matches_of(statement)[7] == set()
    # A third payment of that day and method leaves the matched line as it
    # is: a match is never changed.
    pay(admin, unit_id, "2025-01-10", 50)
    assert match_statement(admin, statement) == {"matched": 0, "unmatched": 6}
    assert match_statement(admin, on_reserve) == {"matched": 0, "unmatched": 3}
    # Those two cash lines are the only journal lines with a match: not the
    # third payment, not the transfer's two cash lines, not the check.
    assert set(
        BankMatch.objects.filter(association_id=books.association_id).values_list(
            "journal_line_id", flat=True
        )
    ) == {cash_line(first["entry_id"]), cash_line(second["entry_id"])}
    assert cash_line(entry_id) and cash_line(check["entry_id"])


# --- L7-7: matching by hand ---------------------------------------------------


@pytest.mark.django_db
def test_match_bank_line_matches_what_adds_up_and_refuses_the_rest(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """`match_bank_line` matches a line to journal lines that sum to it, and
    ends `already_matched`, `wrong_account`, `wrong_side`, `dated_after_bank`
    and `does_not_add_up` in the five cases the spec names, changing
    nothing; a debit of 150 and a credit of 50 offered for a deposit of 100
    end `wrong_side`. The same journal line id given twice ends
    `validation_error` with no match inserted, also when the line counted
    twice would have summed to the bank line."""
    admin = world.admin
    books = new_books(admin, operating=10_000, reserve=10_000)
    association_id = books.association_id
    operating = open_account(admin, books, "operating_cash", 10_000)
    unit_id = _owing(world, books, 1_000)

    def received(received_date: str, cents: int) -> UUID:
        return cash_line(pay(admin, unit_id, received_date, cents)["entry_id"])

    of_40, of_60 = received("2025-01-08", 40), received("2025-01-09", 60)
    of_150, of_99 = received("2025-01-09", 150), received("2025-01-09", 99)
    of_100 = received("2025-01-09", 100)
    late = received("2025-01-16", 100)
    bill_id = new_bill(admin, books, world.company.vendor_id, 50, "2025-01-05")
    approve(world.actors["manager"], bill_id, "2025-01-06")
    credit_of_50 = cash_line(
        pay_bill(admin, bill_id, "2025-01-09", 50, check_number=1001)["entry_id"]
    )
    moved = transfer(admin, books, "2025-01-12", 100)
    on_reserve = cash_line(moved, "reserve_cash")
    not_cash = cash_line(moved, "due_to_reserve")
    statement = import_statement(
        admin,
        operating,
        "2025-01",
        10_000,
        [
            ("2025-01-15", "deposit", 100, "Counter deposit 1"),
            ("2025-01-15", "deposit", 100, "Counter deposit 2"),
            ("2025-01-15", "deposit", 200, "Counter deposit 3"),
            ("2025-01-15", "check", 50, "Counter check"),
        ],
    )
    first, second, of_200, check = line_ids(statement)

    before = _state(association_id)
    cases = [
        # A journal line that is not on the account's cash account: the
        # other fund's cash, and an account that is not cash at all.
        (first, [on_reserve], "wrong_account"),
        (first, [not_cash], "wrong_account"),
        (first, [of_40, on_reserve], "wrong_account"),
        # A credit for a line that came in, and a debit for one that went
        # out. A debit of 150 and a credit of 50 are not netted to 100.
        (first, [of_150, credit_of_50], "wrong_side"),
        (first, [credit_of_50], "wrong_side"),
        (check, [of_40], "wrong_side"),
        # A journal line dated the day after the bank line.
        (first, [late], "dated_after_bank"),
        # One cent short, and too much.
        (first, [of_99], "does_not_add_up"),
        (first, [of_40, of_60, of_99], "does_not_add_up"),
        (check, [cash_line(moved)], "does_not_add_up"),
    ]
    for bank_line_id, journal_line_ids, code in cases:
        _refused(
            world,
            clients,
            "match_bank_line",
            match_line_payload(bank_line_id, journal_line_ids),
            code,
        )
    # The same id twice, also where the line counted twice would sum to the
    # bank line of 200; no id; and an id that is no journal line's.
    for payload in (
        match_line_payload(first, [of_40, of_60, of_40]),
        match_line_payload(of_200, [of_100, of_100]),
        match_line_payload(first, []),
        {"bank_line_id": str(first)},
        {"bank_line_id": str(first), "journal_line_ids": str(of_100)},
    ):
        _refused(world, clients, "match_bank_line", payload, "validation_error", 422)
    for payload in (
        match_line_payload(UUID(MISSING), [of_100]),
        match_line_payload(first, [UUID(MISSING)]),
        match_line_payload(first, [of_100, UUID(MISSING)]),
    ):
        _refused(world, clients, "match_bank_line", payload, "not_found", 404)
    assert _state(association_id) == before
    assert matches_of(statement) == {1: set(), 2: set(), 3: set(), 4: set()}

    # Two journal lines that sum to the bank line.
    counts = table_counts()
    response = post_command(
        clients["accountant"],
        "match_bank_line",
        match_line_payload(first, [of_60, of_40]),
    )
    assert response.status_code == 200, response.content
    assert response.json()["result"] == {"matched": 2}
    set_company(world.company.id)
    assert matched_to(first) == {of_40, of_60}
    assert table_counts() == {
        **counts,
        "bank_match": counts["bank_match"] + 2,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }

    # The bank line has a match; and a journal line has one, to another
    # bank line.
    before = _state(association_id)
    for bank_line_id, journal_line_ids in (
        (first, [of_100]),
        (second, [of_60, of_40]),
        (second, [of_40, of_60]),
        (of_200, [of_100, of_60, of_40]),
    ):
        _refused(
            world,
            clients,
            "match_bank_line",
            match_line_payload(bank_line_id, journal_line_ids),
            "already_matched",
        )
    assert _state(association_id) == before
    assert match_line(admin, second, [of_100]) == {"matched": 1}
    assert match_line(admin, check, [credit_of_50]) == {"matched": 1}


# --- L7-8: recording a fee and interest ---------------------------------------


@pytest.mark.django_db
def test_record_bank_item_posts_the_fee_and_the_interest(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """`record_bank_item` posts exactly two lines for a fee, a debit on
    `expense_bank_fees` and a credit on `operating_cash`, and for interest a
    debit on `reserve_cash` and a credit on `reserve_interest_income`, dated
    the line's `posted_date`, and matches the line to the entry's cash line.
    It ends `not_a_bank_item` for a deposit, `no_account_for_item` for a fee
    on the reserve account and for interest on the operating account,
    `already_matched` on a second call, and `period_closed` when the month
    is closed."""
    admin = world.admin
    books = new_books(admin, operating=10_000, reserve=20_000)
    association_id = books.association_id
    operating = open_account(admin, books, "operating_cash", 10_000)
    reserve = open_account(admin, books, "reserve_cash", 20_000)
    on_operating = import_statement(
        admin,
        operating,
        "2025-01",
        10_000,
        [
            ("2025-01-30", "fee", 2_500, "FEE-2025-01"),
            ("2025-01-31", "interest", 40, "INT-2025-01"),
            ("2025-01-31", "deposit", 100, "DEP-ach-2025-01-30"),
            ("2025-01-31", "transfer", 5, "TRF", "out"),
        ],
    )
    on_reserve = import_statement(
        admin,
        reserve,
        "2025-01",
        20_000,
        [
            ("2025-01-31", "interest", 6_316, "INT-2025-01"),
            ("2025-01-31", "fee", 30, "FEE-2025-01"),
        ],
    )
    fee, interest_on_operating, deposit, moved = line_ids(on_operating)
    interest, fee_on_reserve = line_ids(on_reserve)

    before = _state(association_id)
    for bank_line_id, code in (
        (deposit, "not_a_bank_item"),
        (moved, "not_a_bank_item"),
        (fee_on_reserve, "no_account_for_item"),
        (interest_on_operating, "no_account_for_item"),
    ):
        _refused(
            world,
            clients,
            "record_bank_item",
            {"bank_line_id": str(bank_line_id)},
            code,
        )
    _refused(
        world, clients, "record_bank_item", {"bank_line_id": MISSING}, "not_found", 404
    )
    _refused(world, clients, "record_bank_item", {}, "validation_error", 422)
    assert _state(association_id) == before

    counts = table_counts()
    response = post_command(
        clients["accountant"], "record_bank_item", {"bank_line_id": str(fee)}
    )
    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    assert set(result) == {"entry_id"}
    entry = JournalEntry.objects.get(pk=result["entry_id"])
    assert (
        entry.kind,
        entry.memo,
        entry.entry_date,
        entry.line_count,
        entry.actor_type,
        entry.actor_id,
        entry.command_name,
    ) == (
        "bank_item",
        "fee FEE-2025-01",
        datetime.date(2025, 1, 30),
        2,
        "staff",
        world.staff_ids["accountant"],
        "record_bank_item",
    )
    assert stored_lines(entry.id) == [
        (1, "expense_bank_fees", "operating", 2_500),
        (2, "operating_cash", "operating", -2_500),
    ]
    assert matched_to(fee) == {cash_line(entry.id)}
    assert table_counts() == {
        **counts,
        "journal_entry": counts["journal_entry"] + 1,
        "journal_line": counts["journal_line"] + 2,
        "bank_match": counts["bank_match"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }

    interest_entry = record_item(admin, interest)
    recorded = JournalEntry.objects.get(pk=interest_entry)
    assert (recorded.kind, recorded.memo, recorded.entry_date) == (
        "bank_item",
        "interest INT-2025-01",
        datetime.date(2025, 1, 31),
    )
    assert stored_lines(interest_entry) == [
        (1, "reserve_cash", "reserve", 6_316),
        (2, "reserve_interest_income", "reserve", -6_316),
    ]
    assert matched_to(interest) == {cash_line(interest_entry, "reserve_cash")}
    assert _balances(books, "2025-01-31") == {
        "operating_cash": 7_500,
        "operating_fund_balance": -10_000,
        "expense_bank_fees": 2_500,
        "reserve_cash": 26_316,
        "reserve_fund_balance": -20_000,
        "reserve_interest_income": -6_316,
    }

    # A second call for either line.
    before = _state(association_id)
    for bank_line_id in (fee, interest):
        _refused(
            world,
            clients,
            "record_bank_item",
            {"bank_line_id": str(bank_line_id)},
            "already_matched",
        )
    assert _state(association_id) == before

    # A fee of a month that is closed.
    closed = new_books(admin, operating=10_000)
    account = open_account(admin, closed, "operating_cash", 10_000)
    statement = import_statement(
        admin, account, "2025-01", 10_000, [("2025-01-31", "fee", 25, "FEE-2025-01")]
    )
    close_period(closed.periods["2025-01"].id)
    before = _state(closed.association_id)
    _refused(
        world,
        clients,
        "record_bank_item",
        {"bank_line_id": str(line_ids(statement)[0])},
        "period_closed",
    )
    assert _state(closed.association_id) == before
    # The books of that association are left as the raw close found them:
    # nothing matched, nothing reconciled, which the bank check passes.
    assert bank_problems(closed.association_id, day("2025-12-31")) == []


@pytest.mark.django_db
def test_agent_cannot_record_a_bank_item(world: World) -> None:
    """`set_autonomy_level` refuses `auto` for `record_bank_item`, and with
    an `auto` row for it inserted by raw SQL an agent's call ends `proposed`
    and nothing is posted. A staff member who approves the proposal records
    the fee under their own name."""
    assert registered_commands()["record_bank_item"].agent_may_execute is False
    admin = world.admin
    books = new_books(admin, operating=10_000)
    association_id = books.association_id
    account = open_account(admin, books, "operating_cash", 10_000)
    statement = import_statement(
        admin, account, "2025-01", 10_000, [("2025-01-31", "fee", 2_500, "FEE-2025-01")]
    )
    payload = {"bank_line_id": str(line_ids(statement)[0])}

    for scope in ({"association_id": str(association_id)}, {}):
        refused = run_command(
            "set_autonomy_level",
            {**scope, "command_name": "record_bank_item", "level": "auto"},
            admin,
        )
        assert (refused.outcome, refused.error_code, refused.detail) == (
            "rejected_invalid",
            "validation_error",
            "payload: level_not_allowed",
        )
    for level in ("suggest", "off"):
        executed(
            "set_autonomy_level",
            {"command_name": "record_bank_item", "level": level},
            admin,
        )

    # A row of `auto` written around the command, for the association and
    # for the whole company.
    for scope_id in (association_id, None):
        run_sql("DELETE FROM autonomy_setting WHERE command_name = 'record_bank_item'")
        run_sql(
            "INSERT INTO autonomy_setting (company_id, association_id, "
            "command_name, level) VALUES (%s, %s, 'record_bank_item', 'auto')",
            [world.company.id, scope_id],
        )
        assert autonomy_level(association_id, "record_bank_item") == "auto"
        before = _state(association_id)
        outcome = run_command("record_bank_item", payload, world.agent)
        assert outcome.outcome == "proposed", outcome
        after = _state(association_id)
        assert after[:4] == before[:4]
        assert after[4] == {
            **before[4],
            "proposal": before[4]["proposal"] + 1,
            "command_result": before[4]["command_result"] + 1,
        }
    assert not JournalEntry.objects.filter(
        association_id=association_id, kind="bank_item"
    ).exists()

    assert outcome.result is not None
    approved = run_command(
        "approve_proposal",
        {"proposal_id": outcome.result["proposal_id"]},
        world.actors["accountant"],
    )
    assert approved.outcome == "executed", approved
    entry = JournalEntry.objects.get(association_id=association_id, kind="bank_item")
    assert (entry.actor_type, entry.actor_id) == (
        "staff",
        world.staff_ids["accountant"],
    )


# --- L7-9: the figures of a reconciliation ------------------------------------


@pytest.mark.django_db
def test_reconciliation_figures(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=a reconciliation states the statement balance, the books'
    balance, what is in transit and what is outstanding, and they agree;
    fails_when=any of the written-out figures of L7-9 differs, or a month
    that does not agree is recorded as reconciled;
    no_claim=one account, two months, figures chosen by hand.
    """
    months = two_months(world)
    books, association_id = months.books, months.books.association_id
    admin = world.admin

    # While a line has no match the statement cannot be reconciled, and the
    # detail says how many lines: all three, then the fee alone.
    before = _state(association_id)
    _refused(
        world,
        clients,
        "reconcile_bank_account",
        {"statement_id": str(months.january)},
        "unmatched_lines",
        detail="3",
    )
    assert _state(association_id) == before
    assert match_statement(admin, months.january) == {"matched": 2, "unmatched": 1}
    assert matches_of(months.january) == {
        1: {cash_line(months.first_deposit_entry)},
        2: {cash_line(months.first_check_entry)},
        3: set(),
    }
    before = _state(association_id)
    _refused(
        world,
        clients,
        "reconcile_bank_account",
        {"statement_id": str(months.january)},
        "unmatched_lines",
        detail="1",
    )
    assert _state(association_id) == before
    record_item(admin, line_ids(months.january)[2])

    counts, entries = table_counts(), journal(association_id)
    response = post_command(
        clients["accountant"],
        "reconcile_bank_account",
        {"statement_id": str(months.january)},
    )

    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    # 100,000 + 30,000 - 12,500 - 1,500 at the bank; in the books also the
    # 20,000 received on the 31st and the 7,000 paid on the 30th.
    assert result == {
        "reconciliation_id": result["reconciliation_id"],
        "statement_closing_cents": 116_000,
        "ledger_balance_cents": 129_000,
        "deposits_in_transit_cents": 20_000,
        "outstanding_payments_cents": 7_000,
    }
    assert JANUARY_FIGURES == (116_000, 129_000, 20_000, 7_000)
    assert 116_000 == 129_000 - 20_000 + 7_000
    stored = BankReconciliation.objects.get(pk=result["reconciliation_id"])
    assert (
        stored.association_id,
        stored.statement_id,
        stored.statement_closing_cents,
        stored.ledger_balance_cents,
        stored.deposits_in_transit_cents,
        stored.outstanding_payments_cents,
        stored.reconciled_by_type,
        stored.reconciled_by_id,
    ) == (
        association_id,
        months.january,
        116_000,
        129_000,
        20_000,
        7_000,
        "staff",
        world.staff_ids["accountant"],
    )
    assert cash_balance(books, "operating_cash", "2025-01-31") == 129_000
    # It posts nothing: one reconciliation, its result and its audit entry.
    assert journal(association_id) == entries
    assert table_counts() == {
        **counts,
        "bank_reconciliation": counts["bank_reconciliation"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }

    # February's statement shows the second deposit on the 2nd and the
    # second check on the 5th, closes at 129,000 and reconciles with
    # nothing in transit and nothing outstanding.
    february, figures = reconcile_february(admin, months)
    assert matches_of(february) == {
        1: {cash_line(months.second_deposit_entry)},
        2: {cash_line(months.second_check_entry)},
    }
    assert {
        name: cents for name, cents in figures.items() if name.endswith("cents")
    } == {
        "statement_closing_cents": 129_000,
        "ledger_balance_cents": 129_000,
        "deposits_in_transit_cents": 0,
        "outstanding_payments_cents": 0,
    }
    assert reconciliations_of(february) == [FEBRUARY_FIGURES]
    # January's figures are as they were: what reached the bank in February
    # was still in transit and outstanding at the end of January.
    assert reconciliations_of(months.january) == [JANUARY_FIGURES]
    assert bank_problems(association_id, day("2025-02-28")) == []
    # A statement may be reconciled again, and the latest row counts.
    again = reconcile(admin, months.january)
    assert again["reconciliation_id"] != result["reconciliation_id"]
    assert reconciliations_of(months.january) == [JANUARY_FIGURES, JANUARY_FIGURES]

    outcome = run_command("reconcile_bank_account", {"statement_id": MISSING}, admin)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", "not_found")


@pytest.mark.django_db
def test_statements_are_reconciled_in_order(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """`reconcile_bank_account` ends `earlier_statement_unreconciled` for
    February while January has no reconciliation, and `executed` once it
    has one. It changes nothing when it is refused."""
    months = two_months(world)
    admin, association_id = world.admin, months.books.association_id
    assert match_statement(admin, months.january) == {"matched": 2, "unmatched": 1}
    record_item(admin, line_ids(months.january)[2])
    february = import_statement(
        admin,
        months.bank_account_id,
        "2025-02",
        116_000,
        [
            ("2025-02-02", "deposit", 20_000, "DEP-ach-2025-01-31"),
            ("2025-02-05", "check", 7_000, "1002"),
        ],
    )
    assert match_statement(admin, february) == {"matched": 2, "unmatched": 0}

    before = _state(association_id)
    _refused(
        world,
        clients,
        "reconcile_bank_account",
        {"statement_id": str(february)},
        "earlier_statement_unreconciled",
    )
    assert _state(association_id) == before

    assert reconcile(admin, months.january)["ledger_balance_cents"] == 129_000
    assert reconcile(admin, february)["statement_closing_cents"] == 129_000


# --- L7-11: a reconciliation the books have moved away from --------------------


@pytest.mark.django_db
def test_stale_reconciliation_is_caught(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a reconciliation that the books have moved away from does
    not count;
    fails_when=a month closes on a stale reconciliation;
    no_claim=one late entry.
    """
    months = two_months(world)
    books, association_id = months.books, months.books.association_id
    admin = world.admin
    assert reconcile_january(admin, months)["ledger_balance_cents"] == 129_000
    assert bank_problems(association_id, day("2025-01-31")) == []

    # A late entry: 5,000 more received from the owner on January 28, in a
    # month that is reconciled and still open.
    pay(admin, months.unit_id, "2025-01-28", 5_000)

    stale = (
        "bank account Bank account behind operating_cash, 2025-01: its "
        "reconciliation no longer agrees with the books: it holds (116000, "
        "129000, 20000, 7000) and the books now give (116000, 134000, 25000, "
        "7000)"
    )
    assert bank_problems(association_id, day("2025-01-31")) == [stale]
    # The day before the month ends the statement is not in scope yet.
    assert bank_problems(association_id, day("2025-01-30")) == []
    # The difference is still zero: the entry raised the books' balance and
    # what is in transit by the same amount. The month does not close.
    assert 116_000 == 134_000 - 25_000 + 7_000
    before = _state(association_id)
    _refused(
        world,
        clients,
        "close_period",
        close_payload(association_id, "2025-01"),
        "not_tied",
        detail=stale[:200],
    )
    assert _state(association_id) == before
    assert Period.objects.get(pk=books.periods["2025-01"].id).status == "open"

    # Reconciling again fixes it: the new row is the one that counts.
    again = reconcile(admin, months.january)
    assert {name: cents for name, cents in again.items() if name.endswith("cents")} == {
        "statement_closing_cents": 116_000,
        "ledger_balance_cents": 134_000,
        "deposits_in_transit_cents": 25_000,
        "outstanding_payments_cents": 7_000,
    }
    assert reconciliations_of(months.january) == [
        JANUARY_FIGURES,
        (116_000, 134_000, 25_000, 7_000),
    ]
    assert bank_problems(association_id, day("2025-01-31")) == []
    assert close(admin, association_id, "2025-01")["accounts"] == 26


# --- L7-11b: a fee the books cannot cover --------------------------------------


@pytest.mark.django_db
def test_a_fee_is_recorded_below_the_books_cash_and_then_blocks_payments(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """A fee recorded when the books' cash is below it ends `executed` and
    leaves the cash account below zero; a vendor payment dated after it
    then ends `insufficient_cash`, until cash arrives."""
    admin = world.admin
    books = new_books(admin, operating=1_000)
    association_id = books.association_id
    account = open_account(admin, books, "operating_cash", 1_000)
    bill_id = new_bill(admin, books, world.company.vendor_id, 100, "2025-01-05")
    approve(world.actors["manager"], bill_id, "2025-01-06")
    # The bank took 2,500 where the books hold 1,000. The statement itself
    # cannot close below zero, so the bank shows money the books do not
    # know of yet: a deposit of 2,000 that no payment accounts for.
    statement = import_statement(
        admin,
        account,
        "2025-01",
        1_000,
        [
            ("2025-01-10", "deposit", 2_000, "DEP-ach-2025-01-09"),
            ("2025-01-15", "fee", 2_500, "FEE-2025-01"),
        ],
    )

    record_item(admin, line_ids(statement)[1])

    assert cash_balance(books, "operating_cash", "2025-01-15") == -1_500
    assert cash_balance(books, "operating_cash", "2025-01-14") == 1_000
    # A payment dated after the fee, and one dated before it, which the
    # fee's date would take below what it already is.
    before = _state(association_id)
    for paid_date in ("2025-01-20", "2025-01-10"):
        _refused(
            world,
            clients,
            "pay_vendor_bill",
            pay_payload(bill_id, paid_date, 100),
            "insufficient_cash",
        )
    assert _state(association_id) == before

    # The 2,000 the bank showed is recorded as received, which leaves 500:
    # the payment of 100 dated the 20th then goes through.
    unit_id = world.fresh_unit(association_id)
    pay(admin, unit_id, "2025-01-09", 2_000)
    pay_bill(admin, bill_id, "2025-01-20", 100, check_number=1001)
    assert cash_balance(books, "operating_cash", "2025-01-31") == 400


# --- The roles of the seven commands ------------------------------------------


@pytest.mark.django_db
def test_bank_command_role_matrix(world: World, clients: dict[str, ApiClient]) -> None:
    """Each of the seven bank commands ends `executed` for an admin and for
    an accountant, and `denied_permission` for a manager and a read-only
    user, in process and with 403 over HTTP. A denied call writes nothing
    but its audit entry."""
    assert set(BANK_COMMANDS) <= set(registered_commands())
    wrong = []
    for role in ROLES:
        allowed = role in ("admin", "accountant")
        # Books of its own for each role: an operating account with a
        # statement of one deposit and one fee, a payment that the deposit
        # accounts for, and something owed to the reserve fund.
        admin = world.admin
        books = new_books(admin, operating=10_000)
        association_id = books.association_id
        unit_id = _owing(world, books, 300)
        received = cash_line(pay(admin, unit_id, "2025-01-10", 700)["entry_id"])
        opened = open_account(admin, books, "operating_cash", 10_000)
        statement = import_statement(
            admin,
            opened,
            "2025-01",
            10_000,
            [
                ("2025-01-12", "deposit", 700, "Counter deposit"),
                ("2025-01-31", "fee", 25, "FEE-2025-01"),
            ],
        )
        deposit, fee = line_ids(statement)
        calls: list[tuple[str, dict[str, Any]]] = [
            ("open_bank_account", open_payload(books, "reserve_cash", 0)),
            (
                "import_bank_statement",
                statement_payload(opened, "2025-02", 10_675, []),
            ),
            ("match_bank_statement", {"statement_id": str(statement)}),
            ("match_bank_line", match_line_payload(deposit, [received])),
            ("record_bank_item", {"bank_line_id": str(fee)}),
            ("transfer_between_funds", transfer_payload(books, "2025-01-25", 300)),
            ("reconcile_bank_account", {"statement_id": str(statement)}),
        ]
        assert [name for name, _ in calls] == list(BANK_COMMANDS)
        for name, payload in calls:
            before = _state(association_id)
            outcome = run_command(name, payload, world.actors[role])
            expected: tuple[str, str | None] = (
                ("executed", None) if allowed else ("denied_permission", "forbidden")
            )
            if (outcome.outcome, outcome.error_code) != expected:
                wrong.append((name, role, outcome.outcome, outcome.error_code))
            if not allowed:
                assert _state(association_id) == before
                response = post_command(clients[role], name, payload)
                assert response.status_code == 403, (name, role)
                set_company(world.company.id)
                assert _state(association_id) == before
        if not allowed:
            # The same calls by the admin, so that every book ends sound.
            for name, payload in calls:
                executed(name, payload, admin)
        assert reconciliations_of(statement) == [(10_675, 10_375, 0, 300)]
    assert wrong == []
