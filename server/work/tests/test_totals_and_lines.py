"""What waits by kind, and the bills as lines (U4-1 to U4-5 and the queue's
half of U4-10 of docs/specs/u4-what-waits-first.md).

The board says what waits by kind, over the associations of the scope and
the items of no association together. The queue gives the bills of a state
as one line for each association, with how many and what they come to, and
every item holds twelve names, `count`, `thing`, `total_cents` and `due`
among them (U5-4 of docs/specs/u5-rows-that-name-the-thing.md, and the
day an item is due by of docs/specs/w1-when-it-is-due.md). Both are read
over HTTP, as a page reads them.

Nothing is imported from another test file but `support.py`: the bills in
every state are recorded here.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts, table_rows
from agents.models import InboundEmail
from agents.tests.check_support import read_bill
from agents.tests.support import Inbox
from architectural.tests.raw_rows import request_row
from assistant.tests.raw_rows import a_login, question_row
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, staff_actor
from correspondence.tests.raw_rows import insert
from inspections.tests.readings_support import log_reading
from inspections.tests.support import (
    LAWN,
    added,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from ledger.status import BILL_STATUS_SQL
from ledger.tests.books import (
    Books,
    books_of,
    new_association,
    new_books,
    set_up_payload,
)
from ledger.tests.closing import close
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill, pay_bill, raw_vendor_payment
from tenancy.context import set_company
from vendorportal.tests.raw_rows import insert_login, submission_row
from work import items as work_items
from work.tests.support import (
    BOARD,
    KINDS,
    QUEUE,
    banked_books,
    board,
    counts_of,
    emails_in_every_state,
    items_of,
    queue,
    quiet_statement,
    reconciled_statement,
    square,
    target,
)

# The twelve names of an item, written out here.
ITEM_NAMES = {
    "association",
    "date",
    "title",
    "agent",
    "reason",
    "period",
    "reconciliation",
    "count",
    "target",
    "thing",
    "total_cents",
    "due",
}
BILL_KINDS = {"bill_to_approve": "open", "bill_to_pay": "approved"}


def _named_books(world: World, name: str) -> Books:
    """A new association of that name, with a ledger for 2025 set up as
    `new_books` sets one up, and 100,000 cents of operating cash."""
    association_id = new_association(world.admin, name)
    executed(
        "set_up_ledger",
        set_up_payload(association_id, "2025-01", 100_000, 0),
        world.admin,
    )
    return books_of(association_id)


def _bills_in_every_state(
    world: World, books: Books, vendor_id: UUID, *, more_open: int, more_approved: int
) -> None:
    """A bill in each state a bill can be in: open, approved, approved and
    paid, and paid with no approval, which only raw SQL can make. Then
    `more_open` open bills more and `more_approved` approved ones."""
    admin = world.admin
    new_bill(admin, books, vendor_id, 1_100, "2025-03-01")
    approved = new_bill(admin, books, vendor_id, 1_200, "2025-03-02")
    approve(world.actors["manager"], approved, "2025-03-05")
    paid = new_bill(admin, books, vendor_id, 1_300, "2025-03-03")
    approve(world.actors["manager"], paid, "2025-03-05")
    pay_bill(world.actors["accountant"], paid, "2025-03-06", 1_300)
    unapproved = new_bill(admin, books, vendor_id, 1_400, "2025-03-04")
    raw_vendor_payment(books, unapproved, vendor_id, "2025-03-06", 1_400)
    for number in range(more_open):
        new_bill(admin, books, vendor_id, 2_000 + number, "2025-03-07")
    for number in range(more_approved):
        more = new_bill(admin, books, vendor_id, 3_000 + number, "2025-03-08")
        approve(world.actors["manager"], more, "2025-03-09")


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


def _line(
    books: Books, name: str, kind: str, count: int, total_cents: int, due: str
) -> dict[str, Any]:
    """A line of bills as the queue writes one: its association, how many
    bills it stands for, what they come to and the day the first of them
    is due, no title, no date and no thing, and the association's bills of
    that status as its target."""
    return {
        "association": {"id": str(books.association_id), "name": name},
        "date": None,
        "title": None,
        "agent": None,
        "reason": None,
        "period": None,
        "reconciliation": None,
        "count": count,
        "target": target(
            "bills", association_id=books.association_id, status=BILL_KINDS[kind]
        ),
        "thing": None,
        "total_cents": total_cents,
        "due": due,
    }


def _work_of_every_kind(inbox: Inbox) -> dict[str, UUID]:
    """Company A with an item of every kind, some of them of no
    association. Returns the associations by what they hold.

    Of no association: the fixture's proposal, and three emails that wait,
    the fixture's, a new one and one that needs a person, and one owner's
    email that is not finished. The email whose coding waits is the
    proposal of that coding, under the inbox's association, which is the
    admin's. The email whose coding was approved left one bill to approve
    in that association.

    `admins`: one open bill and two approved ones, assigned to the admin.
    `managers`: four open bills, assigned to the manager.
    `unreconciled`: a bank statement that is not reconciled.
    `ready`: its one bank account is reconciled, so January is ready.
    `closed`: January is closed and has no packet.

    And in the fixture's first association, which is the admin's: one
    violation that waits for a notice, one photograph that needs a person
    and one question an owner asked that nobody has finished. And of no
    association, one bill that was picked for a blind check.
    """
    world = inbox.world
    admin = world.admin
    emails_in_every_state(inbox)
    vendor_id = new_vendor(admin)
    admins = new_books(admin, operating=100_000)
    new_bill(admin, admins, vendor_id, 1_000, "2025-03-10")
    for number in range(2):
        approved = new_bill(admin, admins, vendor_id, 2_000 + number, "2025-03-11")
        approve(world.actors["manager"], approved, "2025-03-12")
    _assign(world, "admin", admins.association_id)
    managers = new_books(admin, operating=100_000)
    for number in range(4):
        new_bill(admin, managers, vendor_id, 4_000 + number, "2025-03-13")
    _assign(world, "manager", managers.association_id)
    unreconciled, accounts = banked_books(world, "operating_cash")
    quiet_statement(admin, accounts["operating_cash"], "operating_cash")
    ready, accounts = banked_books(world, "operating_cash")
    reconciled_statement(admin, accounts["operating_cash"], "operating_cash")
    closed = new_books(admin)
    close(admin, closed.association_id, "2025-01")
    # A violation that waits for a notice, in the fixture's first
    # association: a lawn rule line, a round, a photograph of its home,
    # which the system actor adds, and a finding on it.
    record_rule(world, LAWN)
    walked = start_round(world, "2025-02-12")
    record_finding(
        world, added(system(world), walked, world.company.unit_ids[0], png())
    )
    # A photograph that needs a person, in the same round: one of another
    # home, which the agent's reading handed to a person.
    log_reading(
        world,
        added(system(world), walked, world.fresh_unit(), png(tail=b"needs a person")),
        "declined",
    )
    # An owner's email that is not finished, of no association: one taken
    # in from an address on no record, with the command itself.
    executed(
        "receive_owner_email",
        {
            "source_key": "work:every-kind:1",
            "received_date": "2025-03-09",
            "from_address": "A Made-up Owner <made.up.owner@example.com>",
            "subject": "A question about the gate",
            "body": "Hello,\n\nWhen is the gate mended?\n\nA made-up owner",
        },
        admin,
    )
    # A question an owner of the fixture's first association asked in the
    # portal, about its home, that nobody has finished.
    insert(
        "owner_question",
        question_row(
            world.company.id,
            a_login(world.company.id),
            world.company.association_ids[0],
            world.company.unit_ids[0],
        ),
    )
    # A request to change that home, sent in the portal, that waits.
    insert(
        "architectural_request",
        request_row(
            world.company.id,
            a_login(world.company.id),
            world.company.association_ids[0],
            world.company.unit_ids[0],
        ),
    )
    # An invoice the fixture's vendor sent from its portal, for an
    # association whose name it typed, that nobody has finished.
    insert(
        "vendor_submission",
        submission_row(
            world.company.id,
            insert_login(world.company.id, world.company.vendor_id),
            world.company.vendor_id,
        ),
    )
    # A bill the agent read that was picked for a blind check and waits for
    # it, of no association: its own is hidden.
    read_bill(inbox, drawn=True)
    return {
        "admins": admins.association_id,
        "managers": managers.association_id,
        "unreconciled": unreconciled.association_id,
        "ready": ready.association_id,
        "closed": closed.association_id,
    }


@pytest.mark.django_db
def test_the_board_says_what_waits_by_kind(inbox: Inbox) -> None:
    """protects=U4-1: Today can lead with what waits by kind, since the
    board says for each kind how many items wait in the scope, over its
    associations and the items of no association together;
    fails_when=a kind's total is not the sum of that kind over the squares
    and the items of that kind of no association, the totals do not add up
    to the squares' `waiting` and `unplaced`, a kind with no item is a key,
    the emails or the proposals of no association are left out, `mine`
    counts the bills of an association that is another manager's, or the
    answer holds another key than the four;
    no_claim=one company with an item of every kind; that the page shows
    them is held by the screens' tests.
    """
    world = inbox.world
    client = world.client("admin")
    # Before anything is added: the fixture's proposal and its one email,
    # both of no association, and no kind else.
    before = board(client, scope="all")
    assert before["totals"] == {"proposal": 1, "invoice_email": 1}
    assert before["unplaced"] == 2

    held = _work_of_every_kind(inbox)

    body = board(client, scope="all")
    assert set(body) == {"scope", "items", "unplaced", "totals"}
    assert body["totals"] == {
        # The fixture's, of no association, and the coding's, of the
        # inbox's association.
        "proposal": 2,
        # Of no association: the fixture's, the new one and the one that
        # needs a person. The proposed one is its proposal's item.
        "invoice_email": 3,
        # One of the admin's three, the manager's four, and the bill the
        # approved coding recorded for the inbox's association.
        "bill_to_approve": 6,
        "bill_to_pay": 2,
        "bank_to_reconcile": 1,
        "month_to_close": 1,
        "packet_to_make": 1,
        # The one violation of the fixture's first association.
        "violation_to_notice": 1,
        # The one photograph of that association that needs a person.
        "photograph_to_look_at": 1,
        # The one owner's email, of no association.
        "owner_email": 1,
        # The one question an owner of the fixture's first association asked.
        "owner_question": 1,
        # The one invoice a vendor sent, of no association.
        "vendor_submission": 1,
        # The one request to change a home of that association.
        "architectural_request": 1,
        # The one bill that waits for a blind check. It is no proposal here.
        "bill_to_check": 1,
    }
    assert list(body["totals"]) == KINDS
    # Each kind: the sum over the squares, and the items of no association.
    of_none = {
        "proposal": 1,
        "invoice_email": 3,
        "owner_email": 1,
        "vendor_submission": 1,
        "bill_to_check": 1,
    }
    for kind in KINDS:
        over_squares = sum(item["kinds"].get(kind, 0) for item in body["items"])
        assert body["totals"][kind] == over_squares + of_none.get(kind, 0), kind
    assert body["unplaced"] == sum(of_none.values()) == 7
    assert sum(body["totals"].values()) == (
        sum(item["waiting"] for item in body["items"]) + body["unplaced"]
    )
    assert square(body, held["managers"])["kinds"] == {"bill_to_approve": 4}

    # Under `mine` the admin's own: the fixture's two associations and the
    # one with three bills. The manager's four open bills are not counted,
    # nor the three associations that are nobody's, and a kind with nothing
    # left is no key.
    mine = board(client, scope="mine")
    assert mine["scope"] == "mine"
    assert str(held["managers"]) not in {
        item["association_id"] for item in mine["items"]
    }
    assert mine["totals"] == {
        "proposal": 2,
        "invoice_email": 3,
        # The one open bill of the admin's three, and the inbox's.
        "bill_to_approve": 2,
        "bill_to_pay": 2,
        # The fixture's first association is the admin's.
        "violation_to_notice": 1,
        "photograph_to_look_at": 1,
        "owner_email": 1,
        "owner_question": 1,
        "vendor_submission": 1,
        "architectural_request": 1,
        "bill_to_check": 1,
    }
    assert mine["unplaced"] == 7
    assert sum(mine["totals"].values()) == (
        sum(item["waiting"] for item in mine["items"]) + mine["unplaced"]
    )
    # The manager's own holds the four, and not the admin's three.
    theirs = board(world.client("manager"), scope="mine")
    assert theirs["totals"] == {
        "proposal": 1,
        "invoice_email": 3,
        "bill_to_approve": 4,
        "owner_email": 1,
        "vendor_submission": 1,
        "bill_to_check": 1,
    }


@pytest.mark.django_db
def test_the_board_and_the_queue_agree_on_every_kind(inbox: Inbox) -> None:
    """protects=U4-2: a total of Today leads to the Work page on that kind,
    and the card there is headed by the same number;
    fails_when=under `all` or under `mine` a kind's figure in the board's
    totals is not that kind's count in the queue, or a kind that is missing
    from the totals has a count other than 0: as when an email whose
    coding's proposal waits is counted as an email by the one and not by
    the other;
    no_claim=one company with an item of every kind and an email in each
    of its five states; the admin's and the manager's own.
    """
    world = inbox.world
    _work_of_every_kind(inbox)
    for role, scope in (
        ("admin", "all"),
        ("admin", "mine"),
        ("manager", "mine"),
        ("read_only", "mine"),
    ):
        client = world.client(role)
        totals = board(client, scope=scope)["totals"]
        counts = {
            entry["kind"]: entry["count"]
            for entry in queue(client, scope=scope)["kinds"]
        }
        assert set(counts) == set(KINDS)
        for kind in KINDS:
            assert counts[kind] == totals.get(kind, 0), (role, scope, kind)
        assert all(figure > 0 for figure in totals.values()), (role, scope)
    # Under `all` every kind waits, so every kind was compared with a figure.
    assert set(board(world.client("admin"), scope="all")["totals"]) == set(KINDS)


def _three_with_bills(world: World) -> dict[str, Books]:
    """Three associations with bills in every state, named so that the one
    made last has the first name: the order of their names is never the
    order of their ids. And a fourth, made after them, whose one bill is
    approved.

    Maple Court: one open, two approved, two paid.
    Birchwood Commons: three open, one approved, two paid.
    Acacia Terrace: one open, four approved, two paid.
    Quince Row: one approved.
    """
    vendor_id = new_vendor(world.admin)
    made: dict[str, Books] = {}
    for name, more_open, more_approved in (
        ("Maple Court", 0, 1),
        ("Birchwood Commons", 2, 0),
        ("Acacia Terrace", 0, 3),
    ):
        made[name] = _named_books(world, name)
        _bills_in_every_state(
            world,
            made[name],
            vendor_id,
            more_open=more_open,
            more_approved=more_approved,
        )
    made["Quince Row"] = _named_books(world, "Quince Row")
    only = new_bill(world.admin, made["Quince Row"], vendor_id, 5_000, "2025-03-10")
    approve(world.actors["manager"], only, "2025-03-11")
    # Made in this order, so the ids are in it.
    ids = [books.association_id for books in made.values()]
    assert ids == sorted(ids)
    return made


@pytest.mark.django_db
def test_the_bills_of_an_association_are_one_line(world: World) -> None:
    """protects=U4-3: Work shows the bills of a state as one line for each
    association, which says how many they are and opens that association's
    bills of that state;
    fails_when=an association with a bill of a state has no line for it or
    has two, an association with none has one, the bills of two
    associations stand in one line, a line's count is not the number of
    those bills, a paid bill is counted, a line has a title or a date, its
    target is not the association's bills of that status, the lines stand
    in another order than their associations' names, or the kind's count is
    not the sum of its lines;
    no_claim=four associations with bills, and the fixture's first, whose
    one bill is paid; the lines of other kinds are not lines.
    """
    made = _three_with_bills(world)
    client = world.client("read_only")

    body = queue(client, scope="all")

    # By the association's name, which is not the order they were made in.
    # Each line with what its bills come to: 1,100 for the one open bill,
    # and for Birchwood Commons 1,100, 2,000 and 2,001. And with the day
    # its first bill is due: `_bills_in_every_state` dates the first open
    # bill 2025-03-01, which is due thirty days after, and every later
    # open bill 2025-03-07. The three days are one, so the names decide.
    assert items_of(body, "bill_to_approve") == [
        _line(
            made["Acacia Terrace"],
            "Acacia Terrace",
            "bill_to_approve",
            1,
            1_100,
            "2025-03-31",
        ),
        _line(
            made["Birchwood Commons"],
            "Birchwood Commons",
            "bill_to_approve",
            3,
            5_101,
            "2025-03-31",
        ),
        _line(
            made["Maple Court"],
            "Maple Court",
            "bill_to_approve",
            1,
            1_100,
            "2025-03-31",
        ),
    ]
    # Quince Row has an approved bill and no open one: a line here, and
    # none above. The approved bills: 1,200 for each of the three, with
    # 3,000, 3,001 and 3,002 for Acacia Terrace and 3,000 for Maple Court,
    # and Quince Row's 5,000. `_bills_in_every_state` dates the first
    # approved bill 2025-03-02 and every later one 2025-03-08, and
    # `_three_with_bills` dates Quince Row's one bill 2025-03-10: the
    # first three lines are due on one day and Quince Row's after them,
    # so the days run as the names do.
    assert items_of(body, "bill_to_pay") == [
        _line(
            made["Acacia Terrace"],
            "Acacia Terrace",
            "bill_to_pay",
            4,
            10_203,
            "2025-04-01",
        ),
        _line(
            made["Birchwood Commons"],
            "Birchwood Commons",
            "bill_to_pay",
            1,
            1_200,
            "2025-04-01",
        ),
        _line(
            made["Maple Court"], "Maple Court", "bill_to_pay", 2, 4_200, "2025-04-01"
        ),
        _line(made["Quince Row"], "Quince Row", "bill_to_pay", 1, 5_000, "2025-04-09"),
    ]
    # The kind's count is the number of bills: the sum of its lines. The
    # six paid bills, approved or not, and the fixture's paid one are in
    # no line.
    assert counts_of(body)["bill_to_approve"] == 5
    assert counts_of(body)["bill_to_pay"] == 8
    for kind in BILL_KINDS:
        lines = items_of(body, kind)
        assert sum(line["count"] for line in lines) == counts_of(body)[kind]
        assert str(world.association_id) not in {
            line["association"]["id"] for line in lines
        }
        # The order of the board's squares: the lines of a kind stand as
        # the squares that hold that kind stand.
        squares = board(client, scope="all")["items"]
        assert [line["association"]["id"] for line in lines] == [
            item["association_id"] for item in squares if kind in item["kinds"]
        ]

    # With one association asked for, each kind holds one line or none.
    one = queue(client, association_id=made["Maple Court"].association_id)
    assert items_of(one, "bill_to_approve") == [
        _line(
            made["Maple Court"],
            "Maple Court",
            "bill_to_approve",
            1,
            1_100,
            "2025-03-31",
        )
    ]
    assert items_of(one, "bill_to_pay") == [
        _line(made["Maple Court"], "Maple Court", "bill_to_pay", 2, 4_200, "2025-04-01")
    ]
    quince = queue(client, association_id=made["Quince Row"].association_id)
    assert items_of(quince, "bill_to_approve") == []
    assert [line["count"] for line in items_of(quince, "bill_to_pay")] == [1]
    assert counts_of(quince) == {"bill_to_pay": 1}


@pytest.mark.django_db
def test_the_lines_of_bills_are_not_cut_at_twenty(world: World) -> None:
    """protects=U4-3: every association that has bills to pay has its line
    on Work, however many associations there are;
    fails_when=with 22 associations that each have an approved bill the
    kind holds fewer than 22 lines, the lines are not in the order of the
    board's squares, or with one of them asked for the kind holds another
    number of lines than one;
    no_claim=22 associations with one approved bill each, under names made
    up at random; that the order is by name and not by id is held by the
    test of the named three.
    """
    admin = world.admin
    vendor_id = new_vendor(admin)
    made = []
    for number in range(22):
        books = new_books(admin, operating=100_000)
        bill_id = new_bill(admin, books, vendor_id, 1_000 + number, "2025-03-10")
        approve(world.actors["manager"], bill_id, "2025-03-11")
        made.append(books.association_id)
    client = world.client("accountant")

    body = queue(client, scope="all")

    lines = items_of(body, "bill_to_pay")
    assert len(lines) == 22
    assert {line["association"]["id"] for line in lines} == {
        str(association_id) for association_id in made
    }
    assert [line["count"] for line in lines] == [1] * 22
    assert counts_of(body)["bill_to_pay"] == 22
    squares = board(client, scope="all")["items"]
    assert [line["association"]["id"] for line in lines] == [
        item["association_id"] for item in squares if "bill_to_pay" in item["kinds"]
    ]
    one = queue(client, association_id=made[0])
    assert len(items_of(one, "bill_to_pay")) == 1
    assert counts_of(one) == {"bill_to_pay": 1}


@pytest.mark.django_db
def test_a_line_counts_what_the_bills_endpoint_lists(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U4-4: the number a line of bills says is the number of
    rows the Bills page shows when the line is followed, because both read
    one rule;
    fails_when=for an association of the named three a line's count is not
    the number of bills `GET /api/associations/{id}/bills` gives under that
    status, as when a paid bill is counted or an approved bill is counted
    as a bill to approve; or the lines do not follow when the
    `BILL_STATUS_SQL` the work items read is replaced;
    no_claim=the condition is replaced by one that selects the paid bills;
    what the real condition selects is held by the first half and by
    server/work/tests/test_one_rule.py.
    """
    made = _three_with_bills(world)
    client = world.client("read_only")

    def listed(association_id: UUID, status: str) -> int:
        response = client.get(
            f"/api/associations/{association_id}/bills", {"status": status}
        )
        assert response.status_code == 200, response.content
        assert response.json()["next_cursor"] is None
        return len(response.json()["items"])

    def lines(kind: str) -> dict[str, int]:
        body = queue(client, scope="all")
        return {
            line["association"]["name"]: line["count"] for line in items_of(body, kind)
        }

    for kind, status in BILL_KINDS.items():
        said = lines(kind)
        for name, books in made.items():
            assert said.get(name, 0) == listed(books.association_id, status), (
                kind,
                name,
            )
    # No two figures of an association are alike, so a bill counted under
    # the wrong state changes one.
    assert lines("bill_to_approve") == {
        "Acacia Terrace": 1,
        "Birchwood Commons": 3,
        "Maple Court": 1,
    }
    assert lines("bill_to_pay") == {
        "Acacia Terrace": 4,
        "Birchwood Commons": 1,
        "Maple Court": 2,
        "Quince Row": 1,
    }

    # The condition the work items read, replaced: the bills to approve are
    # then the paid ones, two for each of the three and the fixture's one.
    monkeypatch.setattr(
        work_items,
        "BILL_STATUS_SQL",
        {**BILL_STATUS_SQL, "open": BILL_STATUS_SQL["paid"]},
    )
    assert lines("bill_to_approve") == {
        "Acacia Terrace": 2,
        "Alder Association 1": 1,
        "Birchwood Commons": 2,
        "Maple Court": 2,
    }
    # The other kind reads its own condition, which was left.
    assert lines("bill_to_pay")["Acacia Terrace"] == 4


