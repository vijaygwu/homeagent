"""A violation's status and a photograph's state
(docs/specs/m4-7-1-inspections.md, "One rule each" and the first half of
criterion 16): the two rules as functions, and their fragments for a
statement held to the functions row by row, for violations of each of the
four statuses and for photographs with a finding that stands, one that
was taken back, both, and none.

Each expected status and state is written out beside the row it is of.
The last test holds the modules of the rules and of this part's three
commands to no clock.
"""

import ast
from pathlib import Path
from uuid import UUID

import pytest

import inspections
from actions.tests.world import World
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.status import (
    PHOTOGRAPH_STATE_SQL,
    PHOTOGRAPH_STATES,
    VIOLATION_STATUS_JOINS,
    VIOLATION_STATUS_SQL,
    VIOLATION_STATUSES,
    VIOLATION_WAITING_SQL,
    finding_stands_sql,
    photograph_state,
    taken_back,
    violation_status,
)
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
    run_sql,
    start_round,
    system,
)

FEBRUARY = "2025-02-12"
MARCH = "2025-03-12"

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


def _photograph(world: World, round_id: UUID, unit_id: UUID) -> UUID:
    """A photograph of a home in a round: a file no earlier call of the
    test added."""
    content = png(tail=f"photograph {world.number()}".encode())
    return added(system(world), round_id, unit_id, content)


def _ids(sql: str) -> list[UUID]:
    """The ids a statement gives, as it gives them."""
    return [row[0] for row in run_sql(sql)]


# --- The two rules as functions ---------------------------------------------------


def test_a_violations_status_follows_its_closing_and_its_notices() -> None:
    """protects=a violation has one status, by one rule: `to_notice`
    while it is not closed and has no notice, `noticed` while it is not
    closed and has one, and `cured` or `withdrawn` by its closing;
    fails_when=an open violation with a notice reads as needing one, one
    with none reads as noticed, a closed violation reads by its notices
    and not by its closing, or the two reasons are confused;
    no_claim=the function alone, for the values written out here.
    """
    assert VIOLATION_STATUSES == ("to_notice", "noticed", "cured", "withdrawn")
    for closed_as, notices, status in (
        (None, 0, "to_notice"),
        (None, 1, "noticed"),
        (None, 2, "noticed"),
        (None, 40, "noticed"),
        ("cured", 0, "cured"),
        ("cured", 1, "cured"),
        ("cured", 3, "cured"),
        ("withdrawn", 0, "withdrawn"),
        ("withdrawn", 1, "withdrawn"),
        ("withdrawn", 3, "withdrawn"),
    ):
        assert violation_status(closed_as, notices) == status, (closed_as, notices)


def test_a_finding_that_was_taken_back_counts_for_no_state() -> None:
    """protects=a photograph has one state, by one rule:
    `finding_recorded` when it holds a finding that was not taken back,
    and `no_finding` otherwise; and a finding was taken back exactly when
    its violation was closed as withdrawn;
    fails_when=a finding of an open violation or of one that was put
    right reads as taken back, one of a withdrawn violation reads as
    standing, or a photograph with no finding that stands reads as
    holding one;
    no_claim=the two functions alone, for the values written out here.
    """
    assert PHOTOGRAPH_STATES == ("finding_recorded", "no_finding")
    assert [taken_back(closed_as) for closed_as in (None, "cured", "withdrawn")] == [
        False,
        False,
        True,
    ]
    assert [photograph_state(stand) for stand in (0, 1, 2, 7)] == [
        "no_finding",
        "finding_recorded",
        "finding_recorded",
        "finding_recorded",
    ]


# --- The fragments, row by row ----------------------------------------------------


