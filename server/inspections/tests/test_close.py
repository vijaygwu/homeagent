"""`close_violation` (docs/specs/m4-7-1-inspections.md, "Commands" and
criterion 14): a violation is put right by a later photograph of its home
or is withdrawn with a reason; the six refusals, each alone and in the
spec's order; the payloads that are not valid; and that a closed
violation takes no notice and no second closing.

What is later goes by a round's day. 2025-03-13 is a Thursday, the pickup
day `record_rule` gives trash containers unless told otherwise, and
2025-03-12 is the day before it. The last test holds the three commands
of this part to no clock.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor, CommandContext
from actions.execute import CommandOutcome
from actions.registry import CommandError, registered_commands
from actions.tests.world import World, audit_entry_of
from conftest import executed, run_command
from inspections.models import ViolationClosing
from inspections.tests.support import (
    CLOSE,
    FINDING,
    LAWN,
    NOTICE,
    TRASH,
    VEHICLES,
    WITHDRAW,
    added,
    close_as_cured,
    close_as_withdrawn,
    inspection_rows,
    make_notice,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)

# The days of the rounds. February 12 and March 12 are Wednesdays.
FEBRUARY = "2025-02-12"
TUESDAY = "2025-03-11"
WEDNESDAY = "2025-03-12"
THURSDAY = "2025-03-13"
FRIDAY = "2025-03-14"
SUNDAY = "2025-03-16"
MONDAY = "2025-03-17"
NEXT_TUESDAY = "2025-03-18"
APRIL = "2025-04-09"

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


def _photograph(world: World, round_id: UUID, unit_id: UUID | None = None) -> UUID:
    """A photograph of the fixture's first home, or of another, in a
    round: a file no earlier call of the test added."""
    content = png(tail=f"photograph {world.number()}".encode())
    return added(system(world), round_id, unit_id or world.company.unit_ids[0], content)


def _cured(
    world: World, violation_id: UUID | str, photograph_id: UUID | str, note: str = ""
) -> CommandOutcome:
    """A staff member's call that closes a violation as put right,
    however it ends."""
    return run_command(
        CLOSE,
        {
            "violation_id": str(violation_id),
            "reason": "cured",
            "photograph_id": str(photograph_id),
            "note": note,
        },
        world.admin,
    )


def _withdrawn(
    world: World, violation_id: UUID | str, note: str = "Recorded by mistake."
) -> CommandOutcome:
    """A staff member's call that closes a violation as withdrawn,
    however it ends."""
    return run_command(
        CLOSE,
        {"violation_id": str(violation_id), "reason": "withdrawn", "note": note},
        world.admin,
    )


def _refused(outcome: CommandOutcome, code: str) -> None:
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), (
        code,
        outcome,
    )


def _not_put_right(
    world: World, violation_id: UUID | str, photograph_id: UUID, code: str
) -> None:
    """A closing as put right that must be refused with that code, and
    store nothing in any of the ten tables."""
    before = inspection_rows()
    _refused(_cured(world, violation_id, photograph_id), code)
    assert inspection_rows() == before, code


def _withdraw(world: World, photograph_id: UUID) -> None:
    executed(
        WITHDRAW,
        {"photograph_id": str(photograph_id), "why": "Added by mistake."},
        world.admin,
    )


def _violation(
    world: World, round_id: UUID, kind: str = LAWN, unit_id: UUID | None = None
) -> UUID:
    """A violation of a kind a finding opens on a new photograph of a
    home in a round: its id."""
    found = record_finding(world, _photograph(world, round_id, unit_id), kind)
    assert found["opened"] is True
    return UUID(found["violation_id"])


# --- A closing --------------------------------------------------------------------


@pytest.mark.django_db
def test_a_violation_is_closed_as_put_right_or_as_withdrawn(world: World) -> None:
    """protects=a violation ends in one of two ways, and the closing says
    which: put right, with the later photograph that shows it and
    whatever a person adds, or withdrawn, with the reason why and no
    photograph;
    fails_when=a closing is not carried out for a later photograph of the
    home or for a withdrawal with a reason; its row holds another
    violation, home, kind, reason, photograph, note or actor than the
    call gave; a closing as put right stores no photograph or one as
    withdrawn stores one; or the result holds anything but the closing's
    id;
    no_claim=three homes of one association and the lawn; who may call is
    another part's.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, WEDNESDAY)
    homes = (world.company.unit_ids[0], world.fresh_unit(), world.fresh_unit())
    violations = [_violation(world, february, LAWN, unit) for unit in homes]
    later = [_photograph(world, march, unit) for unit in homes[:2]]

    outcomes = (
        _cured(world, violations[0], later[0]),
        _cured(world, violations[1], later[1], "Mown on the second walk."),
        _withdrawn(world, violations[2], "The picture is of the house next door."),
    )
    expected = (
        ("cured", later[0], ""),
        ("cured", later[1], "Mown on the second walk."),
        ("withdrawn", None, "The picture is of the house next door."),
    )
    for outcome, violation_id, unit, (reason, photograph_id, note) in zip(
        outcomes, violations, homes, expected, strict=True
    ):
        assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
        assert outcome.result is not None
        assert set(outcome.result) == {"closing_id"}
        closing = ViolationClosing.objects.get(pk=outcome.result["closing_id"])
        assert (
            closing.violation_id,
            closing.unit_id,
            closing.kind,
            closing.reason,
            closing.photograph_id,
            closing.note,
            closing.closed_by_type,
            closing.closed_by_id,
        ) == (
            violation_id,
            unit,
            LAWN,
            reason,
            photograph_id,
            note,
            "staff",
            world.admin.id,
        )
    assert ViolationClosing.objects.count() == 3


