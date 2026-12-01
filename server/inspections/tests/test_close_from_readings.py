"""What `close_violation` gained with the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md, "Commands", and criterion 20):
`finding_waits`, for a cure while a proposed finding of the violation's
kind waits on a later photograph of the home; `from_readings`, the field
the runner's proposals set; and `premise_changed`, for an approval of
such a proposal once what it rested on has changed.

Each cause is made alone, and each is held to the code the handler's
order gives it. What a proposal rests on is one function,
`why_no_closing_from_readings`, which is held here on a table of cases.

The rounds are walked on Wednesdays: 2025-02-12, 2025-03-12 and
2025-04-09. The trash containers' line has Monday as its pickup day
until a test says otherwise; with Thursday, a Wednesday is the day before
it. Every test is rolled back.
"""

import datetime
import hashlib
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from actions.execute import CommandOutcome, payload_sha256
from actions.models import CommandResult, Proposal
from actions.registry import registered_commands
from actions.tests.world import World, audit_entry_of
from audit.models import AuditEntry
from conftest import executed, run_command
from inspections import rules
from inspections.models import (
    InspectionPhotograph,
    Violation,
    ViolationClosing,
    ViolationClosingProposal,
)
from inspections.status import CLOSING_COMMAND, waiting_proposals
from inspections.tests.reading import document
from inspections.tests.readings_support import (
    approve,
    approved,
    closing_payload,
    log_closing,
    log_reading,
    propose_closing,
    propose_finding,
    read_with_findings,
    rejected,
    rules_held,
    second_agent,
)
from inspections.tests.support import (
    CLOSE,
    LAWN,
    TRASH,
    VEHICLES,
    WITHDRAW,
    added,
    inspection_rows,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)

# Wednesdays.
FEBRUARY = "2025-02-12"
MARCH = "2025-03-12"
APRIL = "2025-04-09"
# The Thursday after the round of March: the pickup day once the line is
# recorded again with Thursday.
THURSDAY_ROUND = "2025-03-13"
MONDAY, THURSDAY = 0, 3

# The id of no row, and the two ids of the stored call written out below.
STORED_VIOLATION = "01960000-0000-7000-8000-0000000000b1"
STORED_PHOTOGRAPH = "01960000-0000-7000-8000-0000000000b2"


@dataclass
class Ground:
    """Three rule lines in force and the rounds of February and March,
    for the fixture's first association."""

    world: World
    february: UUID
    march: UUID

    def photograph(self, round_id: UUID, unit_id: UUID) -> UUID:
        """A photograph of a home in a round: a file no earlier call of
        the test added."""
        content = png(tail=f"photograph {self.world.number()}".encode())
        return added(system(self.world), round_id, unit_id, content)


@dataclass(frozen=True)
class Case:
    """A violation first seen in February, the photograph of its home in
    March, and what the runner left of them."""

    unit_id: UUID
    kind: str
    violation_id: UUID
    sighting: UUID
    later: UUID
    # The runner's proposal to close the violation from `later`, or None.
    proposal_id: UUID | None


def _ground(world: World) -> Ground:
    record_rule(world, LAWN)
    record_rule(world, TRASH, pickup_weekday=MONDAY)
    record_rule(world, VEHICLES, section_number="2")
    return Ground(
        world=world,
        february=start_round(world, FEBRUARY),
        march=start_round(world, MARCH),
    )


def _case(
    ground: Ground, kind: str = LAWN, *, read: bool = True, proposed: bool = True
) -> Case:
    """A violation of a kind on a home of its own, first seen in
    February, and a photograph of that home in March. With `read`, the
    agent read the March photograph against the lines in force and found
    nothing; with `proposed`, the runner proposed closing the violation
    from it, and the system logged that it did."""
    world = ground.world
    unit_id = world.fresh_unit()
    sighting = ground.photograph(ground.february, unit_id)
    found = record_finding(world, sighting, kind, "What was seen in February.")
    assert found["opened"] is True
    violation_id = UUID(found["violation_id"])
    later = ground.photograph(ground.march, unit_id)
    if read:
        log_reading(world, later)
    proposal_id = None
    if proposed:
        proposal_id = propose_closing(world, violation_id, later)
        log_closing(world, violation_id, later, proposal_id)
    return Case(unit_id, kind, violation_id, sighting, later, proposal_id)


def _violation(case: Case) -> Violation:
    return Violation.objects.get(pk=case.violation_id)


def _photograph(photograph_id: UUID) -> InspectionPhotograph:
    return InspectionPhotograph.objects.select_related("round").get(pk=photograph_id)


