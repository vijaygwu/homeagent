"""What is due first on Work (docs/specs/w1-when-it-is-due.md, W1-21): a
line of bills holds the day its first bill is due and stands by it; the
proposal of a questionnaire's draft holds the questionnaire's return-by day
while the questionnaire is not finished, and stands before a proposal with
none; every other item holds no such day; and the queue takes no day,
counts nothing overdue and asks the database as often as it asked.

The items are read through `GET /api/work/queue`, as a page reads them.
Every day here is a fixed day.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import InvoiceCoding
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import StandInQuestionnaireModel
from agents.tests.lender_support import Desk, build_desk, not_found
from agents.tests.support import Inbox
from conftest import ApiClient, executed
from ledger import due
from ledger.tests.books import Books, books_of, new_association, set_up_payload
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill
from tenancy.context import set_company
from work.api import QueueParams
from work.tests.support import BOARD, QUEUE, board, counts_of, items_of, queue
from world.questions import KINDS_BY_CODE

RECORD = "record_vendor_bill_due_day"
WAITING = "/api/work/waiting"
LINE_KINDS = ("bill_to_approve", "bill_to_pay")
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
# A question the stand-in answers from a figure, so that a draft of it is a
# proposal that waits.
RESERVE_CASH = KINDS_BY_CODE["F01"].wordings[0]


def _named_books(world: World, name: str) -> Books:
    """A new association of that name, with a ledger for 2025 and 100,000
    cents of operating cash."""
    association_id = new_association(world.admin, name)
    executed(
        "set_up_ledger",
        set_up_payload(association_id, "2025-01", 100_000, 0),
        world.admin,
    )
    return books_of(association_id)


def _give(world: World, bill_id: UUID, due_date: str) -> None:
    executed(RECORD, {"bill_id": str(bill_id), "due_date": due_date}, world.admin)


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


def _lines(body: dict[str, Any], kind: str) -> list[tuple[str, str | None, int, int]]:
    """The lines of a kind in the queue's order: each association's name,
    the line's first due day, its count and its total."""
    return [
        (line["association"]["name"], line["due"], line["count"], line["total_cents"])
        for line in items_of(body, kind)
    ]


def _waiting(client: ApiClient) -> dict[str, int]:
    response = client.get(WAITING)
    assert response.status_code == 200, response.content
    counts: dict[str, int] = response.json()
    return counts


# --- The lines of bills ---------------------------------------------------------------


