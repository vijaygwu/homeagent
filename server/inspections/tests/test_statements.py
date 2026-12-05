"""What the nine readings ask the database (criterion 17 of
docs/specs/m4-7-1-inspections.md, and inspection rule 10): no reading
writes a row, takes a lock or reads a clock; the image endpoint is the
one reading that reads `inspection_photograph_image`; and the list of a
round's photographs and the list of violations ask the database the same
number of times for a page of two as for a page of fifty.

The statements are counted with `CaptureQueriesContext`, around one GET
of the test client. Every signed-in request sends five statements of its
own before and after the reading's: the savepoint the request runs in and
its release, the session's row, the company's setting and the signed-in
person's row. They are checked to be those five and then left out, the
same way for every reading, so a number here is the reading's own.

The ground is one association of fifty-two homes, each with a photograph
of one round and a violation, so that a page of fifty is full and is not
the last. Every test is rolled back.
"""

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

import inspections
from actions.tests.world import World, table_rows
from conftest import ApiClient
from inspections.tests.reading import CHANGING, CLOCKS, LOCKING, home, read, statements
from inspections.tests.support import (
    INSPECTION_TABLES,
    LAWN,
    TRASH,
    VEHICLES,
    added,
    close_as_cured,
    close_as_withdrawn,
    make_notice,
    png,
    record_finding,
    record_rule,
    sha256,
    start_round,
    system,
)
from tenancy.context import set_company

FEBRUARY, MARCH = "2025-02-10", "2025-03-10"
FILE = png(tail=b"A made-up file.")
HOMES = 52

# The tables a reading of this piece may name, beside the piece's ten.
OTHER_TABLES = (
    "unit",
    "association",
    "company",
    "document",
    "document_section",
    "staff_user",
    "agent",
    "audit_entry",
    "proposal",
    "command_result",
)

# How many statements of its own each reading sends for the ground of this
# file, with three rule lines in force, one of whose sections an amendment
# has replaced. They are what the readings send today, written out so
# that a change in one is seen; the two lists' are the ones the spec holds.
SENT = {
    "what the page opens on": 21,
    # Two more since the agent reads the photographs
    # (docs/specs/m4-7-2-photograph-reading.md): the rule lines in force,
    # and the rows the round's readings were held against. No photograph
    # of this ground was read, so no line's words are asked for; what a
    # round that was read sends is `test_agent_readings.py`'s.
    "a round's photographs": 6,
    # Four more: the reading, the look, the proposals of a finding the
    # photograph has had, and whether it is in use, which the command's
    # own function now answers with a statement where the page worked it
    # out from the findings it held.
    "one photograph": 28,
    "the image": 3,
    "the image, its tag named": 2,
    "the homes": 2,
    "the documents": 4,
    "the violations": 2,
    # Two more: the proposals to close it that wait, and the proposed
    # findings of its kind that wait on its later photographs. And one
    # more since a violation is followed
    # (docs/specs/s3-a-violation-followed.md): the proposals of its next
    # notice that wait.
    "one violation": 16,
    "the draft of a notice": 12,
}

# What a statement holds that changes a row from inside it, as a `WITH`
# that inserts does, once its values are taken out.
WRITES_WITHIN = re.compile(
    r"\b(insert\s+into|update|delete\s+from|truncate|merge\s+into)\b", re.IGNORECASE
)

# The modules a reading runs: the endpoints, and the one rule of each
# thing they ask.
READING_MODULES = ("api.py", "standing.py", "status.py", "rules.py", "letter.py")
# What a module would name to read a clock, as an attribute of a module or
# of a class, and what it would import to do so.
CLOCK_ATTRIBUTES = frozenset({"today", "now", "utcnow", "localtime", "localdate"})
CLOCK_MODULES = frozenset({"time", "django.utils.timezone"})
CLOCK_NAMES = frozenset({"Now", "timezone", "now", "today", "utcnow", "TransactionNow"})


@dataclass(frozen=True)
class Ground:
    association_id: UUID
    round_id: UUID
    # The fixture's home's photograph of February, which holds a finding,
    # and the violation that finding opened, which has a notice and a
    # later photograph.
    photograph_id: UUID
    violation_id: UUID


