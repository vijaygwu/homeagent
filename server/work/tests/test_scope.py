"""Whose work (W-5): `mine` holds the items of the associations a staff
member is assigned and the items of no association, `all` holds every item
of the company, and the answer names the scope that was used.
"""

from uuid import UUID

import pytest

from actions.tests.world import World
from conftest import executed
from ledger.tests.books import new_books
from ledger.tests.documents import new_vendor
from ledger.tests.payments import new_bill
from work.tests.support import board, counts_of, items_of, queue


def _assign(world: World, role: str, association_id: UUID) -> None:
    executed(
        "assign_staff",
        {
            "association_id": str(association_id),
            "staff_user_id": str(world.staff_ids[role]),
            "assigned": True,
        },
        world.admin,
    )


@pytest.mark.django_db
def test_mine_holds_my_associations_and_the_items_of_none(world: World) -> None:
    """protects=W-5: a manager sees the work of the associations assigned
    to them and the work that belongs to no association, and can still ask
    for everybody's; with no scope asked for, a person with an association
    gets their own and a person with none gets all;
    fails_when=`mine` shows another manager's association or its items,
    leaves out the items of no association, the default for a person with
    an assignment is `all` or for a person with none `mine`, or the answer
    names another scope than the one it used;
    no_claim=three associations with one open bill each; assignments are
    made by the admin through `assign_staff`.
    """
    admin = world.admin
    vendor_id = new_vendor(admin)
    books = [new_books(admin) for _ in range(3)]
    for number, one in enumerate(books):
        new_bill(admin, one, vendor_id, 1_000 + number, "2025-03-10")
    manager_has, other_has, nobody_has = (one.association_id for one in books)
    _assign(world, "manager", manager_has)
    _assign(world, "accountant", other_has)
    first, second = world.company.association_ids

    def ids(body: dict[str, object], kind: str = "bill_to_approve") -> set[str]:
        return {entry["association"]["id"] for entry in items_of(body, kind)}

    manager = world.client("manager")
    # With no scope asked for: the manager has an association, so `mine`.
    for query in ({}, {"scope": "mine"}):
        body = queue(manager, **query)
        assert body["scope"] == "mine", query
        assert ids(body) == {str(manager_has)}
        # The items of no association are in everybody's work.
        assert counts_of(body) == {
            "proposal": 1,
            "invoice_email": 1,
            "bill_to_approve": 1,
        }
        shown = board(manager, **query)
        assert shown["scope"] == "mine"
        assert [item["association_id"] for item in shown["items"]] == [str(manager_has)]
        assert shown["items"][0]["mine"] is True
        assert shown["items"][0]["waiting"] == 1
        assert shown["unplaced"] == 2
    # Asked for all: every association of the company, and which are theirs.
    body = queue(manager, scope="all")
    assert body["scope"] == "all"
    assert ids(body) == {str(manager_has), str(other_has), str(nobody_has)}
    assert counts_of(body)["bill_to_approve"] == 3
    shown = board(manager, scope="all")
    assert shown["scope"] == "all"
    assert {item["association_id"] for item in shown["items"]} == {
        str(first),
        str(second),
        str(manager_has),
        str(other_has),
        str(nobody_has),
    }
    assert {item["association_id"] for item in shown["items"] if item["mine"]} == {
        str(manager_has)
    }
    assert shown["unplaced"] == 2

    # The read-only user is assigned nothing: with no scope asked for, all.
    read_only = world.client("read_only")
    body = queue(read_only)
    assert body["scope"] == "all"
    assert counts_of(body)["bill_to_approve"] == 3
    shown = board(read_only)
    assert shown["scope"] == "all"
    assert len(shown["items"]) == 5
    assert {item["mine"] for item in shown["items"]} == {False}
    # Asked for their own all the same: no association, and the items of
    # none.
    body = queue(read_only, scope="mine")
    assert body["scope"] == "mine"
    assert counts_of(body) == {"proposal": 1, "invoice_email": 1}
    shown = board(read_only, scope="mine")
    assert (shown["scope"], shown["items"], shown["unplaced"]) == ("mine", [], 2)

    # The accountant's own is the other association, and not the manager's.
    body = queue(world.client("accountant"))
    assert body["scope"] == "mine"
    assert ids(body) == {str(other_has)}
    # The admin is assigned the fixture's two, which have no item.
    body = queue(world.client("admin"))
    assert body["scope"] == "mine"
    assert counts_of(body) == {"proposal": 1, "invoice_email": 1}

    # An assignment that is taken away is gone from `mine`.
    executed(
        "assign_staff",
        {
            "association_id": str(manager_has),
            "staff_user_id": str(world.staff_ids["manager"]),
            "assigned": False,
        },
        admin,
    )
    body = queue(manager)
    assert body["scope"] == "all"
    assert counts_of(queue(manager, scope="mine")) == {
        "proposal": 1,
        "invoice_email": 1,
    }