@pytest.mark.django_db
def test_the_lines_of_bills_stand_by_the_day_their_first_bill_is_due(
    world: World,
) -> None:
    """protects=W1-21, due-day rule 6 and work rule 4: a line of bills
    holds the earliest due day among its bills, by the one rule, and the
    lines of a kind stand by that day, two of one day by their
    associations' names;
    fails_when=a line's `due` is not the earliest of its bills' due days,
    a stored day is not weighed against the default ones, the lines of
    four associations whose first due days differ from the order of their
    names stand by the names, two lines of one day stand in another order
    than by name, a line's count or total moves with a due day, or a line
    holds a name beside the twelve;
    no_claim=four associations of company A, each with open bills and
    three with approved ones; the days are written out here.
    """
    admin, manager = world.admin, world.actors["manager"]
    vendor_id = new_vendor(admin)
    ash = _named_books(world, "Ash Court")
    birch = _named_books(world, "Birch Row")
    cedar = _named_books(world, "Cedar Walk")
    dogwood = _named_books(world, "Dogwood Place")

    def bill(books: Books, invoice_date: str, cents: int) -> UUID:
        return new_bill(admin, books, vendor_id, cents, invoice_date)

    # The bills that wait for an approval. Each line's first due day:
    # Ash Court, one bill, by the default: 2025-03-21 and thirty days.
    ash_bill = bill(ash, "2025-03-21", 1_100)
    # Birch Row, two: by the default 2025-03-05, and one given a later
    # day than its default, 2025-03-12, which no longer counts.
    bill(birch, "2025-02-03", 1_200)
    _give(world, bill(birch, "2025-02-10", 1_300), "2025-06-01")
    # Cedar Walk, two: one given 2025-04-20, the day Ash Court's is due,
    # and one due 2025-04-24 by the default.
    _give(world, bill(cedar, "2025-03-01", 1_400), "2025-04-20")
    bill(cedar, "2025-03-25", 1_500)
    # Dogwood Place, two: by the default 2025-03-03, and one given
    # 2025-03-01, a stored day that is the earliest.
    bill(dogwood, "2025-02-01", 1_600)
    _give(world, bill(dogwood, "2025-02-20", 1_700), "2025-03-01")

    client = world.client("admin")
    body = queue(client, scope="all")
    # By the day: Dogwood Place, Birch Row, then the two of one day by
    # name. By their names they would stand Ash, Birch, Cedar, Dogwood.
    assert _lines(body, "bill_to_approve") == [
        ("Dogwood Place", "2025-03-01", 2, 1_600 + 1_700),
        ("Birch Row", "2025-03-05", 2, 1_200 + 1_300),
        ("Ash Court", "2025-04-20", 1, 1_100),
        ("Cedar Walk", "2025-04-20", 2, 1_400 + 1_500),
    ]
    assert _lines(body, "bill_to_pay") == []
    assert counts_of(body)["bill_to_approve"] == 7

    # The bills that wait for a payment stand by their own days: Ash
    # Court's is due 2025-02-04 by the default, Dogwood Place's was given
    # that day, and Birch Row's is due 2025-02-19. Cedar Walk has none.
    approved = [
        bill(ash, "2025-01-05", 2_100),
        bill(birch, "2025-01-20", 2_200),
        bill(dogwood, "2025-01-10", 2_300),
    ]
    _give(world, approved[2], "2025-02-04")
    for one in approved:
        approve(manager, one, "2025-03-27")
    body = queue(client, scope="all")
    assert _lines(body, "bill_to_pay") == [
        ("Ash Court", "2025-02-04", 1, 2_100),
        ("Dogwood Place", "2025-02-04", 1, 2_300),
        ("Birch Row", "2025-02-19", 1, 2_200),
    ]
    # The lines to approve are as they were: a line is of its own bills.
    assert [name for name, *_ in _lines(body, "bill_to_approve")] == [
        "Dogwood Place",
        "Birch Row",
        "Ash Court",
        "Cedar Walk",
    ]
    for kind in LINE_KINDS:
        for line in items_of(body, kind):
            assert set(line) == ITEM_NAMES
            assert (line["date"], line["title"], line["thing"]) == (None, None, None)
            assert line["target"]["page"] == "bills"

    # With one association asked for, its two lines hold the same days.
    own = queue(client, association_id=str(dogwood.association_id))
    assert _lines(own, "bill_to_approve") == [
        ("Dogwood Place", "2025-03-01", 2, 1_600 + 1_700)
    ]
    assert _lines(own, "bill_to_pay") == [("Dogwood Place", "2025-02-04", 1, 2_300)]

    # A day given later moves a line: Ash Court's one bill to approve is
    # given 2025-05-30, and its line then stands after Cedar Walk's, by
    # its day and not by its name.
    _give(world, ash_bill, "2025-05-30")
    assert [
        (name, day)
        for name, day, *_ in _lines(queue(client, scope="all"), "bill_to_approve")
    ] == [
        ("Dogwood Place", "2025-03-01"),
        ("Birch Row", "2025-03-05"),
        ("Cedar Walk", "2025-04-20"),
        ("Ash Court", "2025-05-30"),
    ]


# --- The proposals ---------------------------------------------------------------------


def _drafted(desk: Desk, **parts: Any) -> UUID:
    """A questionnaire taken in and drafted by the stand-in, so that its
    draft's proposal waits."""
    questionnaire_id = desk.take_in([RESERVE_CASH], **parts)
    draft_questionnaires(
        desk.company_id, [questionnaire_id], StandInQuestionnaireModel()
    )
    proposal = desk.proposal_of(questionnaire_id)
    assert proposal is not None and proposal.status == "pending"
    return questionnaire_id


def _proposals(body: dict[str, Any]) -> list[tuple[str, str | None, str | None]]:
    """The proposals in the queue's order: each one's command, the
    questionnaire its page opens, and its `due`."""
    return [
        (item["title"], item["target"]["questionnaire_id"], item["due"])
        for item in items_of(body, "proposal")
    ]


