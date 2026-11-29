"""`open_next_year` and `close_fiscal_year` with calls that really overlap
(L9-3 and L9-8 of docs/specs/m1-9-year-end.md): two openings of the same
twelve months, and two closes of the same fiscal year, each pair under two
idempotency keys in two real connections.

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own, and leave their rows behind, as the tests in
test_real_commit.py do.
"""

from typing import Any
from uuid import uuid4

import pytest
from django.db import connection, transaction

from actions.execute import execute
from conftest import add_staff, staff_actor
from ledger.checks import year_end_problems
from ledger.commands import close_fiscal_year, open_next_year
from ledger.models import FiscalYearClose, JournalEntry, JournalLine, Period
from ledger.tests.books import commit_books
from ledger.tests.reporting import general_entry
from ledger.tests.test_bank_real_commit import _a_new_unit
from ledger.tests.test_vendor_payment_real_commit import _race_for_the_association
from ledger.tests.year_end import (
    close_months,
    close_year_payload,
    months,
    open_payload,
    open_year,
)
from tenancy.context import set_company
from tenancy.models import Unit


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_openings(django_db_blocker: Any) -> None:
    """protects=two openings at once leave twelve new months;
    fails_when=24 are added, or one ends `duplicate`;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Openings")
        admin, books = committed.admin, committed.books
        with transaction.atomic():
            set_company(committed.company_id)
            accountant_id, _ = add_staff(committed.company_id, "accountant")
            accountant = staff_actor(accountant_id)

        # The same first month, each call under a key of its own. The first
        # is held just before it inserts: it has locked the association and
        # found 2026-01 to be the next month.
        payload = open_payload(books.association_id, "2026-01")
        first, second = _race_for_the_association(
            open_next_year,
            "insert_periods",
            lambda: execute("open_next_year", payload, uuid4().hex, admin),
            lambda: execute("open_next_year", payload, uuid4().hex, accountant),
            _a_new_unit(committed),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        # The second waited for the first, and then found its months: it is
        # refused by the command, not by the table's unique key.
        assert (second.outcome, second.error_code) == ("rejected_invalid", "not_next")
        with transaction.atomic():
            set_company(committed.company_id)
            periods = Period.objects.filter(association_id=books.association_id)
            assert [
                first_day.isoformat()[:7]
                for first_day in periods.order_by("first_day").values_list(
                    "first_day", flat=True
                )
            ] == months("2025-01", 24)
            assert set(periods.values_list("status", flat=True)) == {"open"}
            assert first.result is not None
            assert first.result["periods_created"] == 12
            assert (
                str(periods.get(first_day="2026-01-01").id)
                == first.result["first_period_id"]
            )
            # The bystander's unit went in while the first held the lock.
            assert Unit.objects.filter(association_id=books.association_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_year_closes(django_db_blocker: Any) -> None:
    """protects=two closes at once leave one closing entry;
    fails_when=two entries are posted;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Year Closes")
        admin, books = committed.admin, committed.books
        association_id = books.association_id
        with transaction.atomic():
            set_company(committed.company_id)
            accountant_id, _ = add_staff(committed.company_id, "accountant")
            accountant = staff_actor(accountant_id)
            # A year that earned 300 cents of interest, with the next year
            # opened and all twelve of its months closed.
            general_entry(
                admin,
                books,
                "2025-03-10",
                "reserve_cash",
                "reserve_interest_income",
                300,
            )
            open_year(admin, association_id, "2026-01")
            close_months(admin, association_id, "2025-01", 12)

        # The same year, each call under a key of its own. The first is
        # held just before it works out the lines: it has locked the
        # association and found the year not closed and ready to close.
        payload = close_year_payload(association_id, "2025-01")
        first, second = _race_for_the_association(
            close_fiscal_year,
            "closing_lines",
            lambda: execute("close_fiscal_year", payload, uuid4().hex, admin),
            lambda: execute("close_fiscal_year", payload, uuid4().hex, accountant),
            _a_new_unit(committed),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        # The second waited for the first, and then found its row: it is
        # refused by the command, not by the table's unique key.
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "year_already_closed",
        )
        with transaction.atomic():
            set_company(committed.company_id)
            # The journal holds one `year_end` entry, the first one's.
            (entry,) = JournalEntry.objects.filter(
                association_id=association_id, kind="year_end"
            )
            assert first.result is not None
            assert str(entry.id) == first.result["closing_entry_id"]
            assert (entry.actor_type, entry.actor_id) == ("staff", admin.id)
            assert sorted(
                JournalLine.objects.filter(entry_id=entry.id).values_list(
                    "account__role", "amount_cents"
                )
            ) == [("reserve_fund_balance", -300), ("reserve_interest_income", 300)]
            row = FiscalYearClose.objects.get(association_id=association_id)
            assert (row.closing_entry_id, row.closed_by_type, row.closed_by_id) == (
                entry.id,
                "staff",
                admin.id,
            )
            assert year_end_problems(association_id) == []
            # The bystander's unit went in while the first held the lock.
            assert Unit.objects.filter(association_id=association_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()
