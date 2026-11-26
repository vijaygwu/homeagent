"""The close and the bank (L7-12): a month does not close until every bank
account of the association is reconciled for it, and not on a
reconciliation the books have moved away from.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World, post_command, table_counts
from conftest import run_command
from ledger.checks import bank_problems
from ledger.models import BankAccount, Period, PeriodBalance
from ledger.tests.banking import (
    bank_rows,
    import_statement,
    insert_bank_account,
    line_ids,
    match_statement,
    open_account,
    reconcile,
    record_item,
)
from ledger.tests.books import journal, new_books
from ledger.tests.closing import close, close_payload, period_rows
from ledger.tests.documents import day, pay
from tenancy.context import set_company


def _state(association_id: UUID) -> tuple[Any, ...]:
    counts = table_counts()
    del counts["audit_entry"]
    return (
        journal(association_id),
        bank_rows(association_id),
        period_rows(association_id),
        counts,
    )


def _refused(world: World, association_id: UUID, period: str, code: str) -> str:
    """close_period ends `rejected_invalid` with `code`, in process and
    over HTTP with 409, and changes nothing. Returns the detail."""
    payload = close_payload(association_id, period)
    before = _state(association_id)
    outcome = run_command("close_period", payload, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    response = post_command(world.client("accountant"), "close_period", payload)
    assert response.status_code == 409, response.content
    body = response.json()
    assert (body["error_code"], body["detail"]) == (code, outcome.detail)
    set_company(world.company.id)
    assert _state(association_id) == before
    assert not PeriodBalance.objects.filter(association_id=association_id).exists()
    assert outcome.detail is not None
    return outcome.detail


@pytest.mark.django_db
def test_close_needs_reconciled_bank_accounts(world: World) -> None:
    """protects=a month cannot close while a bank account is unreconciled or
    disagrees with the books;
    fails_when=a month with a missing statement, an unreconciled statement
    or a stale reconciliation closes;
    no_claim=one association with two accounts.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000, reserve=200_000)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    pay(admin, unit_id, "2025-01-10", 30_000)
    operating = open_account(admin, books, "operating_cash", 100_000)
    reserve = open_account(admin, books, "reserve_cash", 200_000)
    names = dict(BankAccount.objects.values_list("id", "name"))
    assert names[operating] != names[reserve]

    # No statement for the month: the detail names the first bank account,
    # in the order of the cash accounts' codes.
    assert _refused(world, association_id, "2025-01", "not_reconciled") == (
        "Bank account behind operating_cash"
    )

    # A statement that was imported and has no line matched yet. The bank
    # check has nothing to report about it; the close's own rule refuses.
    statement = import_statement(
        admin,
        operating,
        "2025-01",
        100_000,
        [
            ("2025-01-11", "deposit", 30_000, "DEP-ach-2025-01-10"),
            ("2025-01-31", "fee", 1_500, "FEE-2025-01"),
        ],
    )
    assert bank_problems(association_id, day("2025-01-31")) == []
    assert (
        _refused(world, association_id, "2025-01", "not_reconciled")
        == (names[operating])
    )
    # Matched, and still not reconciled.
    assert match_statement(admin, statement) == {"matched": 1, "unmatched": 1}
    record_item(admin, line_ids(statement)[1])
    assert bank_problems(association_id, day("2025-01-31")) == []
    assert (
        _refused(world, association_id, "2025-01", "not_reconciled")
        == (names[operating])
    )

    # The operating account is reconciled: the reserve account, which has
    # no statement, is the one named.
    reconcile(admin, statement)
    assert (
        _refused(world, association_id, "2025-01", "not_reconciled") == (names[reserve])
    )
    on_reserve = import_statement(admin, reserve, "2025-01", 200_000, [])
    assert (
        _refused(world, association_id, "2025-01", "not_reconciled") == (names[reserve])
    )
    reconcile(admin, on_reserve)

    # A late entry makes the operating account's reconciliation stale: the
    # month ends `not_tied`, and the detail names the bank account and the
    # month.
    pay(admin, unit_id, "2025-01-20", 400)
    detail = _refused(world, association_id, "2025-01", "not_tied")
    assert detail.startswith(f"bank account {names[operating]}, 2025-01: ")
    assert "no longer agrees with the books" in detail
    assert detail == bank_problems(association_id, day("2025-01-31"))[0][:200]

    # Reconciled again, the month closes.
    reconcile(admin, statement)
    result = close(admin, association_id, "2025-01")
    assert result["accounts"] == 26
    assert Period.objects.get(pk=books.periods["2025-01"].id).status == "closed"

    # February has no statement for either account.
    assert _refused_after_a_close(world, association_id) == names[operating]


def _refused_after_a_close(world: World, association_id: UUID) -> str:
    """February of an association whose January is closed ends
    `not_reconciled`; the stored balances of January stay. Returns the
    detail."""
    outcome = run_command(
        "close_period", close_payload(association_id, "2025-02"), world.admin
    )
    assert (outcome.outcome, outcome.error_code) == (
        "rejected_invalid",
        "not_reconciled",
    )
    assert PeriodBalance.objects.filter(association_id=association_id).count() == 26
    assert outcome.detail is not None
    return outcome.detail


@pytest.mark.django_db
def test_an_association_with_no_bank_account_closes_as_before(world: World) -> None:
    """An association with a ledger and no bank account closes without a
    statement or a reconciliation, as it did before bank accounts; and a
    bank account opened after a month's last day is not asked of that
    month."""
    books = new_books(world.admin, operating=5_000)
    assert not BankAccount.objects.filter(association_id=books.association_id).exists()
    assert close(world.admin, books.association_id, "2025-01")["accounts"] == 26
    assert close(world.admin, books.association_id, "2025-02")["accounts"] == 26

    # A bank account dated February 1, which only raw SQL can write: it is
    # opened after January's last day, so January closes without it, and
    # February does not.
    later = new_books(world.admin, operating=5_000)
    insert_bank_account(later, "operating_cash", 5_000, opened_on="2025-02-01")
    assert close(world.admin, later.association_id, "2025-01")["accounts"] == 26
    outcome = run_command(
        "close_period", close_payload(later.association_id, "2025-02"), world.admin
    )
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "not_reconciled",
        "Raw account behind operating_cash",
    )
