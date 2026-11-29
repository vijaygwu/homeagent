"""`finalize_lender_questionnaire` with calls that really overlap (A6-10):
two finalizes of one questionnaire, in two real connections.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the tests in
ledger/tests/test_real_commit.py do.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction

from actions.execute import execute
from agents.commands import finalize_lender_questionnaire
from agents.models import QuestionnaireAnswerSheet
from agents.tests.lender_support import FINALIZE, LENDER, found, not_found
from conftest import add_staff, executed, staff_actor
from ledger.tests.books import commit_books
from ledger.tests.test_bank_real_commit import _a_new_unit
from ledger.tests.test_vendor_payment_real_commit import _race_for_the_association
from tenancy.context import set_company
from tenancy.models import Unit


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_two_finalizes_at_once_leave_one_answer_sheet(django_db_blocker: Any) -> None:
    """Two finalizes of one questionnaire at the same time, in two real
    connections, leave one answer sheet: the second waits for the first
    and then finds its sheet, and ends `already_finalized`, not `duplicate`.
    A write that references the association is not held up meanwhile."""
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Finalizes")
        admin, association_id = committed.admin, committed.books.association_id
        with transaction.atomic():
            set_company(committed.company_id)
            manager_id, _ = add_staff(committed.company_id, "manager")
            manager = staff_actor(manager_id)
            unit_id = executed(
                "create_unit",
                {
                    "association_id": str(association_id),
                    "label": "1",
                    "street": "1 Concurrent Way",
                    "city": "Springfield",
                    "postal_code": "00000",
                },
                admin,
            )["unit_id"]
            executed(
                "close_period",
                {"association_id": str(association_id), "period": "2025-01"},
                admin,
            )
            questionnaire_id = UUID(
                executed(
                    "receive_lender_questionnaire",
                    {
                        "association_id": str(association_id),
                        "unit_id": unit_id,
                        "lender_name": LENDER,
                        "received_date": "2025-02-10",
                        "questions": ["One?"],
                    },
                    admin,
                )["questionnaire_id"]
            )

        def payload(answers: list[dict[str, Any]]) -> dict[str, Any]:
            return {
                "questionnaire_id": str(questionnaire_id),
                "as_of": "2025-01",
                "answers": answers,
            }

        # Two sheets that differ in what they hold, each under a key of its
        # own. The first is held just before it inserts: it has locked the
        # association and found no sheet.
        first, second = _race_for_the_association(
            finalize_lender_questionnaire,
            "insert_answer_sheet",
            lambda: execute(
                FINALIZE, payload([found(1, "the first one's")]), uuid4().hex, admin
            ),
            lambda: execute(FINALIZE, payload([not_found(1)]), uuid4().hex, manager),
            _a_new_unit(committed),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        # The second waited for the first, and then found its sheet: it is
        # refused by the command, not by the table's unique key.
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_finalized",
        )
        with transaction.atomic():
            set_company(committed.company_id)
            sheet = QuestionnaireAnswerSheet.objects.get(
                questionnaire_id=questionnaire_id
            )
            assert first.result is not None
            assert str(sheet.id) == first.result["answer_sheet_id"]
            assert (sheet.finalized_by_type, sheet.finalized_by_id) == (
                "staff",
                admin.id,
            )
            # The first one's answer, and none of the second's.
            assert [(one["label"], one["value"]) for one in sheet.answers] == [
                ("supported", "the first one's")
            ]
            # The bystander's unit went in while the first held the lock.
            assert Unit.objects.filter(association_id=association_id).count() == 2
        assert not connection.in_atomic_block
        connection.close()
