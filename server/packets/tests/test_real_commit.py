"""`make_board_packet` with calls that really overlap (P2-6): two packets
for one association and one month, in two real connections.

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
from packets.commands import make_board_packet
from packets.models import BoardPacket
from packets.tests.support import packet_payload
from tenancy.context import set_company
from tenancy.models import Unit


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_packets(django_db_blocker: Any) -> None:
    """protects=two packets made at once are versions 1 and 2;
    fails_when=both get one version, or one fails;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Packets", operating=25_000)
        admin, books = committed.admin, committed.books
        with transaction.atomic():
            set_company(committed.company_id)
            manager_id, _ = add_staff(committed.company_id, "manager")
            manager = staff_actor(manager_id)
            # No bank account, so the month closes without a reconciliation.
            close(admin, books.association_id, "2025-01")

        # Two packets for the same month, each under a key of its own. The
        # first is held just before it inserts: it has locked the
        # association, built its content and found no packet for the month.
        first, second = _race_for_the_association(
            make_board_packet,
            "insert_packet",
            lambda: execute(
                "make_board_packet",
                packet_payload(books.association_id, "2025-01", "The first."),
                uuid4().hex,
                admin,
            ),
            lambda: execute(
                "make_board_packet",
                packet_payload(books.association_id, "2025-01", "The second."),
                uuid4().hex,
                manager,
            ),
            _a_new_unit(committed),
        )

        # The second waited for the first, and then found its packet: both
        # are carried out, and neither is refused by the table's unique key.
        assert (first.outcome, first.error_code) == ("executed", None)
        assert (second.outcome, second.error_code) == ("executed", None)
        assert first.result is not None and second.result is not None
        assert (first.result["version"], second.result["version"]) == (1, 2)
        with transaction.atomic():
            set_company(committed.company_id)
            assert list(
                BoardPacket.objects.filter(association_id=books.association_id)
                .order_by("version")
                .values_list("id", "version", "note", "made_by_type", "made_by_id")
            ) == [
                (
                    BoardPacket.objects.get(pk=first.result["board_packet_id"]).id,
                    1,
                    "The first.",
                    "staff",
                    admin.id,
                ),
                (
                    BoardPacket.objects.get(pk=second.result["board_packet_id"]).id,
                    2,
                    "The second.",
                    "staff",
                    manager.id,
                ),
            ]
            # Both hold the same month's figures.
            contents = list(
                BoardPacket.objects.filter(
                    association_id=books.association_id
                ).values_list("content", flat=True)
            )
            assert contents[0] == contents[1]
            assert contents[0]["summary"]["funds"][0]["cash_cents"] == 25_000
            # The bystander's unit went in while the first held the lock.
            assert Unit.objects.filter(association_id=books.association_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()