@pytest.mark.django_db
def test_an_item_holds_twelve_names_a_count_and_a_date_but_for_a_line(
    inbox: Inbox,
) -> None:
    """protects=U4-5: a page can word every row from the same twelve names,
    `thing`, `total_cents` and `due` among them, and can say "and N more"
    from the counts of the rows it shows;
    fails_when=an item of any kind holds another name than the twelve, as
    `invoice_number` or `amount_cents` sent as null; `count` is not 1 for a
    proposal, an email, a bank account, a month or a packet; a line of
    bills, of violations or of the bills to check has a date or another item has none; or for a
    kind that shows all it has the counts of its items do not add up to
    the kind's count;
    no_claim=one company with an item of every kind, each kind showing all
    it has.
    """
    _work_of_every_kind(inbox)

    body = queue(inbox.world.client("accountant"), scope="all")

    seen = set()
    for kind in body["kinds"]:
        assert kind["items"], kind["kind"]
        for entry in kind["items"]:
            assert set(entry) == ITEM_NAMES, (kind["kind"], set(entry))
            if kind["kind"] in (*BILL_KINDS, "violation_to_notice", "bill_to_check"):
                assert entry["date"] is None, entry
                assert entry["title"] is None, entry
            else:
                assert entry["count"] == 1, entry
                assert entry["date"] is not None, entry
            seen.add(kind["kind"])
        # Every kind here shows all it has.
        assert sum(entry["count"] for entry in kind["items"]) == kind["count"]
    assert seen == set(KINDS)
    # The lines: the admin's three bills in two, the manager's four, and
    # the one bill of the inbox's association.
    to_approve = [entry["count"] for entry in items_of(body, "bill_to_approve")]
    assert sorted(to_approve) == [1, 1, 4]
    assert [entry["count"] for entry in items_of(body, "bill_to_pay")] == [2]


