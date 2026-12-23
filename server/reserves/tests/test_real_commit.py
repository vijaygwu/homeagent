"""`save_reserve_plan` with calls that really overlap (criterion 22 of
docs/specs/f1-reserve-fund-planner.md): two plans for one association, in
two real connections.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the tests in
ledger/tests/test_real_commit.py do.
"""

from typing import Any
from uuid import uuid4

import pytest
from django.db import connection, transaction

from actions.execute import execute
from conftest import add_staff, staff_actor
from ledger.tests.books import commit_books
from ledger.tests.closing import close
from ledger.tests.test_bank_real_commit import _a_new_unit
from ledger.tests.test_vendor_payment_real_commit import _race_for_the_association
from reserves.commands import save_reserve_plan
from reserves.models import ReservePlan
from reserves.tests.support import SAVE, save_payload
from tenancy.context import set_company


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_two_plans_saved_at_once(django_db_blocker: Any) -> None:
    """protects=two plans saved at once are versions 1 and 2
    (criterion 22);
    fails_when=both get one version, or one fails;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Plans", reserve=25_000)
        admin, books = committed.admin, committed.books
        with transaction.atomic():
            set_company(committed.company_id)
            manager_id, _ = add_staff(committed.company_id, "manager")
            manager = staff_actor(manager_id)
            close(admin, books.association_id, "2025-01")

        # The first is held just before it inserts: it has locked the
        # association and found no plan.
        first, second = _race_for_the_association(
            save_reserve_plan,
            "insert_plan",
            lambda: execute(
                SAVE,
                save_payload(books.association_id, name="The first"),
                uuid4().hex,
                admin,
            ),
            lambda: execute(
                SAVE,
                save_payload(books.association_id, name="The second"),
                uuid4().hex,
                manager,
            ),
            _a_new_unit(committed),
        )
        for outcome, version in ((first, 1), (second, 2)):
            assert (outcome.outcome, outcome.error_code) == ("executed", None)
            assert outcome.result is not None
            assert outcome.result["version"] == version
        with transaction.atomic():
            set_company(committed.company_id)
            assert list(
                ReservePlan.objects.filter(association_id=books.association_id)
                .order_by("version")
                .values_list("version", "name", "made_by_id")
            ) == [(1, "The first", admin.id), (2, "The second", manager.id)]
        assert not connection.in_atomic_block
        connection.close()