def _ground(world: World) -> Ground:
    """Fifty-two homes of the fixture's first association, each with a
    photograph of February and a violation for the lawn: five have a
    notice, three were withdrawn and one was put right. The company is
    left set."""
    homes = [world.company.unit_ids[0]]
    for number in range(102, 101 + HOMES):
        homes.append(home(world, str(number), f"{number} Alder Way"))
    record_rule(world, LAWN)
    record_rule(world, TRASH)
    record_rule(world, VEHICLES, section_number="2")
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    photographs = [added(system(world), february, unit_id, FILE) for unit_id in homes]
    violations = [
        UUID(record_finding(world, photograph)["violation_id"])
        for photograph in photographs
    ]
    assert len(set(violations)) == HOMES
    # March: a later photograph of the first home and of the third.
    added(system(world), march, homes[0], FILE)
    later = added(system(world), march, homes[2], FILE)
    for violation_id in violations[:5]:
        make_notice(world, violation_id, "2025-02-12", "2025-02-26")
    for violation_id in violations[5:8]:
        close_as_withdrawn(world, violation_id)
    close_as_cured(world, violations[2], later)
    set_company(world.company.id)
    return Ground(
        association_id=world.association_id,
        round_id=february,
        photograph_id=photographs[0],
        violation_id=violations[0],
    )


def _own(sent: list[str]) -> list[str]:
    """A reading's statements without the five every signed-in request
    sends: the savepoint and its release, the session's row, the
    company's setting and the signed-in person's row."""
    assert len(sent) >= 5, sent
    assert sent[0].startswith("SAVEPOINT "), sent[0]
    assert '"django_session"' in sent[1], sent[1]
    assert sent[2].startswith("SELECT set_config('app.company_id'"), sent[2]
    assert '"staff_user"' in sent[3] and '"password"' in sent[3], sent[3]
    assert sent[-1].startswith("RELEASE SAVEPOINT "), sent[-1]
    return sent[4:-1]


def _tables(sql: str) -> tuple[str, ...]:
    """The tables a statement names, of those a reading may name, in the
    order of their names."""
    return tuple(
        sorted(
            table
            for table in (*INSPECTION_TABLES, *OTHER_TABLES)
            if re.search(rf"\b{table}\b", sql)
        )
    )


def _shape(sql: str) -> str:
    """A statement without its values: every quoted text and every
    number is a mark, and a list of marks is one mark."""
    shape = re.sub(r"'(?:[^']|'')*'(?:::\w+(?:\[\])?)?", "?", sql)
    shape = re.sub(r"\b\d+\b", "?", shape)
    shape = re.sub(r"\?(?:\s*,\s*\?)+", "?", shape)
    return " ".join(shape.split())


def _readings(ground: Ground) -> dict[str, tuple[str, dict[str, Any], dict[str, str]]]:
    """Each of the nine readings, by a name: its address, what it is
    asked and the headers of the request. The image is asked twice, once
    with its tag named."""
    photograph = f"/api/inspection-photographs/{ground.photograph_id}"
    violation = f"/api/violations/{ground.violation_id}"
    association = f"/api/associations/{ground.association_id}"
    return {
        "what the page opens on": (f"{association}/inspections", {}, {}),
        "a round's photographs": (
            f"/api/inspection-rounds/{ground.round_id}/photographs",
            {},
            {},
        ),
        "one photograph": (photograph, {}, {}),
        "the image": (f"{photograph}/image", {}, {}),
        "the image, its tag named": (
            f"{photograph}/image",
            {},
            {"If-None-Match": f'"{sha256(FILE)}"'},
        ),
        "the homes": (f"{association}/inspection-homes", {}, {}),
        "the documents": (f"{association}/inspection-documents", {}, {}),
        "the violations": (f"{association}/violations", {"status": "all"}, {}),
        "one violation": (violation, {}, {}),
        "the draft of a notice": (
            f"{violation}/notice-draft",
            {"notice_date": "2025-03-01", "cure_by": "2025-03-15"},
            {},
        ),
    }