@pytest.mark.django_db
def test_a_questionnaires_proposal_holds_its_return_by_day_and_stands_first(
    inbox: Inbox,
) -> None:
    """protects=W1-21 and work rule 4: the proposal of a questionnaire's
    draft holds the questionnaire's return-by day and stands before a
    proposal that has none, the earlier day first; and nothing finished is
    marked;
    fails_when=a draft's proposal holds another day than its
    questionnaire's return-by day, a proposal of a draft with no day or of
    an invoice email holds a day, the two with days do not stand first
    with the earlier first, the others stand in another order than by the
    day proposed and by id, a proposal whose questionnaire a person
    finalized by hand holds the day or stands among those with one, or an
    item of another kind holds a `due`;
    no_claim=five proposals made in one transaction beside the fixture's,
    so that the day each was proposed is one and the ids part them, as in
    the queue's other tests; the queue's first twenty.
    """
    world = inbox.world
    desk = build_desk(world)
    client = world.client("manager")
    set_company(world.company.id)

    # In the order they are proposed: an invoice email's coding, a draft
    # with no day, a draft with the later day, a draft with the earlier
    # day, and a draft with a day whose questionnaire a person then
    # finalizes by hand while the proposal still waits.
    email_id = inbox.take_in(number="GW-T")
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    assert InvoiceCoding.objects.get(email_id=email_id).proposal_id is not None
    no_day = _drafted(desk)
    later = _drafted(desk, return_by="2025-04-10", contact_name="Marlow Quince")
    earlier = _drafted(desk, return_by="2025-03-15")
    finished = _drafted(desk, return_by="2025-03-01")
    # A bill that waits, a new email and an open month's work are items of
    # other kinds.
    books = _named_books(world, "Elm Close")
    new_bill(world.admin, books, new_vendor(world.admin), 900, "2025-03-10")

    before = queue(client, scope="all")
    # While none is finished, the three with days stand first, by day.
    assert _proposals(before) == [
        ("finalize_lender_questionnaire", str(finished), "2025-03-01"),
        ("finalize_lender_questionnaire", str(earlier), "2025-03-15"),
        ("finalize_lender_questionnaire", str(later), "2025-04-10"),
        ("create_vendor", None, None),
        ("record_vendor_invoice", None, None),
        ("finalize_lender_questionnaire", str(no_day), None),
    ]

    # A person finalizes one by hand. Its draft's proposal still waits.
    assert desk.finalize(finished, [not_found(1)]).outcome == "executed"
    proposal = desk.proposal_of(finished)
    assert proposal is not None
    proposal.refresh_from_db()
    assert proposal.status == "pending"

    body = queue(client, scope="all")
    assert _proposals(body) == [
        # The two of drafts with days, the earlier first, though it was
        # proposed after the later.
        ("finalize_lender_questionnaire", str(earlier), "2025-03-15"),
        ("finalize_lender_questionnaire", str(later), "2025-04-10"),
        # The others as they stood: by the day proposed and then by id,
        # which is the order they were proposed in. The fixture's is the
        # oldest. The one a person finalized holds no day, though its
        # questionnaire has one, and stands among those with none.
        ("create_vendor", None, None),
        ("record_vendor_invoice", None, None),
        ("finalize_lender_questionnaire", str(no_day), None),
        ("finalize_lender_questionnaire", str(finished), None),
    ]
    assert counts_of(body)["proposal"] == 6
    # The thing of a questionnaire's proposal is as it was: the lender and
    # the home, and neither the day nor the contact.
    for item in items_of(body, "proposal")[:2]:
        assert set(item) == ITEM_NAMES
        assert item["thing"]["kind"] == "questionnaire"
        assert item["thing"]["day"] is None
        assert "Marlow" not in str(item["thing"])
    # Every item that is no line of bills and no draft's proposal holds no
    # `due`; the one line holds its bill's.
    seen = 0
    for kind in body["kinds"]:
        for item in kind["items"]:
            seen += 1
            assert set(item) == ITEM_NAMES, kind["kind"]
            if kind["kind"] == "bill_to_approve":
                assert item["due"] == "2025-04-09"
            elif kind["kind"] != "proposal":
                assert item["due"] is None, kind["kind"]
    assert seen >= 8
    assert {kind["kind"] for kind in body["kinds"] if kind["items"]} >= {
        "proposal",
        "invoice_email",
        "bill_to_approve",
    }
    # With that association asked for, the same order among its own.
    of_desk = queue(client, association_id=str(desk.association_id))
    assert _proposals(of_desk) == [
        ("finalize_lender_questionnaire", str(earlier), "2025-03-15"),
        ("finalize_lender_questionnaire", str(later), "2025-04-10"),
        ("finalize_lender_questionnaire", str(no_day), None),
        ("finalize_lender_questionnaire", str(finished), None),
    ]