@pytest.mark.django_db
def test_a_closed_violation_takes_no_notice_and_no_second_closing(
    world: World,
) -> None:
    """protects=criterion 14, `already_closed`: a violation is closed
    once and is never opened again: a closed one, put right or
    withdrawn, takes no second closing of either reason and no notice;
    fails_when=a second closing of a closed violation is carried out, or
    is refused with another code; a notice of it is carried out, or is
    refused with another code than `closed`; or a refused call stores a
    row;
    no_claim=two homes and the lawn, one violation put right and one
    withdrawn, each with a notice made before it was closed.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, WEDNESDAY)
    april = start_round(world, APRIL)
    neighbour = world.fresh_unit()
    put_right = _violation(world, february)
    taken_back = _violation(world, february, LAWN, neighbour)
    for violation_id in (put_right, taken_back):
        make_notice(world, violation_id, "2025-02-14", "2025-02-28")
    close_as_cured(world, put_right, _photograph(world, march))
    close_as_withdrawn(world, taken_back)
    spare = {
        put_right: _photograph(world, april),
        taken_back: _photograph(world, april, neighbour),
    }

    before = inspection_rows()
    for violation_id, photograph_id in spare.items():
        _refused(_cured(world, violation_id, photograph_id), "already_closed")
        _refused(_withdrawn(world, violation_id), "already_closed")
        for actor in (system(world), world.admin):
            notice = run_command(
                NOTICE,
                {
                    "violation_id": str(violation_id),
                    "notice_date": "2025-04-11",
                    "cure_by": "2025-04-25",
                },
                actor,
            )
            _refused(notice, "closed")
    assert inspection_rows() == before
    assert ViolationClosing.objects.count() == 2


# --- The refusals of a closing as put right ---------------------------------------


@pytest.mark.django_db
def test_a_withdrawn_photograph_shows_nothing_put_right(world: World) -> None:
    """protects=criterion 14, `withdrawn`: a photograph that was added by
    mistake and withdrawn is usable for nothing, so it closes no
    violation;
    fails_when=a closing as put right that names a withdrawn photograph
    is carried out, or is refused with another code, or stores a row; or
    a photograph of the same round that was not withdrawn is refused;
    no_claim=one home and the lawn.
    """
    record_rule(world, LAWN)
    violation_id = _violation(world, start_round(world, FEBRUARY))
    march = start_round(world, WEDNESDAY)
    gone = _photograph(world, march)
    kept = _photograph(world, march)
    _withdraw(world, gone)
    _not_put_right(world, violation_id, gone, "withdrawn")
    assert _cured(world, violation_id, kept).outcome == "executed"


@pytest.mark.django_db
def test_a_photograph_of_another_home_shows_nothing_put_right(world: World) -> None:
    """protects=criterion 14, `wrong_home`: a violation is put right by a
    photograph of its own home and of no other;
    fails_when=a closing as put right that names a later photograph of a
    neighbouring home, or of a home of the company's other association,
    is carried out, or is refused with another code, or stores a row;
    no_claim=the lawn, one neighbour and the home of the fixture's second
    association.
    """
    record_rule(world, LAWN)
    violation_id = _violation(world, start_round(world, FEBRUARY))
    march = start_round(world, WEDNESDAY)
    next_door = _photograph(world, march, world.fresh_unit())
    elsewhere = _photograph(
        world,
        start_round(world, WEDNESDAY, world.company.association_ids[1]),
        world.company.unit_ids[1],
    )
    _not_put_right(world, violation_id, next_door, "wrong_home")
    _not_put_right(world, violation_id, elsewhere, "wrong_home")
    assert _cured(world, violation_id, _photograph(world, march)).outcome == "executed"


@pytest.mark.django_db
def test_a_photograph_that_still_shows_it_closes_nothing(world: World) -> None:
    """protects=criterion 14, `still_seen`: a photograph that holds a
    finding of the violation's kind that was not taken back shows the
    breach and not its end, and this is said before `not_later`, which
    holds for such a photograph too, so that a person is told why;
    fails_when=a closing that names one of the violation's own
    sightings, the latest or an earlier one, is carried out, or is
    refused as `not_later`; a later photograph whose one finding of the
    kind was taken back is refused; or a later photograph that holds a
    finding of another kind is refused;
    no_claim=three homes: one with two sightings of the lawn, one whose
    later photograph holds a finding that was taken back, and one whose
    later photograph holds a finding of vehicles.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    february = start_round(world, FEBRUARY)
    march = start_round(world, WEDNESDAY)
    april = start_round(world, APRIL)

    first = _photograph(world, february)
    second = _photograph(world, march)
    violation_id = UUID(record_finding(world, first)["violation_id"])
    assert record_finding(world, second)["opened"] is False
    _not_put_right(world, violation_id, second, "still_seen")
    _not_put_right(world, violation_id, first, "still_seen")
    assert _cured(world, violation_id, _photograph(world, april)).outcome == "executed"

    # A finding that was taken back does not count: the photograph of
    # March held one, of a violation that was withdrawn, and then shows
    # the next violation, first seen in February, put right.
    taken_back_home = world.fresh_unit()
    of_march = _photograph(world, march, taken_back_home)
    mistaken = record_finding(world, of_march)
    close_as_withdrawn(world, mistaken["violation_id"])
    stands = _violation(world, february, LAWN, taken_back_home)
    assert _cured(world, stands, of_march).outcome == "executed"

    # A finding of another kind does not count either.
    other_kind_home = world.fresh_unit()
    lawn = _violation(world, february, LAWN, other_kind_home)
    with_a_car = _photograph(world, march, other_kind_home)
    record_finding(world, with_a_car, VEHICLES)
    assert _cured(world, lawn, with_a_car).outcome == "executed"


