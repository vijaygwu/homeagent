"""The board (W-3): every association of the scope once, in order, with
what waits there, and the number of items that belong to no association.
"""

from uuid import UUID

import pytest

from actions.tests.world import World
from ledger.tests.books import new_association, new_books
from ledger.tests.closing import close
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill
from tenancy.models import Association
from work.tests.support import BOARD, banked_books, board, quiet_statement, square


@pytest.mark.django_db
def test_the_board_holds_every_association_once_with_what_waits_there(
    world: World,
) -> None:
    """protects=W-3: the board shows every association of the company
    once, by name and then id, each with its state, the number of its
    items, the kinds that have any, its latest closed month and whether it
    is the asker's, and beside them the number of items of no association;
    fails_when=an association is missing or listed twice, the order is not
    by name, an association with no books is left out, a state, a count, a
    kind or a closed month is wrong, an association with no month and a
    pending proposal is not `waiting`, or `unplaced` is not the number of
    items of no association;
    no_claim=one company; the items themselves are held to their rows by
    the tests of each kind.
    """
    admin = world.admin
    first, second = world.company.association_ids
    # No books, nothing waiting.
    bare = new_association(admin, "Aspen Court")
    # No month, and a pending proposal: waiting.
    proposed_for = new_association(admin, "Zinnia Row")
    world.propose(
        "create_unit",
        {
            "association_id": str(proposed_for),
            "label": "1",
            "street": "1 Zinnia Row",
            "city": "Springfield",
            "postal_code": "00000",
        },
    )
    # Books whose January and February are closed, with no packet, an open
    # bill and two approved ones.
    books = new_books(admin, operating=100_000)
    busy = books.association_id
    close(admin, busy, "2025-01")
    close(admin, busy, "2025-02")
    vendor_id = new_vendor(admin)
    new_bill(admin, books, vendor_id, 1_000, "2025-03-10")
    for number in range(2):
        approved = new_bill(admin, books, vendor_id, 2_000 + number, "2025-03-11")
        approve(world.actors["manager"], approved, "2025-03-12")
    # Books with a bank account whose January statement is not reconciled.
    banked, accounts = banked_books(world, "operating_cash")
    quiet_statement(admin, accounts["operating_cash"], "operating_cash")

    body = board(world.client("read_only"), scope="all")

    assert body["scope"] == "all"
    # Every association of the company once, by name and then id.
    expected_order = [
        str(association_id)
        for association_id in Association.objects.order_by("name", "id").values_list(
            "id", flat=True
        )
    ]
    assert [item["association_id"] for item in body["items"]] == expected_order
    assert len(expected_order) == len(set(expected_order)) == 6
    names = [item["name"] for item in body["items"]]
    assert names == sorted(names)
    assert names[:3] == ["Alder Association 1", "Alder Association 2", "Aspen Court"]
    assert names[-1] == "Zinnia Row"
    for item in body["items"]:
        assert set(item) == {
            "association_id",
            "name",
            "mine",
            "state",
            "waiting",
            "kinds",
            "closed_through",
        }

    def shown(association_id: UUID) -> dict[str, object]:
        item = square(body, association_id)
        return {
            name: item[name] for name in ("state", "waiting", "kinds", "closed_through")
        }

    # The fixture's two: books and nothing waiting; the second's January is
    # closed and has its packet.
    assert shown(first) == {
        "state": "clear",
        "waiting": 0,
        "kinds": {},
        "closed_through": None,
    }
    assert shown(second) == {
        "state": "clear",
        "waiting": 0,
        "kinds": {},
        "closed_through": "2025-01",
    }
    assert shown(bare) == {
        "state": "no_books",
        "waiting": 0,
        "kinds": {},
        "closed_through": None,
    }
    assert shown(proposed_for) == {
        "state": "waiting",
        "waiting": 1,
        "kinds": {"proposal": 1},
        "closed_through": None,
    }
    assert shown(busy) == {
        "state": "waiting",
        "waiting": 4,
        "kinds": {"bill_to_approve": 1, "bill_to_pay": 2, "packet_to_make": 1},
        "closed_through": "2025-02",
    }
    assert shown(banked.association_id) == {
        "state": "waiting",
        "waiting": 1,
        "kinds": {"bank_to_reconcile": 1},
        "closed_through": None,
    }
    # The read-only user is assigned nothing; the admin, the fixture's two.
    assert {item["mine"] for item in body["items"]} == {False}
    as_admin = board(world.client("admin"), scope="all")
    assert [item["mine"] for item in as_admin["items"]] == [
        item["association_id"] in (str(first), str(second))
        for item in as_admin["items"]
    ]
    # The fixture's proposal to create a vendor and its one email belong to
    # no association. The proposal for Zinnia Row is that association's.
    assert body["unplaced"] == 2
    world.pending_proposal()
    assert board(world.client("read_only"), scope="all")["unplaced"] == 3


@pytest.mark.django_db
def test_the_board_refuses_what_it_does_not_know(world: World) -> None:
    """protects=an unknown scope is refused and not read as a known one;
    fails_when=a scope other than `mine` and `all` answers 200;
    no_claim=four values.
    """
    client = world.client("admin")
    for scope in ("everyone", "Mine", "", "mine,all"):
        assert client.get(BOARD, {"scope": scope}).status_code == 422, scope
    assert client.post(BOARD, {}).status_code == 405