@pytest.mark.django_db
def test_a_kind_of_more_than_twenty_shows_its_twenty_oldest(inbox: Inbox) -> None:
    """protects=U4-5: a kind the database counts and orders shows its 20
    oldest items, and the page can say how many more there are;
    fails_when=of 26 emails that wait the items are not the twenty oldest
    by day and then id, of 25 proposals they are not the twenty made
    first, either kind shows more than twenty, or the counts of the items
    do not add up to twenty under a kind's count of more;
    no_claim=the emails are taken in on five days in an order unlike that
    of their ids; the proposals are all proposed on one day, so their
    order is that of their ids.
    """
    world = inbox.world
    # 25 emails on five days, taken in so that the order of their ids is
    # not the order of their days. The fixture's own, of March 1, waits
    # too.
    days = ["2025-02-05", "2025-02-01", "2025-02-04", "2025-02-02", "2025-02-03"]
    taken = [
        (days[number % 5], inbox.take_in(received_date=days[number % 5]))
        for number in range(25)
    ]
    fixtures = world.company.email_id
    received = InboundEmail.objects.values_list("received_date", flat=True).get(
        pk=fixtures
    )
    waiting = sorted([*taken, (str(received), fixtures)])
    assert waiting[-1] == ("2025-03-01", fixtures)
    # 24 proposals more, after the fixture's: every third names an
    # association, so that the order they were made in can be read from
    # the items.
    made = ["create_vendor"]
    for number in range(1, 25):
        if number % 3 == 0:
            world.propose("create_unit", world.valid_payload("create_unit"))
            made.append("create_unit")
        else:
            world.pending_proposal()
            made.append("create_vendor")

    body = queue(world.client("manager"), scope="all")

    emails = items_of(body, "invoice_email")
    assert [entry["target"]["email_id"] for entry in emails] == [
        str(email_id) for _, email_id in waiting[:20]
    ]
    assert [entry["date"] for entry in emails] == [day for day, _ in waiting[:20]]
    assert emails[0]["date"] == "2025-02-01" and emails[-1]["date"] == "2025-02-04"
    proposals = items_of(body, "proposal")
    assert [entry["title"] for entry in proposals] == made[:20]
    assert made[:20] != made[5:]
    assert [entry["association"] is None for entry in proposals] == [
        title == "create_vendor" for title in made[:20]
    ]
    assert counts_of(body) == {"proposal": 25, "invoice_email": 26}
    for entries in (emails, proposals):
        assert len(entries) == 20
        assert sum(entry["count"] for entry in entries) == 20


