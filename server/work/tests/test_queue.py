"""The queue (W-4): the seven kinds in order, each with its exact count
and at most 20 items, oldest first; one association's alone when one is
asked for; and what it refuses.
"""

import pytest

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.tests.books import new_association, new_books
from ledger.tests.closing import close
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill
from tenancy.models import Association
from work.tests.support import (
    MISSING,
    QUEUE,
    counts_of,
    item,
    items_of,
    proposed_on,
    queue,
    target,
    thing,
)


@pytest.mark.django_db
def test_a_kind_gives_its_exact_count_and_its_first_twenty_oldest_first(
    world: World,
) -> None:
    """protects=W-4: a kind with more than 20 items says exactly how many
    it has and shows the 20 oldest, by date and then by id, so that the
    page can say how many more there are;
    fails_when=the count is the number of items shown, more than 20 items
    are given, the items are not the oldest, they are in another order, or
    a kind with nothing has a count or an item;
    no_claim=one kind has more than 20 items: the packets to make, which
    are counted and ordered after they are read. The 25 bills to pay are
    one line; the kinds the database counts and orders, the emails and the
    proposals, are held by a test of server/work/tests/test_totals_and_lines.py.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000)
    vendor_id = new_vendor(admin)
    # 25 approved bills on five dates, recorded so that the order of their
    # ids is not the order of their dates.
    dates = ["2025-03-05", "2025-03-01", "2025-03-04", "2025-03-02", "2025-03-03"]
    for number in range(25):
        invoice_date = dates[number % 5]
        bill_id = new_bill(admin, books, vendor_id, 1_000 + number, invoice_date)
        approve(world.actors["manager"], bill_id, "2025-03-06")
    # 22 associations whose January is closed and has no packet.
    closed = []
    for _ in range(22):
        association_id = new_books(admin).association_id
        close(admin, association_id, "2025-01")
        closed.append(association_id)

    body = queue(world.client("accountant"), scope="all")

    assert counts_of(body) == {
        "proposal": 1,
        "invoice_email": 1,
        "bill_to_pay": 25,
        "packet_to_make": 22,
    }
    # The 25 bills are one line, of the one association that has them: its
    # count is 25, as the kind's is, and it has no date and a first due
    # day: thirty days after the earliest of the five invoice days,
    # 2025-03-01.
    name = Association.objects.values_list("name", flat=True).get(
        pk=books.association_id
    )
    assert items_of(body, "bill_to_pay") == [
        item(
            (books.association_id, name),
            None,
            count=25,
            target=target(
                "bills", association_id=books.association_id, status="approved"
            ),
            total_cents=25_300,
            due="2025-03-31",
        )
    ]
    # The packets all have the same date: by id, which is the order the
    # months were made in.
    to_make = items_of(body, "packet_to_make")
    assert [entry["association"]["id"] for entry in to_make] == [
        str(association_id) for association_id in closed[:20]
    ]
    # A kind with nothing has a count of zero and no item.
    for kind in body["kinds"]:
        if kind["kind"] in ("bill_to_approve", "bank_to_reconcile", "month_to_close"):
            assert kind == {"kind": kind["kind"], "count": 0, "items": []}
        # A kind shows at most 20 items. The bills to pay are one line,
        # which stands for 25.
        shown = 1 if kind["kind"] == "bill_to_pay" else min(kind["count"], 20)
        assert len(kind["items"]) == shown
        assert sum(entry["count"] for entry in kind["items"]) == min(
            kind["count"], 25 if kind["kind"] == "bill_to_pay" else 20
        )


@pytest.mark.django_db
def test_with_an_association_the_queue_holds_that_association_alone(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=W-4: asked for one association, the queue gives that
    association's items and no other, names it, and leaves out the items
    of no association, whatever scope is asked for and whoever asks;
    fails_when=another association's item or an item of no association is
    listed, the association is not named, the scope narrows the answer, an
    id that is not an association of the company answers anything but 404,
    or an unknown scope or an id that is not one answers anything but 422;
    no_claim=two associations with one bill each.
    """
    admin = world.admin
    vendor_id = new_vendor(admin)
    asked = new_books(admin)
    other = new_books(admin)
    new_bill(admin, asked, vendor_id, 1_100, "2025-03-10")
    new_bill(admin, other, vendor_id, 2_200, "2025-03-11")
    # A proposal for the association that is asked for, and the fixture's,
    # which names none.
    proposal_id = world.propose(
        "create_unit",
        {
            "association_id": str(asked.association_id),
            "label": "1",
            "street": "1 Asked Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
    )
    name = Association.objects.values_list("name", flat=True).get(
        pk=asked.association_id
    )
    association = (asked.association_id, name)

    # The read-only user is assigned no association; the admin is assigned
    # the fixture's two, and not this one.
    for role, scope in (
        ("read_only", None),
        ("read_only", "mine"),
        ("admin", None),
        ("admin", "mine"),
        ("admin", "all"),
    ):
        asked_scope = {} if scope is None else {"scope": scope}
        body = queue(
            world.client(role), association_id=asked.association_id, **asked_scope
        )
        assert body["scope"] == "all", (role, scope)
        assert body["association"] == {"id": str(asked.association_id), "name": name}
        assert counts_of(body) == {"proposal": 1, "bill_to_approve": 1}, (role, scope)
        assert items_of(body, "proposal") == [
            item(
                association,
                proposed_on(proposal_id),
                title="create_unit",
                agent="Alder Agent",
                target=target("audit"),
                # The unit it would add, by its label.
                thing=thing("home", home="1"),
            )
        ]
        # The one open bill of the association asked for, as one line,
        # which comes to that bill's amount: the other association's bill
        # of 2,200 is not in it.
        (line,) = items_of(body, "bill_to_approve")
        assert line["count"] == 1
        assert line["total_cents"] == 1_100
        assert line["association"] == {"id": str(asked.association_id), "name": name}
        # No email, though the fixture's waits: it belongs to no association.
        assert items_of(body, "invoice_email") == []

    client = world.client("read_only")
    # With none asked for, `association` is null.
    assert queue(client)["association"] is None
    # An association with no item answers the seven kinds, each empty.
    bare = new_association(admin)
    assert counts_of(queue(client, association_id=bare)) == {}

    # An id that is not an association of the company: another company's,
    # an id of nothing, and the id of something that is not an association.
    for not_one in (
        two_companies.b.association_ids[0],
        MISSING,
        world.company.vendor_id,
    ):
        for with_scope in ({}, {"scope": "all"}, {"scope": "mine"}):
            response = client.get(QUEUE, {"association_id": str(not_one), **with_scope})
            assert response.status_code == 404, not_one
            assert response.json() == {"detail": "not found"}
    for refused in (
        {"scope": "everyone"},
        {"scope": ""},
        {"scope": "everyone", "association_id": str(asked.association_id)},
        {"association_id": "not-an-id"},
    ):
        assert client.get(QUEUE, refused).status_code == 422, refused
    assert client.post(QUEUE, {}).status_code == 405