@pytest.mark.django_db
def test_a_photograph_that_is_not_later_shows_nothing_put_right(world: World) -> None:
    """protects=criterion 14, `not_later`: a violation is put right by a
    photograph of a round walked after the round of its last sighting,
    which is the sighting of the latest round, whichever was recorded
    last;
    fails_when=a closing that names a photograph of an earlier round, or
    of the last sighting's own round, is carried out, or is refused with
    another code; the last sighting is taken to be the finding recorded
    last, so that a photograph of the latest sighting's round closes the
    violation; or a photograph of a later round is refused;
    no_claim=one home and the lawn, with the sighting of March recorded
    before the sighting of February; the photographs asked hold no
    finding.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, WEDNESDAY)
    april = start_round(world, APRIL)
    violation_id = _violation(world, march)
    assert record_finding(world, _photograph(world, february))["opened"] is False
    _not_put_right(world, violation_id, _photograph(world, february), "not_later")
    _not_put_right(world, violation_id, _photograph(world, march), "not_later")
    assert _cured(world, violation_id, _photograph(world, april)).outcome == "executed"


@pytest.mark.django_db
def test_containers_are_not_shown_put_right_on_the_pickup_day_or_the_day_before(
    world: World,
) -> None:
    """protects=criterion 14, `pickup_day`: on the pickup day and on the
    day before it a rule may let containers stand out, so a photograph of
    either day shows nothing of the others and closes no violation of
    trash containers. The day is that of the rule line that stands;
    fails_when=a closing of a violation of trash containers that names a
    photograph of the pickup weekday, or of the day before it, is
    carried out, or is refused with another code; the day before a
    Monday is not taken to be the Sunday; a photograph of two days before
    or of the day after is refused; the pickup day of the line the
    finding was recorded under is asked once a later line names another
    day; or a violation of the lawn is refused for such a photograph;
    no_claim=four homes; a line for Thursday, then one for Monday, then
    one for Monday that is not in force, which still stands and whose day
    is still asked, as the spec's words have it.
    """
    record_rule(world, TRASH)
    record_rule(world, LAWN)
    rounds = {
        day: start_round(world, day)
        for day in (FEBRUARY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SUNDAY, MONDAY)
    }
    home = world.company.unit_ids[0]
    two_days_before, day_after, lawn_home = (world.fresh_unit() for _ in range(3))
    violation_id = _violation(world, rounds[FEBRUARY], TRASH)
    of = {day: _photograph(world, round_id) for day, round_id in rounds.items()}

    # Collected on Thursday: the Wednesday and the Thursday show nothing.
    _not_put_right(world, violation_id, of[THURSDAY], "pickup_day")
    _not_put_right(world, violation_id, of[WEDNESDAY], "pickup_day")
    # Two days before and the day after are days like any other.
    for unit, day in ((two_days_before, TUESDAY), (day_after, FRIDAY)):
        theirs = _violation(world, rounds[FEBRUARY], TRASH, unit)
        closing = _cured(world, theirs, _photograph(world, rounds[day], unit))
        assert closing.outcome == "executed", day
    # The lawn is not collected: a Thursday's photograph shows it mown.
    lawn = _violation(world, rounds[FEBRUARY], LAWN, lawn_home)
    assert (
        _cured(world, lawn, _photograph(world, rounds[THURSDAY], lawn_home)).outcome
        == "executed"
    )

    # The line is recorded again with Monday: the Sunday and the Monday
    # show nothing.
    record_rule(world, TRASH, pickup_weekday=0)
    _not_put_right(world, violation_id, of[SUNDAY], "pickup_day")
    _not_put_right(world, violation_id, of[MONDAY], "pickup_day")
    # A line that stands and is not in force is still the line that
    # stands.
    record_rule(world, TRASH, pickup_weekday=0, in_force=False)
    _not_put_right(world, violation_id, of[SUNDAY], "pickup_day")
    _not_put_right(world, violation_id, of[MONDAY], "pickup_day")
    # The Thursday is no pickup day now, and its photograph closes the
    # violation that was found under the line for Thursday.
    closing = _cured(world, violation_id, of[THURSDAY])
    assert closing.outcome == "executed", closing
    assert closing.result is not None
    stored = ViolationClosing.objects.get(pk=closing.result["closing_id"])
    assert (stored.unit_id, stored.kind, stored.photograph_id) == (
        home,
        TRASH,
        of[THURSDAY],
    )


@pytest.mark.django_db
def test_the_refusals_come_in_the_specs_order(world: World) -> None:
    """protects=criterion 14: where two refusals apply, a person is told
    the one the spec gives first: `already_closed`, `withdrawn`,
    `wrong_home`, `still_seen`, `not_later`, `pickup_day`;
    fails_when=two of the six are asked in another order, so that a
    photograph for which both apply is refused with the later one;
    no_claim=a violation of trash containers collected on Thursday, last
    seen on a Friday, and the photographs written out here, each of
    which meets the refusal it is given and every one named beside it.
    """
    record_rule(world, TRASH)
    rounds = {
        day: start_round(world, day)
        for day in (FEBRUARY, THURSDAY, FRIDAY, NEXT_TUESDAY)
    }
    neighbour = world.fresh_unit()
    # The home's violation, seen in February, on the Thursday and on the
    # Friday.
    seen_first = _photograph(world, rounds[FEBRUARY])
    seen_on_thursday = _photograph(world, rounds[THURSDAY])
    seen_last = _photograph(world, rounds[FRIDAY])
    violation_id = UUID(record_finding(world, seen_first, TRASH)["violation_id"])
    for photograph_id in (seen_on_thursday, seen_last):
        assert record_finding(world, photograph_id, TRASH)["opened"] is False
    spare_of_thursday = _photograph(world, rounds[THURSDAY])
    gone = _photograph(world, rounds[THURSDAY])
    # The neighbour's: a violation seen on the next Tuesday, a spare
    # photograph of the Thursday and a withdrawn one.
    theirs_seen = _photograph(world, rounds[NEXT_TUESDAY], neighbour)
    record_finding(world, theirs_seen, TRASH)
    theirs_of_thursday = _photograph(world, rounds[THURSDAY], neighbour)
    theirs_gone = _photograph(world, rounds[NEXT_TUESDAY], neighbour)
    _withdraw(world, gone)
    _withdraw(world, theirs_gone)

    # `withdrawn` before `wrong_home`, and before `not_later` and
    # `pickup_day`.
    _not_put_right(world, violation_id, theirs_gone, "withdrawn")
    _not_put_right(world, violation_id, gone, "withdrawn")
    # `wrong_home` before `still_seen`, and before `not_later` and
    # `pickup_day`.
    _not_put_right(world, violation_id, theirs_seen, "wrong_home")
    _not_put_right(world, violation_id, theirs_of_thursday, "wrong_home")
    # `still_seen` before `not_later`, and before `pickup_day`.
    _not_put_right(world, violation_id, seen_last, "still_seen")
    _not_put_right(world, violation_id, seen_on_thursday, "still_seen")
    # `not_later` before `pickup_day`: a Thursday before the last
    # sighting.
    _not_put_right(world, violation_id, spare_of_thursday, "not_later")

    # `already_closed` before each of the five.
    close_as_withdrawn(world, violation_id)
    for photograph_id in (
        theirs_gone,
        gone,
        theirs_seen,
        theirs_of_thursday,
        seen_last,
        seen_on_thursday,
        spare_of_thursday,
    ):
        _not_put_right(world, violation_id, photograph_id, "already_closed")


# --- The payload ------------------------------------------------------------------


@pytest.mark.django_db
def test_a_cure_names_a_photograph_and_a_withdrawal_says_why(world: World) -> None:
    """protects=criterion 14: a closing says what ended the violation: a
    payload with a photograph and `withdrawn`, with none and `cured`, or
    with an empty note and `withdrawn` is not valid, so no violation is
    put right on a person's word alone and none is withdrawn without a
    reason;
    fails_when=one of those payloads is carried out or is refused by a
    rule and not as not valid; a note of spaces alone counts as a reason;
    a note of 301 characters or a reason that is neither of the two is
    taken; a call that is not valid stores a row; or a withdrawal with a
    reason of 300 characters is refused or stored cut;
    no_claim=the payload's own rules; the table's checks are another
    part's.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, WEDNESDAY)
    violation_id = _violation(world, february)
    later = _photograph(world, march)
    longest = "The picture " + "x" * 287 + "."
    assert len(longest) == 300
    base: dict[str, Any] = {"violation_id": str(violation_id)}
    not_valid: tuple[dict[str, Any], ...] = (
        {"reason": "withdrawn", "photograph_id": str(later), "note": "A mistake."},
        {"reason": "cured", "photograph_id": None, "note": ""},
        {"reason": "cured", "note": ""},
        {"reason": "cured", "note": "It was mown."},
        {"reason": "withdrawn", "note": ""},
        {"reason": "withdrawn"},
        {"reason": "withdrawn", "photograph_id": None, "note": "   "},
        {"reason": "withdrawn", "note": longest + "x"},
        {"reason": "cured", "photograph_id": str(later), "note": longest + "x"},
        {"reason": "put_right", "photograph_id": str(later), "note": ""},
        {"reason": "", "note": "A mistake."},
        {"photograph_id": str(later), "note": ""},
    )
    before = inspection_rows()
    for payload in not_valid:
        outcome = run_command(CLOSE, base | payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), payload
    assert inspection_rows() == before

    closing = _withdrawn(world, violation_id, longest)
    assert closing.outcome == "executed", closing
    assert closing.result is not None
    stored = ViolationClosing.objects.get(pk=closing.result["closing_id"])
    assert (stored.reason, stored.photograph_id, stored.note) == (
        "withdrawn",
        None,
        longest,
    )


