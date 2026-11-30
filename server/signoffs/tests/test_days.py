"""The days a person gives (R1-8): a day before the packet was made or the
sheet was finalized is refused, that day itself and a day in the future
are not, and nothing of who checked and what was sent reads a clock.

The day a packet was made and the day a sheet was finalized are UTC days:
the UTC day of the time the row holds, which a test reads back from the
row or stores itself by raw SQL. No test reads a clock to choose a day.
"""

import ast
import datetime
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

import signoffs
from actions.actor import Actor, CommandContext
from actions.registry import CommandError, registered_commands
from actions.tests.world import World, audit_entry_of, table_counts
from audit.models import AuditEntry
from conftest import executed, run_command
from ledger.models import BankReconciliation
from ledger.tests.books import books_of
from packets.tests.support import insert_packet, one_bank_books
from signoffs.tests.support import (
    COMMANDS,
    GIVEN,
    LAST_DAY,
    RATIFIED,
    RESULT_KEYS,
    REVIEW,
    SENT,
    TABLES,
    finalized_on,
    given_payload,
    made_on,
    ratified_payload,
    review_payload,
    run_sql,
    sent_payload,
    signoff_rows,
)

# For each of the three commands that take a day: the payload's name for
# it, the code a day before the thing existed ends with, a payload the
# command accepts, and the UTC day the thing was made, read from its row.
DAYS: dict[
    str, tuple[str, str, Callable[..., dict[str, Any]], Callable[[UUID], datetime.date]]
] = {
    GIVEN: ("given_on", "given_before_made", given_payload, made_on),
    RATIFIED: ("ratified_on", "ratified_before_made", ratified_payload, made_on),
    SENT: ("sent_on", "sent_before_finalized", sent_payload, finalized_on),
}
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
# One answer a sheet may hold, for a sheet stored by raw SQL.
AN_ANSWER = json.dumps(
    [
        {
            "question": 1,
            "label": "not_found",
            "answer": "Nothing on file answers this question.",
            "value": None,
            "sources": [],
        }
    ]
)


