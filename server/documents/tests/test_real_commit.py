"""`record_document` with calls that really overlap (D1-13): two recordings
of one title for one association, in two real connections.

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
from documents.commands import record_document
from documents.models import Document, DocumentSection
from documents.tests.support import document_payload, section
from ledger.tests.books import commit_books
from ledger.tests.test_bank_real_commit import _a_new_unit
from ledger.tests.test_vendor_payment_real_commit import _race_for_the_association
from tenancy.context import set_company
from tenancy.models import Unit


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_recordings(django_db_blocker: Any) -> None:
    """protects=two recordings of one title at once leave one document;
    fails_when=both are stored, or one ends `duplicate`;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Recordings")
        admin, association_id = committed.admin, committed.books.association_id
        with transaction.atomic():
            set_company(committed.company_id)
            manager_id, _ = add_staff(committed.company_id, "manager")
            manager = staff_actor(manager_id)

        # Two documents under one title that differ in what they hold, each
        # under a key of its own. The first is held just before it inserts:
        # it has locked the association and found the title free.
        title = "Declaration of Concurrent Lake"
        first, second = _race_for_the_association(
            record_document,
            "insert_document",
            lambda: execute(
                "record_document",
                document_payload(
                    association_id,
                    title=title,
                    sections=[section("1", body="The first one's words.")],
                ),
                uuid4().hex,
                admin,
            ),
            lambda: execute(
                "record_document",
                document_payload(
                    association_id,
                    title=title,
                    kind="rules",
                    sections=[section("1"), section("2")],
                ),
                uuid4().hex,
                manager,
            ),
            _a_new_unit(committed),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        # The second waited for the first, and then found its title: it is
        # refused by the command, not by the table's unique key.
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "title_taken",
        )
        with transaction.atomic():
            set_company(committed.company_id)
            document = Document.objects.get(association_id=association_id)
            assert first.result is not None
            assert str(document.id) == first.result["document_id"]
            assert (document.kind, document.title) == ("declaration", title)
            assert (document.recorded_by_type, document.recorded_by_id) == (
                "staff",
                admin.id,
            )
            # The first one's one section, and none of the second's.
            assert list(
                DocumentSection.objects.filter(
                    association_id=association_id
                ).values_list("document_id", "position", "number", "body")
            ) == [(document.id, 1, "1", "The first one's words.")]
            # The bystander's unit went in while the first held the lock.
            assert Unit.objects.filter(association_id=association_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()