# --- The association of a call ----------------------------------------------------


@pytest.mark.django_db
def test_each_of_the_three_commands_is_of_its_homes_association(world: World) -> None:
    """protects=a finding is a call of its photograph's round's
    association, and a notice and a closing are calls of their
    violation's, so the Audit log and an association's own settings hold
    the calls about its homes and no other's; and a call that names a
    row that is not there is refused before anything is asked;
    fails_when=the audit entry of `record_inspection_finding`,
    `make_violation_notice` or `close_violation` names no association,
    or the same one whichever home the call is about, for a call that
    is carried out or for one a rule refused; an entry's payload holds
    other names than the command's own; or a call with an id that is no
    photograph or no violation ends anything but `not_found`;
    no_claim=the two associations of one company, each with a home, a
    rule line for the lawn and a round; a row of another company is the
    fence's test.
    """
    first, second = world.company.association_ids
    document_id = executed(
        "record_document",
        {
            "association_id": str(second),
            "kind": "rules",
            "title": "Rules of Alder Association 2",
            "effective_date": "2021-01-01",
            "sections": [
                {
                    "number": "1",
                    "heading": "Lawns",
                    "body": "The owner of a home keeps its lawn mown.",
                }
            ],
        },
        world.admin,
    )["document_id"]
    record_rule(world, LAWN)
    record_rule(world, LAWN, association_id=second, document_id=UUID(document_id))
    for association_id, unit_id in zip(
        (first, second), world.company.unit_ids, strict=True
    ):
        february = start_round(world, FEBRUARY, association_id)
        photograph = _photograph(world, february, unit_id)
        finding = {
            "photograph_id": str(photograph),
            "kind": LAWN,
            "observation": "The front lawn has not been mowed.",
        }
        found = run_command(FINDING, finding, world.admin)
        assert found.outcome == "executed", found
        assert found.result is not None
        violation_id = found.result["violation_id"]
        notice = {
            "violation_id": violation_id,
            "notice_date": "2025-02-14",
            "cure_by": "2025-02-28",
            "letter_sha256": None,
        }
        closing = {
            "violation_id": violation_id,
            "reason": "withdrawn",
            "photograph_id": None,
            "note": "Recorded by mistake.",
        }
        calls = (
            (found, FINDING, finding, "executed", None),
            (
                run_command(FINDING, finding, world.admin),
                FINDING,
                finding,
                "rejected_invalid",
                "already_recorded",
            ),
            (
                run_command(NOTICE, notice, world.admin),
                NOTICE,
                notice,
                "rejected_invalid",
                "draft_changed",
            ),
            (
                run_command(NOTICE, notice, system(world)),
                NOTICE,
                notice,
                "executed",
                None,
            ),
            (
                run_command(CLOSE, closing, world.admin),
                CLOSE,
                closing,
                "executed",
                None,
            ),
            (
                run_command(CLOSE, closing, world.admin),
                CLOSE,
                closing,
                "rejected_invalid",
                "already_closed",
            ),
        )
        for outcome, command, payload, ended, code in calls:
            assert (outcome.outcome, outcome.error_code) == (ended, code), outcome
            entry = audit_entry_of(outcome)
            assert (entry.command_name, entry.association_id) == (
                command,
                association_id,
            ), (command, ended)
            assert entry.payload == payload, command

    # An id that is no row of the company.
    nowhere = str(uuid4())
    for command, payload in (
        (FINDING, {"photograph_id": nowhere, "kind": LAWN, "observation": "Weeds."}),
        (
            NOTICE,
            {
                "violation_id": nowhere,
                "notice_date": "2025-02-14",
                "cure_by": "2025-02-28",
            },
        ),
        (CLOSE, {"violation_id": nowhere, "reason": "withdrawn", "note": "A mistake."}),
        (
            CLOSE,
            {
                "violation_id": violation_id,
                "reason": "cured",
                "photograph_id": nowhere,
                "note": "",
            },
        ),
    ):
        for actor in (world.admin, system(world)):
            outcome = run_command(command, payload, actor)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "not_found",
            ), (command, outcome)
            assert audit_entry_of(outcome).association_id is None