def _state() -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: every row of the
    four tables, and the row counts of every table but the audit log."""
    counts = table_counts()
    del counts["audit_entry"]
    return (signoff_rows(), counts)


def _insert_sheet(world: World, created_at: str) -> UUID:
    """An answer sheet stored by raw SQL at a time the test names: for a
    questionnaire taken in here, as of the fixture's closed January, as
    the system actor finalized it."""
    company = world.company
    questionnaire_id = executed(
        "receive_lender_questionnaire",
        {
            "association_id": str(company.association_ids[1]),
            "unit_id": str(company.unit_ids[1]),
            "lender_name": "Larkmoor Home Loans",
            "received_date": "2025-02-20",
            "questions": ["How many units are in the project?"],
        },
        world.admin,
    )["questionnaire_id"]
    period_id = books_of(company.association_ids[1]).periods["2025-01"].id
    ((sheet_id,),) = run_sql(
        "INSERT INTO questionnaire_answer_sheet (company_id, questionnaire_id, "
        "as_of_period_id, answers, finalized_by_type, finalized_by_id, created_at) "
        "VALUES (%s, %s, %s, %s::jsonb, 'system', NULL, %s) RETURNING id",
        [company.id, questionnaire_id, period_id, AN_ANSWER, created_at],
    )
    assert isinstance(sheet_id, UUID)
    return sheet_id


# --- A day before, the day itself and a day in the future -----------------------


@pytest.mark.django_db
def test_a_day_before_the_thing_existed_is_refused_and_no_later_day_is(
    world: World,
) -> None:
    """protects=R1-8: a packet is not recorded as given or ratified on a
    day before it was made, and a sheet is not recorded as sent on a day
    before it was finalized; the day it was made, which is a UTC day, and
    any later day, the last a date can hold among them, are accepted, as
    the ledger's commands accept a day in the future;
    fails_when=the day before the UTC day of the row's time is carried
    out, or ends in another code than the command's own, or leaves
    anything but its audit entry; that UTC day itself is refused, as when
    the row's time is compared as a time and not as its day, or as the day
    of another zone; or 9999-12-31 is refused, as when a day in the future
    is held against a clock;
    no_claim=the fixture's packet and sheet, whose time is the database's
    own and is read back from the row; two packets and two sheets stored
    here by raw SQL, one a microsecond before the UTC day ends and one
    written with an offset whose own day is the day before the UTC day;
    the manager records.
    """
    company = world.company
    books = books_of(company.association_ids[1])
    # A microsecond before midnight of UTC, and half past eight in the
    # evening five hours behind UTC, which is half past one the next
    # morning in UTC.
    late, behind = "2025-03-10 23:59:59.999999+00", "2025-03-10 20:30:00-05"
    packets = {
        "the fixture's": company.board_packet_id,
        "late in the UTC day": insert_packet(books, "2025-01", 2, created_at=late),
        "the next UTC day": insert_packet(books, "2025-01", 3, created_at=behind),
    }
    sheets = {
        "the fixture's": company.answer_sheet_id,
        "late in the UTC day": _insert_sheet(world, late),
        "the next UTC day": _insert_sheet(world, behind),
    }
    made = {
        "late in the UTC day": datetime.date(2025, 3, 10),
        "the next UTC day": datetime.date(2025, 3, 11),
    }
    manager = world.actors["manager"]

    for command, (field, code, payload_of, made_day) in DAYS.items():
        things = sheets if command == SENT else packets
        for label, thing_id in things.items():
            day = made_day(thing_id)
            if label in made:
                # The UTC day of the time the test stored.
                assert day == made[label], (command, label)
            where = (command, label)

            # The day before: refused by the command's own code, with
            # nothing stored but the one audit entry.
            before = _state()
            audits = AuditEntry.objects.count()
            refused = run_command(
                command,
                payload_of(thing_id, **{field: day - datetime.timedelta(days=1)}),
                manager,
            )
            assert (refused.outcome, refused.error_code) == (
                "rejected_invalid",
                code,
            ), (where, refused)
            assert audit_entry_of(refused).error_code == code
            assert _state() == before, where
            assert AuditEntry.objects.count() == audits + 1

            # The day itself, and the last day a date can hold.
            for given in (day, LAST_DAY):
                outcome = run_command(
                    command, payload_of(thing_id, **{field: given}), manager
                )
                assert (outcome.outcome, outcome.error_code) == (
                    "executed",
                    None,
                ), (where, given, outcome)
                assert outcome.result is not None
                ((stored,),) = run_sql(
                    f"SELECT {field} FROM {TABLES[command]} WHERE id = %s",
                    [outcome.result[RESULT_KEYS[command]]],
                )
                assert stored == given, where
    assert LAST_DAY == datetime.date(9999, 12, 31)


# --- Nothing reads a clock --------------------------------------------------------


def _modules() -> dict[str, Path]:
    """Every module under server/signoffs/ but its tests, by its path
    inside the app."""
    folder = Path(signoffs.__file__).parent
    return {
        str(path.relative_to(folder)): path
        for path in sorted(folder.rglob("*.py"))
        if "tests" not in path.relative_to(folder).parts
    }


def test_no_module_of_the_app_names_a_clock() -> None:
    """protects=R1-8: no command, no reading, no seed and no rule of who
    checked and what was sent reads a clock, so a record's day is the
    day a person gave and a reading says the same on any day;
    fails_when=a module under server/signoffs/ but its tests names
    `date.today`, `datetime.now`, `timezone.now` or `utcnow`, imports
    `now` or `today`, imports Django's `timezone` or the module `time`,
    holds the text of a statement that reads the database's clock, or
    uses the database's `Now` for anything but the time a row is stored
    at;
    no_claim=the modules are read on their syntax trees and as text; a
    clock read through another app's module would not be seen. The time a
    row is stored at is the database's, by the column's own default,
    which the four models and the migration write as `db_default`.
    """
    modules = _modules()
    assert {
        "models.py",
        "reading.py",
        "standing.py",
        "commands/__init__.py",
        "commands/record_answer_sheet_sent.py",
        "commands/record_packet_given.py",
        "commands/record_packet_ratified.py",
        "commands/review_bank_reconciliation.py",
        "management/commands/seed_packet_signoffs.py",
        "management/commands/seed_reconciliation_review.py",
        "migrations/0001_initial.py",
    } <= set(modules)
    names_now: dict[str, int] = {}
    for name, path in modules.items():
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        defaults = 0
        uses = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr not in ("today", "now", "utcnow"), (name, node.attr)
                uses += node.attr == "Now"
            elif isinstance(node, ast.Name):
                assert node.id not in ("today", "now", "utcnow"), (name, node.id)
                uses += node.id == "Now"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] != "time", (name, alias.name)
                    assert alias.name != "django.utils.timezone", (name, alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert module.split(".")[0] != "time", (name, module)
                assert module != "django.utils.timezone", (name, module)
                for alias in node.names:
                    assert alias.name not in ("today", "now", "utcnow"), (
                        name,
                        alias.name,
                    )
                    assert (module, alias.name) != ("django.utils", "timezone"), name
            elif isinstance(node, ast.Call):
                for keyword in node.keywords:
                    value = keyword.value
                    if keyword.arg == "db_default" and isinstance(value, ast.Call):
                        called = value.func
                        by_name = isinstance(called, ast.Name) and called.id == "Now"
                        by_path = (
                            isinstance(called, ast.Attribute) and called.attr == "Now"
                        )
                        defaults += by_name or by_path
        # The database's `Now` is written only as the default of a column.
        assert uses == defaults, (name, uses, defaults)
        if uses:
            names_now[name] = uses
        # No text of a statement that reads the database's clock. `Now(`
        # with a capital is the column's default, held above.
        lowered = source.replace("Now(", "").lower()
        for word in CLOCK_WORDS:
            assert word not in lowered, (name, word)
    # The four tables' `created_at`, in the models and in the migration,
    # and nowhere else.
    assert names_now == {"models.py": 4, "migrations/0001_initial.py": 4}


def _handled(
    command: str, payload: dict[str, Any], actor: Actor
) -> tuple[Any, list[str]]:
    """Run a command's handler by itself, as the action layer runs it, and
    return its result with every statement it sent."""
    registered = registered_commands()[command]
    valid = registered.Payload.model_validate(payload)
    ctx = CommandContext(actor=actor, company_id=actor.company_id, request_id=uuid4())
    with CaptureQueriesContext(connection) as captured:
        result = registered.handle(valid, ctx)
    return result, [query["sql"] for query in captured.captured_queries]


@pytest.mark.django_db
def test_no_handler_asks_the_database_for_the_day(world: World) -> None:
    """protects=R1-8: no handler of the four reads a clock, not the
    database's either: a day is the one a person gave, compared with a
    stored day, and a day that is left out is no day;
    fails_when=a statement one of the four handlers sends holds
    `CURRENT_DATE`, `now(`, `clock_timestamp` or another of the
    database's clocks, for a call that is carried out or for one refused
    for its day; or a payload with its day left out is carried out, as
    when the database's day is taken in its place;
    no_claim=each handler is run by itself, outside the action layer,
    with a payload the command's own schema validated; the review is of a
    reconciliation the admin made on books built here, and the reviewer
    is the manager. The time a row is stored at is the column's default
    and is in no statement a handler sends.
    """
    company = world.company
    manager = world.actors["manager"]
    _, account = one_bank_books(world)
    reconciliation_id = BankReconciliation.objects.values_list("id", flat=True).get(
        statement__bank_account_id=account
    )
    packet_id, sheet_id = company.board_packet_id, company.answer_sheet_id
    payloads = {
        REVIEW: review_payload(reconciliation_id),
        GIVEN: given_payload(packet_id),
        RATIFIED: ratified_payload(packet_id),
        SENT: sent_payload(sheet_id),
    }
    assert set(payloads) == set(COMMANDS)
    before = signoff_rows()
    for command, payload in payloads.items():
        result, statements = _handled(command, payload, manager)
        # The handler was carried out: it read, and it stored its one row.
        assert set(result.model_dump()) == {RESULT_KEYS[command]}
        assert any(sql.lstrip().upper().startswith("INSERT") for sql in statements)
        assert len(statements) >= 2, (command, statements)
        for sql in statements:
            for word in CLOCK_WORDS:
                assert word not in sql.lower(), (command, word, sql)
    after = signoff_rows()
    assert [len(after[table]) - len(before[table]) for table in after] == [1, 1, 1, 1]

    # A call refused for its day reads the stored time and no clock.
    for command, (field, code, payload_of, made_day) in DAYS.items():
        thing_id = sheet_id if command == SENT else packet_id
        early = payload_of(
            thing_id, **{field: made_day(thing_id) - datetime.timedelta(days=1)}
        )
        registered = registered_commands()[command]
        ctx = CommandContext(
            actor=manager, company_id=manager.company_id, request_id=uuid4()
        )
        with (
            CaptureQueriesContext(connection) as captured,
            pytest.raises(CommandError) as raised,
        ):
            registered.handle(registered.Payload.model_validate(early), ctx)
        assert raised.value.code == code, command
        assert captured.captured_queries, command
        for query in captured.captured_queries:
            for word in CLOCK_WORDS:
                assert word not in query["sql"].lower(), (command, word)

    # A day that is left out is no day: the call is refused as not valid,
    # sends nothing that reads a clock, and stores nothing.
    stored = _state()
    for command, (field, _, payload_of, _) in DAYS.items():
        thing_id = sheet_id if command == SENT else packet_id
        payload = payload_of(thing_id)
        del payload[field]
        with CaptureQueriesContext(connection) as captured:
            outcome = run_command(command, payload, manager)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), (command, outcome)
        for query in captured.captured_queries:
            for word in ("current_date", "clock_timestamp"):
                assert word not in query["sql"].lower(), (command, word)
    assert _state() == stored