@pytest.mark.django_db
def test_with_no_day_anywhere_the_queue_stands_as_it_stood(inbox: Inbox) -> None:
    """protects=W1-21: with no due day stored and no return-by day
    anywhere, the lines and the proposals stand as they stood before a
    thing had a day;
    fails_when=three lines of bills whose first invoices are of one day
    stand in another order than by their associations' names, or
    proposals none of which has a `due` stand in another order than by the
    day proposed and by id;
    no_claim=three associations whose earliest invoices are of one day,
    so that their first due days are one: lines whose default days differ
    stand by those days, which the test above holds.
    """
    world = inbox.world
    desk = build_desk(world)
    admin = world.admin
    vendor_id = new_vendor(admin)
    client = world.client("manager")
    set_company(world.company.id)
    # Made in another order than their names.
    made = {
        name: _named_books(world, name)
        for name in ("Maple Yard", "Juniper Mews", "Larch Green")
    }
    for number, books in enumerate(made.values(), start=1):
        new_bill(admin, books, vendor_id, 1_000 * number, "2025-03-10")
        new_bill(admin, books, vendor_id, 100 * number, f"2025-03-{10 + number}")
    email_id = inbox.take_in(number="GW-U")
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    first = _drafted(desk)
    second = _drafted(desk)

    body = queue(client, scope="all")
    assert _lines(body, "bill_to_approve") == [
        ("Juniper Mews", "2025-04-09", 2, 2_000 + 200),
        ("Larch Green", "2025-04-09", 2, 3_000 + 300),
        ("Maple Yard", "2025-04-09", 2, 1_000 + 100),
    ]
    assert _proposals(body) == [
        ("create_vendor", None, None),
        ("record_vendor_invoice", None, None),
        ("finalize_lender_questionnaire", str(first), None),
        ("finalize_lender_questionnaire", str(second), None),
    ]


# --- No day, and no statement more ---------------------------------------------------