# --- No clock ---------------------------------------------------------------------


def _handled(
    command: str, payload: dict[str, Any], actor: Actor
) -> tuple[dict[str, Any] | str, list[str]]:
    """Run a command's handler by itself, as the action layer runs it:
    its result, or the code it refused with, and every statement it
    sent."""
    registered = registered_commands()[command]
    valid = registered.Payload.model_validate(payload)
    ctx = CommandContext(actor=actor, company_id=actor.company_id, request_id=uuid4())
    result: dict[str, Any] | str
    with CaptureQueriesContext(connection) as captured:
        try:
            result = registered.handle(valid, ctx).model_dump(mode="json")
        except CommandError as refusal:
            result = refusal.code
    return result, [query["sql"] for query in captured.captured_queries]


def _the_three_by_themselves(world: World) -> dict[str, list[str]]:
    """A finding, a notice and a closing of the fixture's first home, of
    rounds of the years 9998 and 9999, each handler run by itself: seven
    calls, three carried out and four refused, and the statements each
    sent, by a name for the call."""
    record_rule(world, LAWN)
    seen = _photograph(world, start_round(world, "9998-01-05"))
    later = _photograph(world, start_round(world, "9999-01-04"))
    statements: dict[str, list[str]] = {}

    def run(name: str, command: str, payload: dict[str, Any], actor: Actor) -> Any:
        result, statements[name] = _handled(command, payload, actor)
        return result

    finding = {"photograph_id": str(seen), "kind": LAWN, "observation": "Weeds."}
    found = run("a finding", FINDING, finding, world.admin)
    assert found["opened"] is True
    assert run("a second finding", FINDING, finding, world.admin) == "already_recorded"
    violation_id = found["violation_id"]
    notice = {
        "violation_id": violation_id,
        "notice_date": "9998-01-06",
        "cure_by": "9998-01-20",
    }
    assert run("a notice", NOTICE, notice, system(world))["number"] == 1
    early = notice | {"notice_date": "9998-01-04"}
    assert run("an early notice", NOTICE, early, system(world)) == "before_last_seen"
    closing = {
        "violation_id": violation_id,
        "reason": "cured",
        "photograph_id": str(later),
        "note": "",
    }
    by_its_own_sighting = closing | {"photograph_id": str(seen)}
    refused = run("a closing by a sighting", CLOSE, by_its_own_sighting, world.admin)
    assert refused == "still_seen"
    assert set(run("a closing", CLOSE, closing, world.admin)) == {"closing_id"}
    assert run("a second closing", CLOSE, closing, world.admin) == "already_closed"
    assert len(statements) == 7
    return statements