@pytest.mark.django_db
def test_the_fragments_agree_with_the_rule_for_every_violation(world: World) -> None:
    """protects=criterion 16, first half: a page that filters or counts
    violations by a status shows exactly the violations whose own status
    it is: the fragments of a statement and `violation_status` agree for
    every row, and what waits for a person is what needs a notice;
    fails_when=a fragment selects a violation whose status by the
    function is another, leaves one of its own out, or two fragments
    select one violation; a violation with several notices is given more
    than once by the joins; an open violation reads by the closing or the
    notices of an earlier violation of its home; or the fragment of what
    waits is not the fragment of `to_notice`;
    no_claim=ten violations of the lawn and of vehicles on eight homes
    of one association, of each of the four statuses, with no notice,
    one, two and three; the function is handed what the rows of the
    closings and the notices hold, read apart from the fragments.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    expected: dict[UUID, str] = {}

    def violation(notices: int, kind: str = LAWN, unit_id: UUID | None = None) -> UUID:
        """A violation of a home of its own, or of the home given, first
        seen in February, with that many notices."""
        unit = unit_id or world.fresh_unit()
        found = record_finding(world, _photograph(world, february, unit), kind)
        assert found["opened"] is True
        for _ in range(notices):
            make_notice(world, found["violation_id"], "2025-02-14", "2025-02-28")
        return UUID(found["violation_id"])

    def put_right(violation_id: UUID) -> None:
        unit = Violation.objects.get(pk=violation_id).unit_id
        close_as_cured(world, violation_id, _photograph(world, march, unit))

    # Not closed: with no notice, with one and with three.
    expected[violation(0)] = "to_notice"
    expected[violation(1)] = "noticed"
    expected[violation(3)] = "noticed"
    # Put right: with no notice and with two.
    for notices in (0, 2):
        closed = violation(notices)
        put_right(closed)
        expected[closed] = "cured"
    # Withdrawn: with no notice and with one.
    for notices in (0, 1):
        closed = violation(notices)
        close_as_withdrawn(world, closed)
        expected[closed] = "withdrawn"
    # An open violation with no notice that follows a withdrawn one with
    # a notice, on the same home and of the same kind; and beside it an
    # open violation of another kind of that home, with a notice.
    home = world.fresh_unit()
    earlier = violation(1, LAWN, home)
    close_as_withdrawn(world, earlier)
    expected[earlier] = "withdrawn"
    expected[violation(0, LAWN, home)] = "to_notice"
    expected[violation(1, VEHICLES, home)] = "noticed"
    assert sorted(expected.values()) == [
        "cured",
        "cured",
        "noticed",
        "noticed",
        "noticed",
        "to_notice",
        "to_notice",
        "withdrawn",
        "withdrawn",
        "withdrawn",
    ]
    assert set(expected) == set(Violation.objects.values_list("id", flat=True))

    # The function, handed what the rows hold.
    reasons = dict(ViolationClosing.objects.values_list("violation_id", "reason"))
    by_function = {
        violation_id: violation_status(
            reasons.get(violation_id),
            ViolationNotice.objects.filter(violation_id=violation_id).count(),
        )
        for violation_id in expected
    }
    assert by_function == expected

    # The fragments. The joins alone give every violation once.
    statement = f"SELECT v.id FROM violation v {VIOLATION_STATUS_JOINS} WHERE TRUE"
    assert sorted(_ids(statement)) == sorted(expected)
    assert set(VIOLATION_STATUS_SQL) == {"to_notice", "noticed", "cured", "withdrawn"}
    by_fragment: dict[UUID, list[str]] = {violation_id: [] for violation_id in expected}
    for status, fragment in VIOLATION_STATUS_SQL.items():
        selected = _ids(statement + fragment)
        assert len(selected) == len(set(selected)), status
        for violation_id in selected:
            by_fragment[violation_id].append(status)
    assert by_fragment == {
        violation_id: [status] for violation_id, status in expected.items()
    }
    # What waits for a person is what needs a notice, and nothing else.
    assert sorted(_ids(statement + VIOLATION_WAITING_SQL)) == sorted(
        violation_id
        for violation_id, status in expected.items()
        if status == "to_notice"
    )
    assert VIOLATION_WAITING_SQL == VIOLATION_STATUS_SQL["to_notice"]


@pytest.mark.django_db
def test_the_fragments_agree_with_the_rule_for_every_photograph(world: World) -> None:
    """protects=criterion 16, first half: a round's list under "No
    finding recorded" and under "Finding recorded" shows exactly the
    photographs whose own state it is: the fragments of a statement and
    `photograph_state` agree for every photograph, and a finding that was
    taken back counts for neither;
    fails_when=a fragment selects a photograph whose state by the
    function is another, leaves one of its own out, or both select one
    photograph; a photograph whose only finding was taken back reads as
    holding one; a photograph with a finding that stands beside one that
    was taken back reads as holding none; the finding of a violation that
    was put right counts as taken back; or a photograph with two findings
    is given twice;
    no_claim=nine photographs of eight homes, of two rounds, written out
    here with their states; a withdrawn photograph has no state and is
    not among them.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    expected: dict[UUID, str] = {}

    def photograph(state: str, round_id: UUID = february) -> tuple[UUID, UUID]:
        """A photograph of a home of its own, with the state the test
        says it will have: the photograph and its home."""
        unit = world.fresh_unit()
        photograph_id = _photograph(world, round_id, unit)
        expected[photograph_id] = state
        return photograph_id, unit

    # No finding.
    photograph("no_finding")
    # A finding that stands, of an open violation.
    stands, _ = photograph("finding_recorded")
    record_finding(world, stands)
    # A finding that was taken back.
    taken, _ = photograph("no_finding")
    close_as_withdrawn(world, record_finding(world, taken)["violation_id"])
    # Both, of one kind: taken back, and recorded again on the photograph.
    again, _ = photograph("finding_recorded")
    close_as_withdrawn(world, record_finding(world, again)["violation_id"])
    record_finding(world, again, observation="The front lawn is not mown.")
    # Both, of two kinds: the lawn's taken back, the vehicle's standing.
    mixed, _ = photograph("finding_recorded")
    close_as_withdrawn(world, record_finding(world, mixed)["violation_id"])
    record_finding(world, mixed, VEHICLES)
    # Two findings, both taken back.
    neither, _ = photograph("no_finding")
    for kind in (LAWN, VEHICLES):
        close_as_withdrawn(world, record_finding(world, neither, kind)["violation_id"])
    # Two findings that stand.
    two, _ = photograph("finding_recorded")
    for kind in (LAWN, VEHICLES):
        record_finding(world, two, kind)
    # The finding of a violation that was put right stands; the later
    # photograph that shows it put right holds none.
    put_right, unit = photograph("finding_recorded")
    cure = _photograph(world, march, unit)
    expected[cure] = "no_finding"
    close_as_cured(world, record_finding(world, put_right)["violation_id"], cure)

    assert sorted(expected.values()) == ["finding_recorded"] * 5 + ["no_finding"] * 4
    assert set(expected) == set(
        InspectionPhotograph.objects.values_list("id", flat=True)
    )

    # The function, handed how many findings of each photograph stand:
    # those whose violation was not closed as withdrawn.
    reasons = dict(ViolationClosing.objects.values_list("violation_id", "reason"))
    standing: dict[UUID, int] = {photograph_id: 0 for photograph_id in expected}
    stand: set[UUID] = set()
    for finding in InspectionFinding.objects.all():
        if reasons.get(finding.violation_id) != "withdrawn":
            standing[finding.photograph_id] += 1
            stand.add(finding.id)
        assert taken_back(reasons.get(finding.violation_id)) is (
            finding.id not in stand
        )
    assert {
        photograph_id: photograph_state(count)
        for photograph_id, count in standing.items()
    } == expected
    assert sorted(standing.values()) == [0, 0, 0, 0, 1, 1, 1, 1, 2]

    # The fragments.
    statement = "SELECT p.id FROM inspection_photograph p WHERE TRUE"
    assert set(PHOTOGRAPH_STATE_SQL) == {"finding_recorded", "no_finding"}
    by_fragment: dict[UUID, list[str]] = {
        photograph_id: [] for photograph_id in expected
    }
    for state, fragment in PHOTOGRAPH_STATE_SQL.items():
        selected = _ids(statement + fragment)
        assert len(selected) == len(set(selected)), state
        for photograph_id in selected:
            by_fragment[photograph_id].append(state)
    assert by_fragment == {
        photograph_id: [state] for photograph_id, state in expected.items()
    }
    # The condition that a finding stands, for a statement of findings.
    findings = "SELECT f.id FROM inspection_finding f WHERE "
    assert set(_ids(findings + finding_stands_sql("f"))) == stand
    assert len(stand) == 6
    assert InspectionFinding.objects.count() == 11