@pytest.mark.django_db
def test_the_queue_takes_no_day_and_asks_as_often(inbox: Inbox) -> None:
    """protects=W1-21, due-day rule 4 and work rule 6: the queue takes no
    day and counts nothing overdue, the board and the count of the shell
    answer what they answered, and the queue asks the database as often
    whatever the number of associations, due days and return-by days;
    fails_when=the queue's answer follows an `on` it is handed, its
    parameters gain a day, an item gains a name for what is overdue, the
    board's answer or one of the shell's seven counts moves when a due day
    is recorded, the queue sends a statement more with ten associations
    that hold bills than with two, a statement more once due days and
    return-by days are stored, more than one statement for the bills of a
    kind, or a statement of its own for the return-by days;
    no_claim=the counts are made inside this test and compared with each
    other; how many statements the queue sent before this piece is counted
    by the build on the code before it and written in its progress file.
    """
    world = inbox.world
    desk = build_desk(world)
    admin, manager = world.admin, world.actors["manager"]
    vendor_id = new_vendor(admin)
    client = world.client("admin")
    set_company(world.company.id)

    def one_more(name: str) -> list[UUID]:
        """An association with two open bills and an approved one."""
        books = _named_books(world, name)
        bills = [
            new_bill(admin, books, vendor_id, 1_000, "2025-03-10"),
            new_bill(admin, books, vendor_id, 1_100, "2025-03-12"),
            new_bill(admin, books, vendor_id, 2_000, "2025-03-11"),
        ]
        approve(manager, bills[2], "2025-03-13")
        return bills

    def asked() -> dict[str, list[str]]:
        sent = {
            "queue, all": _statements(client, QUEUE, scope="all"),
            "queue, mine": _statements(client, QUEUE, scope="mine"),
            "board": _statements(client, BOARD, scope="all"),
            "waiting": _statements(client, WAITING),
        }
        set_company(world.company.id)
        return sent

    # Two associations with bills, an invoice email's proposal and two
    # drafts' proposals, and no day stored anywhere.
    bills = [*one_more("Nettle Rise"), *one_more("Oak Hollow")]
    email_id = inbox.take_in(number="GW-V")
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    _drafted(desk)
    _drafted(desk)
    plain = asked()
    board_before = board(client, scope="all")
    waiting_before = _waiting(client)
    queue_before = queue(client, scope="all")

    # Due days for four of the six bills, one of them twice: the board
    # and the seven counts of the shell are as they were, and the queue's
    # counts and totals too.
    for one, due_date in zip(
        bills[:4],
        ("2025-03-20", "2025-03-25", "2025-06-30", "2025-03-14"),
        strict=True,
    ):
        _give(world, one, due_date)
    _give(world, bills[0], "2025-03-18")
    assert board(client, scope="all") == board_before
    assert _waiting(client) == waiting_before
    assert set(waiting_before) == {
        "work",
        "invoice_emails",
        "questionnaires",
        "owner_emails",
        "owner_questions",
        "vendor_submissions",
        "architectural_requests",
    }
    queue_after = queue(client, scope="all")
    for kind in LINE_KINDS:
        # The same lines with the same counts and totals, in whatever
        # order their days now put them.
        assert sorted(
            (name, count, total) for name, _, count, total in _lines(queue_after, kind)
        ) == sorted(
            (name, count, total) for name, _, count, total in _lines(queue_before, kind)
        ), kind
    assert counts_of(queue_after) == counts_of(queue_before)
    # Before, both lines of a kind were of one day and stood by name.
    assert _lines(queue_before, "bill_to_approve") == [
        ("Nettle Rise", "2025-04-09", 2, 2_100),
        ("Oak Hollow", "2025-04-09", 2, 2_100),
    ]
    # Now each stands by the day stored for its first bill: for Nettle
    # Rise the row recorded last, 2025-03-18.
    assert _lines(queue_after, "bill_to_approve") == [
        ("Oak Hollow", "2025-03-14", 2, 2_100),
        ("Nettle Rise", "2025-03-18", 2, 2_100),
    ]
    assert _lines(queue_after, "bill_to_pay") == [
        ("Oak Hollow", "2025-04-10", 1, 2_000),
        ("Nettle Rise", "2025-06-30", 1, 2_000),
    ]

    # The queue takes no day: handed one, it answers what it answers
    # without, and no parameter and no name of an item is of a day asked.
    assert set(QueueParams.model_fields) == {"scope", "association_id"}
    for on in ("2025-03-15", "2030-01-01"):
        assert queue(client, scope="all", on=on) == queue_after
    for kind in queue_after["kinds"]:
        for item in kind["items"]:
            assert set(item) == ITEM_NAMES

    # Two drafts more, with return-by days, and eight associations more
    # with bills, half of them given due days: as many statements as with
    # two associations and no day anywhere.
    _drafted(desk, return_by="2025-03-28")
    _drafted(desk, return_by="2025-03-21")
    for number in range(8):
        more = one_more(f"Pine Court {number}")
        if number % 2:
            _give(world, more[0], "2025-03-16")
            _give(world, more[2], "2025-03-17")
    with_days = asked()
    for name, statements in plain.items():
        assert len(with_days[name]) == len(statements), name
    assert len(items_of(queue(client, scope="all"), "bill_to_pay")) == 10

    for name in ("queue, all", "queue, mine"):
        sent = with_days[name]
        # The bills of a kind are read with one statement, which counts
        # them by association and finds the first due day there, by the
        # rule's own join.
        of_bills = [sql for sql in sent if "vendor_bill b" in sql]
        assert len(of_bills) == 2, name
        for sql in of_bills:
            assert "GROUP BY b.association_id" in sql, name
            assert due.BILL_DUE_JOIN.strip() in sql, name
            assert f"min({due.bill_due_sql()})" in sql, name
        assert sum(1 for sql in sent if "vendor_bill_due_day" in sql) == 2, name
        # The return-by day is read in the proposals' own statement, by a
        # subquery, and by no statement of its own.
        of_return_by = [sql for sql in sent if "return_by" in sql]
        assert len(of_return_by) == 1, name
        assert 'FROM "proposal"' in of_return_by[0], name
        assert "NULLS LAST" in of_return_by[0], name
    # The board and the shell's count read no return-by day, and the due
    # day only where the one statement of the bills carries it.
    for name in ("board", "waiting"):
        assert not any("return_by" in sql for sql in with_days[name]), name
