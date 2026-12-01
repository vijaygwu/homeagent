"""`start_inspection_round` (docs/specs/m4-7-1-inspections.md, "Commands"):
one walk of an association on one day. An association has one round for a
day, and no clock is read: a day in the future is not refused.

Who may call the command is in test_only_a_person.py.
"""

import ast
import datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

import inspections
from actions.actor import CommandContext
from actions.registry import CommandError, registered_commands
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import TwoCompanies, run_command
from inspections.models import InspectionRound
from inspections.tests.support import (
    ADD,
    ROUND,
    RULE,
    WITHDRAW,
    inspection_rows,
    system,
)

APP = Path(inspections.__file__).parent
# The modules of this part: the four commands a walk begins with, the bytes
# beside a call and the reader of a file's header.
MODULES = (
    f"commands/{RULE}.py",
    f"commands/{ROUND}.py",
    f"commands/{ADD}.py",
    f"commands/{WITHDRAW}.py",
    "bytes_beside.py",
    "image_header.py",
)
# What a statement that reads the database's clock holds, in lower case.
CLOCK_WORDS = (
    "current_date",
    "now(",
    "clock_timestamp",
    "current_timestamp",
    "statement_timestamp",
    "transaction_timestamp",
    "localtimestamp",
    "current_time",
)


def _payload(world: World, walked_on: str, **changes: Any) -> dict[str, Any]:
    payload = {"association_id": str(world.association_id), "walked_on": walked_on}
    return {**payload, **changes}


def _refused(world: World, payload: dict[str, Any], code: str) -> None:
    """The admin's call of the command with `payload` is refused with
    `code`, and stores nothing but its audit entry."""
    rows, counts = inspection_rows(), table_counts()
    outcome = run_command(ROUND, payload, world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.result) == (
        "rejected_invalid",
        code,
        None,
    ), outcome
    assert (inspection_rows(), table_counts()) == (
        rows,
        {**counts, "audit_entry": counts["audit_entry"] + 1},
    )


