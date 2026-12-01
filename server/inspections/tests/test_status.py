"""A violation's status and a photograph's state
(docs/specs/m4-7-1-inspections.md, "One rule each" and the first half of
criterion 16): the two rules as functions, and their fragments for a
statement held to the functions row by row, for violations of each of the
four statuses and for photographs with a finding that stands, one that
was taken back, both, and none.

Since the agent reads the photographs
(docs/specs/m4-7-2-photograph-reading.md, criteria 9 and 21) a
photograph's state is one of five, the first that holds. The function is
held on a table of rows, and its fragments to it for photographs of each
of the five states and of each way to `nothing_found`; a proposal that
waits and whether a reading still stands are held beside it.

Each expected status and state is written out beside the row it is of.
The last test holds the modules of the rules and of this part's three
commands to no clock.
"""

import ast
from pathlib import Path
from uuid import UUID

import pytest

import inspections
from actions.models import Proposal
from actions.tests.world import World
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionRule,
    PhotographLook,
    PhotographReading,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.status import (
    CLOSING_COMMAND,
    FINDING_COMMAND,
    PHOTOGRAPH_HOLDS_A_FINDING_SQL,
    PHOTOGRAPH_STATE_SQL,
    PHOTOGRAPH_STATES,
    PHOTOGRAPH_UNFINISHED_SQL,
    PHOTOGRAPH_WAITING_SQL,
    UNFINISHED_STATES,
    VIOLATION_STATUS_JOINS,
    VIOLATION_STATUS_SQL,
    VIOLATION_STATUSES,
    VIOLATION_WAITING_SQL,
    HeldAgainst,
    finding_stands_sql,
    finding_waits_sql,
    findings_proposed,
    kinds_not_held,
    names_waiting_sql,
    photograph_state,
    proposals_ever,
    reading_stands,
    taken_back,
    violation_status,
    waiting_count_sql,
    waiting_on,
    waiting_proposals,
    waiting_sql,
)
from inspections.tests.reading import document, read
from inspections.tests.readings_support import (
    approved,
    held_against,
    in_force,
    lines_in_force,
    log_closing,
    log_reading,
    look,
    propose_closing,
    propose_finding,
    read_with_findings,
    rejected,
    rules_held,
    second_agent,
)
from inspections.tests.support import (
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
    run_sql,
    start_round,
    system,
)
from tenancy.context import set_company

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


def _by_findings(stand: int, taken: int = 0) -> str:
    """The state of a photograph of which nothing is known but its
    findings: no proposal waits on it, the agent has not read it and no
    person has marked it."""
    return photograph_state(
        proposals_waiting=0,
        findings_that_stand=stand,
        findings_taken_back=taken,
        reading_outcome=None,
        looked_at=False,
    )