@pytest.mark.django_db
def test_no_reading_writes_a_row_takes_a_lock_or_reads_a_clock(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 17, inspection rule 10 and inspection rule 4:
    opening a page changes nothing and reads the same on any day, and a
    photograph's bytes are read for a page in one place alone;
    fails_when=after one of the nine readings a row of a fenced table of
    the company is not as it was before it, an audit entry among them; a
    statement a reading sends begins with a word that changes a row,
    holds such a word further in, as a `WITH` that inserts does, takes a
    lock on a row, or names the database's clock; a reading other
    than the image reads `inspection_photograph_image`, or the image
    reads it more than once, or reads it at all for a request that names
    the tag; a signed-in request's own five statements are not the five
    this file leaves out; or a reading sends another number of
    statements than is written here for it;
    no_claim=one request of each reading, by a read-only member, on a
    ground of fifty-two homes: the numbers are of that ground and are no
    rule but for the two lists, which the next test holds. A reading that
    answers 404 or 409 is not counted here; that a refused draft writes
    nothing is `test_draft.py`'s. A clock read in Python is the third
    test's.
    """
    ground = _ground(world)
    client = clients["read_only"]

    counted: dict[str, int] = {}
    for name, (url, query, headers) in _readings(ground).items():
        set_company(world.company.id)
        before = table_rows()

        # A request that names the tag is answered 304, with no body.
        sent = statements(client, url, query, headers, 304 if headers else 200)

        set_company(world.company.id)
        after = table_rows()
        assert after.keys() == before.keys()
        for table in before:
            assert after[table] == before[table], (name, table)
        for sql in sent:
            words = sql.lstrip().upper()
            assert not words.startswith(CHANGING), (name, sql)
            # Nor does one change a row from inside a statement that
            # begins as a reading does.
            assert WRITES_WITHIN.search(_shape(sql)) is None, (name, sql)
            assert not any(lock in words for lock in LOCKING), (name, sql)
            assert not any(clock in sql.lower() for clock in CLOCKS), (name, sql)
        own = _own(sent)
        of_the_bytes = [sql for sql in own if "inspection_photograph_image" in sql]
        assert len(of_the_bytes) == (1 if name == "the image" else 0), name
        counted[name] = len(own)
    assert counted == SENT
    assert len(table_rows()["inspection_photograph_image"]) == HOMES + 2


@pytest.mark.django_db
def test_the_two_lists_ask_as_often_for_a_page_of_two_as_for_a_page_of_fifty(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 17 and work rule 6: a list of a round's
    photographs or of violations costs the database the same whatever the
    size of a page, and neither reads a byte of a photograph;
    fails_when=for the list of a round's photographs, with no state and
    with either one, or for the list of violations, under each of its
    five values of `status`, a page of fifty sends another number of
    statements than a page of two, or a statement of another text once
    its values are taken out; the photographs' list sends other than six
    statements, which read the round, the page with its homes, the page's
    findings with their violations' closings, the counts, the rule lines
    in force and the rows the round's readings were held against, or the
    violations' list other than two, which read that the association is
    there and the page; a page asks for more than one row past its size;
    one of them names `inspection_photograph_image`; a page of two or of
    fifty is not full with a cursor to the next, so that the two were
    not two sizes; or a list asked with no size does not give fifty rows
    and then the two that are left;
    no_claim=fifty-two photographs of one round and fifty-two violations
    of one association, read by a manager; the time a statement takes is
    not measured.
    """
    ground = _ground(world)
    client = clients["manager"]
    photographs = f"/api/inspection-rounds/{ground.round_id}/photographs"
    violations = f"/api/associations/{ground.association_id}/violations"

    def asked(url: str, query: dict[str, Any], limit: int) -> list[str]:
        page = read(client, url, {**query, "limit": limit})
        assert len(page["items"]) == limit, (url, query, limit)
        assert page["next_cursor"] is not None, (url, query, limit)
        sent = _own(statements(client, url, {**query, "limit": limit}))
        assert not any("inspection_photograph_image" in sql for sql in sent)
        return sent

    # Every photograph of the round holds a finding: three were taken
    # back, so three stand under `needs_person`, and a page of two of
    # those is full while one of fifty is not asked.
    for query in ({}, {"state": "finding_recorded"}):
        of_two = asked(photographs, query, 2)
        of_fifty = asked(photographs, query, 50) if not query else of_two
        assert len(of_two) == len(of_fifty) == 6, query
        assert [_shape(sql) for sql in of_two] == [_shape(sql) for sql in of_fifty]
        if not query:
            assert [_tables(sql) for sql in of_two] == [
                ("inspection_round",),
                (
                    "inspection_photograph",
                    "inspection_photograph_withdrawal",
                    "photograph_look",
                    "photograph_reading",
                    "proposal",
                    "unit",
                ),
                ("inspection_finding", "violation_closing"),
                (
                    "inspection_finding",
                    "inspection_photograph",
                    "inspection_photograph_withdrawal",
                    "photograph_look",
                    "photograph_reading",
                    "proposal",
                    "violation_closing",
                ),
                ("inspection_rule",),
                (
                    "inspection_photograph",
                    "inspection_photograph_withdrawal",
                    "photograph_reading",
                    "photograph_reading_rule",
                ),
            ]
            # One row past the page, to know whether there is a next.
            assert of_two[1].rstrip().endswith("LIMIT 3")
            assert of_fifty[1].rstrip().endswith("LIMIT 51")
    assert len(asked(photographs, {"state": "needs_person"}, 2)) == 6

    for status in ("all", "open", "to_notice"):
        of_two = asked(violations, {"status": status}, 2)
        of_fifty = (
            asked(violations, {"status": status}, 50) if status == "all" else of_two
        )
        assert len(of_two) == len(of_fifty) == 2, status
        assert [_shape(sql) for sql in of_two] == [_shape(sql) for sql in of_fifty]
        if status == "all":
            assert [_tables(sql) for sql in of_two] == [
                ("association",),
                (
                    "inspection_finding",
                    "inspection_photograph",
                    "inspection_round",
                    "unit",
                    "violation",
                    "violation_closing",
                    "violation_notice",
                ),
            ]
            assert of_two[1].rstrip().endswith("LIMIT 3")
            assert of_fifty[1].rstrip().endswith("LIMIT 51")
    for status in ("noticed", "closed"):
        assert len(asked(violations, {"status": status}, 2)) == 2, status
    # A page is fifty where no size is asked for, and the rest follow it.
    for url, query in ((photographs, {}), (violations, {"status": "all"})):
        whole = read(client, url, query)
        assert len(whole["items"]) == 50, url
        rest = read(client, url, {**query, "cursor": whole["next_cursor"]})
        assert len(rest["items"]) == HOMES - 50, url
        assert rest["next_cursor"] is None, url
        assert not {item["id"] for item in whole["items"]} & {
            item["id"] for item in rest["items"]
        }, url
    # The page after the first costs the same.
    first = read(client, violations, {"status": "all", "limit": 2})
    after = _own(
        statements(
            client,
            violations,
            {"status": "all", "limit": 2, "cursor": first["next_cursor"]},
        )
    )
    assert len(after) == 2


def _clock_words(source: str) -> list[str]:
    """What a module's source names that reads a clock, read on its syntax
    tree: an attribute such as `date.today` or `timezone.now`, a module
    that gives the time, or one of the names a clock is imported by."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr in CLOCK_ATTRIBUTES:
            found.append(f"attribute {node.attr}")
        elif isinstance(node, ast.Import):
            found += [
                f"import {alias.name}"
                for alias in node.names
                if alias.name in CLOCK_MODULES
            ]
        elif isinstance(node, ast.ImportFrom):
            if node.module in CLOCK_MODULES:
                found.append(f"from {node.module}")
            found += [
                f"from {node.module} import {alias.name}"
                for alias in node.names
                if alias.name in CLOCK_NAMES
            ]
        elif isinstance(node, ast.Name) and node.id in CLOCK_NAMES:
            found.append(f"name {node.id}")
    return found


def test_the_modules_a_reading_runs_name_no_clock() -> None:
    """protects=inspection rule 10: no reading of this piece reads a
    clock, so that a page reads the same on any day for the same rows and
    past its day stays a mark of the page's own day;
    fails_when=`api.py`, `standing.py`, `status.py`, `rules.py` or
    `letter.py` of `server/inspections/` names `date.today`,
    `datetime.now`, `timezone.now` or the like, or imports `time`,
    `django.utils.timezone`, `Now` or `timezone`; or a statement text one
    of them writes out names the database's clock;
    no_claim=the five modules are read on their syntax trees and as
    text, so a clock reached through another module would not be seen
    here: the statements a reading sends are held by the first test. The
    commands' own modules are their tests'.
    """
    assert inspections.__file__ is not None
    folder = Path(inspections.__file__).parent
    for name in READING_MODULES:
        source = (folder / name).read_text(encoding="utf-8")
        assert _clock_words(source) == [], name
        lowered = source.lower()
        for clock in CLOCKS:
            assert clock not in lowered, (name, clock)
    # The reader of the source finds a clock where one is named.
    with_a_clock = (
        "import datetime\n"
        "from django.utils import timezone\n"
        "day = datetime.date.today()\n"
        "moment = timezone.now()\n"
    )
    assert set(_clock_words(with_a_clock)) == {
        "from django.utils import timezone",
        "attribute today",
        "name timezone",
        "attribute now",
    }
