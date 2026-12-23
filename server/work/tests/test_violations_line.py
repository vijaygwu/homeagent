"""The violations that wait for a notice, as a kind of work
(docs/specs/m4-7-1-inspections.md, "Reading", the paragraph **Work**; the
second half of acceptance criterion 16; work rule 3).

Work gained an eighth kind, `violation_to_notice`: the violations of one
association that wait for a notice are one line with their count, as the
bills of one state are. Here the kind is held to its rows. Every row is
made through the commands, the board and the queue are read over HTTP, as
a page reads them, and a line's count is held to what
`GET /api/associations/{id}/violations?status=to_notice` lists.

Every test is rolled back. Every name is made up, every day is a fixed
day, and a picture is bytes `png()` of the inspections' test support
writes out.
"""

from dataclasses import dataclass
from typing import Any, get_args
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from pytest_django.fixtures import Settings

from actions.tests.world import ROLES, World, build_world, table_counts, table_rows
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed
from inspections.tests.support import (
    LAWN,
    VEHICLES,
    added,
    close_as_cured,
    close_as_withdrawn,
    make_notice,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from ledger.tests.books import new_association
from tenancy.context import set_company
from work import api as work_api
from work import items as work_items
from work.tests.support import BOARD, QUEUE, board, counts_of, items_of, queue, square

KIND = "violation_to_notice"
WAITING = "/api/work/waiting"
# The three days the rounds of these tests were walked on.
FEBRUARY, MARCH, APRIL = "2025-02-12", "2025-03-12", "2025-04-09"
# The two days of a notice made two days after the round of February, and
# of one made two days after the round of April, each with fourteen days
# to put it right.
SOON = ("2025-02-14", "2025-02-28")
LATER = ("2025-04-11", "2025-04-25")
# The fourteen kinds of work, written out here.
NINE_KINDS = (
    "proposal",
    "invoice_email",
    "bill_to_approve",
    "bill_to_pay",
    "bank_to_reconcile",
    "month_to_close",
    "packet_to_make",
    "violation_to_notice",
    "photograph_to_look_at",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "bill_to_check",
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


@pytest.fixture(autouse=True)
def uploads_on(settings: Settings) -> None:
    """Every test here runs on a copy that takes in a photograph, whatever
    the environment says, as the inspections' own tests do."""
    settings.PHOTOGRAPH_UPLOADS = True


@dataclass(frozen=True)
class Community:
    """An association a test made, with its homes."""

    association_id: UUID
    name: str
    unit_ids: tuple[UUID, ...]


def _community(world: World, name: str, homes: int) -> Community:
    """A new association of that name with that many homes, a declaration
    of one section, and a lawn rule line in force that cites it."""
    association_id = new_association(world.admin, name)
    document_id = UUID(
        executed(
            "record_document",
            {
                "association_id": str(association_id),
                "kind": "declaration",
                "title": f"Declaration of {name}",
                "effective_date": "2020-01-01",
                "sections": [
                    {
                        "number": "1",
                        "heading": "Upkeep",
                        "body": "The owner of a home keeps its lawn mown.",
                    }
                ],
            },
            world.admin,
        )["document_id"]
    )
    record_rule(world, LAWN, association_id=association_id, document_id=document_id)
    return Community(
        association_id,
        name,
        tuple(world.fresh_unit(association_id) for _ in range(homes)),
    )


def _photograph(world: World, round_id: UUID, unit_id: UUID) -> UUID:
    """A photograph of a home in a round, added by the system actor, which
    alone adds a file the company does not hold. Each is a file of its
    own."""
    return added(
        system(world), round_id, unit_id, png(tail=str(world.number()).encode())
    )


def _seen(world: World, round_id: UUID, unit_id: UUID, kind: str = LAWN) -> UUID:
    """A photograph of a home in a round and a finding of a kind on it:
    the violation the finding opened, or was added to."""
    found = record_finding(world, _photograph(world, round_id, unit_id), kind)
    return UUID(found["violation_id"])


def _listed(
    client: ApiClient, association_id: UUID, status: str = "to_notice"
) -> list[dict[str, Any]]:
    """Every violation an association's list gives under a status, two to
    a page, following each cursor to the end."""
    items: list[dict[str, Any]] = []
    cursor = None
    for _ in range(100):
        asked: dict[str, Any] = {"status": status, "limit": 2}
        if cursor is not None:
            asked["cursor"] = cursor
        response = client.get(f"/api/associations/{association_id}/violations", asked)
        assert response.status_code == 200, response.content
        body = response.json()
        assert set(body) == {"items", "next_cursor"}
        assert len(body["items"]) <= 2
        items += body["items"]
        cursor = body["next_cursor"]
        if cursor is None:
            return items
    raise AssertionError("the list has no end")


def _line(community: Community, count: int) -> dict[str, Any]:
    """A line of violations as the queue writes one: its association and
    how many violations wait there, no title, no date, no day it is due
    by, no total and no thing, and the association's violations that need
    a notice as its target."""
    return {
        "association": {"id": str(community.association_id), "name": community.name},
        "date": None,
        "title": None,
        "agent": None,
        "reason": None,
        "period": None,
        "reconciliation": None,
        "count": count,
        "target": {
            "page": "inspections",
            "association_id": str(community.association_id),
            "period": None,
            "bank_account_id": None,
            "status": "to_notice",
            "questionnaire_id": None,
            "email_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
        },
        "thing": None,
        "total_cents": None,
        "due": None,
    }


def _lines(client: ApiClient, **asked: Any) -> list[tuple[str, int]]:
    """The lines of violations in the queue's order: each association's
    name and the line's count."""
    body = queue(client, **(asked or {"scope": "all"}))
    return [
        (line["association"]["name"], line["count"]) for line in items_of(body, KIND)
    ]


def _queries(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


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


def test_the_new_kind_is_the_last_of_the_kinds_and_a_kind_of_lines() -> None:
    """protects=work rule 3 and the spec's paragraph Work: the violations
    that wait for a notice are the eighth kind of work, the last but for
    the photographs that need a person, the owners' emails, the owners'
    questions, the invoices vendors sent, the architectural requests and
    the bills to check, which came after it, and a kind whose items are lines, and a target
    can name the page `inspections` and the status `to_notice`;
    fails_when=`KINDS` of server/work/items.py is another list than the
    fourteen written out here, `violation_to_notice` is not its eighth or is
    not among `LINE_KINDS`, `LINE_KINDS` is another list than the five
    written out here, or `WorkKind`, `TargetPage` or the values of a
    target's `status` in server/work/api.py are others than those written
    out here;
    no_claim=the names are read, and no request is made: what the kind
    counts is in the tests below, and that the screens word it is held by
    the screens' tests.
    """
    assert work_items.KINDS == NINE_KINDS
    assert work_items.KINDS[7] == "violation_to_notice"
    assert work_items.LINE_KINDS == (
        "bill_to_approve",
        "bill_to_pay",
        "violation_to_notice",
        "photograph_to_look_at",
        "bill_to_check",
    )
    assert get_args(work_api.WorkKind) == NINE_KINDS
    assert get_args(work_api.TargetPage) == (
        "invoices",
        "audit",
        "bills",
        "bank",
        "trial-balance",
        "board-packets",
        "questionnaire",
        "board-reports",
        "close",
        "inspections",
        "owner_email",
        "owner_question",
        "vendor_submission",
        "architectural_request",
        "rule_sheet",
        "track_record",
    )
    # A target's status is one of the two of the bills, the one of the
    # violations, the one of a round's photographs, or none.
    status = work_api.TargetOut.model_fields["status"].annotation
    (values, none) = get_args(status)
    assert get_args(values) == ("open", "approved", "to_notice", "needs_person")
    assert none is type(None)


@pytest.mark.django_db
def test_the_violations_that_wait_for_a_notice_are_one_line_with_their_count(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=the spec's paragraph Work, acceptance criterion 16 and
    work rules 3, 4 and 7: a person sees on Work how many violations of an
    association still need a notice, as one line that opens that
    association's violations under "Needs a notice", and the number is the
    number that page lists;
    fails_when=a violation that is not closed and has no notice is not
    counted, one that has a notice is counted, also after it was seen
    again, one closed as put right or as withdrawn is counted, a home's
    two violations of two kinds count as one, a new violation of a home
    whose earlier one was put right is not counted, the line's count is
    not the number of violations the association's list gives under
    `to_notice`, the line holds a date, a title, a day it is due by, a
    total or a thing, an item holds another name than the twelve, the
    target is another than the page `inspections` with the association's
    id and the status `to_notice`, the kind's count or the board's total
    is not the line's count, the line does not follow a notice or a
    closing recorded later, a line stays when nothing waits, or a
    violation of another company is in the line or in a total;
    no_claim=the fixture's first association, with six homes made here,
    lawn and vehicles rule lines that cite the fixture's declaration, and
    three rounds; the other company has one violation that waits. Notices
    are made as the system actor, which is held to no draft.
    """
    a, b = world.company, two_companies.b
    association_id = world.association_id
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    waits, two_kinds, has_notice, put_right, taken_back, seen_again = (
        world.fresh_unit() for _ in range(6)
    )
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    april = start_round(world, APRIL)

    # February. Six homes are seen with a lawn not mown, and one of them
    # with a trailer too: seven violations, of which four are dealt with
    # below.
    first = _seen(world, february, waits)
    second = _seen(world, february, two_kinds)
    third = _seen(world, february, two_kinds, VEHICLES)
    with_notice = _seen(world, february, has_notice)
    cured = _seen(world, february, put_right)
    withdrawn = _seen(world, february, taken_back)
    cured_too = _seen(world, february, seen_again)
    # One has a notice, and is seen again in March: it has its notice
    # still. Two are put right by a photograph of March, and one is
    # withdrawn.
    make_notice(world, with_notice, *SOON)
    assert _seen(world, march, has_notice) == with_notice
    close_as_cured(world, cured, _photograph(world, march, put_right))
    close_as_cured(world, cured_too, _photograph(world, march, seen_again))
    close_as_withdrawn(world, withdrawn)
    # April. A home whose lawn was put right is seen with it not mown: a
    # new violation, which waits.
    fourth = _seen(world, april, seen_again)
    assert fourth != cured_too
    # Four wait: three homes' lawns and one home's trailer.
    waiting = {first, second, third, fourth}
    assert len(waiting) == 4

    # The other company: a violation that waits, in its first association.
    theirs = build_world(b)
    record_rule(theirs, LAWN)
    their_violation = _seen(theirs, start_round(theirs, FEBRUARY), b.unit_ids[0])
    set_company(a.id)

    client = world.client("read_only")
    body = queue(client, scope="all")
    set_company(a.id)

    # The whole item, written out: its association, its count and its
    # target, and nothing else.
    assert items_of(body, KIND) == [
        {
            "association": {"id": str(association_id), "name": "Alder Association 1"},
            "date": None,
            "title": None,
            "agent": None,
            "reason": None,
            "period": None,
            "reconciliation": None,
            "count": 4,
            "target": {
                "page": "inspections",
                "association_id": str(association_id),
                "period": None,
                "bank_account_id": None,
                "status": "to_notice",
                "questionnaire_id": None,
                "email_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": None,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
            },
            "thing": None,
            "total_cents": None,
            "due": None,
        }
    ]
    (line,) = items_of(body, KIND)
    assert set(line) == ITEM_NAMES
    # The kind's count is the number of violations, and the board's total
    # and the association's square hold the same number. The fixture's own
    # two items are of no association. The photograph whose finding was
    # taken back, when its violation was withdrawn, needs a person since
    # the agent reads the photographs: it is one item of the ninth kind.
    assert counts_of(body) == {
        "proposal": 1,
        "invoice_email": 1,
        KIND: 4,
        "photograph_to_look_at": 1,
    }
    on_board = board(client, scope="all")
    assert on_board["totals"] == {
        "proposal": 1,
        "invoice_email": 1,
        KIND: 4,
        "photograph_to_look_at": 1,
    }
    of_association = square(on_board, association_id)
    assert (of_association["state"], of_association["waiting"]) == ("waiting", 5)
    assert of_association["kinds"] == {KIND: 4, "photograph_to_look_at": 1}

    # The count is what the violations' list gives under `to_notice`: the
    # four, each with no notice and no closing. The one with a notice and
    # the three that are closed are listed under their own filters.
    listed = _listed(client, association_id)
    assert {item["id"] for item in listed} == {str(one) for one in waiting}
    assert len(listed) == line["count"] == 4
    for item in listed:
        assert (item["status"], item["notice"], item["closed"]) == (
            "to_notice",
            None,
            None,
        )
    assert [item["id"] for item in _listed(client, association_id, "noticed")] == [
        str(with_notice)
    ]
    assert {item["id"] for item in _listed(client, association_id, "closed")} == {
        str(cured),
        str(cured_too),
        str(withdrawn),
    }
    assert len(_listed(client, association_id, "all")) == 8

    # Nothing of the other company is in the line or in a total, and the
    # other company's own line holds its one.
    assert str(their_violation) not in {item["id"] for item in listed}
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    assert _lines(as_b) == [("Birch Association 1", 1)]
    assert board(as_b, scope="all")["totals"] == {
        "proposal": 1,
        "invoice_email": 1,
        KIND: 1,
    }
    assert [item["id"] for item in _listed(as_b, b.association_ids[0])] == [
        str(their_violation)
    ]

    # The line is there while its rows say so. A notice for one and a
    # withdrawal of another: two wait.
    set_company(a.id)
    make_notice(world, first, *LATER)
    close_as_withdrawn(world, second)
    assert _lines(client) == [("Alder Association 1", 2)]
    assert {item["id"] for item in _listed(client, association_id)} == {
        str(third),
        str(fourth),
    }
    assert board(client, scope="all")["totals"][KIND] == 2
    # A notice for each of the two: nothing waits, and there is no line,
    # no count and no total.
    set_company(a.id)
    make_notice(world, third, *LATER)
    make_notice(world, fourth, *LATER)
    after = queue(client, scope="all")
    assert items_of(after, KIND) == []
    # The two photographs whose findings were taken back, by the two
    # withdrawals, still need a person: that is the ninth kind's, and no
    # violation waits.
    assert counts_of(after) == {
        "proposal": 1,
        "invoice_email": 1,
        "photograph_to_look_at": 2,
    }
    on_board = board(client, scope="all")
    assert on_board["totals"] == {
        "proposal": 1,
        "invoice_email": 1,
        "photograph_to_look_at": 2,
    }
    assert square(on_board, association_id)["kinds"] == {"photograph_to_look_at": 2}
    assert _listed(client, association_id) == []
    # The other company's line is as it was.
    assert _lines(as_b) == [("Birch Association 1", 1)]


@pytest.mark.django_db
def test_the_lines_stand_by_name_and_the_board_and_the_queue_count_them(
    world: World,
) -> None:
    """protects=the spec's paragraph Work, acceptance criterion 16 and
    work rules 3 and 9: each association with a violation that waits has
    its one line on Work, the lines stand by their associations' names, as
    lines of bills with no day do, and the board's total for the kind, the
    queue's count and the shell's count of Work all hold the violations
    the lines count;
    fails_when=an association with none that waits has a line, one with
    one or with several has none or has two, a line's count is not the
    number of violations its association's list gives under `to_notice`,
    paged to its end, the lines stand in the order their associations
    were made in and not by name, the kind's count is not the sum of its
    lines, the board's total for the kind is not the queue's count, under
    `all`, under `mine` or for a member with no association, a square's
    figure for the kind is not its line's count, `mine` holds the line of
    an association that is another person's, the queue asked for one
    association holds another's line, or the shell's count of Work leaves
    the violations out;
    no_claim=four associations made here, named so that the order of
    their names is not the order of their ids: one with three violations
    that wait, one with one, one with two, and one whose only violation
    has a notice; every violation is of the lawn.
    """
    # Made in this order, so that the ids are in it and the names are not.
    maple = _community(world, "Maple Court", homes=1)
    birchwood = _community(world, "Birchwood Commons", homes=3)
    acacia = _community(world, "Acacia Terrace", homes=1)
    quince = _community(world, "Quince Row", homes=2)
    made = (maple, birchwood, acacia, quince)
    ids = [community.association_id for community in made]
    assert ids == sorted(ids)
    for community in made:
        walked = start_round(world, FEBRUARY, community.association_id)
        violations = [_seen(world, walked, unit_id) for unit_id in community.unit_ids]
        if community is acacia:
            # Its one violation has a notice: nothing of it waits.
            make_notice(world, violations[0], *SOON)
    # The manager is given Birchwood Commons, and the admin Quince Row.
    _assign(world, "manager", birchwood.association_id)
    _assign(world, "admin", quince.association_id)
    waiting = {maple.name: 1, birchwood.name: 3, acacia.name: 0, quince.name: 2}

    client = world.client("read_only")
    body = queue(client, scope="all")

    # By the association's name. Acacia Terrace, whose violation has a
    # notice, and the fixture's two associations have no line.
    assert items_of(body, KIND) == [
        _line(birchwood, 3),
        _line(maple, 1),
        _line(quince, 2),
    ]
    assert counts_of(body)[KIND] == 6
    # None, one and several: each line's count is the number of violations
    # the association's list gives under `to_notice`, paged to its end.
    said = dict(_lines(client))
    for community in made:
        listed = _listed(client, community.association_id)
        assert len(listed) == waiting[community.name], community.name
        assert said.get(community.name, 0) == len(listed), community.name
        assert {item["status"] for item in listed} <= {"to_notice"}, community.name
    assert acacia.name not in said
    assert [
        item["status"] for item in _listed(client, acacia.association_id, "all")
    ] == ["noticed"]

    # The board's total for the kind is the queue's count, and each
    # square's figure its line's count, in the order of the squares.
    on_board = board(client, scope="all")
    assert on_board["totals"] == {"proposal": 1, "invoice_email": 1, KIND: 6}
    assert on_board["totals"][KIND] == counts_of(body)[KIND]
    assert sum(line["count"] for line in items_of(body, KIND)) == counts_of(body)[KIND]
    for community in made:
        of_association = square(on_board, community.association_id)
        assert of_association["kinds"].get(KIND, 0) == waiting[community.name]
    assert [line["association"]["id"] for line in items_of(body, KIND)] == [
        item["association_id"] for item in on_board["items"] if KIND in item["kinds"]
    ]

    # Under `mine`, and for a member with no association, for whom the
    # scope is `all`: the board's total is the queue's count.
    for role, scope, lines in (
        ("admin", "all", [(birchwood.name, 3), (maple.name, 1), (quince.name, 2)]),
        ("admin", "mine", [(quince.name, 2)]),
        ("manager", "mine", [(birchwood.name, 3)]),
        ("accountant", "mine", []),
        ("read_only", None, [(birchwood.name, 3), (maple.name, 1), (quince.name, 2)]),
    ):
        asked = {} if scope is None else {"scope": scope}
        mine = world.client(role)
        of_queue = queue(mine, **asked)
        assert [
            (line["association"]["name"], line["count"])
            for line in items_of(of_queue, KIND)
        ] == lines, (role, scope)
        total = sum(count for _, count in lines)
        assert counts_of(of_queue).get(KIND, 0) == total, (role, scope)
        assert board(mine, **asked)["totals"].get(KIND, 0) == total, (role, scope)

    # With one association asked for, its own line and no other's.
    one = queue(client, association_id=str(birchwood.association_id))
    assert items_of(one, KIND) == [_line(birchwood, 3)]
    assert counts_of(one) == {KIND: 3}
    none = queue(client, association_id=str(acacia.association_id))
    assert items_of(none, KIND) == []
    assert counts_of(none) == {}

    # The shell's count of Work is a count of the board: the fixture's
    # proposal and email, and the six violations.
    counted = client.get(WAITING)
    assert counted.status_code == 200, counted.content
    assert counted.json()["work"] == 8 == sum(on_board["totals"].values())
    # The manager's own: the proposal, the email and Birchwood Commons'
    # three.
    assert world.client("manager").get(WAITING).json()["work"] == 5


@pytest.mark.django_db
def test_the_line_follows_the_one_rule_of_what_needs_a_notice(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the spec's paragraph Work and work rule 2: the board and
    the queue count the line by `VIOLATION_WAITING_SQL`, the one rule of
    what needs a notice, and by no condition of their own;
    fails_when=the lines and the board's total do not follow when the
    `VIOLATION_WAITING_SQL` the work items read is replaced by the
    condition of a violation that has a notice, as when the statement
    writes a condition of its own;
    no_claim=two associations, one with two violations that wait and one
    with a violation that has a notice; the condition is replaced by one
    written out here, and what the real one selects is held by the tests
    above and by the inspections' own test of the status.
    """
    waits = _community(world, "Waits Court", homes=2)
    told = _community(world, "Told Court", homes=1)
    walked = start_round(world, FEBRUARY, waits.association_id)
    for unit_id in waits.unit_ids:
        _seen(world, walked, unit_id)
    walked = start_round(world, FEBRUARY, told.association_id)
    make_notice(world, _seen(world, walked, told.unit_ids[0]), *SOON)
    client = world.client("accountant")
    assert _lines(client) == [("Waits Court", 2)]
    assert board(client, scope="all")["totals"][KIND] == 2

    # The condition of a violation that is not closed and has a notice.
    monkeypatch.setattr(
        work_items,
        "VIOLATION_WAITING_SQL",
        " AND closing.id IS NULL AND latest.id IS NOT NULL",
    )
    assert _lines(client) == [("Told Court", 1)]
    assert board(client, scope="all")["totals"][KIND] == 1


@pytest.mark.django_db
def test_the_line_adds_no_statement_that_grows_with_the_associations(
    world: World,
) -> None:
    """protects=the spec's paragraph Work and work rule 6: the board and
    the queue ask the database no more often for the line of violations
    than for a line of bills, and the same number of times for one
    association with violations that wait as for three;
    fails_when=with three associations that hold rule lines, rounds and
    photographs and no violation, the board or the queue sends another
    number of statements than with a violation that waits in one of them,
    but for the one statement more by which the queue reads the names of
    its items' associations, which it sends for the first item of an
    association of any kind; either sends a statement more with eight
    violations that wait in three associations than with one in one; the
    violations are counted with more than one statement, or by one that
    does not count them by association with the one rule's joins; or a
    statement of either reads a finding, a notice outside that one
    statement, or a photograph;
    no_claim=the counts are made inside this test, on its own rows, and
    compared with each other: how many statements each reading sends is
    in the build's notes and is not held here, since it moves with every
    statement another kind gains.
    """
    admin = world.client("admin")
    made = [
        _community(world, name, homes=3)
        for name in ("Counted Court", "Counted Row", "Counted Walk")
    ]
    rounds = {
        community.name: start_round(world, FEBRUARY, community.association_id)
        for community in made
    }
    # The admin's own are the fixture's two and the first of the three.
    _assign(world, "admin", made[0].association_id)
    # A photograph of every home, and no finding yet.
    photographs = {
        community.name: [
            _photograph(world, rounds[community.name], unit_id)
            for unit_id in community.unit_ids
        ]
        for community in made
    }

    def asked() -> dict[str, list[str]]:
        sent = {
            "board, all": _queries(admin, BOARD, scope="all"),
            "board, mine": _queries(admin, BOARD, scope="mine"),
            "queue, all": _queries(admin, QUEUE, scope="all"),
            "queue, mine": _queries(admin, QUEUE, scope="mine"),
        }
        set_company(world.company.id)
        return sent

    without = asked()
    assert _lines(admin) == []
    set_company(world.company.id)

    # One violation that waits, in the admin's own association.
    record_finding(world, photographs["Counted Court"][0])
    with_one = asked()
    assert _lines(admin) == [("Counted Court", 1)]
    set_company(world.company.id)

    # Eight in three associations: every home of the three but one.
    for name, of_homes in photographs.items():
        for photograph_id in of_homes:
            if photograph_id not in (
                photographs["Counted Court"][0],
                photographs["Counted Walk"][2],
            ):
                record_finding(world, photograph_id)
    with_three = asked()
    assert _lines(admin) == [
        ("Counted Court", 3),
        ("Counted Row", 3),
        ("Counted Walk", 2),
    ]
    assert _lines(admin, scope="mine") == [("Counted Court", 3)]

    # The board: the same number without a violation, with one and with
    # eight. The queue: one statement more with its first item of an
    # association, the reading of those associations' names, and then the
    # same number for one association as for three.
    added_by_the_line = {
        "board, all": 0,
        "board, mine": 0,
        "queue, all": 1,
        "queue, mine": 1,
    }
    for name, statements in without.items():
        assert len(with_one[name]) == len(statements) + added_by_the_line[name], name
        assert len(with_three[name]) == len(with_one[name]), name
    for name in ("queue, all", "queue, mine"):
        # The one more is the reading of the names of the items'
        # associations, which the queue sends once whatever the kinds: with
        # no item of an association it has no name to read.
        names = [
            sql
            for sql in with_one[name]
            if 'FROM "association"' in sql and '"association"."name"' in sql
        ]
        before = [
            sql
            for sql in without[name]
            if 'FROM "association"' in sql and '"association"."name"' in sql
        ]
        assert len(names) == len(before) + 1, name
    for name, statements in with_three.items():
        # The violations are counted with one statement, by association,
        # with the joins and the condition of the one rule.
        of_violations = [sql for sql in statements if "violation v" in sql]
        assert len(of_violations) == 1, name
        (counting,) = of_violations
        assert "SELECT v.association_id, count(*)" in counting, name
        assert "GROUP BY v.association_id" in counting, name
        assert "LEFT JOIN violation_closing closing" in counting, name
        assert "closing.id IS NULL AND latest.id IS NULL" in counting, name
        # The photographs that need a person, the kind that came after
        # this one, are counted with one statement of their own, by round.
        (of_photographs,) = [
            sql for sql in statements if "FROM inspection_photograph p" in sql
        ]
        assert "GROUP BY r.association_id, r.id, r.walked_on" in of_photographs, name
        # No other statement reads a table of the inspections.
        for sql in statements:
            if sql is counting or sql is of_photographs:
                continue
            for table in (
                "violation",
                "inspection_finding",
                "inspection_photograph",
                "inspection_round",
                "inspection_rule",
            ):
                assert table not in sql, (name, table)
        assert "inspection_finding" not in counting, name
        assert "inspection_photograph" not in counting, name
    # Under `mine` the statement is kept to the admin's own associations.
    (counting,) = [sql for sql in with_three["queue, mine"] if "violation v" in sql]
    assert "v.association_id = ANY(" in counting
    (counting,) = [sql for sql in with_three["queue, all"] if "violation v" in sql]
    assert "v.association_id = ANY(" not in counting


@pytest.mark.django_db
def test_every_role_reads_the_line_and_the_reading_writes_nothing(
    world: World, api_client: ApiClient
) -> None:
    """protects=the spec's section Reading and work rule 1: every staff
    role reads the line of violations on the board and in the queue, and
    reading it writes no row and no audit entry and takes no lock;
    fails_when=the board or the queue answers anything but 401 with no
    session, one of the four roles is answered anything but 200 or does
    not read the line with its count, a request runs a statement that
    changes a row other than the session's or takes a lock, or a fenced
    table or the audit log holds another row afterwards;
    no_claim=one association with two violations that wait; an owner's
    session opens neither endpoint, which is held for every operation of
    the schema by `test_sessions_do_not_cross` of
    server/portal/tests/test_signin.py, and no test is added for it here.
    """
    court = _community(world, "Read Court", homes=2)
    walked = start_round(world, FEBRUARY, court.association_id)
    for unit_id in court.unit_ids:
        _seen(world, walked, unit_id)

    for path in (BOARD, QUEUE):
        response = api_client.get(path, {"scope": "all"})
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        client = world.client(role)
        assert items_of(queue(client, scope="all"), KIND) == [_line(court, 2)], role
        on_board = board(client, scope="all")
        assert on_board["totals"][KIND] == 2, role
        assert square(on_board, court.association_id)["kinds"] == {KIND: 2}, role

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
        (QUEUE, {"association_id": str(court.association_id)}),
        (WAITING, {}),
    ):
        statements += _queries(client, path, **query)

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    assert any("violation v" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
