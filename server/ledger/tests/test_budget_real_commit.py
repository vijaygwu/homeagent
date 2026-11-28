"""`adopt_budget` with calls that really overlap (L8-5): two adoptions for
one association and one fiscal year, in two real connections.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the tests in
test_real_commit.py do.
"""

from typing import Any
from uuid import uuid4

import pytest
from django.db import connection, transaction

from actions.execute import execute
from conftest import add_staff, staff_actor
from ledger.checks import budget_problems
from ledger.commands import adopt_budget
from ledger.models import Budget, BudgetLine
from ledger.tests.books import commit_books
from ledger.tests.budgeting import budget_payload, equal_months
from ledger.tests.test_bank_real_commit import _a_new_unit
from ledger.tests.test_vendor_payment_real_commit import _race_for_the_association
from tenancy.context import set_company
from tenancy.models import Unit


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_adoptions(django_db_blocker: Any) -> None:
    """protects=two adoptions at once leave one budget;
    fails_when=both are stored, or one ends `duplicate`;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Adoptions")
        admin, books = committed.admin, committed.books
        with transaction.atomic():
            set_company(committed.company_id)
            accountant_id, _ = add_staff(committed.company_id, "accountant")
            accountant = staff_actor(accountant_id)

        # Two budgets for the same year that differ in what they hold, each
        # under a key of its own. The first is held just before it inserts:
        # it has locked the association and found no budget for the year.
        first, second = _race_for_the_association(
            adopt_budget,
            "insert_budget",
            lambda: execute(
                "adopt_budget", budget_payload(books, "2025-01"), uuid4().hex, admin
            ),
            lambda: execute(
                "adopt_budget",
                budget_payload(books, "2025-01", expense_pool=equal_months(900)),
                uuid4().hex,
                accountant,
            ),
            _a_new_unit(committed),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        # The second waited for the first, and then found its budget: it is
        # refused by the command, not by the table's unique key.
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_adopted",
        )
        with transaction.atomic():
            set_company(committed.company_id)
            budget = Budget.objects.get(association_id=books.association_id)
            assert first.result is not None
            assert str(budget.id) == first.result["budget_id"]
            assert (budget.adopted_by_type, budget.adopted_by_id) == ("staff", admin.id)
            # The first one's 24 lines, and none of the second's.
            lines = BudgetLine.objects.filter(association_id=books.association_id)
            assert lines.count() == 24
            assert set(lines.values_list("account__role", flat=True)) == {
                "operating_assessment_revenue",
                "expense_landscaping",
            }
            assert budget_problems(books.association_id) == []
            # The bystander's unit went in while the first held the lock.
            assert Unit.objects.filter(association_id=books.association_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()