@pytest.mark.django_db
def test_a_round_is_started_for_an_association_and_a_day(world: World) -> None:
    """protects=a walk of a community can be recorded: one round for the
    association and the day a person stated, under that person's name;
    fails_when=the admin's call is not carried out; its result holds
    anything but the round's id; it stores more or less than one row of
    `inspection_round` and none of the nine other tables; or the row does
    not hold the association, the day and the admin as the one who
    started it;
    no_claim=one association and one day.
    """
    rows, counts = inspection_rows(), table_counts()
    outcome = run_command(ROUND, _payload(world, "2025-02-12"), world.admin)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"round_id"}
    started = InspectionRound.objects.get(pk=outcome.result["round_id"])
    assert (
        started.company_id,
        started.association_id,
        started.walked_on,
        started.started_by_type,
        started.started_by_id,
    ) == (
        world.company.id,
        world.association_id,
        datetime.date(2025, 2, 12),
        "staff",
        world.admin.id,
    )
    after = inspection_rows()
    assert {table: len(found) for table, found in after.items()} == {
        table: len(found) + (1 if table == "inspection_round" else 0)
        for table, found in rows.items()
    }
    assert table_counts() == {
        **counts,
        "inspection_round": counts["inspection_round"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.association_id) == (
        ROUND,
        "executed",
        world.association_id,
    )


@pytest.mark.django_db
def test_an_association_has_one_round_for_a_day(world: World) -> None:
    """protects=a day's photographs of an association stand in one round:
    a second round for the same association and day is refused with
    `round_exists`;
    fails_when=a second call for the association and the day of a round
    that exists, by the same person, by another person or by the system
    actor, ends as anything but `rejected_invalid` with `round_exists`,
    or stores anything but its audit entry; or a round for the day
    before, for the day after, or for the same day of the company's
    second association is refused;
    no_claim=the calls come one after another; two at the same moment
    meet the table's unique key, which is another part's.
    """
    first = run_command(ROUND, _payload(world, "2025-02-12"), world.admin)
    assert first.outcome == "executed", first
    _refused(world, _payload(world, "2025-02-12"), "round_exists")
    rows = inspection_rows()
    for actor in (world.actors["manager"], system(world)):
        again = run_command(ROUND, _payload(world, "2025-02-12"), actor)
        assert (again.outcome, again.error_code) == (
            "rejected_invalid",
            "round_exists",
        ), again
    assert inspection_rows() == rows

    second_association = str(world.company.association_ids[1])
    for payload in (
        _payload(world, "2025-02-11"),
        _payload(world, "2025-02-13"),
        _payload(world, "2025-02-12", association_id=second_association),
    ):
        outcome = run_command(ROUND, payload, world.admin)
        assert outcome.outcome == "executed", (payload, outcome)
    assert InspectionRound.objects.count() == 4
    # A round the system actor started is in the way of a person's too.
    by_system = run_command(ROUND, _payload(world, "2025-03-12"), system(world))
    assert by_system.outcome == "executed", by_system
    _refused(world, _payload(world, "2025-03-12"), "round_exists")


@pytest.mark.django_db
@pytest.mark.parametrize("walked_on", ["2999-12-31", "9999-12-31", "1990-01-01"])
def test_a_day_in_the_future_is_not_refused(world: World, walked_on: str) -> None:
    """protects=inspection rule 10: the command reads no clock, so the
    day of a round is the one a person stated, and a load of the world
    reads the same on any day it is run;
    fails_when=a round for a day far in the future, for the last day a
    date can hold, or for a day long past is refused, or is stored under
    another day than the one stated;
    no_claim=that the handler asks the database for no day either is the
    next test's.
    """
    outcome = run_command(ROUND, _payload(world, walked_on), world.admin)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    started = InspectionRound.objects.get(pk=outcome.result["round_id"])
    assert started.walked_on.isoformat() == walked_on


@pytest.mark.django_db
def test_the_handler_asks_the_database_for_no_day(world: World) -> None:
    """protects=inspection rule 10: the handler reads no clock, not the
    database's either, for a round that is started and for one that is
    refused;
    fails_when=a statement the handler sends, for a day in the future
    that is taken or for a day that already has a round, holds
    `CURRENT_DATE`, `now(`, `clock_timestamp` or another of the
    database's clocks; or a payload with its day left out is carried out,
    as when a day of today is taken in its place;
    no_claim=the handler is run by itself, outside the action layer, with
    a payload the command's own schema validated. The time a row is
    stored at is the column's default and is in no statement a handler
    sends.
    """
    command = registered_commands()[ROUND]
    valid = command.Payload.model_validate(_payload(world, "2999-12-31"))

    def handled() -> tuple[str | None, list[str]]:
        """Run the handler by itself, as the action layer runs it: the
        code it refused with, or None, and every statement it sent."""
        ctx = CommandContext(
            actor=world.admin, company_id=world.company.id, request_id=uuid4()
        )
        code = None
        with CaptureQueriesContext(connection) as captured:
            try:
                with transaction.atomic():
                    command.handle(valid, ctx)
            except CommandError as refused:
                code = refused.code
        return code, [query["sql"] for query in captured.captured_queries]

    code, statements = handled()
    assert code is None
    assert any(sql.lstrip().upper().startswith("INSERT") for sql in statements)
    again, more = handled()
    assert again == "round_exists" and more
    assert InspectionRound.objects.filter(walked_on="2999-12-31").count() == 1
    for sql in (*statements, *more):
        for word in CLOCK_WORDS:
            assert word not in sql.lower(), (word, sql)

    # A day that is left out is no day.
    payload = _payload(world, "2025-02-12")
    del payload["walked_on"]
    _refused(world, payload, "validation_error")


def test_no_module_of_this_part_names_a_clock() -> None:
    """protects=inspection rule 10: no command of the four a walk begins
    with, and neither the bytes beside a call nor the reader of a header,
    reads a clock;
    fails_when=one of the six modules names `today`, `now` or `utcnow`,
    imports the module `time` or Django's `timezone`, or holds the text
    of a statement that reads the database's clock;
    no_claim=the modules are read on their syntax trees and as text; a
    clock read through another module would not be seen, and the other
    modules of the app are other parts'.
    """
    for name in MODULES:
        source = (APP / name).read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Attribute):
                assert node.attr not in ("today", "now", "utcnow"), (name, node.attr)
            elif isinstance(node, ast.Name):
                assert node.id not in ("today", "now", "utcnow", "Now"), (name, node.id)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] != "time", (name, alias.name)
                    assert alias.name != "django.utils.timezone", (name, alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert module.split(".")[0] != "time", (name, module)
                assert module != "django.utils.timezone", (name, module)
                for alias in node.names:
                    assert alias.name not in ("today", "now", "utcnow", "timezone"), (
                        name,
                        alias.name,
                    )
        lowered = source.lower()
        for word in CLOCK_WORDS:
            assert word not in lowered, (name, word)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "walked_on",
    ["2025-02-30", "12 February 2025", "2025-02-12T00:00:00", "", None, 20250212],
    ids=[
        "a day no month has",
        "a day in words",
        "a time",
        "an empty text",
        "nothing",
        "a number",
    ],
)
def test_a_day_that_is_no_day_starts_no_round(world: World, walked_on: Any) -> None:
    """protects=a round's day is a day: what is not a date written as
    YYYY-MM-DD starts no round;
    fails_when=a payload whose day is the thirtieth of February, a day in
    words, a time, an empty text, nothing or a number ends as anything
    but `rejected_invalid` with `validation_error`, or stores anything
    but its audit entry;
    no_claim=the refusal's text is not held.
    """
    payload = {**_payload(world, "2025-02-12"), "walked_on": walked_on}
    _refused(world, payload, "validation_error")


@pytest.mark.django_db
def test_a_round_is_started_for_no_association_of_another_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=no round reaches across companies: another company's
    association is as one that does not exist;
    fails_when=a round for another company's association ends as anything
    but `rejected_invalid` with `not_found`, or stores anything but its
    audit entry;
    no_claim=the fence itself is another part's.
    """
    theirs: UUID = two_companies.b.association_ids[0]
    _refused(
        world, _payload(world, "2025-02-12", association_id=str(theirs)), "not_found"
    )
