"""An architectural request on Work, beside the side link and in the Audit
log (criteria 13, 14, 17, 20 and 23 of
docs/specs/m2-3-architectural-requests.md). Every test is rolled back.
"""

import json
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import World
from architectural.models import ArchitecturalRequest
from architectural.tests.support import (
    CLOSING,
    DAY,
    DECIDE,
    FIRST_OUTCOMES,
    STAFF,
    SUBMIT,
    TEXT,
    Asker,
    day,
    decide,
    decided,
    record_day,
    sent,
    stored,
)
from conftest import ApiClient, run_command
from ledger.tests.books import new_books
from portal.tests.support import read_today
from tenancy.models import Unit
from work.tests.support import thing, thing_target

pytestmark = pytest.mark.django_db

KIND = "architectural_request"
WAITING = "/api/work/waiting"
BOARD = "/api/work/board"
QUEUE = "/api/work/queue"
TABLES = (
    "architectural_request",
    "architectural_decide_by",
    "architectural_decision",
    "architectural_reading",
)


def _kind(client: Any, **query: Any) -> dict[str, Any]:
    kinds = client.get(QUEUE, query).json()["kinds"]
    assert kinds[-1]["kind"] == KIND and len(kinds) == 13
    found: dict[str, Any] = kinds[-1]
    return found


def _ids(items: list[dict[str, Any]]) -> list[str]:
    return [item["target"]["architectural_request_id"] for item in items]


def _due(world: World, request_id: UUID, days: int) -> None:
    ran = record_day(world, request_id, day(days))
    assert ran.outcome == "executed", ran


def test_a_request_that_waits_is_an_item_until_it_is_decided(
    world: World, asker: Asker
) -> None:
    """protects="Work, the count and the log" and criteria 11 and 20: a
    request that waits is an item of its association, titled by its home,
    with the day that stands as its `due`, on the queue, on the board and
    in both counts of the shell; it goes when it is decided and comes back
    with its day when that is corrected to "Nothing was decided";
    fails_when=it is missing, stays after a decision, stands under another
    association, holds the first day recorded and not the last, loses its
    day by the correction, or an item holds the request's text or its kind;
    no_claim=the page's own words, and the mark "Overdue", are its test's.
    """
    first, second = world.company.association_ids
    client = world.client("admin")
    before = client.get(WAITING).json()
    assert before["architectural_requests"] == 0
    request_id = sent(world, asker)
    label = Unit.objects.values_list("label", flat=True).get(pk=asker.unit_id)

    kind = _kind(client, association_id=str(first))
    assert kind["count"] == 1
    (item,) = kind["items"]
    assert (item["title"], item["date"]) == (label, read_today().iso)
    assert item["association"]["id"] == str(first)
    assert item["due"] is None and item["thing"] is None
    held = {name: value for name, value in item["target"].items() if value is not None}
    assert held == {"page": KIND, "architectural_request_id": str(request_id)}
    assert TEXT not in json.dumps(item) and "fence" not in json.dumps(item)
    assert _kind(client, association_id=str(second))["count"] == 0

    # Of two days the later record stands, though its day is earlier.
    _due(world, request_id, 40)
    _due(world, request_id, 30)
    (item,) = _kind(client, association_id=str(first))["items"]
    assert item["due"] == day(30)
    board = client.get(BOARD, {"scope": "all"}).json()
    assert board["totals"][KIND] == 1
    waits = {**before, "architectural_requests": 1, "work": before["work"] + 1}
    assert client.get(WAITING).json() == waits

    denied = decided(world, request_id, "denied")
    assert _kind(client, association_id=str(first))["count"] == 0
    assert KIND not in client.get(BOARD, {"scope": "all"}).json()["totals"]
    assert client.get(WAITING).json() == before

    decided(world, request_id, "not_decided", denied)
    assert _kind(client, association_id=str(first))["items"] == [item]
    assert client.get(WAITING).json() == waits


def test_a_day_long_past_leaves_the_request_waiting(world: World, asker: Asker) -> None:
    """protects=criteria 13 and 15: a request past its day to decide by
    waits as before, with that day as its `due`, and nothing the server
    sends says that it is late;
    fails_when=it leaves Work or a count when its day has passed, or an
    item says more of its day than the day;
    no_claim=the mark is the page's, from its reader's own day.
    """
    request = stored(world, asker, sent_on="2024-01-10")
    _due(world, request.id, 0)
    client = world.client("manager")
    (today,) = _kind(client, scope="all")["items"]
    ran = record_day(world, request.id, "2024-02-10")
    assert ran.outcome == "executed", ran
    (past,) = _kind(client, scope="all")["items"]
    assert past == {**today, "due": "2024-02-10"}
    assert client.get(WAITING).json()["architectural_requests"] == 1


def test_work_gives_the_first_due_first_and_then_the_oldest(
    world: World, asker: Asker
) -> None:
    """protects=criterion 14: Work's items stand first due first, then
    those with no day, oldest first, in the order of the list under
    `status=waiting`, and no more than twenty of them beside an exact
    count;
    fails_when=the order or the count differs, two of one day stand
    otherwise than oldest first, or one with no day stands before one that
    has one;
    no_claim=how the list pages is its own test's.
    """
    requests = [stored(world, asker).id for _ in range(24)]
    # The newest is due first; two in the middle share a day.
    for place, days in ((23, 5), (11, 9), (7, 9), (2, 20)):
        _due(world, requests[place], days)
    ordered = [requests[place] for place in (23, 7, 11, 2)]
    ordered += [each for each in requests if each not in ordered]
    client = world.client("manager")
    kind = _kind(client, scope="all")
    assert kind["count"] == 24
    assert _ids(kind["items"]) == [str(each) for each in ordered[:20]]
    assert [item["due"] for item in kind["items"][:5]] == [
        day(5),
        day(9),
        day(9),
        day(20),
        None,
    ]
    listed = client.get(STAFF, {"status": "waiting", "limit": 50}).json()["items"]
    assert [item["id"] for item in listed] == [str(each) for each in ordered]