def _queries(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


@pytest.mark.django_db
def test_the_board_and_the_queue_read_and_answer_every_role(
    inbox: Inbox, api_client: ApiClient
) -> None:
    """protects=U4-10 and work rule 1: the board with its totals and the
    queue with its lines read; neither writes a row or an audit entry, and
    every staff role may read both;
    fails_when=either answers anything but 401 with no session or anything
    but 200 to one of the four roles, a request runs a statement that
    changes a row other than the session's or takes a lock, or a fenced
    table holds another row afterwards;
    no_claim=one company with an item of every kind; an owner's session is
    refused by the test that walks every operation of the schema.
    """
    world = inbox.world
    held = _work_of_every_kind(inbox)
    for path in (BOARD, QUEUE):
        for query in ({}, {"scope": "all"}, {"scope": "mine"}):
            response = api_client.get(path, query)
            assert response.status_code == 401, (path, query)
            assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        client = world.client(role)
        assert board(client, scope="all")["totals"]["bill_to_pay"] == 2, role
        assert counts_of(queue(client, scope="all"))["bill_to_approve"] == 6, role

    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    statements: list[str] = []
    for path, query in (
        (BOARD, {}),
        (BOARD, {"scope": "all"}),
        (BOARD, {"scope": "mine"}),
        (QUEUE, {}),
        (QUEUE, {"scope": "all"}),
        (QUEUE, {"scope": "mine"}),
        (QUEUE, {"association_id": str(held["admins"])}),
    ):
        statements += _queries(client, path, **query)

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries


@pytest.mark.django_db
def test_the_bills_of_another_company_are_in_no_line_and_no_total(
    two_companies: TwoCompanies,
) -> None:
    """protects=U4-10 and work rule 7: a staff member sees the bills of
    their own company in the lines and in the totals, and nothing of
    another's;
    fails_when=a line or a total of one company counts a bill of the
    other, or a line names the other's association;
    no_claim=two companies, the first with one open bill more and the
    second with two open bills and an approved one; the fence is what
    keeps them apart, and no query here filters by company.
    """
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    new_bill(
        staff_actor(a.admin_id),
        books_of(a.association_ids[0]),
        a.vendor_id,
        1_100,
        "2025-03-10",
    )
    set_company(b.id)
    theirs = staff_actor(b.admin_id)
    books = books_of(b.association_ids[0])
    for amount_cents in (9_900, 9_800):
        new_bill(theirs, books, b.vendor_id, amount_cents, "2025-03-10")
    approved = new_bill(theirs, books, b.vendor_id, 9_700, "2025-03-10")
    approve(theirs, approved, "2025-03-11")
    set_company(None)

    def shown(email: str) -> tuple[dict[str, int], dict[str, list[tuple[str, int]]]]:
        """The board's totals, and the lines of the two kinds by name."""
        client = ApiClient()
        assert client.login(email).status_code == 200
        body = queue(client, scope="all")
        return board(client, scope="all")["totals"], {
            kind: [
                (line["association"]["name"], line["count"])
                for line in items_of(body, kind)
            ]
            for kind in BILL_KINDS
        }

    assert shown(a.admin_email) == (
        {"proposal": 1, "invoice_email": 1, "bill_to_approve": 1},
        {"bill_to_approve": [("Alder Association 1", 1)], "bill_to_pay": []},
    )
    assert shown(b.admin_email) == (
        {"proposal": 1, "invoice_email": 1, "bill_to_approve": 2, "bill_to_pay": 1},
        {
            "bill_to_approve": [("Birch Association 1", 2)],
            "bill_to_pay": [("Birch Association 1", 1)],
        },
    )


@pytest.mark.django_db
def test_the_statements_do_not_grow_with_the_associations_or_the_bills(
    world: World,
) -> None:
    """protects=U4-10 and work rule 6: the board with its totals and the
    queue with its lines ask the database the same number of times however
    many associations hold bills and proposals, and the queue reads no
    bill it does not send;
    fails_when=either endpoint runs a statement more with thirty
    associations that each hold bills and a proposal than with three, the
    queue reads the bills of a kind with more than one statement, or with
    25 approved bills a statement of the queue reads `invoice_number`;
    no_claim=the two counts are made inside this test and compared with
    each other; associations with books, bills and a proposal each, and no
    bank account.
    """
    admin = world.admin
    client = world.client("admin")
    vendor_id = new_vendor(admin)

    def one_more(approved: int = 1) -> None:
        """An association of the admin's with an open bill, approved ones
        and a proposal."""
        books = new_books(admin, operating=100_000)
        new_bill(admin, books, vendor_id, 1_000, "2025-03-10")
        for number in range(approved):
            bill_id = new_bill(admin, books, vendor_id, 2_000 + number, "2025-03-11")
            approve(world.actors["manager"], bill_id, "2025-03-12")
        world.propose(
            "create_unit",
            {
                "association_id": str(books.association_id),
                "label": "1",
                "street": "1 Counted Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
        )
        _assign(world, "admin", books.association_id)

    def asked() -> dict[str, list[str]]:
        return {
            "board, all": _queries(client, BOARD, scope="all"),
            "board, mine": _queries(client, BOARD, scope="mine"),
            "queue, all": _queries(client, QUEUE, scope="all"),
            "queue, mine": _queries(client, QUEUE, scope="mine"),
        }

    for _ in range(3):
        one_more()
    with_three = asked()
    for _ in range(26):
        one_more()
    # The thirtieth holds 25 approved bills.
    one_more(approved=25)
    with_thirty = asked()

    assert len(items_of(queue(client, scope="all"), "bill_to_pay")) == 30
    assert board(client, scope="mine")["totals"]["bill_to_pay"] == 29 + 25
    for name, statements in with_three.items():
        assert len(with_thirty[name]) == len(statements), name
    for name in ("queue, all", "queue, mine"):
        # The bills of a kind are read with one statement, which counts
        # them by association, and no bill is read for itself.
        of_bills = [sql for sql in with_thirty[name] if "vendor_bill b" in sql]
        assert len(of_bills) == 2, name
        assert all("GROUP BY b.association_id" in sql for sql in of_bills), name
        # The rule of what a vendor sent compares a number with the bills'.
        of_no_submission = [
            sql for sql in with_thirty[name] if '"vendor_submission"' not in sql
        ]
        assert len(of_no_submission) == len(with_thirty[name]) - 2, name
        assert not any("invoice_number" in sql for sql in of_no_submission), name


# --- U5-4 of docs/specs/u5-rows-that-name-the-thing.md ---------------------------


def _line_totals(client: ApiClient, kind: str, **asked: Any) -> dict[str, int | None]:
    """What each line of a kind comes to, by its association's name."""
    body = queue(client, **(asked or {"scope": "all"}))
    return {
        line["association"]["name"]: line["total_cents"]
        for line in items_of(body, kind)
    }


@pytest.mark.django_db
def test_a_line_of_bills_says_what_its_bills_come_to(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U5-4: a line of bills on Work says what the bills come to,
    and the figure is the one the Bills page shows above its list when the
    line is followed, because both sum by one rule;
    fails_when=for an association of the named four a line's `total_cents`
    is not `amount_cents` of that state of the bills' summary, or not the
    sum of the amounts the bills list gives under that status: as when a
    bill is left out, a paid bill is summed, approved or not, or the total
    of the bills to approve stands on the line of the bills to pay; a line
    holds another association's bill; the total is sent under another
    name, as `amount_cents`; or the totals do not follow when the
    `BILL_STATUS_SQL` the work items read is replaced;
    no_claim=four associations whose bills of every state have unlike
    amounts; the condition is replaced by one that selects the paid bills.
    """
    made = _three_with_bills(world)
    client = world.client("read_only")

    def summed(association_id: UUID, status: str) -> int:
        """What the bills' summary says the bills of a state come to."""
        response = client.get(f"/api/associations/{association_id}/bills/summary")
        assert response.status_code == 200, response.content
        figure: int = response.json()[status]["amount_cents"]
        return figure

    def listed(association_id: UUID, status: str) -> int:
        """The amounts the bills list gives under a status, added up."""
        response = client.get(
            f"/api/associations/{association_id}/bills", {"status": status}
        )
        assert response.status_code == 200, response.content
        assert response.json()["next_cursor"] is None
        return sum(bill["amount_cents"] for bill in response.json()["items"])

    for kind, status in BILL_KINDS.items():
        said = _line_totals(client, kind)
        for name, books in made.items():
            of_summary = summed(books.association_id, status)
            assert of_summary == listed(books.association_id, status), (kind, name)
            if name in said:
                assert said[name] == of_summary, (kind, name)
            else:
                # No bill of that state, so no line and nothing summed.
                assert of_summary == 0, (kind, name)
    # Written out. No two amounts of an association are alike, so a bill
    # left out, a paid bill let in or a bill under the wrong state changes
    # a figure: each of the three has paid bills of 1,300 and 1,400, and
    # the fixture's first association, whose one bill is paid, has no line.
    assert _line_totals(client, "bill_to_approve") == {
        "Acacia Terrace": 1_100,
        "Birchwood Commons": 5_101,
        "Maple Court": 1_100,
    }
    assert _line_totals(client, "bill_to_pay") == {
        "Acacia Terrace": 10_203,
        "Birchwood Commons": 1_200,
        "Maple Court": 4_200,
        "Quince Row": 5_000,
    }
    # With one association asked for, its own totals and no other's.
    maple = made["Maple Court"].association_id
    assert _line_totals(client, "bill_to_approve", association_id=maple) == {
        "Maple Court": 1_100
    }
    assert _line_totals(client, "bill_to_pay", association_id=maple) == {
        "Maple Court": 4_200
    }
    # The sum has a name of its own: an item holds no `amount_cents`.
    for kind in BILL_KINDS:
        for line in items_of(queue(client, scope="all"), kind):
            assert set(line) == ITEM_NAMES
            assert "amount_cents" not in line and "invoice_number" not in line

    # The condition the work items read, replaced: the bills to approve are
    # then the paid ones, 1,300 and 1,400 for each of the three and the
    # fixture's one of 12,500, and the totals follow.
    monkeypatch.setattr(
        work_items,
        "BILL_STATUS_SQL",
        {**BILL_STATUS_SQL, "open": BILL_STATUS_SQL["paid"]},
    )
    assert _line_totals(client, "bill_to_approve") == {
        "Acacia Terrace": 2_700,
        "Alder Association 1": 12_500,
        "Birchwood Commons": 2_700,
        "Maple Court": 2_700,
    }
    # The other kind reads its own condition, which was left.
    assert _line_totals(client, "bill_to_pay")["Acacia Terrace"] == 10_203


@pytest.mark.django_db
def test_a_total_is_a_lines_alone_and_holds_no_other_companys_bill(
    inbox: Inbox, two_companies: TwoCompanies
) -> None:
    """protects=U5-4 and work rule 7: `total_cents` is the total of a line
    of bills, or the amount of the one invoice a vendor sent, and of
    nothing else, and a line sums the bills of its own
    company alone;
    fails_when=an item that is neither holds a total, a line
    holds none, an item of any kind holds another name than the twelve, a
    line's total is not what the bills' summary says for that association,
    or a line of one company sums a bill of the other;
    no_claim=company A with an item of every kind, and company B with two
    open bills and an approved one; the fence is what keeps the companies
    apart, and no query here filters by company.
    """
    world = inbox.world
    a, b = two_companies.a, two_companies.b
    held = _work_of_every_kind(inbox)
    set_company(b.id)
    theirs = staff_actor(b.admin_id)
    books = books_of(b.association_ids[0])
    for amount_cents in (9_900, 9_800):
        new_bill(theirs, books, b.vendor_id, amount_cents, "2025-03-10")
    approve(
        theirs, new_bill(theirs, books, b.vendor_id, 9_700, "2025-03-10"), "2025-03-11"
    )
    set_company(a.id)
    client = world.client("accountant")

    body = queue(client, scope="all")

    seen = set()
    for kind in body["kinds"]:
        assert kind["items"], kind["kind"]
        for entry in kind["items"]:
            assert set(entry) == ITEM_NAMES, (kind["kind"], set(entry))
            if kind["kind"] in BILL_KINDS:
                assert isinstance(entry["total_cents"], int), entry
                assert entry["total_cents"] > 0, entry
            elif kind["kind"] == "vendor_submission":
                assert entry["total_cents"] == 12_500, entry
            else:
                assert entry["total_cents"] is None, entry
            seen.add(kind["kind"])
    assert seen == set(KINDS)
    # The admin's one open bill of 1,000 and two approved ones of 2,000 and
    # 2,001; the manager's four open ones, 4,000 to 4,003; and the bill
    # the approved coding recorded for the inbox's association, 1,250.00.
    names = {
        line["association"]["id"]: line["association"]["name"]
        for kind in BILL_KINDS
        for line in items_of(body, kind)
    }
    assert _line_totals(client, "bill_to_approve") == {
        names[str(held["admins"])]: 1_000,
        names[str(held["managers"])]: 16_006,
        "Alder Association 1": 125_000,
    }
    assert _line_totals(client, "bill_to_pay") == {names[str(held["admins"])]: 4_001}
    # Company B's bills are in none of them, and its own lines hold them.
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    assert _line_totals(as_b, "bill_to_approve") == {"Birch Association 1": 19_700}
    assert _line_totals(as_b, "bill_to_pay") == {"Birch Association 1": 9_700}


@pytest.mark.django_db
def test_a_total_a_browser_cannot_read_exactly_is_not_sent(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U5-4: a line's total is shown as money only where a
    browser reads it exactly, as the bills' summary and the list of the
    associations answer a figure that is too large;
    fails_when=a line's total above 2^53 - 1 answers anything but 500 with
    `{"detail": "figure too large"}`, or the largest total a browser reads
    exactly is refused;
    no_claim=no bill can hold such an amount, so the function that reads
    the rows of the statement is replaced, for the bills to pay alone.
    """
    client = world.client("manager")
    association_id = world.association_id
    rows = work_items.bill_rows

    def with_a_total(total_cents: int) -> Any:
        # A row holds four values: the association, how many bills, what
        # they come to and the day the first of them is due, a fixed day.
        def replaced(
            kind: str, scope: Any
        ) -> list[tuple[UUID, int, int, datetime.date]]:
            if kind == "bill_to_pay":
                return [(association_id, 1, total_cents, datetime.date(2025, 4, 9))]
            return rows(kind, scope)

        monkeypatch.setattr(work_items, "bill_rows", replaced)
        return client.get(QUEUE, {"scope": "all"})

    # The largest whole number a browser reads from JSON exactly.
    largest = with_a_total(9_007_199_254_740_991)
    assert largest.status_code == 200, largest.content
    (line,) = items_of(largest.json(), "bill_to_pay")
    assert (line["count"], line["total_cents"]) == (1, 9_007_199_254_740_991)
    too_large = with_a_total(9_007_199_254_740_992)
    assert too_large.status_code == 500
    assert too_large.json() == {"detail": "figure too large"}
    # With one association asked for, the same.
    one = client.get(QUEUE, {"association_id": str(association_id)})
    assert one.status_code == 500
    assert one.json() == {"detail": "figure too large"}
