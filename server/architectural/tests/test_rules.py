"""The two rules of architectural requests, each for a row and for a
statement: a request's status and the day it is to be decided by (criteria
12, 15 and 17 of docs/specs/m2-3-architectural-requests.md). Every test is
rolled back.
"""

import io
import tokenize
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

import architectural
from actions.tests.world import World
from architectural import due
from architectural.models import (
    ArchitecturalDecideBy,
    ArchitecturalDecision,
    ArchitecturalRequest,
)
from architectural.status import (
    REQUEST_STATUSES,
    in_line,
    records_of,
    request_status,
    requests_not_finished,
    requests_with_status,
)
from architectural.tests.support import (
    FIRST_OUTCOMES,
    STAFF,
    Asker,
    day,
    decided,
    ended,
    record_day,
    stored,
)

pytestmark = pytest.mark.django_db


def _found(condition: Any) -> set[UUID]:
    return set(
        ArchitecturalRequest.objects.filter(condition).values_list("id", flat=True)
    )


def test_the_status_of_a_row_is_the_status_of_a_statement(
    world: World, asker: Asker
) -> None:
    """protects=criterion 17: one status for each request by either rule,
    for all six, for one corrected, one put back and one put back and
    decided again;
    fails_when=the two rules give one request two statuses, or a request
    has none or several by the statement's;
    no_claim=Work and the count ask the same condition, and their own
    tests hold it.
    """
    expected: dict[UUID, str] = {stored(world, asker).id: "waiting"}
    for outcome in FIRST_OUTCOMES:
        request_id = stored(world, asker).id
        decided(world, request_id, outcome)
        expected[request_id] = outcome
        for later in (*FIRST_OUTCOMES, "not_decided"):
            corrected = stored(world, asker).id
            standing = decided(world, corrected, outcome)
            standing = decided(world, corrected, later, standing)
            expected[corrected] = "waiting" if later == "not_decided" else later
        again = stored(world, asker).id
        standing = decided(world, again, outcome)
        standing = decided(world, again, "not_decided", standing)
        decided(world, again, outcome, standing)
        expected[again] = outcome
    records = records_of(expected)
    assert {key: request_status(found) for key, found in records.items()} == expected
    assert set(expected.values()) == set(REQUEST_STATUSES)
    for status in REQUEST_STATUSES:
        assert _found(requests_with_status(status)) == {
            key for key, value in expected.items() if value == status
        }, status
    waiting = _found(requests_not_finished())
    assert waiting == _found(requests_with_status("waiting"))
    body = world.client("read_only").get(STAFF, {"status": "waiting"}).json()
    assert {UUID(item["id"]) for item in body["items"]} == waiting
    for unknown in ("not_decided", "overdue"):
        with pytest.raises(ValueError, match="no status"):
            requests_with_status(unknown)


def test_the_records_stand_in_line_in_whatever_order_they_are_read(
    world: World, asker: Asker
) -> None:
    """protects="The status: one rule": the one that stands is the one no
    other takes the place of, and not the first or last that was read;
    fails_when=the order of the rows changes the line;
    no_claim=the database holds that the records are one line.
    """
    request_id = stored(world, asker).id
    ids: list[UUID] = []
    for outcome in FIRST_OUTCOMES:
        ids.append(decided(world, request_id, outcome, ids[-1] if ids else None))
    rows = {row.id: row for row in ArchitecturalDecision.objects.all()}
    for order in (ids, ids[::-1], ids[2:] + ids[:2]):
        line = in_line(rows[row_id] for row_id in order).line
        assert [row.id for row in line] == ids[::-1]
    assert in_line([]).standing is None


def test_the_day_recorded_last_stands_by_either_rule(
    world: World, asker: Asker
) -> None:
    """protects=criterion 12 and rule 6: of several days the row recorded
    last stands, also where its day is earlier;
    fails_when=the greatest day or the first row stands, a request with no
    day has one, or the rule for a row and for a statement differ;
    no_claim=no reading says that a day has passed.
    """
    expected: dict[UUID, str | None] = {stored(world, asker).id: None}
    for days in ([30], [30, 60], [60, 30], [40, 20, 30]):
        request_id = stored(world, asker).id
        for ahead in days:
            assert ended(record_day(world, request_id, day(ahead))) == (
                "executed",
                None,
            )
        expected[request_id] = day(days[-1])
    by_statement: dict[UUID, date | None] = dict(
        ArchitecturalRequest.objects.annotate(decide_by=due.standing_day()).values_list(
            "id", "decide_by"
        )
    )
    for request_id, on in expected.items():
        rows = list(ArchitecturalDecideBy.objects.filter(request_id=request_id))
        for order in (rows, rows[::-1]):
            row = due.standing_row(order)
            assert (None if row is None else str(row.day)) == on
        assert due.row_of(request_id) == due.standing_row(rows)
        found = by_statement[request_id]
        assert (None if found is None else str(found)) == on
    client = world.client("manager")
    for request_id, on in expected.items():
        body = client.get(f"{STAFF}/{request_id}").json()
        shown = body["decide_by_record"]
        assert body["decide_by"] == on
        assert (None if shown is None else shown["day"]) == on


def test_the_status_and_the_decision_read_no_day_to_decide_by() -> None:
    """protects=criterion 15 and rule 1: nothing that says what a request's
    status is, or that records a decision, can read the day to decide by;
    fails_when=the code of either file names the table, its module or the
    field, or `status.py` names a clock or a day at all;
    no_claim=the code's names are read, not its comments and texts.
    """
    app = Path(architectural.__file__).parent

    def names(file: str) -> set[str]:
        source = io.StringIO((app / file).read_text())
        return {
            token.string
            for token in tokenize.generate_tokens(source.readline)
            if token.type == tokenize.NAME
        }

    status = names("status.py")
    decision = names("commands/decide_architectural_request.py")
    assert "requests_not_finished" in status and "decided_by" in decision
    for found in (status, decision):
        assert not found & {"due", "decide_by", "ArchitecturalDecideBy", "standing_day"}
    assert not status & {"datetime", "date", "today", "now", "day", "database_date"}