def test_the_list_work_and_the_count_give_one_number(
    world: World, asker: Asker
) -> None:
    """protects=criterion 17: the list under `status=waiting`, Work under
    all associations, the board and the count beside the side link give one
    number, whatever was recorded of a request;
    fails_when=one of the four counts a request with one of the five
    outcomes, or leaves out one nobody decided or one put back by a
    correction;
    no_claim=that a row and a statement read one status is
    `test_rules.py`'s.
    """
    waits = [stored(world, asker).id for _ in range(2)]
    for outcome in FIRST_OUTCOMES:
        decided(world, stored(world, asker).id, outcome)
    put_back = stored(world, asker).id
    decided(world, put_back, "not_decided", decided(world, put_back, "approved"))
    waits.append(put_back)

    client = world.client("read_only")
    listed = client.get(STAFF, {"status": "waiting", "limit": 50}).json()["items"]
    kind = _kind(client, scope="all")
    assert [item["id"] for item in listed] == [str(each) for each in waits]
    assert _ids(kind["items"]) == [str(each) for each in waits]
    totals = client.get(BOARD, {"scope": "all"}).json()["totals"]
    count = client.get(WAITING).json()["architectural_requests"]
    assert kind["count"] == totals[KIND] == count == len(waits) == 3


def test_the_log_names_the_home_and_the_day_and_no_text(
    world: World, asker: Asker
) -> None:
    """protects="Work, the count and the log" and criterion 20: the log
    names what each of the three commands touched by its home and the day
    it was sent, and links to it, and a call that stored no request names
    the home alone;
    fails_when=an entry's thing is missing or differs, holds the day to
    decide by for the day it was sent, or holds a word of the request, of
    the decision or of who sent it;
    no_claim=an entry's payload holds what was stored, and no page shows
    it.
    """
    request = stored(world, asker, sent_on="2025-03-10")
    _due(world, request.id, 30)
    decided(world, request.id, "closed")
    # A second record of it is refused, and still names the request.
    refused = decide(world, request.id, "denied")
    assert refused.error_code == "already_decided"
    made = sent(world, asker)
    failed = run_command(
        SUBMIT,
        {
            "portal_user_id": str(asker.login_id),
            "unit_id": str(asker.unit_id),
            "kind": "fence",
            "text": TEXT,
            "follows_id": str(made),
        },
        Actor.system(world.company.id),
    )
    assert failed.error_code == "cannot_be_followed"

    label = Unit.objects.values_list("label", flat=True).get(pk=asker.unit_id)

    def named(request_id: UUID, sent_on: str) -> dict[str, Any]:
        return thing(
            KIND,
            home=label,
            day=sent_on,
            target=thing_target(KIND, architectural_request_id=request_id),
        )

    earlier = named(request.id, "2025-03-10")
    client = world.client("admin")
    for command, expected in (
        (SUBMIT, [thing(KIND, home=label), named(made, read_today().iso)]),
        (DAY, [earlier]),
        (DECIDE, [earlier, earlier]),
    ):
        items = client.get("/api/audit", {"command_name": command}).json()["items"]
        things = [item["thing"] for item in items]
        assert things == expected, command
        for text in (TEXT, CLOSING, "fence"):
            assert text not in json.dumps(things), command


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


def test_the_statements_do_not_grow_with_the_requests(
    world: World, asker: Asker
) -> None:
    """protects=criterion 23 and work rule 6: for the requests the board
    sends one statement, the queue two under every scope and the shell's
    count two, whatever the requests, their days and the associations, and
    the day to decide by adds none;
    fails_when=one of them sends more statements with three hundred
    requests than with three, or with fifty associations than with two, or
    another number that names a table of the requests;
    no_claim=the numbers of the whole readings are compared inside this
    test and not pinned: they move with every kind.
    """
    client = world.client("admin")
    own = str(world.company.association_ids[0])

    def asked() -> dict[str, list[str]]:
        return {
            "board, all": _statements(client, BOARD, scope="all"),
            "board, mine": _statements(client, BOARD, scope="mine"),
            "queue, all": _statements(client, QUEUE, scope="all"),
            "queue, mine": _statements(client, QUEUE, scope="mine"),
            "queue, one": _statements(client, QUEUE, association_id=own),
            "waiting": _statements(client, WAITING),
        }

    for _ in range(3):
        _due(world, stored(world, asker).id, 10)
    with_three = asked()

    template = stored(world, asker)
    ArchitecturalRequest.objects.bulk_create(
        ArchitecturalRequest(
            company_id=template.company_id,
            portal_user_id=template.portal_user_id,
            unit_id=template.unit_id,
            association_id=template.association_id,
            kind="roof",
            text=TEXT,
            sent_on=template.sent_on,
        )
        for _ in range(296)
    )
    for request in ArchitecturalRequest.objects.filter(kind="roof")[:20]:
        _due(world, request.id, 20)
    for _ in range(48):
        new_books(world.admin)
    with_many = asked()
    assert _kind(client, scope="all")["count"] == 300

    for name, statements in with_many.items():
        assert len(statements) == len(with_three[name]), name
        naming = [sql for sql in statements if any(table in sql for table in TABLES)]
        assert len(naming) == (1 if name.startswith("board") else 2), name