def test_a_finding_that_was_taken_back_counts_for_no_state() -> None:
    """protects=a photograph has one state, by one rule:
    `finding_recorded` when it holds a finding that was not taken back,
    and, where nothing but its findings is known of it, `not_read`
    otherwise; and a finding was taken back exactly when its violation
    was closed as withdrawn;
    fails_when=a finding of an open violation or of one that was put
    right reads as taken back, one of a withdrawn violation reads as
    standing, or a photograph with no finding that stands reads as
    holding one;
    no_claim=the two functions alone, for the values written out here;
    the five states and their order are the tests' further down.
    """
    assert PHOTOGRAPH_STATES == (
        "finding_proposed",
        "finding_recorded",
        "needs_person",
        "nothing_found",
        "not_read",
    )
    assert [taken_back(closed_as) for closed_as in (None, "cured", "withdrawn")] == [
        False,
        False,
        True,
    ]
    assert [_by_findings(stand) for stand in (0, 1, 2, 7)] == [
        "not_read",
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
    """protects=criterion 16, first half: a round's list under a state
    shows exactly the photographs whose own state it is: the fragments of
    a statement and `photograph_state` agree for every photograph, and a
    finding that was taken back is no finding recorded;
    fails_when=a fragment selects a photograph whose state by the
    function is another, leaves one of its own out, or two select one
    photograph; a photograph whose only finding was taken back reads as
    holding one; a photograph with a finding that stands beside one that
    was taken back reads as holding none; the finding of a violation that
    was put right counts as taken back; or a photograph with two findings
    is given twice;
    no_claim=nine photographs of eight homes, of two rounds, written out
    here with their states, which the agent has not read and no person
    has marked: one with no finding is `not_read`, and one whose findings
    were all taken back `needs_person`. The states a reading, a look and
    a proposal lead to are the next test's. A withdrawn photograph has no
    state and is not among them.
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
    photograph("not_read")
    # A finding that stands, of an open violation.
    stands, _ = photograph("finding_recorded")
    record_finding(world, stands)
    # A finding that was taken back.
    taken, _ = photograph("needs_person")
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
    neither, _ = photograph("needs_person")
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
    expected[cure] = "not_read"
    close_as_cured(world, record_finding(world, put_right)["violation_id"], cure)

    assert sorted(expected.values()) == (
        ["finding_recorded"] * 5 + ["needs_person"] * 2 + ["not_read"] * 2
    )
    assert set(expected) == set(
        InspectionPhotograph.objects.values_list("id", flat=True)
    )

    # The function, handed how many findings of each photograph stand,
    # those whose violation was not closed as withdrawn, and how many
    # were taken back.
    reasons = dict(ViolationClosing.objects.values_list("violation_id", "reason"))
    standing: dict[UUID, int] = {photograph_id: 0 for photograph_id in expected}
    back: dict[UUID, int] = {photograph_id: 0 for photograph_id in expected}
    stand: set[UUID] = set()
    for finding in InspectionFinding.objects.all():
        if reasons.get(finding.violation_id) != "withdrawn":
            standing[finding.photograph_id] += 1
            stand.add(finding.id)
        else:
            back[finding.photograph_id] += 1
        assert taken_back(reasons.get(finding.violation_id)) is (
            finding.id not in stand
        )
    assert {
        photograph_id: _by_findings(count, back[photograph_id])
        for photograph_id, count in standing.items()
    } == expected
    assert sorted(standing.values()) == [0, 0, 0, 0, 1, 1, 1, 1, 2]
    assert sorted(back.values()) == [0, 0, 0, 0, 0, 1, 1, 1, 2]

    # The fragments.
    statement = "SELECT p.id FROM inspection_photograph p WHERE TRUE"
    assert set(PHOTOGRAPH_STATE_SQL) == {
        "finding_proposed",
        "finding_recorded",
        "needs_person",
        "nothing_found",
        "not_read",
    }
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


# --- The five states --------------------------------------------------------------


def test_a_photographs_state_is_the_first_of_the_five_that_holds() -> None:
    """protects=a photograph's state, widened
    (docs/specs/m4-7-2-photograph-reading.md): one of five, the first
    that holds, so that a photograph on which a proposal waits is never
    shown as finished, and one the agent read clean is never one a person
    must look at;
    fails_when=for one of the rows written out here the function gives
    another state than the one beside it: a waiting proposal does not
    come first, whatever else is known; a finding that stands does not
    come second; a reading that handed the photograph over, or a finding
    that was taken back, does not make it `needs_person` while no person
    has marked it, or still does once one has; a reading or a look with
    none of these is not `nothing_found`; or a photograph with neither
    is not `not_read`;
    no_claim=the function alone. Each row is what waits, what stands,
    what was taken back, the reading's outcome and whether a person
    looked.
    """
    for waits, stand, back, outcome, looked, state in (
        # 1. A proposal waits: first, whatever else.
        (1, 0, 0, None, False, "finding_proposed"),
        (2, 0, 0, "proposed", False, "finding_proposed"),
        (1, 1, 0, "proposed", False, "finding_proposed"),
        (1, 3, 2, "needs_person", True, "finding_proposed"),
        (1, 0, 1, "nothing_found", True, "finding_proposed"),
        # 2. A finding stands.
        (0, 1, 0, None, False, "finding_recorded"),
        (0, 1, 1, "needs_person", False, "finding_recorded"),
        (0, 2, 0, "proposed", True, "finding_recorded"),
        # 3. No look, and a reading that handed it over or a finding
        # that was taken back.
        (0, 0, 0, "needs_person", False, "needs_person"),
        (0, 0, 1, None, False, "needs_person"),
        (0, 0, 1, "nothing_found", False, "needs_person"),
        (0, 0, 2, "proposed", False, "needs_person"),
        (0, 0, 1, "needs_person", False, "needs_person"),
        # 4. A reading or a look, and none of the above.
        (0, 0, 0, "nothing_found", False, "nothing_found"),
        (0, 0, 0, "proposed", False, "nothing_found"),
        (0, 0, 0, None, True, "nothing_found"),
        (0, 0, 0, "needs_person", True, "nothing_found"),
        (0, 0, 1, None, True, "nothing_found"),
        (0, 0, 3, "needs_person", True, "nothing_found"),
        (0, 0, 0, "nothing_found", True, "nothing_found"),
        # 5. None of the above.
        (0, 0, 0, None, False, "not_read"),
    ):
        assert (
            photograph_state(
                proposals_waiting=waits,
                findings_that_stand=stand,
                findings_taken_back=back,
                reading_outcome=outcome,
                looked_at=looked,
            )
            == state
        ), (waits, stand, back, outcome, looked)
    assert UNFINISHED_STATES == ("needs_person", "finding_proposed", "not_read")
    assert (FINDING_COMMAND, CLOSING_COMMAND) == (
        "record_inspection_finding",
        "close_violation",
    )


@pytest.mark.django_db
def test_the_fragments_agree_with_the_rule_for_each_of_the_five_states(
    world: World,
) -> None:
    """protects=criteria 9 and 21: a round's list under a state, its
    counts and its filter "Not finished" show exactly the photographs
    whose own state it is: `photograph_state` and its SQL agree on rows
    of each of the five states and of each way to `nothing_found`;
    fails_when=a fragment selects a photograph whose state by the
    function is another, leaves one of its own out, or two fragments
    select one photograph, or one twice; a photograph that holds a
    finding of one kind and a waiting proposal of another is anything but
    `finding_proposed`; one whose proposals were all rejected, one a
    person marked, one the agent read clean, or one whose finding was
    taken back and that a person has since marked, is anything but
    `nothing_found`; a look made before a finding was recorded and taken
    back does not count as that look; a proposal another agent made does
    not wait as the runner's does; a proposal to close a violation makes
    the photograph it names `finding_proposed`; the fragment of what is
    not finished is not the three states together; the fragment of the
    photographs that hold a finding leaves out one whose state is
    another, or takes one whose finding was taken back; what waits for a
    person as a line of work is not the fragment of `needs_person`; or
    the round's list gives a photograph another state than the rule;
    no_claim=thirty photographs of homes of their own, written out here
    with their states; the function is handed what the rows of the
    proposals, the findings, the readings and the looks hold, read apart
    from the fragments. A withdrawn photograph has no state and is not
    among them.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES, section_number="2")
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    other_agent = second_agent(world)
    expected: dict[UUID, str] = {}

    def photograph(state: str, round_id: UUID = february) -> UUID:
        """A photograph of a home of its own, with the state the test
        says it will have."""
        photograph_id = _photograph(world, round_id, world.fresh_unit())
        expected[photograph_id] = state
        return photograph_id

    def take_back(photograph_id: UUID, kind: str = LAWN) -> None:
        """A finding by hand on the photograph, taken back."""
        found = record_finding(world, photograph_id, kind)
        close_as_withdrawn(world, found["violation_id"])

    # Neither read nor looked at, and nothing on it.
    photograph("not_read")
    # A proposal by another agent that was rejected, and no reading: as
    # if nothing had been.
    one = photograph("not_read")
    rejected(world, propose_finding(world, one, agent=other_agent))

    # A finding that stands: by hand, with a look beside it, taken back
    # and recorded again, and by a person's approval of the agent's.
    record_finding(world, photograph("finding_recorded"))
    one = photograph("finding_recorded")
    record_finding(world, one)
    look(world, one)
    one = photograph("finding_recorded")
    take_back(one)
    record_finding(world, one, observation="The front lawn is not mown.")
    one = photograph("finding_recorded")
    _, proposals = read_with_findings(world, one)
    approved(world, proposals[LAWN])
    one = photograph("finding_recorded")
    _, proposals = read_with_findings(world, one, (LAWN, VEHICLES))
    approved(world, proposals[LAWN])
    rejected(world, proposals[VEHICLES])

    # A proposal waits: the runner's, another agent's with no reading,
    # two on one photograph, one beside a rejected one, one beside a
    # finding of another kind that stands, one beside a look, and one a
    # blocked reading left.
    read_with_findings(world, photograph("finding_proposed"))
    propose_finding(world, photograph("finding_proposed"), agent=other_agent)
    read_with_findings(world, photograph("finding_proposed"), (LAWN, VEHICLES))
    one = photograph("finding_proposed")
    _, proposals = read_with_findings(world, one, (LAWN, VEHICLES))
    rejected(world, proposals[LAWN])
    one = photograph("finding_proposed")
    record_finding(world, one, LAWN)
    propose_finding(world, one, VEHICLES, "A trailer stands on the driveway.")
    one = photograph("finding_proposed")
    look(world, one)
    propose_finding(world, one)
    one = photograph("finding_proposed")
    blocked = propose_finding(world, one)
    log_reading(
        world,
        one,
        "blocked",
        reason="blocked_off",
        proposals=[{"kind": LAWN, "proposal_id": str(blocked)}],
    )

    # A person must look: the agent handed it over, its number was
    # another home's, a blocked reading's proposal was rejected, a
    # finding by hand was taken back, with a clean reading beside it or
    # with none, and the agent's own approved finding was taken back.
    log_reading(world, photograph("needs_person"), "declined")
    log_reading(world, photograph("needs_person"), "wrong_number", number_seen="77")
    one = photograph("needs_person")
    blocked = propose_finding(world, one)
    log_reading(
        world,
        one,
        "blocked",
        reason="blocked_off",
        proposals=[{"kind": LAWN, "proposal_id": str(blocked)}],
    )
    rejected(world, blocked)
    take_back(photograph("needs_person"))
    one = photograph("needs_person")
    log_reading(world, one)
    take_back(one)
    one = photograph("needs_person")
    _, proposals = read_with_findings(world, one)
    close_as_withdrawn(world, approved(world, proposals[LAWN])["violation_id"])

    # Nothing found, each way: the agent read it clean; a person marked
    # it; its proposals were all rejected; the agent handed it over and a
    # person has looked; its finding was taken back and a person has
    # since marked it; a look made before the finding was recorded and
    # taken back; and the agent's approved finding taken back, with a
    # look.
    log_reading(world, photograph("nothing_found"))
    look(world, photograph("nothing_found"))
    one = photograph("nothing_found")
    _, proposals = read_with_findings(world, one, (LAWN, VEHICLES))
    for proposal_id in proposals.values():
        rejected(world, proposal_id)
    one = photograph("nothing_found")
    log_reading(world, one, "declined")
    look(world, one, "The yard is in order.")
    one = photograph("nothing_found")
    take_back(one)
    look(world, one)
    one = photograph("nothing_found")
    look(world, one)
    take_back(one)
    one = photograph("nothing_found")
    _, proposals = read_with_findings(world, one)
    close_as_withdrawn(world, approved(world, proposals[LAWN])["violation_id"])
    look(world, one)
    # A proposal to close a violation is no proposal of a finding: the
    # later photograph it names was read clean and stays so, and the
    # sighting it would close keeps its finding.
    home = world.fresh_unit()
    sighting = _photograph(world, february, home)
    expected[sighting] = "finding_recorded"
    violation_id = record_finding(world, sighting)["violation_id"]
    later = _photograph(world, march, home)
    expected[later] = "nothing_found"
    log_reading(world, later)
    log_closing(world, violation_id, later, propose_closing(world, violation_id, later))

    assert sorted(expected.values()) == (
        ["finding_proposed"] * 7
        + ["finding_recorded"] * 6
        + ["needs_person"] * 6
        + ["not_read"] * 2
        + ["nothing_found"] * 8
    )
    assert len(expected) == 29
    assert set(expected) == set(
        InspectionPhotograph.objects.values_list("id", flat=True)
    )

    # The function, handed what the rows hold, read apart from the
    # fragments.
    waiting = {photograph_id: 0 for photograph_id in expected}
    for payload in Proposal.objects.filter(
        status="pending", command_name="record_inspection_finding"
    ).values_list("payload", flat=True):
        waiting[UUID(payload["photograph_id"])] += 1
    reasons = dict(ViolationClosing.objects.values_list("violation_id", "reason"))
    stand = {photograph_id: 0 for photograph_id in expected}
    back = {photograph_id: 0 for photograph_id in expected}
    for finding in InspectionFinding.objects.all():
        counted = back if reasons.get(finding.violation_id) == "withdrawn" else stand
        counted[finding.photograph_id] += 1
    outcomes = dict(PhotographReading.objects.values_list("photograph_id", "outcome"))
    looked = set(PhotographLook.objects.values_list("photograph_id", flat=True))
    by_function = {
        photograph_id: photograph_state(
            proposals_waiting=waiting[photograph_id],
            findings_that_stand=stand[photograph_id],
            findings_taken_back=back[photograph_id],
            reading_outcome=outcomes.get(photograph_id),
            looked_at=photograph_id in looked,
        )
        for photograph_id in expected
    }
    assert by_function == expected
    assert sorted(waiting.values())[-8:] == [0, 1, 1, 1, 1, 1, 1, 2]
    assert len(outcomes) == 16 and len(looked) == 7

    # The fragments: each photograph under its one state, once.
    statement = "SELECT p.id FROM inspection_photograph p WHERE TRUE"
    assert tuple(PHOTOGRAPH_STATE_SQL) == PHOTOGRAPH_STATES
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

    # What is not finished: the three states together, each once.
    unfinished = _ids(statement + PHOTOGRAPH_UNFINISHED_SQL)
    assert len(unfinished) == len(set(unfinished)) == 15
    assert set(unfinished) == {
        photograph_id
        for photograph_id, state in expected.items()
        if state in ("needs_person", "finding_proposed", "not_read")
    }
    # The photographs that hold a finding that was not taken back,
    # whatever their state: the six, and the one of them on which a
    # proposal of another kind waits.
    holding = _ids(statement + PHOTOGRAPH_HOLDS_A_FINDING_SQL)
    assert len(holding) == len(set(holding)) == 7
    assert set(holding) == {
        photograph_id for photograph_id, count in stand.items() if count
    }
    assert sorted(expected[photograph_id] for photograph_id in holding) == (
        ["finding_proposed"] + ["finding_recorded"] * 6
    )
    # What waits for a person as a line of work.
    assert PHOTOGRAPH_WAITING_SQL == PHOTOGRAPH_STATE_SQL["needs_person"]

    # The round's list gives each photograph the rule's state, and its
    # counts are the fragments'.
    set_company(world.company.id)
    client = world.client("read_only")
    listed = read(
        client, f"/api/inspection-rounds/{february}/photographs", {"limit": 200}
    )
    assert {UUID(item["id"]): item["state"] for item in listed["items"]} == {
        photograph_id: state
        for photograph_id, state in expected.items()
        if photograph_id != later
    }
    assert listed["counts"] == {
        "all": 28,
        "finding_proposed": 7,
        "finding_recorded": 6,
        "needs_person": 6,
        "nothing_found": 7,
        "not_read": 2,
    }
    for state in PHOTOGRAPH_STATES:
        under = read(
            client,
            f"/api/inspection-rounds/{february}/photographs",
            {"limit": 200, "state": state},
        )
        assert {UUID(item["id"]) for item in under["items"]} == {
            photograph_id
            for photograph_id, own in expected.items()
            if own == state and photograph_id != later
        }, state