# --- No clock ---------------------------------------------------------------------


def test_no_module_of_the_rules_names_a_clock() -> None:
    """protects=no reading and no command reads a clock: a status, a
    state, the rule line that stands, a letter and what stops a finding,
    a notice and a closing are worked out from stored days and rows, so
    they read the same on any day;
    fails_when=the module of the status, of the standing, of the rules,
    of the letter, of the kinds or of the house number, or one of the
    three commands of this part, names `today`, `now` or `utcnow`,
    imports the module `time` or Django's `timezone`, or holds the text
    of a statement that reads the database's clock;
    no_claim=nine modules, read on their syntax trees and as text; a
    clock read through another module would not be seen. The other
    modules of the app are other parts'.
    """
    folder = Path(inspections.__file__).parent
    modules = (
        "status.py",
        "standing.py",
        "rules.py",
        "letter.py",
        "kinds.py",
        "house_number.py",
        "commands/record_inspection_finding.py",
        "commands/make_violation_notice.py",
        "commands/close_violation.py",
    )
    for name in modules:
        source = (folder / name).read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Attribute):
                assert node.attr not in ("today", "now", "utcnow", "Now"), (name, node)
            elif isinstance(node, ast.Name):
                assert node.id not in ("today", "now", "utcnow", "Now"), (name, node)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] != "time", (name, alias.name)
                    assert alias.name != "django.utils.timezone", (name, alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert module.split(".")[0] != "time", (name, module)
                assert module != "django.utils.timezone", (name, module)
                for alias in node.names:
                    assert alias.name not in ("today", "now", "utcnow", "Now"), (
                        name,
                        alias.name,
                    )
                    assert (module, alias.name) != ("django.utils", "timezone"), name
        lowered = source.lower()
        for word in CLOCK_WORDS:
            assert word not in lowered, (name, word)