def _by_hand(world: World, case: Case, photograph_id: UUID) -> CommandOutcome:
    """A person's own cure by a photograph, with no `from_readings`."""
    return run_command(
        CLOSE,
        closing_payload(case.violation_id, photograph_id, from_readings=False),
        world.admin,
    )


def _refused(outcome: CommandOutcome, code: str) -> None:
    assert (outcome.outcome, outcome.error_code, outcome.result) == (
        "rejected_invalid",
        code,
        None,
    ), (code, outcome)


def _rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the fifteen tables."""
    rows = inspection_rows()
    assert len(rows) == 15 and "violation_closing_proposal" in rows
    return rows


def _approval_is_refused(world: World, case: Case, code: str) -> None:
    """An admin's approval of the case's proposal is refused with that
    code, writes no row of the fifteen tables, and leaves the proposal
    waiting and the violation open."""
    assert case.proposal_id is not None
    before = _rows()
    _refused(approve(world, case.proposal_id), code)
    assert _rows() == before, code
    assert Proposal.objects.get(pk=case.proposal_id).status == "pending"
    assert not ViolationClosing.objects.filter(violation_id=case.violation_id).exists()


def _closed_by_hand(world: World, case: Case) -> None:
    """The same violation and the same photograph, sent by a person with
    no `from_readings`, are carried out: such a call asks nothing of what
    a proposal rested on."""
    outcome = _by_hand(world, case, case.later)
    assert outcome.outcome == "executed", outcome
    closing = ViolationClosing.objects.get(violation_id=case.violation_id)
    assert (closing.reason, closing.photograph_id) == ("cured", case.later)


# --- An approval that is carried out ----------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("kind", [LAWN, TRASH, VEHICLES])
def test_an_approval_is_carried_out_where_what_it_rested_on_still_holds(
    world: World, kind: str
) -> None:
    """protects=criterion 20: a person who approves a proposed closing
    closes the violation as put right by the photograph the proposal
    names, as that person, though the proposal itself waits and its
    record is there when the handler asks;
    fails_when=the approval of a proposal that holds `from_readings` is
    refused where the photograph's round is the latest later round of the
    home, its one photograph was read against the lines that stand and
    never had a proposal of the kind, and, for trash containers, the day
    is neither the pickup day nor the day before; the closing is not a
    cure by that photograph with the approver as the one who closed it;
    the proposal does not become approved; or the stored proposal and the
    entry of the stored command's own execution do not hold
    `from_readings`;
    no_claim=one home with one later photograph, for each of the three
    kinds; the proposal is the fixture's agent's own call, with the
    record the system logs beside it.
    """
    ground = _ground(world)
    case = _case(ground, kind)
    assert case.proposal_id is not None
    # It waits, and its record is there.
    (waits,) = waiting_proposals(CLOSING_COMMAND, violation_id=case.violation_id)
    assert (waits.id, waits.payload) == (
        case.proposal_id,
        closing_payload(case.violation_id, case.later),
    )
    assert waits.payload["from_readings"] is True
    assert ViolationClosingProposal.objects.filter(
        violation_id=case.violation_id, photograph_id=case.later
    ).exists()
    assert (
        rules.why_no_closing_from_readings(_violation(case), _photograph(case.later))
        is None
    )

    outcome = approve(world, case.proposal_id, world.actors["manager"])
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    closing = ViolationClosing.objects.get(pk=outcome.result["result"]["closing_id"])
    assert (
        closing.violation_id,
        closing.reason,
        closing.photograph_id,
        closing.note,
        closing.closed_by_type,
        closing.closed_by_id,
    ) == (
        case.violation_id,
        "cured",
        case.later,
        "",
        "staff",
        world.staff_ids["manager"],
    )
    assert Proposal.objects.get(pk=case.proposal_id).status == "approved"
    # The entry the stored command's own execution wrote holds the field.
    own = AuditEntry.objects.get(
        command_name=CLOSE, proposal_id=case.proposal_id, outcome="executed"
    )
    assert own.payload == closing_payload(case.violation_id, case.later)
    # A second approval finds the proposal decided.
    _refused(approve(world, case.proposal_id), "proposal_not_pending")


# --- An approval that is refused --------------------------------------------------


def _another_photograph_not_read(ground: Ground, case: Case) -> None:
    ground.photograph(ground.march, case.unit_id)


def _a_later_round(ground: Ground, case: Case) -> None:
    april = start_round(ground.world, APRIL)
    log_reading(ground.world, ground.photograph(april, case.unit_id))


def _the_line_recorded_again(ground: Ground, case: Case) -> None:
    """The same section and, for trash containers, the same pickup day:
    another row with the same words."""
    world = ground.world
    if case.kind == TRASH:
        record_rule(world, TRASH, pickup_weekday=MONDAY)
    elif case.kind == VEHICLES:
        record_rule(world, VEHICLES, section_number="2")
    else:
        record_rule(world, LAWN)


def _the_words_replaced(ground: Ground, case: Case) -> None:
    """An amendment that replaces the section the three lines cite, or
    for vehicles the second: the line stays and its words change."""
    world = ground.world
    number = "2" if case.kind == VEHICLES else "1"
    document(
        world,
        "amendment",
        "Second Amendment to Declaration of Alder Association 1",
        "2025-03-20",
        [(number, "Upkeep", "Each home is kept as its neighbours keep theirs.")],
        amends=world.company.document_id,
    )


def _the_line_no_longer_in_force(ground: Ground, case: Case) -> None:
    world = ground.world
    record_rule(
        world,
        case.kind,
        section_number="2" if case.kind == VEHICLES else "1",
        pickup_weekday=MONDAY if case.kind == TRASH else None,
        in_force=False,
    )


def _a_rejected_proposal_of_the_kind(ground: Ground, case: Case) -> None:
    world = ground.world
    proposal_id = propose_finding(
        world, case.later, case.kind, agent=second_agent(world)
    )
    rejected(world, proposal_id)


PREMISES = {
    "a photograph of the home added to that round and not read": (
        _another_photograph_not_read
    ),
    "a later round that holds a photograph of the home": _a_later_round,
    "the line recorded again": _the_line_recorded_again,
    "the words replaced by an amendment": _the_words_replaced,
    "the line no longer in force": _the_line_no_longer_in_force,
    "a rejected proposal of the kind on the photograph": (
        _a_rejected_proposal_of_the_kind
    ),
}


@pytest.mark.django_db
@pytest.mark.parametrize("cause", sorted(PREMISES))
@pytest.mark.parametrize("kind", [LAWN, TRASH, VEHICLES])
def test_an_approval_is_refused_once_what_it_rested_on_has_changed(
    world: World, cause: str, kind: str
) -> None:
    """protects=criterion 20 and inspection rule 23: an approval of a
    proposed closing is held to everything the proposal rested on, when
    the person presses: the readings of the home's latest later round,
    held against the line and the words that stand;
    fails_when=after one of these causes, alone, the approval is carried
    out, or is refused with another code than `premise_changed`: a
    photograph of the home added to that round and not read; a later
    round that holds a photograph of the home; the kind's line recorded
    again, though with the same words; the cited section's words replaced
    by an amendment; the line no longer in force; a proposal of the kind
    on the photograph, by another agent, that was rejected. Or a refused
    approval writes a row of the fifteen tables or decides the proposal;
    a staff member's own call that holds the field is not refused the
    same way; or the same violation and photograph, sent with no
    `from_readings`, are not carried out;
    no_claim=each cause alone, for each of the three kinds; the cause is
    made after the proposal, so before it the approval would have been
    carried out, which the test before this one shows.
    """
    ground = _ground(world)
    case = _case(ground, kind)
    assert (
        rules.why_no_closing_from_readings(_violation(case), _photograph(case.later))
        is None
    )
    PREMISES[cause](ground, case)

    _approval_is_refused(world, case, "premise_changed")
    # Through any door: a staff member's own call that holds the field.
    before = _rows()
    _refused(
        run_command(CLOSE, closing_payload(case.violation_id, case.later), world.admin),
        "premise_changed",
    )
    assert _rows() == before
    # A call without the field asks none of it.
    _closed_by_hand(world, case)
    assert case.proposal_id is not None
    _refused(approve(world, case.proposal_id), "already_closed")


@pytest.mark.django_db
def test_each_other_cause_is_refused_with_the_code_the_handlers_order_gives_it(
    world: World,
) -> None:
    """protects=criterion 20: what stops an approval says what a person
    can do about it: a finding that waits is decided first, a finding
    recorded since is a sighting of the violation, and a pickup day
    recorded since makes the round's day one on which the rule lets the
    containers stand out;
    fails_when=the approval is refused as anything but `finding_waits`
    while a proposal of the kind waits on the photograph, and as anything
    but `premise_changed` once that proposal was rejected; as anything
    but `still_seen` once a finding of the kind was recorded on the
    photograph; as anything but `not_later` once a finding of the kind
    was recorded on another photograph of the home in that round, which
    the open violation takes as its last sighting; or as anything but
    `pickup_day` once the trash containers' line was recorded again with
    a pickup day that makes the round's day the day before it; or a
    refused approval writes a row or decides the proposal;
    no_claim=each cause alone, on a case of its own; a proposal of
    another kind, and a finding of another kind, stop nothing, which the
    last lines show.
    """
    ground = _ground(world)

    # A proposal of the kind that still waits, and then is rejected.
    case = _case(ground)
    waits = propose_finding(world, case.later, LAWN, agent=second_agent(world))
    _approval_is_refused(world, case, "finding_waits")
    rejected(world, waits)
    _approval_is_refused(world, case, "premise_changed")

    # A finding of the kind recorded since on the photograph itself.
    case = _case(ground)
    record_finding(world, case.later, LAWN, "Still not mown in March.")
    _approval_is_refused(world, case, "still_seen")

    # A finding of the kind recorded since on another photograph of the
    # home in that round: the violation's last sighting is of March now.
    case = _case(ground)
    other = ground.photograph(ground.march, case.unit_id)
    log_reading(world, other)
    found = record_finding(world, other, LAWN, "Still not mown in March.")
    assert (found["opened"], UUID(found["violation_id"])) == (False, case.violation_id)
    _approval_is_refused(world, case, "not_later")

    # A pickup day recorded since: Thursday, and March 12 is a Wednesday.
    case = _case(ground, TRASH)
    record_rule(world, TRASH, pickup_weekday=THURSDAY)
    _approval_is_refused(world, case, "pickup_day")

    # Another kind stops nothing: a proposal of a finding for vehicles
    # that waits on the photograph, and a finding for vehicles on it.
    case = _case(ground)
    propose_finding(world, case.later, VEHICLES, "A trailer stands on the driveway.")
    assert case.proposal_id is not None
    assert approve(world, case.proposal_id).outcome == "executed"
    case = _case(ground)
    record_finding(world, case.later, VEHICLES, "A trailer stands on the driveway.")
    assert case.proposal_id is not None
    assert approve(world, case.proposal_id).outcome == "executed"


# --- A finding that waits ---------------------------------------------------------


@pytest.mark.django_db
def test_a_cure_waits_for_a_proposed_finding_of_its_kind_on_a_later_photograph(
    world: World,
) -> None:
    """protects=criterion 20: a violation is not closed as put right
    while a proposed finding of its kind waits on a later photograph of
    its home, by hand and through an approval alike: that finding,
    approved, would be a sighting of the very violation;
    fails_when=a person's own cure, or the approval of a proposed cure
    with or without `from_readings`, is carried out or refused as
    anything but `finding_waits` while such a proposal waits, whoever
    made it and whichever later photograph of the home it is on; a
    proposal of another kind, on a photograph of another home, or on a
    photograph of a round that is not later than the last sighting's,
    refuses a cure; a closing as withdrawn is refused for it; a refused
    call writes a row; or the cure is not carried out once the proposal
    was rejected;
    no_claim=the lawn's violations of homes of their own; a finding that
    was approved is a sighting, which the test before this one holds.
    """
    ground = _ground(world)
    april = start_round(world, APRIL)
    other_agent = second_agent(world)

    # By hand, on the photograph named and on another later one.
    case = _case(ground, proposed=False)
    waits = propose_finding(world, case.later, LAWN, agent=other_agent)
    before = _rows()
    _refused(_by_hand(world, case, case.later), "finding_waits")
    assert _rows() == before
    later_still = ground.photograph(april, case.unit_id)
    _refused(_by_hand(world, case, later_still), "finding_waits")
    rejected(world, waits)
    elsewhere = propose_finding(world, later_still, LAWN)
    _refused(_by_hand(world, case, case.later), "finding_waits")
    rejected(world, elsewhere)
    assert _by_hand(world, case, later_still).outcome == "executed"

    # Through an approval, of a proposal with the field and of one
    # without it.
    for from_readings in (True, False):
        case = _case(ground, proposed=False)
        closing = propose_closing(world, case.violation_id, case.later, from_readings)
        waits = propose_finding(world, case.later, LAWN, agent=other_agent)
        before = _rows()
        _refused(approve(world, closing), "finding_waits")
        assert _rows() == before
        assert Proposal.objects.get(pk=closing).status == "pending"
        rejected(world, waits)
        # With the field, the rejected proposal has changed what the
        # closing rested on; without it nothing more is asked.
        if from_readings:
            _refused(approve(world, closing), "premise_changed")
        else:
            assert approve(world, closing).outcome == "executed"

    # What does not make a cure wait.
    case = _case(ground, proposed=False)
    other_home = _case(ground, proposed=False)
    propose_finding(world, case.later, VEHICLES, "A trailer stands on the driveway.")
    propose_finding(world, other_home.later, LAWN)
    propose_finding(world, case.sighting, LAWN)
    assert rules.finding_waits_later(_violation(case), _february()) is None
    assert _by_hand(world, case, case.later).outcome == "executed"
    assert rules.finding_waits_later(_violation(other_home), _february()) == (
        other_home.later
    )

    # A closing as withdrawn waits for nothing.
    case = _case(ground, proposed=False)
    propose_finding(world, case.later, LAWN)
    withdrawn = run_command(
        CLOSE,
        {
            "violation_id": str(case.violation_id),
            "reason": "withdrawn",
            "note": "Recorded by mistake.",
        },
        world.admin,
    )
    assert withdrawn.outcome == "executed", withdrawn


def _february() -> datetime.date:
    return datetime.date.fromisoformat(FEBRUARY)


@pytest.mark.django_db
def test_the_two_new_refusals_stand_in_the_handlers_order(world: World) -> None:
    """protects=criterion 20: the refusals of a cure come in one order,
    `already_closed`, `withdrawn`, `wrong_home`, `still_seen`,
    `finding_waits`, `not_later`, `pickup_day` and, last,
    `premise_changed`, so that a call two of them stop is told the one a
    person meets first;
    fails_when=a cure by a photograph that still shows the condition,
    while a proposal of the kind waits on a later photograph, is refused
    as anything but `still_seen`; a cure by a photograph that is not
    later, while such a proposal waits, as anything but `finding_waits`,
    and once it was rejected as anything but `not_later`; a cure of
    trash containers by a photograph of the pickup day, while a proposal
    waits on it, as anything but `finding_waits`, and once it was
    rejected as anything but `pickup_day`; a call that holds
    `from_readings` and names a photograph of another home as anything
    but `wrong_home`, a withdrawn one as anything but `withdrawn`, one
    that is not later as anything but `not_later`, one of the pickup day
    that was not read as anything but `pickup_day`, and one that was not
    read as anything but `premise_changed`; or a closed violation as
    anything but `already_closed`;
    no_claim=each pair on rows of its own; the order of the first
    piece's six among themselves is `test_close.py`'s.
    """
    ground = _ground(world)
    april = start_round(world, APRIL)
    thursday = start_round(world, THURSDAY_ROUND)
    record_rule(world, TRASH, pickup_weekday=THURSDAY)

    def cure(case: Case, photograph_id: UUID, from_readings: bool = False) -> str:
        outcome = run_command(
            CLOSE,
            closing_payload(case.violation_id, photograph_id, from_readings),
            world.admin,
        )
        assert outcome.outcome == "rejected_invalid", outcome
        assert outcome.error_code is not None
        return outcome.error_code

    # `still_seen` before `finding_waits`: March holds a second sighting,
    # and a proposal waits on the photograph of April.
    case = _case(ground, read=False, proposed=False)
    record_finding(world, case.later, LAWN, "Still not mown in March.")
    of_april = ground.photograph(april, case.unit_id)
    waits = propose_finding(world, of_april, LAWN)
    assert cure(case, case.later) == "still_seen"
    # `finding_waits` before `not_later`: the photograph of February is
    # not later than the sighting of March.
    assert cure(case, case.sighting) == "still_seen"
    second_of_february = ground.photograph(ground.february, case.unit_id)
    assert cure(case, second_of_february) == "finding_waits"
    assert cure(case, second_of_february, from_readings=True) == "finding_waits"
    rejected(world, waits)
    assert cure(case, second_of_february) == "not_later"
    # `not_later` before `premise_changed`.
    assert cure(case, second_of_february, from_readings=True) == "not_later"

    # `finding_waits` before `pickup_day`: trash containers, and a
    # photograph of the pickup day on which a proposal waits.
    case = _case(ground, TRASH, read=False, proposed=False)
    of_thursday = ground.photograph(thursday, case.unit_id)
    waits = propose_finding(world, of_thursday, TRASH, "Two bins stand at the curb.")
    assert cure(case, of_thursday) == "finding_waits"
    rejected(world, waits)
    assert cure(case, of_thursday) == "pickup_day"
    # `pickup_day` before `premise_changed`: it was not read either.
    assert cure(case, of_thursday, from_readings=True) == "pickup_day"
    # The day before the pickup day, too: the round of March.
    assert cure(case, case.later, from_readings=True) == "pickup_day"

    # `premise_changed` is the last: before it, a withdrawn photograph
    # and one of another home.
    case = _case(ground, read=False, proposed=False)
    other_home = _case(ground, read=False, proposed=False)
    assert cure(case, case.later, from_readings=True) == "premise_changed"
    assert cure(case, other_home.later, from_readings=True) == "wrong_home"
    gone = ground.photograph(april, case.unit_id)
    executed(
        WITHDRAW,
        {"photograph_id": str(gone), "why": "Added by mistake."},
        world.admin,
    )
    assert cure(case, gone, from_readings=True) == "withdrawn"
    # And a closed violation, whatever else holds.
    assert _by_hand(world, case, case.later).outcome == "executed"
    assert cure(case, case.later, from_readings=True) == "already_closed"
    assert cure(case, other_home.later, from_readings=True) == "already_closed"


# --- What a proposal rests on -----------------------------------------------------


@pytest.mark.django_db
def test_what_a_closing_from_the_readings_rests_on(world: World) -> None:
    """protects=inspection rule 23: a closing is proposed, and approved,
    only from readings that read every photograph of the home in its
    latest later round, against the line and the words that stand, with
    no proposal of the kind ever made on one of them, and for trash
    containers on a day when the rule lets nothing stand out;
    fails_when=`why_no_closing_from_readings` gives anything but none
    where all four hold, for a reading that found nothing and for one
    that proposed a finding of another kind; anything but
    `not_latest_round` for a photograph of an earlier later round, of
    the last sighting's own round or of no later round at all; anything
    but `not_read` where a photograph of the round has no reading or one
    that handed it to a person, the photograph named or another;
    anything but `rule_changed` where a reading has no row for the kind,
    was held against another line, or against other words; anything but
    `proposed_before` where a photograph of the round has ever had a
    proposal of the kind, pending, approved or rejected; or anything but
    `pickup_day` for trash containers on the pickup day or the day
    before it; or the five are not asked in that order; or a withdrawn
    photograph of the round counts;
    no_claim=the function alone, on cases of their own, with no closing
    proposed; the handler's own order around it is the tests' above.
    """
    ground = _ground(world)

    def why(case: Case, photograph_id: UUID | None = None) -> str | None:
        return rules.why_no_closing_from_readings(
            _violation(case), _photograph(photograph_id or case.later)
        )

    assert (
        rules.NOT_LATEST_ROUND,
        rules.NOT_READ,
        rules.RULE_CHANGED,
        rules.PROPOSED_BEFORE,
        rules.PICKUP_DAY,
    ) == (
        "not_latest_round",
        "not_read",
        "rule_changed",
        "proposed_before",
        "pickup_day",
    )

    # All four hold: for each kind, and for a reading that proposed a
    # finding of another kind.
    for kind in (LAWN, TRASH, VEHICLES):
        assert why(_case(ground, kind, proposed=False)) is None, kind
    case = _case(ground, read=False, proposed=False)
    read_with_findings(world, case.later, (VEHICLES,))
    assert why(case) is None
    # Two photographs of the home in the round, both read: either names
    # the round.
    second = ground.photograph(ground.march, case.unit_id)
    log_reading(world, second)
    assert why(case) is None and why(case, second) is None
    assert [one.id for one in _latest(case)] == [second, case.later]

    # Not the latest later round.
    case = _case(ground, proposed=False)
    assert why(case, case.sighting) == "not_latest_round"
    april = start_round(world, APRIL)
    of_april = ground.photograph(april, case.unit_id)
    assert why(case) == "not_latest_round"
    assert why(case, of_april) == "not_read"
    log_reading(world, of_april)
    assert why(case, of_april) is None
    assert [one.id for one in _latest(case)] == [of_april]
    # A withdrawn photograph of a later round is in none.
    executed(
        WITHDRAW,
        {"photograph_id": str(of_april), "why": "Added by mistake."},
        world.admin,
    )
    assert why(case) is None
    assert [one.id for one in _latest(case)] == [case.later]
    # No later round at all.
    lonely = _case(ground, proposed=False)
    executed(
        WITHDRAW,
        {"photograph_id": str(lonely.later), "why": "Added by mistake."},
        world.admin,
    )
    assert _latest(lonely) == []
    assert why(lonely, lonely.sighting) == "not_latest_round"

    # Not read: no reading, a reading that handed it over, another
    # photograph of the round.
    case = _case(ground, read=False, proposed=False)
    assert why(case) == "not_read"
    log_reading(world, case.later, "declined")
    assert why(case) == "not_read"
    case = _case(ground, proposed=False)
    unread = ground.photograph(ground.march, case.unit_id)
    assert why(case) == "not_read" and why(case, unread) == "not_read"
    log_reading(world, unread, "wrong_number", number_seen="77")
    assert why(case) == "not_read"

    # The rule: no row for the kind, another line, other words.
    held = rules_held(world.association_id)
    case = _case(ground, read=False, proposed=False)
    log_reading(
        world, case.later, rules=[line for line in held if line["kind"] != LAWN]
    )
    assert why(case) == "rule_changed"
    case = _case(ground, read=False, proposed=False)
    other_words = [
        {**line, "text_sha256": "0" * 64} if line["kind"] == LAWN else line
        for line in held
    ]
    log_reading(world, case.later, rules=other_words)
    assert why(case) == "rule_changed"
    # `not_read` is asked before `rule_changed`, and `rule_changed`
    # before `proposed_before`.
    rejected(world, propose_finding(world, case.later, LAWN))
    assert why(case) == "rule_changed"
    ground.photograph(ground.march, case.unit_id)
    assert why(case) == "not_read"

    # A proposal of the kind, pending or rejected. One that was approved
    # is the next test's.
    for decide in ("pending", "rejected"):
        case = _case(ground, proposed=False)
        assert why(case) is None
        proposal_id = propose_finding(world, case.later, LAWN)
        if decide == "rejected":
            rejected(world, proposal_id)
        assert why(case) == "proposed_before", decide
    # On another photograph of the round, too, and not of another kind.
    case = _case(ground, proposed=False)
    second = ground.photograph(ground.march, case.unit_id)
    log_reading(world, second)
    rejected(world, propose_finding(world, second, VEHICLES, "A trailer."))
    assert why(case) is None
    rejected(world, propose_finding(world, second, LAWN))
    assert why(case) == "proposed_before"

    # Trash containers: the pickup day and the day before it. Thursday is
    # recorded as the pickup day, and the readings are of that line.
    record_rule(world, TRASH, pickup_weekday=THURSDAY)
    case = _case(ground, TRASH, proposed=False)
    assert why(case) == "pickup_day"
    thursday = start_round(world, THURSDAY_ROUND)
    of_thursday = ground.photograph(thursday, case.unit_id)
    log_reading(world, of_thursday)
    assert why(case, of_thursday) == "pickup_day"
    # `proposed_before` is asked before `pickup_day`.
    rejected(world, propose_finding(world, of_thursday, TRASH, "Two bins."))
    assert why(case, of_thursday) == "proposed_before"
    # The lawn of the same days is held to no pickup day.
    lawn = _case(ground, proposed=False)
    assert why(lawn) is None


def _latest(case: Case) -> list[InspectionPhotograph]:
    return rules.latest_later_round(_violation(case), _february())


@pytest.mark.django_db
def test_a_proposal_that_was_approved_bars_a_closing_as_one_that_waits(
    world: World,
) -> None:
    """protects=inspection rule 23: a closing rests on no photograph the
    agent ever proposed the kind on: one whose proposal was approved and
    whose finding was then taken back bars it as a pending or a rejected
    one does;
    fails_when=`why_no_closing_from_readings` gives none for a round one
    of whose photographs had a proposal of the kind that was approved,
    after the finding was taken back and its violation closed as
    withdrawn, or gives another name than `proposed_before`;
    no_claim=one home with two violations of the lawn, one after the
    other: the first is closed as withdrawn before the proposal on the
    March photograph is approved, so that the finding opens a second,
    which is closed as withdrawn in its turn; the closing asked about is
    of a third, opened by hand on the February round's second
    photograph.
    """
    ground = _ground(world)
    case = _case(ground, read=False, proposed=False)
    # The agent read March and proposed the lawn; a person approved it,
    # which added a sighting to the case's violation, and then took the
    # whole violation back.
    _, proposals = read_with_findings(world, case.later)
    found = approved(world, proposals[LAWN])
    assert UUID(found["violation_id"]) == case.violation_id
    executed(
        CLOSE,
        {
            "violation_id": str(case.violation_id),
            "reason": "withdrawn",
            "note": "Recorded by mistake.",
        },
        world.admin,
    )
    # A new violation of the home, seen in February on another photograph.
    again = record_finding(
        world, ground.photograph(ground.february, case.unit_id), LAWN, "Seen anew."
    )
    assert again["opened"] is True
    violation = Violation.objects.get(pk=again["violation_id"])
    assert Proposal.objects.get(pk=proposals[LAWN]).status == "approved"
    assert (
        rules.why_no_closing_from_readings(violation, _photograph(case.later))
        == "proposed_before"
    )


# --- The field --------------------------------------------------------------------


def test_the_payload_holds_the_field_only_where_it_is_true() -> None:
    """protects=criterion 20 and due day rule 3: every call of
    `close_violation` stored before the field keeps its hash, the two
    the world's loader has stored on every copy among them, and a
    withdrawn violation rests on no reading;
    fails_when=a payload that does not hold `from_readings`, or holds it
    false, dumps the name; the payload the world's loader sends for a
    closing, with the two ids written out here, dumps anything but its
    four names as `main` dumped them, or hashes to another digest than
    the one `main` stored for it; a withdrawal's does; a payload that
    holds the field true does not dump it, or hashes as one without it;
    a payload that holds it with the reason `withdrawn` is valid; or the
    field takes anything but a boolean;
    no_claim=the two digests were worked out apart from the payload's
    class, as the SHA-256 of the canonical text written out here, and
    were seen equal to what `main`'s own file of the command gives, in a
    copy, at `0e17a63`. No database is asked.
    """
    payload = registered_commands()[CLOSE].Payload
    # What `world/inspections_load.py` sends for a closing: three names.
    loaders = {
        "violation_id": STORED_VIOLATION,
        "reason": "cured",
        "photograph_id": STORED_PHOTOGRAPH,
    }
    as_stored = {**loaders, "note": ""}
    canonical = (
        '{"note":"","photograph_id":"01960000-0000-7000-8000-0000000000b2",'
        '"reason":"cured","violation_id":"01960000-0000-7000-8000-0000000000b1"}'
    )
    digest = "b938fa738c331aff6613b98cef793ef28de64bf1138033b4318d692481d9075f"
    for sent in (loaders, as_stored, {**loaders, "from_readings": False}):
        dumped = payload.model_validate(sent).model_dump(mode="json")
        assert dumped == as_stored, sent
        assert payload_sha256(dumped) == digest, sent
    assert hashlib.sha256(canonical.encode()).hexdigest() == digest

    withdrawal = {
        "violation_id": STORED_VIOLATION,
        "reason": "withdrawn",
        "note": "Recorded by mistake.",
    }
    dumped = payload.model_validate(withdrawal).model_dump(mode="json")
    assert dumped == {**withdrawal, "photograph_id": None}
    assert payload_sha256(dumped) == (
        "6ac751f01ebf321f5a3e6b9235c1b5ad9f1aaedf4b6cc96a8d42889850b7d8fa"
    )

    # With the field true it is stored, and the call is another call.
    proposed = payload.model_validate({**loaders, "from_readings": True})
    assert proposed.model_dump(mode="json") == {**as_stored, "from_readings": True}
    assert payload_sha256(proposed.model_dump(mode="json")) != digest
    assert closing_payload(STORED_VIOLATION, STORED_PHOTOGRAPH) == {
        **as_stored,
        "from_readings": True,
    }

    # A withdrawn violation rests on no reading.
    with pytest.raises(ValidationError, match="from_readings_not_allowed"):
        payload.model_validate({**withdrawal, "from_readings": True})
    assert payload.model_validate({**withdrawal, "from_readings": False})
    for odd in ("yes please", 2, None, [True]):
        with pytest.raises(ValidationError):
            payload.model_validate({**loaders, "from_readings": odd})


@pytest.mark.django_db
def test_a_stored_call_without_the_field_keeps_its_hash_and_replays(
    world: World,
) -> None:
    """protects=criterion 20: a call of `close_violation` the world's
    loader stored before the field is the same call after it: its stored
    hash is the hash of its four names, and sent again under its key it
    is a replay and no mismatch;
    fails_when=the hash `command_result` holds for a closing sent as the
    loader sends one, by the system actor, with three names, is not the
    hash of those three and an empty note; the same payload sent again
    under the same key is refused as a mismatch or carried out a second
    time; or a refused withdrawal with the field stores anything of a
    closing;
    no_claim=one closing as put right, sent as `inspections_load.py`
    builds one; the digest of a stored call on a copy of `main` is held,
    for two ids written out, by the test before this one.
    """
    ground = _ground(world)
    case = _case(ground, read=False, proposed=False)
    sent = {
        "violation_id": str(case.violation_id),
        "reason": "cured",
        "photograph_id": str(case.later),
    }
    key = "world:assoc-001:closing:1"
    first = run_command(CLOSE, sent, system(world), key)
    assert first.outcome == "executed", first
    stored = CommandResult.objects.get(idempotency_key=key)
    assert stored.payload_sha256 == payload_sha256({**sent, "note": ""})
    assert audit_entry_of(first).payload == {**sent, "note": ""}
    again = run_command(CLOSE, sent, system(world), key)
    assert (again.outcome, again.replayed, again.result) == (
        "executed",
        True,
        first.result,
    )
    assert ViolationClosing.objects.filter(violation_id=case.violation_id).count() == 1

    # A withdrawal with the field is not valid, and closes nothing.
    other = _case(ground, read=False, proposed=False)
    refused = run_command(
        CLOSE,
        {
            "violation_id": str(other.violation_id),
            "reason": "withdrawn",
            "note": "Recorded by mistake.",
            "from_readings": True,
        },
        world.admin,
    )
    assert (refused.outcome, refused.error_code) == (
        "rejected_invalid",
        "validation_error",
    )
    assert refused.detail is not None and "from_readings_not_allowed" in refused.detail
    assert not ViolationClosing.objects.filter(violation_id=other.violation_id).exists()