# --- A proposal that waits --------------------------------------------------------


@pytest.mark.django_db
def test_a_proposal_waits_whoever_made_it_and_only_while_it_is_pending(
    world: World,
) -> None:
    """protects=inspection rule 23: a proposal waits where its row is
    pending and its stored payload names the photograph or the violation,
    whoever made it, and a photograph has had a proposal of a kind
    whatever became of it;
    fails_when=`waiting_proposals` leaves out a pending proposal of a
    finding that names the photograph, the runner's or another agent's,
    gives one that was approved or rejected, one of another photograph,
    of another kind where a kind is asked, or of another command, or
    gives them in another order than they were made; it does not give a
    pending proposal to close a violation by the violation, or by the
    photograph it is to be closed from; `proposals_ever` says no for a
    proposal of the kind that waits, was approved or was rejected, or
    yes for one of another kind, of another photograph or of a closing;
    `findings_proposed` leaves one out or does not say what became of
    it; `waiting_on` gives a photograph on which none of the kind waits,
    or another order than it was asked in; or one of the conditions for
    a statement selects other photographs than the functions give;
    no_claim=three photographs of homes of their own and two agents; the
    statements are asked of `inspection_photograph p`.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES, section_number="2")
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    other_agent = second_agent(world)
    home = world.fresh_unit()
    first = _photograph(world, february, home)
    second = _photograph(world, february, world.fresh_unit())
    untouched = _photograph(world, february, world.fresh_unit())

    def waiting(photograph_id: UUID, kind: str | None = None) -> list[UUID]:
        return [
            proposal.id
            for proposal in waiting_proposals(
                FINDING_COMMAND, photograph_id=photograph_id, kind=kind
            )
        ]

    def selected(condition: str) -> set[UUID]:
        return set(_ids(f"SELECT p.id FROM inspection_photograph p WHERE {condition}"))

    assert waiting(first) == []
    assert not proposals_ever(first, LAWN)
    # Two agents' proposals on the first photograph, of two kinds, and
    # the runner's on the second.
    lawn = propose_finding(world, first, LAWN)
    vehicles = propose_finding(
        world, first, VEHICLES, "A trailer stands on the driveway.", other_agent
    )
    elsewhere = propose_finding(world, second, LAWN)
    assert waiting(first) == [lawn, vehicles]
    assert waiting(first, LAWN) == [lawn]
    assert waiting(first, VEHICLES) == [vehicles]
    assert waiting(first, TRASH) == []
    assert waiting(second) == [elsewhere]
    assert waiting(untouched) == []
    (held, other) = waiting_proposals(FINDING_COMMAND, photograph_id=first)
    assert (held.agent_id, other.agent_id) == (world.agent.id, other_agent.id)
    assert held.payload == {
        "photograph_id": str(first),
        "kind": LAWN,
        "observation": "The front lawn has not been mowed.",
    }
    assert (held.status, held.decided_by_staff_id, held.decided_at) == (
        "pending",
        None,
        None,
    )
    assert waiting_on([untouched, second, first], LAWN) == [second, first]
    assert waiting_on([first, second, untouched], VEHICLES) == [first]
    assert waiting_on([], LAWN) == []
    assert selected(finding_waits_sql("p")) == {first, second}
    assert selected(
        waiting_sql(FINDING_COMMAND, photograph_id="p.id::text", kind="'vehicles'")
    ) == {first}
    counted = dict(
        run_sql(
            "SELECT p.id, "
            + waiting_count_sql(FINDING_COMMAND, photograph_id="p.id::text")
            + " FROM inspection_photograph p"
        )
    )
    assert counted == {first: 2, second: 1, untouched: 0}

    # A closing's proposal waits by its violation and by its photograph,
    # and is no proposal of a finding.
    violation_id = UUID(record_finding(world, untouched)["violation_id"])
    untouched_home = InspectionPhotograph.objects.get(pk=untouched).unit_id
    later = _photograph(world, march, untouched_home)
    closing = propose_closing(world, violation_id, later)
    assert [
        proposal.id
        for proposal in waiting_proposals(CLOSING_COMMAND, violation_id=violation_id)
    ] == [closing]
    assert [
        proposal.id
        for proposal in waiting_proposals(CLOSING_COMMAND, photograph_id=later)
    ] == [closing]
    assert waiting_proposals(CLOSING_COMMAND, photograph_id=untouched) == []
    assert waiting(later) == []
    assert not proposals_ever(later, LAWN)
    assert selected(finding_waits_sql("p")) == {first, second}
    assert selected(names_waiting_sql("p")) == {first, second, later}

    # Decided, a proposal no longer waits, and the photograph has still
    # had it.
    rejected(world, lawn)
    approved(world, vehicles)
    assert waiting(first) == []
    assert proposals_ever(first, LAWN) and proposals_ever(first, VEHICLES)
    assert not proposals_ever(first, TRASH)
    assert proposals_ever(second, LAWN) and not proposals_ever(second, VEHICLES)
    assert not proposals_ever(untouched, LAWN)
    assert [
        (proposal.id, proposal.status, proposal.decided_by_staff_id)
        for proposal in findings_proposed(first)
    ] == [
        (lawn, "rejected", world.staff_ids["admin"]),
        (vehicles, "approved", world.staff_ids["admin"]),
    ]
    assert all(proposal.decided_at is not None for proposal in findings_proposed(first))
    assert findings_proposed(untouched) == []
    assert waiting_on([first, second], LAWN) == [second]
    assert selected(finding_waits_sql("p")) == {second}
    rejected(world, closing)
    assert waiting_proposals(CLOSING_COMMAND, violation_id=violation_id) == []
    assert selected(names_waiting_sql("p")) == {second}


# --- Whether a reading stands -----------------------------------------------------


def test_a_reading_stands_against_the_very_line_and_the_very_words() -> None:
    """protects=inspection rule 22: a reading that found nothing says so
    of the rule lines it was held against, and stands only against the
    line in force and its words as they stand;
    fails_when=`reading_stands` says yes where the kind is not in force,
    where the reading has no row for it, where it was held against
    another line though with the same digest, or against the same line
    with another digest; says no where the line and the digest are the
    ones in force; or `kinds_not_held` gives other kinds than those in
    force the reading does not stand against, or another order than the
    lines in force have;
    no_claim=the two functions alone, on lines and digests written out
    here; no database is asked.
    """
    lawn_line = InspectionRule(id=UUID(int=1), kind=LAWN)
    again = InspectionRule(id=UUID(int=2), kind=LAWN)
    trash_line = InspectionRule(id=UUID(int=3), kind=TRASH)
    vehicles_line = InspectionRule(id=UUID(int=4), kind=VEHICLES)
    one, other = "a" * 64, "b" * 64
    held = {
        LAWN: HeldAgainst(kind=LAWN, rule_id=lawn_line.id, text_sha256=one),
        VEHICLES: HeldAgainst(kind=VEHICLES, rule_id=vehicles_line.id, text_sha256=one),
    }
    stands = {
        LAWN: in_force(lawn_line, one),
        TRASH: in_force(trash_line, one),
        VEHICLES: in_force(vehicles_line, one),
    }
    assert reading_stands(held, stands, LAWN) is True
    assert reading_stands(held, stands, VEHICLES) is True
    # A kind that gained its line after the reading: no row for it.
    assert reading_stands(held, stands, TRASH) is False
    assert kinds_not_held(held, stands) == (TRASH,)
    # A kind that is not in force.
    assert reading_stands(held, {VEHICLES: stands[VEHICLES]}, LAWN) is False
    assert kinds_not_held(held, {VEHICLES: stands[VEHICLES]}) == ()
    # Another line with the same words, and the same line with others.
    assert reading_stands(held, {LAWN: in_force(again, one)}, LAWN) is False
    assert reading_stands(held, {LAWN: in_force(lawn_line, other)}, LAWN) is False
    changed = {
        VEHICLES: in_force(vehicles_line, other),
        TRASH: in_force(trash_line, one),
        LAWN: in_force(again, one),
    }
    assert kinds_not_held(held, changed) == (VEHICLES, TRASH, LAWN)
    assert kinds_not_held(held, {}) == ()
    assert kinds_not_held({}, stands) == (LAWN, TRASH, VEHICLES)
    assert reading_stands({}, {}, LAWN) is False


@pytest.mark.django_db
def test_a_reading_no_longer_stands_once_its_rule_was_recorded_or_changed(
    world: World,
) -> None:
    """protects=criterion 21 and inspection rule 22: a round whose
    photographs were read before a rule line was recorded again, before
    a kind gained its first line, or before an amendment replaced the
    cited section, says so: the reading's own rows are held to the lines
    in force and to their words as they stand;
    fails_when=a reading stands against a kind whose line was recorded
    again with the same section, whose words an amendment has replaced
    since, or which gained its first line after the reading; does not
    stand against a kind nothing has touched; or a kind whose line is no
    longer in force is named among those the reading was not held
    against;
    no_claim=one reading of one photograph, held against the lawn's line
    and the vehicles' as they stood; the lines in force and their
    digests are asked once for each look at them.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES, section_number="2")
    february = start_round(world, FEBRUARY)
    photograph_id = _photograph(world, february, world.fresh_unit())
    assert [line["kind"] for line in rules_held(world.association_id)] == [
        LAWN,
        VEHICLES,
    ]
    reading_id = log_reading(world, photograph_id)

    def not_held() -> tuple[str, ...]:
        return kinds_not_held(
            held_against(reading_id), lines_in_force(world.association_id)
        )

    def stands(kind: str) -> bool:
        return reading_stands(
            held_against(reading_id), lines_in_force(world.association_id), kind
        )

    assert sorted(held_against(reading_id)) == [LAWN, VEHICLES]
    assert not_held() == ()
    assert stands(LAWN) and stands(VEHICLES) and not stands(TRASH)

    # A kind gains its first line.
    record_rule(world, TRASH)
    assert not_held() == (TRASH,)
    assert stands(LAWN) and stands(VEHICLES)
    # A line recorded again, with the same section and so the same words.
    before = lines_in_force(world.association_id)[VEHICLES]
    record_rule(world, VEHICLES, section_number="2")
    after = lines_in_force(world.association_id)[VEHICLES]
    assert after.text_sha256 == before.text_sha256
    assert after.rule.id != before.rule.id
    assert not_held() == (TRASH, VEHICLES)
    assert stands(LAWN) and not stands(VEHICLES)
    # An amendment replaces the lawn's section: the line is the same row,
    # and its words are others.
    before = lines_in_force(world.association_id)[LAWN]
    document(
        world,
        "amendment",
        "Second Amendment to Declaration of Alder Association 1",
        "2025-03-20",
        [("1", "Upkeep", "Each home is kept as its neighbours keep theirs.")],
        amends=world.company.document_id,
    )
    after = lines_in_force(world.association_id)[LAWN]
    assert after.rule.id == before.rule.id
    assert after.text_sha256 != before.text_sha256
    assert not_held() == (LAWN, TRASH, VEHICLES)
    assert not stands(LAWN)
    # A line that is no longer in force is no kind in force.
    record_rule(world, TRASH, in_force=False)
    assert not_held() == (LAWN, VEHICLES)
    assert not stands(TRASH)

    # A reading made now stands against all that is in force.
    fresh = log_reading(world, _photograph(world, february, world.fresh_unit()))
    assert (
        kinds_not_held(held_against(fresh), lines_in_force(world.association_id)) == ()
    )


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
