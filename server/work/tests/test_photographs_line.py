"""The photographs that need a person, as a kind of work, and where a
proposed finding and a proposed closing are decided
(docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages", the
bullet **On Work**; acceptance criterion 22; work rules 3, 4, 6, 7 and 9).

Work gained a ninth kind, `photograph_to_look_at`: the photographs of one
round that need a person are one line with their count, which carries the
day its round was walked and leads to the round under that filter. And a
proposal of `record_inspection_finding` or of `close_violation` leads to
the page `inspections`, whoever made it: its work target is its thing's,
the photograph in its round for the first and the violation for the
second. Here the kind is held to its rows and the proposals to their
targets.

Every row is made through the commands, a reading by the runner itself or
as the runner logs one, and the board and the queue are read over HTTP, as
a page reads them. A line's count is held to what
`GET /api/inspection-rounds/{id}/photographs?state=needs_person` lists.

Every test is rolled back. Every name is made up, every day is a fixed
day, and a picture is bytes `png()` of the inspections' test support
writes out.
"""

import datetime
from dataclasses import dataclass
from typing import Any, get_args
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent, Proposal
from actions.tests.world import ROLES, World, build_world, table_counts, table_rows
from agents.inspection import AGENT_NAME, propose_closings, read_photographs
from agents.tests.inspection_support import (
    ScriptedInspectionModel,
    answer,
    found,
    no_pause,
)
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed
from inspections.house_number import house_number
from inspections.status import PHOTOGRAPH_STATE_SQL, PHOTOGRAPH_WAITING_SQL
from inspections.tests.readings_support import (
    log_reading,
    look,
    propose_closing,
    propose_finding,
    read_with_findings,
    rejected,
    second_agent,
)
from inspections.tests.support import (
    LAWN,
    WITHDRAW,
    added,
    close_as_withdrawn,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from ledger.tests.books import new_association
from tenancy.context import set_company
from tenancy.models import Unit
from work import api as work_api
from work import items as work_items
from work.tests.support import (
    BOARD,
    QUEUE,
    board,
    counts_of,
    item,
    items_of,
    proposed_on,
    queue,
    square,
    target,
    thing,
    thing_target,
)

KIND = "photograph_to_look_at"
WAITING = "/api/work/waiting"
# The three days the rounds of these tests were walked on.
FEBRUARY, MARCH, APRIL = "2025-02-12", "2025-03-12", "2025-04-09"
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
# The twelve names of an item and the thirteen of a work target, written out
# here.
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
TARGET_NAMES = [
    "page",
    "association_id",
    "period",
    "bank_account_id",
    "status",
    "questionnaire_id",
    "email_id",
    "round_id",
    "photograph_id",
    "violation_id",
    "question_id",
    "submission_id",
    "architectural_request_id",
]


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


def _handed_over(world: World, round_id: UUID, unit_id: UUID) -> UUID:
    """A photograph of a home in a round that the agent's reading handed to
    a person, as the runner logs one: the photograph."""
    photograph_id = _photograph(world, round_id, unit_id)
    log_reading(world, photograph_id, "declined")
    return photograph_id


def _withdraw(world: World, photograph_id: UUID) -> None:
    """Withdraw a photograph, as the system actor, which no copy refuses."""
    executed(
        WITHDRAW,
        {"photograph_id": str(photograph_id), "why": "Of another home."},
        system(world),
    )


def _line(
    association: tuple[UUID, str], round_id: UUID, day: str, count: int
) -> dict[str, Any]:
    """A line of photographs as the queue writes one, every name written
    out here: its association, how many photographs of the round need a
    person, the day the round was walked as its date, no title, no day it
    is due by, no total and no thing, and the round under the filter of
    that state as its target."""
    return {
        "association": {"id": str(association[0]), "name": association[1]},
        "date": day,
        "title": None,
        "agent": None,
        "reason": None,
        "period": None,
        "reconciliation": None,
        "count": count,
        "target": {
            "page": "inspections",
            "association_id": str(association[0]),
            "period": None,
            "bank_account_id": None,
            "status": "needs_person",
            "questionnaire_id": None,
            "email_id": None,
            "round_id": str(round_id),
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


def _lines(client: ApiClient, **asked: Any) -> list[tuple[str, str, int]]:
    """The lines of photographs in the queue's order: each association's
    name, the round's day and the line's count."""
    body = queue(client, **(asked or {"scope": "all"}))
    return [
        (line["association"]["name"], line["date"], line["count"])
        for line in items_of(body, KIND)
    ]


def _listed(client: ApiClient, round_id: UUID, state: str = "needs_person") -> set[str]:
    """The photographs a round's list gives under a filter, two to a page,
    following each cursor to the end: their ids."""
    ids: set[str] = set()
    cursor = None
    for _ in range(200):
        asked: dict[str, Any] = {"state": state, "limit": 2}
        if cursor is not None:
            asked["cursor"] = cursor
        response = client.get(f"/api/inspection-rounds/{round_id}/photographs", asked)
        assert response.status_code == 200, response.content
        body = response.json()
        assert len(body["items"]) <= 2
        for entry in body["items"]:
            assert entry["state"] == state, entry
            ids.add(entry["id"])
        cursor = body["next_cursor"]
        if cursor is None:
            return ids
    raise AssertionError("the list has no end")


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


def _number(unit_id: UUID) -> str:
    """The number a home shows: the digits its street begins with."""
    number = house_number(Unit.objects.values_list("street", flat=True).get(pk=unit_id))
    assert number is not None
    return number


def _label(unit_id: UUID) -> str:
    label: str = Unit.objects.values_list("label", flat=True).get(pk=unit_id)
    return label


# --- The kind ---------------------------------------------------------------------


def test_the_ninth_kind_is_the_last_of_the_kinds_and_a_kind_of_lines() -> None:
    """protects=work rule 3 and the spec's bullet On Work: the photographs
    that need a person are the ninth kind of work, the last but for the
    owners' emails, the owners' questions, the invoices vendors sent, the
    architectural requests and the bills to check, which came after it, and a kind whose items
    are lines, and a work target can name a round, a photograph in its
    round or a violation and the status `needs_person`;
    fails_when=`KINDS` of server/work/items.py is another list than the
    fourteen written out here, `photograph_to_look_at` is not its ninth or is
    not the fourth of the five of `LINE_KINDS`, `WorkKind` is another list, a target
    holds another name than the thirteen written out here or lacks one of the
    three ids, or its `status` cannot say `needs_person`;
    no_claim=the names are read, and no request is made: what the kind
    counts is in the tests below, and that the screens word it is held by
    the screens' tests.
    """
    assert work_items.KINDS == NINE_KINDS
    assert work_items.KINDS[8] == KIND == work_items.PHOTOGRAPH_TO_LOOK_AT
    assert work_items.LINE_KINDS[3] == KIND
    assert len(work_items.LINE_KINDS) == 5
    assert get_args(work_api.WorkKind) == NINE_KINDS
    assert list(work_api.TargetOut.model_fields) == TARGET_NAMES
    for name in ("round_id", "photograph_id", "violation_id"):
        assert work_api.TargetOut.model_fields[name].annotation == UUID | None, name
    status = work_api.TargetOut.model_fields["status"].annotation
    (values, none) = get_args(status)
    assert "needs_person" in get_args(values)
    assert none is type(None)
    # The page is the one the violations' line leads to.
    assert "inspections" in get_args(work_api.TargetPage)
    assert len(get_args(work_api.TargetPage)) == 16


@pytest.mark.django_db
def test_the_photographs_of_a_round_that_need_a_person_are_one_line(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=the spec's bullet On Work, acceptance criterion 22 and work
    rules 3, 4 and 7: a person sees on Work how many photographs of a
    round still need a person, as one line that carries the round's day
    and opens that round under "Needs a person", and the number is the
    number that list holds;
    fails_when=a photograph whose reading handed it to a person, or whose
    finding was taken back, is not counted while no person has looked; one
    the agent read clean, one it has not read, one with a proposal that
    waits, one a person marked as looked at or one that was withdrawn is
    counted; two rounds of one association are one line, or a line holds
    no day or another round's; the line's count is not the number of
    photographs the round's list gives under `needs_person`, as when two
    photographs of one home are counted once; the line
    holds a title, a day it is due by, a total or a thing, or an item
    another name than the twelve; the target is another than the page
    `inspections` with the association's id, the round's id and the status
    `needs_person`, or names a photograph or a violation; the kind's count
    or the board's total is the number of lines and not of photographs;
    the line does not follow a look or a withdrawal recorded later, a line
    stays when nothing of its round waits, or a photograph of another
    company is in a line or in a total;
    no_claim=the fixture's first association, with nine homes made here, a
    lawn rule line that cites the fixture's declaration, and two rounds;
    the readings are logged as the runner logs them, by the system actor;
    the other company has one photograph that needs a person.
    """
    a, b = world.company, two_companies.b
    association = (world.association_id, "Alder Association 1")
    record_rule(world, LAWN)
    homes = [world.fresh_unit() for _ in range(9)]
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)

    # February. Three photographs the agent handed to a person, two of them
    # of one home, since the count is of photographs and not of homes, and
    # one for a number that is not the home's; and one whose finding a
    # person recorded and took back: four need a person.
    declined = _handed_over(world, february, homes[0])
    second_of_it = _handed_over(world, february, homes[0])
    misnumbered = _photograph(world, february, homes[1])
    log_reading(world, misnumbered, "wrong_number", number_seen="77")
    taken_back = _photograph(world, february, homes[2])
    close_as_withdrawn(world, record_finding(world, taken_back)["violation_id"])
    # And five that do not: one read clean, one not read, one with a
    # proposed finding that waits, one handed over that a person has
    # looked at, and one handed over that was then withdrawn.
    clean = _photograph(world, february, homes[3])
    log_reading(world, clean, "read_nothing")
    unread = _photograph(world, february, homes[4])
    proposed = _photograph(world, february, homes[5])
    read_with_findings(world, proposed)
    looked_at = _handed_over(world, february, homes[6])
    look(world, looked_at)
    withdrawn = _handed_over(world, february, homes[7])
    _withdraw(world, withdrawn)
    # March. One photograph the agent handed to a person.
    later = _handed_over(world, march, homes[8])
    needing = {declined, second_of_it, misnumbered, taken_back}

    # The other company: a photograph that needs a person, in its first
    # association.
    theirs = build_world(b)
    record_rule(theirs, LAWN)
    their_round = start_round(theirs, FEBRUARY)
    their_photograph = _handed_over(theirs, their_round, b.unit_ids[0])
    set_company(a.id)

    client = world.client("read_only")
    body = queue(client, scope="all")
    set_company(a.id)

    # The two lines, written out whole: each round's own, with its day,
    # its count and its target, and nothing else.
    assert items_of(body, KIND) == [
        _line(association, february, FEBRUARY, 4),
        _line(association, march, MARCH, 1),
    ]
    for line in items_of(body, KIND):
        assert set(line) == ITEM_NAMES
        assert list(line["target"]) == TARGET_NAMES
    # The kind's count is the number of photographs and not of lines, and
    # the board's total and the association's square hold the same number.
    # The fixture's own proposal and email are of no association; the
    # proposed finding is the association's.
    assert counts_of(body) == {"proposal": 2, "invoice_email": 1, KIND: 5}
    on_board = board(client, scope="all")
    assert on_board["totals"] == {"proposal": 2, "invoice_email": 1, KIND: 5}
    of_association = square(on_board, association[0])
    assert (of_association["state"], of_association["waiting"]) == ("waiting", 6)
    assert of_association["kinds"] == {"proposal": 1, KIND: 5}

    # Each line's count is what its round's list gives under
    # `needs_person`, paged to its end; the five others stand under their
    # own states, and the withdrawn one in no list.
    assert _listed(client, february) == {str(one) for one in needing}
    assert _listed(client, march) == {str(later)}
    assert _listed(client, february, "nothing_found") == {str(clean), str(looked_at)}
    assert _listed(client, february, "not_read") == {str(unread)}
    assert _listed(client, february, "finding_proposed") == {str(proposed)}
    counts = client.get(f"/api/inspection-rounds/{february}/photographs").json()
    assert counts["counts"]["needs_person"] == 4
    assert counts["counts"]["all"] == 8

    # Nothing of the other company is in a line or in a total, and the
    # other company's own line holds its one.
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    assert items_of(queue(as_b, scope="all"), KIND) == [
        _line((b.association_ids[0], "Birch Association 1"), their_round, FEBRUARY, 1)
    ]
    assert board(as_b, scope="all")["totals"] == {
        "proposal": 1,
        "invoice_email": 1,
        KIND: 1,
    }
    assert _listed(as_b, their_round) == {str(their_photograph)}
    assert str(their_photograph) not in _listed(client, february)

    # The line is there while its rows say so. A person looks at one and
    # another is withdrawn: two of February wait.
    set_company(a.id)
    look(world, declined, "The gate was shut.")
    _withdraw(world, misnumbered)
    assert _lines(client) == [
        ("Alder Association 1", FEBRUARY, 2),
        ("Alder Association 1", MARCH, 1),
    ]
    assert board(client, scope="all")["totals"][KIND] == 3
    assert _listed(client, february) == {str(second_of_it), str(taken_back)}
    # A look at each of the last two of February: its line is gone, and
    # March's stays.
    set_company(a.id)
    look(world, taken_back)
    look(world, second_of_it)
    after = queue(client, scope="all")
    assert items_of(after, KIND) == [_line(association, march, MARCH, 1)]
    assert counts_of(after) == {"proposal": 2, "invoice_email": 1, KIND: 1}
    # And a look at March's: nothing waits, and there is no line, no count
    # and no total.
    set_company(a.id)
    look(world, later)
    after = queue(client, scope="all")
    assert items_of(after, KIND) == []
    assert counts_of(after) == {"proposal": 2, "invoice_email": 1}
    on_board = board(client, scope="all")
    assert on_board["totals"] == {"proposal": 2, "invoice_email": 1}
    assert square(on_board, association[0])["kinds"] == {"proposal": 1}
    # The other company's line is as it was.
    assert _lines(as_b) == [("Birch Association 1", FEBRUARY, 1)]


@pytest.mark.django_db
def test_the_lines_stand_by_association_and_then_by_day_and_all_are_sent(
    world: World,
) -> None:
    """protects=the spec's bullet On Work, acceptance criterion 22 and work
    rule 9: each round with a photograph that needs a person has its one
    line on Work, the lines stand by their associations' names and then by
    the day their round was walked, the earliest first, every one of them
    is sent, and the board's total for the kind, the queue's count and the
    shell's count of Work all hold the photographs the lines count;
    fails_when=a round with none that needs a person has a line, the lines
    stand in the order their associations or their rounds were made in,
    by the day before the name, or the latest day first, the lines are cut
    at twenty, the kind's count is not the sum of its lines, the board's
    total for the kind is not the queue's count, under `all`, under `mine`
    or for a member with no association, a square's figure for the kind is
    not the sum of its lines' counts, `mine` holds the line of an
    association that is another person's, the queue asked for one
    association holds another's line, or the shell's count of Work leaves
    the photographs out;
    no_claim=three associations made here, named so that the order of
    their names is not the order of their ids, the first with rounds made
    in the opposite of the order of their days; and one more with
    twenty-two rounds, each with one photograph that needs a person.
    """
    # Made in this order, so that the ids are in it and the names are not.
    maple = _community(world, "Maple Court", homes=3)
    birchwood = _community(world, "Birchwood Commons", homes=2)
    acacia = _community(world, "Acacia Terrace", homes=1)
    ids = [one.association_id for one in (maple, birchwood, acacia)]
    assert ids == sorted(ids)
    # Maple Court: April's round is made before February's, with two
    # photographs that need a person in April and one in February.
    maple_april = start_round(world, APRIL, maple.association_id)
    maple_february = start_round(world, FEBRUARY, maple.association_id)
    assert maple_april < maple_february
    for unit_id in maple.unit_ids[:2]:
        _handed_over(world, maple_april, unit_id)
    _handed_over(world, maple_february, maple.unit_ids[2])
    # Birchwood Commons: one in March, and a round of February with a
    # photograph the agent read clean.
    birchwood_march = start_round(world, MARCH, birchwood.association_id)
    _handed_over(world, birchwood_march, birchwood.unit_ids[0])
    birchwood_february = start_round(world, FEBRUARY, birchwood.association_id)
    log_reading(
        world,
        _photograph(world, birchwood_february, birchwood.unit_ids[1]),
        "read_nothing",
    )
    # Acacia Terrace: a round, and a photograph nobody has read.
    _photograph(
        world, start_round(world, MARCH, acacia.association_id), acacia.unit_ids[0]
    )
    # The manager is given Birchwood Commons, and the admin Maple Court.
    _assign(world, "manager", birchwood.association_id)
    _assign(world, "admin", maple.association_id)

    client = world.client("read_only")
    body = queue(client, scope="all")

    # By the association's name and then by the round's day, the earliest
    # first. The round with a clean reading and the one nobody read have
    # no line.
    everywhere = [
        ("Birchwood Commons", MARCH, 1),
        ("Maple Court", FEBRUARY, 1),
        ("Maple Court", APRIL, 2),
    ]
    assert items_of(body, KIND) == [
        _line((birchwood.association_id, birchwood.name), birchwood_march, MARCH, 1),
        _line((maple.association_id, maple.name), maple_february, FEBRUARY, 1),
        _line((maple.association_id, maple.name), maple_april, APRIL, 2),
    ]
    assert counts_of(body)[KIND] == 4
    assert sum(line["count"] for line in items_of(body, KIND)) == 4

    # The board's total for the kind is the queue's count, and each
    # square's figure the sum of its lines' counts.
    on_board = board(client, scope="all")
    assert on_board["totals"] == {"proposal": 1, "invoice_email": 1, KIND: 4}
    for community, waiting in ((maple, 3), (birchwood, 1), (acacia, 0)):
        of_association = square(on_board, community.association_id)
        assert of_association["kinds"].get(KIND, 0) == waiting, community.name

    # Under `mine`, and for a member with no association, for whom the
    # scope is `all`: the board's total is the queue's count.
    for role, scope, lines in (
        ("admin", "all", everywhere),
        ("admin", "mine", everywhere[1:]),
        ("manager", "mine", everywhere[:1]),
        ("accountant", "mine", []),
        ("read_only", None, everywhere),
    ):
        asked = {} if scope is None else {"scope": scope}
        mine = world.client(role)
        assert _lines(mine, **asked) == lines, (role, scope)
        total = sum(count for _, _, count in lines)
        assert counts_of(queue(mine, **asked)).get(KIND, 0) == total, (role, scope)
        assert board(mine, **asked)["totals"].get(KIND, 0) == total, (role, scope)

    # With one association asked for, its own lines and no other's.
    one = queue(client, association_id=str(maple.association_id))
    assert [(line["date"], line["count"]) for line in items_of(one, KIND)] == [
        (FEBRUARY, 1),
        (APRIL, 2),
    ]
    assert counts_of(one) == {KIND: 3}
    none = queue(client, association_id=str(acacia.association_id))
    assert items_of(none, KIND) == []
    assert counts_of(none) == {}

    # The shell's count of Work is a count of the board: the fixture's
    # proposal and email, and the four photographs.
    counted = client.get(WAITING)
    assert counted.status_code == 200, counted.content
    assert counted.json()["work"] == 6 == sum(on_board["totals"].values())
    # The manager's own: the proposal, the email and Birchwood Commons' one.
    assert world.client("manager").get(WAITING).json()["work"] == 3

    # Every line is sent: twenty-two rounds of one association, each with
    # one photograph that needs a person, are twenty-two lines, in the
    # order of their days, though the rounds were made latest first.
    many = _community(world, "Zinnia Row", homes=1)
    first_day = datetime.date(2025, 6, 1)
    days = [
        (first_day + datetime.timedelta(days=place)).isoformat() for place in range(22)
    ]
    for day in reversed(days):
        _handed_over(
            world, start_round(world, day, many.association_id), many.unit_ids[0]
        )
    assert work_items.QUEUE_LIMIT == 20
    body = queue(client, scope="all")
    assert _lines(client) == [*everywhere, *(("Zinnia Row", day, 1) for day in days)]
    assert len(items_of(body, KIND)) == 25
    assert counts_of(body)[KIND] == 26
    assert board(client, scope="all")["totals"][KIND] == 26


@pytest.mark.django_db
def test_the_line_follows_the_one_rule_of_a_photographs_state(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the spec's bullet On Work and work rule 2: the board and
    the queue count the line by `PHOTOGRAPH_WAITING_SQL`, the fragment of
    the one rule of a photograph's state, and by no condition of their
    own;
    fails_when=the lines and the board's total do not follow when the
    `PHOTOGRAPH_WAITING_SQL` the work items read is replaced by the
    condition of a photograph that was not read, as when the statement
    writes a condition of its own; or the fragment the work items read is
    another than the state's own for `needs_person`;
    no_claim=two associations, one with two photographs that need a person
    and one with a photograph nobody has read; the condition is replaced
    by another of the rule's own fragments, and what the real one selects
    is held by the test above and by the inspections' own test of the
    state.
    """
    assert (
        vars(work_items)["PHOTOGRAPH_WAITING_SQL"]
        == PHOTOGRAPH_WAITING_SQL
        == PHOTOGRAPH_STATE_SQL["needs_person"]
    )
    waits = _community(world, "Waits Court", homes=2)
    unread = _community(world, "Unread Court", homes=1)
    walked = start_round(world, FEBRUARY, waits.association_id)
    for unit_id in waits.unit_ids:
        _handed_over(world, walked, unit_id)
    _photograph(
        world, start_round(world, MARCH, unread.association_id), unread.unit_ids[0]
    )
    client = world.client("accountant")
    assert _lines(client) == [("Waits Court", FEBRUARY, 2)]
    assert board(client, scope="all")["totals"][KIND] == 2

    monkeypatch.setattr(
        work_items, "PHOTOGRAPH_WAITING_SQL", PHOTOGRAPH_STATE_SQL["not_read"]
    )
    assert _lines(client) == [("Unread Court", MARCH, 1)]
    assert board(client, scope="all")["totals"][KIND] == 1


# --- Where a proposal is decided ----------------------------------------------------


@pytest.mark.django_db
def test_a_proposed_finding_leads_to_its_photograph_and_a_closing_to_its_violation(
    world: World,
) -> None:
    """protects=the spec's bullet On Work, acceptance criterion 22 and work
    rules 3, 4 and 9: on Work a proposed finding opens its photograph in
    its round and a proposed closing its violation, by the item's own
    target, whoever proposed it;
    fails_when=a proposal of `record_inspection_finding` or of
    `close_violation` leads to the audit log or to another page than
    `inspections`, its target lacks the association, the round and the
    photograph, or the violation, or holds a status or an id of the other
    kind; the target is not its thing's; a proposal the runner made and
    one another agent made by a plain call lead to different places; a
    proposal on a withdrawn photograph, whose thing has no target, leads
    anywhere but to the page `inspections` with the association alone; a
    proposal of another command of the inspections, which no page of this
    piece decides, leads there too; or an item holds another agent, title
    or day than its proposal's;
    no_claim=one association with a lawn rule line and two rounds. The
    runner's proposals are made by `read_photographs`, with a scripted
    model that names a lawn, and by `propose_closings`; the other agent's
    by plain calls of the two commands. That the page opens the address is
    held by the screens' tests.
    """
    company = world.company
    court = _community(world, "Decided Court", homes=4)
    association = (court.association_id, court.name)
    first, second, third, fourth = court.unit_ids
    february = start_round(world, FEBRUARY, court.association_id)
    march = start_round(world, MARCH, court.association_id)

    # The runner reads a photograph of March and proposes a finding.
    seen = _photograph(world, march, first)
    model = ScriptedInspectionModel(
        answer(number_seen=_number(first), found=[found("lawn")])
    )
    (read,) = read_photographs(company.id, [seen], model, pause=no_pause)
    set_company(company.id)
    assert (read.state, read.disposition) == ("read", "read_findings")
    (runners_finding,) = read.proposal_ids
    # A violation of February whose home the runner then reads clean in
    # March: `propose_closings` proposes closing it.
    violation_id = record_finding(world, _photograph(world, february, second))[
        "violation_id"
    ]
    put_right = _photograph(world, march, second)
    clean = ScriptedInspectionModel(answer(number_seen=_number(second)))
    (read,) = read_photographs(company.id, [put_right], clean, pause=no_pause)
    set_company(company.id)
    assert (read.state, read.disposition) == ("read", "read_nothing")
    (closing,) = [
        one for one in propose_closings(company.id) if one.state == "proposed"
    ]
    set_company(company.id)
    assert (closing.violation_id, closing.photograph_id) == (
        UUID(violation_id),
        put_right,
    )
    assert closing.proposal_id is not None
    # Another agent, by plain calls: a finding on a photograph of March,
    # and a closing of a second violation by another.
    other = second_agent(world, "Borrowed Agent")
    plain_photograph = _photograph(world, march, third)
    plain_finding = propose_finding(world, plain_photograph, agent=other)
    other_violation = record_finding(world, _photograph(world, february, fourth))[
        "violation_id"
    ]
    plain_closing = propose_closing(
        world,
        other_violation,
        _photograph(world, march, fourth),
        from_readings=False,
        agent=other,
    )
    # And a finding the other agent proposes on a photograph that was
    # withdrawn before: its thing has no target.
    gone = _photograph(world, march, third)
    _withdraw(world, gone)
    on_gone = propose_finding(world, gone, agent=other)
    # A proposal of another command of the inspections is decided on no
    # page of this piece.
    a_round = world.propose(
        "start_inspection_round",
        {"association_id": str(court.association_id), "walked_on": APRIL},
    )

    def finding_item(proposal_id: UUID, agent: str, photograph_id: UUID) -> Any:
        assert Proposal.objects.get(pk=proposal_id).payload["photograph_id"] == str(
            photograph_id
        )
        home = {seen: first, plain_photograph: third}[photograph_id]
        in_its_round = {
            "association_id": court.association_id,
            "round_id": march,
            "photograph_id": photograph_id,
        }
        return item(
            association,
            proposed_on(proposal_id),
            title="record_inspection_finding",
            agent=agent,
            # The item's own target is its thing's: the photograph in its
            # round, and no status.
            target=target("inspections", **in_its_round),
            thing=thing(
                "violation",
                rule_kind="lawn",
                home=_label(home),
                day=MARCH,
                target=thing_target("inspections", **in_its_round),
            ),
        )

    def closing_item(proposal_id: UUID, agent: str, violation: str, home: UUID) -> Any:
        of_violation = {
            "association_id": court.association_id,
            "violation_id": UUID(violation),
        }
        return item(
            association,
            proposed_on(proposal_id),
            title="close_violation",
            agent=agent,
            target=target("inspections", **of_violation),
            thing=thing(
                "violation",
                rule_kind="lawn",
                home=_label(home),
                target=thing_target("inspections", **of_violation),
            ),
        )

    client = world.client("manager")
    body = queue(client, association_id=str(court.association_id))
    set_company(company.id)
    assert Agent.objects.get(name=AGENT_NAME).id != company.agent_id
    assert items_of(body, "proposal") == [
        finding_item(runners_finding, "Inspection agent", seen),
        closing_item(closing.proposal_id, "Inspection agent", violation_id, second),
        finding_item(plain_finding, "Borrowed Agent", plain_photograph),
        closing_item(plain_closing, "Borrowed Agent", other_violation, fourth),
        # The withdrawn photograph: the page, and the association alone.
        item(
            association,
            proposed_on(on_gone),
            title="record_inspection_finding",
            agent="Borrowed Agent",
            target=target("inspections", association_id=court.association_id),
            thing=thing("violation", rule_kind="lawn", home=_label(third), day=MARCH),
        ),
        # Another command of the inspections: the audit log, as before.
        item(
            association,
            proposed_on(a_round),
            title="start_inspection_round",
            agent="Alder Agent",
            target=target("audit"),
            thing=thing("inspection_round", day=APRIL),
        ),
    ]
    # Written out once, so that the helper is not taken at its word.
    shown = items_of(body, "proposal")
    assert shown[0]["target"] == {
        "page": "inspections",
        "association_id": str(court.association_id),
        "period": None,
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": None,
        "email_id": None,
        "round_id": str(march),
        "photograph_id": str(seen),
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
    }
    assert shown[1]["target"] == {
        "page": "inspections",
        "association_id": str(court.association_id),
        "period": None,
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": None,
        "email_id": None,
        "round_id": None,
        "photograph_id": None,
        "violation_id": violation_id,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
    }
    # Each of the two is its thing's own target, name by name.
    for entry in shown[:4]:
        for name in ("association_id", "round_id", "photograph_id", "violation_id"):
            assert entry["target"][name] == entry["thing"]["target"][name], name
    assert counts_of(body) == {"proposal": 6, "violation_to_notice": 2}

    # A proposal that was decided is no item: the runner's finding,
    # rejected, leaves the queue, and nothing else moves.
    rejected(world, runners_finding)
    after = queue(client, association_id=str(court.association_id))
    assert items_of(after, "proposal") == shown[1:]


# --- Statements, roles and writes ---------------------------------------------------


@pytest.mark.django_db
def test_the_line_adds_no_statement_that_grows_with_the_rounds(world: World) -> None:
    """protects=the spec's bullet On Work and work rule 6: the board and
    the queue ask the database the same number of times for the lines of
    photographs whatever the associations and the rounds;
    fails_when=with three associations that hold rule lines, rounds and
    photographs and none that needs a person, the board or the queue sends
    another number of statements than with one that needs a person in one
    round, but for the one statement more by which the queue reads the
    names of its items' associations, which it sends for the first item of
    an association of any kind; either sends a statement more with twelve
    photographs that need a person in six rounds of three associations
    than with one in one; the photographs are counted with more than one
    statement, or by one that does not count them by round with the
    fragment of the one rule; or the statement is not kept to the scope's
    associations under `mine`;
    no_claim=the counts are made inside this test, on its own rows, and
    compared with each other: how many statements each reading sends is in
    the build's notes and is not held here, since it moves with every
    statement another kind gains.
    """
    admin = world.client("admin")
    made = [
        _community(world, name, homes=3)
        for name in ("Counted Court", "Counted Row", "Counted Walk")
    ]
    rounds = {
        (community.name, day): start_round(world, day, community.association_id)
        for community in made
        for day in (FEBRUARY, MARCH)
    }
    # The admin's own are the fixture's two and the first of the three.
    _assign(world, "admin", made[0].association_id)
    # A photograph of every home in every round, and no reading yet.
    photographs = {
        of_round: [
            _photograph(world, round_id, unit_id)
            for unit_id in next(
                community.unit_ids
                for community in made
                if community.name == of_round[0]
            )
        ]
        for of_round, round_id in rounds.items()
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

    # One photograph that needs a person, in the admin's own association.
    log_reading(world, photographs[("Counted Court", FEBRUARY)][0], "declined")
    with_one = asked()
    assert _lines(admin) == [("Counted Court", FEBRUARY, 1)]
    set_company(world.company.id)

    # Twelve in six rounds of three associations: one more of Counted
    # Court's February, and two of each of the five other rounds.
    for of_homes in photographs.values():
        for photograph_id in of_homes[:2]:
            if photograph_id != photographs[("Counted Court", FEBRUARY)][0]:
                log_reading(world, photograph_id, "declined")
    with_many = asked()
    assert _lines(admin) == [
        (name, day, 2)
        for name in ("Counted Court", "Counted Row", "Counted Walk")
        for day in (FEBRUARY, MARCH)
    ]
    assert _lines(admin, scope="mine") == [
        ("Counted Court", FEBRUARY, 2),
        ("Counted Court", MARCH, 2),
    ]

    # The board: the same number with none, with one and with twelve in
    # six rounds. The queue: one statement more with its first item of an
    # association, the reading of those associations' names, and then the
    # same number for one line as for six.
    added_by_the_line = {
        "board, all": 0,
        "board, mine": 0,
        "queue, all": 1,
        "queue, mine": 1,
    }
    for name, statements in without.items():
        assert len(with_one[name]) == len(statements) + added_by_the_line[name], name
        assert len(with_many[name]) == len(with_one[name]), name
    for name, statements in with_many.items():
        # The photographs are counted with one statement, by round, with
        # the fragment of the one rule and with no withdrawn photograph.
        (counting,) = [
            sql for sql in statements if "FROM inspection_photograph p" in sql
        ]
        assert "SELECT r.association_id, r.id, r.walked_on, count(*)" in counting, name
        assert "GROUP BY r.association_id, r.id, r.walked_on" in counting, name
        assert PHOTOGRAPH_STATE_SQL["needs_person"] in counting, name
        assert "inspection_photograph_withdrawal" in counting, name
        # No other statement reads a reading, a look or a photograph.
        for sql in statements:
            if sql is counting:
                continue
            for table in (
                "photograph_reading",
                "photograph_look",
                "inspection_photograph",
            ):
                assert table not in sql, (name, table)
    # Under `mine` the statement is kept to the admin's own associations.
    (counting,) = [
        sql for sql in with_many["queue, mine"] if "FROM inspection_photograph p" in sql
    ]
    assert "r.association_id = ANY(" in counting
    (counting,) = [
        sql for sql in with_many["queue, all"] if "FROM inspection_photograph p" in sql
    ]
    assert "r.association_id = ANY(" not in counting


@pytest.mark.django_db
def test_every_role_reads_the_line_and_the_reading_writes_nothing(
    world: World, api_client: ApiClient
) -> None:
    """protects=the spec's section Reading and work rule 1: every staff
    role reads the line of photographs on the board and in the queue, and
    reading it writes no row and no audit entry and takes no lock;
    fails_when=the board or the queue answers anything but 401 with no
    session, one of the four roles is answered anything but 200 or does
    not read the line with its count and its day, a request runs a
    statement that changes a row other than the session's or takes a lock,
    or a fenced table or the audit log holds another row afterwards;
    no_claim=one association with two photographs of one round that need a
    person; an owner's session opens neither endpoint, which is held for
    every operation of the schema by `test_sessions_do_not_cross` of
    server/portal/tests/test_signin.py, and no test is added for it here.
    """
    court = _community(world, "Read Court", homes=2)
    walked = start_round(world, FEBRUARY, court.association_id)
    for unit_id in court.unit_ids:
        _handed_over(world, walked, unit_id)
    line = _line((court.association_id, court.name), walked, FEBRUARY, 2)

    for path in (BOARD, QUEUE):
        response = api_client.get(path, {"scope": "all"})
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        client = world.client(role)
        assert items_of(queue(client, scope="all"), KIND) == [line], role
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
    assert any("FROM inspection_photograph p" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