@pytest.mark.django_db
def test_no_handler_of_the_three_asks_the_database_for_the_day(world: World) -> None:
    """protects=no command reads a clock: a finding, a notice and a
    closing hold a day a person stated or a round's, and what is later is
    read from stored days, so the same history reads the same on any day;
    fails_when=a statement the handler of `record_inspection_finding`,
    `make_violation_notice` or `close_violation` sends holds
    `CURRENT_DATE`, `now(`, `clock_timestamp` or another of the
    database's clocks, for a call that is carried out or for one refused;
    or a round, a notice or a cure of the years 9998 and 9999 is refused,
    as when a day is held against the day's date;
    no_claim=each handler is run by itself, outside the action layer,
    with a payload its own schema validated; the time a row is stored at
    is the column's default and is in no statement a handler sends. A
    clock read in Python is not seen here.
    """
    statements = _the_three_by_themselves(world)
    for name, sent in statements.items():
        assert len(sent) >= 2, (name, sent)
        for sql in sent:
            for word in CLOCK_WORDS:
                assert word not in sql.lower(), (name, word, sql)
    # The three that were carried out stored their rows.
    for name in ("a finding", "a notice", "a closing"):
        assert any(
            sql.lstrip().upper().startswith("INSERT") for sql in statements[name]
        ), name


@pytest.mark.django_db
def test_each_handler_of_the_three_takes_the_homes_lock_first(world: World) -> None:
    """protects=a handler that writes to a home's findings or violations
    takes the home's lock first, so two calls on one home run one after
    the other: what stops a finding, a notice or a closing is asked of
    rows no other call is changing, and a notice is the draft a person
    read;
    fails_when=the handler of `record_inspection_finding`,
    `make_violation_notice` or `close_violation` sends no statement that
    locks the home's row, locks another home's, or asks or writes
    anything before the lock but the one row its payload names, from
    which it learns the home, for a call that is carried out or for one
    refused;
    no_claim=the statements each handler sends by itself, on one
    connection: that the lock is the second statement, is of the table
    `unit`, is the no-key kind and names the home. That a second
    connection then waits is not shown here.
    """
    # The home's id as a statement is written out: its 32 digits.
    home = world.company.unit_ids[0].hex
    statements = _the_three_by_themselves(world)
    for name, sent in statements.items():
        first, lock = sent[0], sent[1]
        # The row the payload names, read and not locked.
        assert first.lstrip().upper().startswith("SELECT"), (name, first)
        assert not first.rstrip().upper().endswith("UPDATE"), (name, first)
        named = '"inspection_photograph"' if "finding" in name else '"violation"'
        assert f"FROM {named}" in first, (name, first)
        # Then the home's lock, before anything else is asked or written.
        assert lock.lstrip().upper().startswith("SELECT"), (name, lock)
        assert 'FROM "unit"' in lock, (name, lock)
        assert lock.rstrip().upper().endswith("FOR NO KEY UPDATE"), (name, lock)
        assert home in lock, (name, lock)
