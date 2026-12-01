"""`record_inspection_finding` (docs/specs/m4-7-1-inspections.md,
"Commands" and criterion 12): a home's first finding of a kind opens a
violation, a later one of that kind is added to it, a finding after a
closing opens a new violation that names the closing, a finding is taken
again on the same photograph once its violation was withdrawn, and the
five refusals, each alone and in the spec's order.

Every round has a stated day: what is later goes by a round's day. Every
photograph is bytes written out by `png`, added by the system actor, which
alone may add a file the company does not hold.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.execute import CommandOutcome
from actions.tests.world import World
from conftest import executed, run_command
from inspections.models import (
    InspectionFinding,
    InspectionRule,
    Violation,
    ViolationClosing,
)
from inspections.tests.support import (
    FINDING,
    LAWN,
    TRASH,
    VEHICLES,
    WITHDRAW,
    added,
    close_as_cured,
    close_as_withdrawn,
    inspection_rows,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)

# The days of the rounds, each later than the one before it.
FEBRUARY = "2025-02-12"
MARCH = "2025-03-12"
APRIL = "2025-04-09"
MAY = "2025-05-14"
JUNE = "2025-06-11"

SEEN = "The front lawn has not been mowed."


def _photograph(world: World, round_id: UUID, unit_id: UUID | None = None) -> UUID:
    """A photograph of the fixture's first home, or of another, in a
    round: a file no earlier call of the test added."""
    content = png(tail=f"photograph {world.number()}".encode())
    return added(system(world), round_id, unit_id or world.company.unit_ids[0], content)


def _find(
    world: World, photograph_id: UUID, kind: str = LAWN, observation: Any = SEEN
) -> CommandOutcome:
    """A staff member's call of the command, however it ends."""
    return run_command(
        FINDING,
        {"photograph_id": str(photograph_id), "kind": kind, "observation": observation},
        world.admin,
    )


def _refused(world: World, photograph_id: UUID, code: str, kind: str = LAWN) -> None:
    """A finding that must be refused with that code, and store nothing
    in any of the ten tables."""
    before = inspection_rows()
    outcome = _find(world, photograph_id, kind)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), (
        code,
        outcome,
    )
    assert inspection_rows() == before, code


def _withdraw(world: World, photograph_id: UUID) -> None:
    executed(
        WITHDRAW,
        {"photograph_id": str(photograph_id), "why": "Added by mistake."},
        world.admin,
    )


def _withdraw_the_rule(world: World, kind: str = LAWN) -> None:
    """A rule line of the kind that is not in force, recorded last."""
    record_rule(world, kind, in_force=False)


# --- What a finding opens, and what it is added to -------------------------------


@pytest.mark.django_db
def test_a_first_finding_opens_a_violation_and_a_second_is_added_to_it(
    world: World,
) -> None:
    """protects=criterion 12: a home's first finding of a kind opens a
    violation, and a second finding of that kind on another photograph is
    added to that violation, so a home has one open violation of a kind
    with every sighting in it;
    fails_when=the first finding opens nothing or says it opened nothing;
    the second opens a second violation, or says it opened one; a row of
    the finding or of the violation holds another photograph, kind, rule
    line, observation, home, association or actor than the call gave; or
    the first violation names a closing;
    no_claim=one home, the lawn, and photographs of a later round and of
    the first round; a staff member records and the system actor adds the
    photographs.
    """
    unit_id = world.company.unit_ids[0]
    rule_id = record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    first = _photograph(world, february)
    beside = _photograph(world, february)
    later = _photograph(world, march)

    opened = _find(world, first)
    assert (opened.outcome, opened.error_code) == ("executed", None), opened
    assert opened.result is not None
    assert set(opened.result) == {"finding_id", "violation_id", "opened"}
    assert opened.result["opened"] is True
    violation_id = UUID(opened.result["violation_id"])
    violation = Violation.objects.get()
    assert (
        violation.id,
        violation.company_id,
        violation.association_id,
        violation.unit_id,
        violation.kind,
        violation.previous_closing_id,
    ) == (violation_id, world.company.id, world.association_id, unit_id, LAWN, None)
    finding = InspectionFinding.objects.get()
    assert (
        finding.id,
        finding.photograph_id,
        finding.kind,
        finding.rule_id,
        finding.observation,
        finding.violation_id,
        finding.recorded_by_type,
        finding.recorded_by_id,
    ) == (
        UUID(opened.result["finding_id"]),
        first,
        LAWN,
        rule_id,
        SEEN,
        violation_id,
        "staff",
        world.admin.id,
    )

    # A second finding of the kind, on a photograph of a later round, and
    # a third, on another photograph of the first round, are added to it.
    for photograph_id, observation in (
        (later, "Grass and weeds still stand above the sill."),
        (beside, "The side lawn is as high as the front."),
    ):
        again = record_finding(world, photograph_id, observation=observation)
        assert again["opened"] is False
        assert UUID(again["violation_id"]) == violation_id
        stored = InspectionFinding.objects.get(pk=again["finding_id"])
        assert (stored.photograph_id, stored.observation, stored.violation_id) == (
            photograph_id,
            observation,
            violation_id,
        )
    assert Violation.objects.count() == 1
    assert InspectionFinding.objects.filter(violation_id=violation_id).count() == 3
    assert ViolationClosing.objects.count() == 0


@pytest.mark.django_db
def test_two_kinds_on_one_photograph_are_two_violations(world: World) -> None:
    """protects=a violation is of one home and one kind: what one
    photograph shows of the lawn, of the containers and of a vehicle are
    three violations, and another home's lawn is that home's;
    fails_when=a finding of a second kind on the photograph is refused or
    is added to the violation of the first kind, a violation holds
    another kind or another home than its finding's, or a finding on
    another home's photograph is added to this home's violation;
    no_claim=one photograph with the three kinds, and one more home of
    the same association in the same round.
    """
    unit_id = world.company.unit_ids[0]
    neighbour = world.fresh_unit()
    for kind in (LAWN, TRASH, VEHICLES):
        record_rule(world, kind)
    february = start_round(world, FEBRUARY)
    photograph = _photograph(world, february)
    next_door = _photograph(world, february, neighbour)

    found = {
        kind: record_finding(world, photograph, kind)
        for kind in (LAWN, TRASH, VEHICLES)
    }
    assert [result["opened"] for result in found.values()] == [True, True, True]
    violations = {kind: UUID(result["violation_id"]) for kind, result in found.items()}
    assert len(set(violations.values())) == 3
    for kind, violation_id in violations.items():
        violation = Violation.objects.get(pk=violation_id)
        assert (violation.unit_id, violation.kind, violation.previous_closing_id) == (
            unit_id,
            kind,
            None,
        )
        finding = InspectionFinding.objects.get(violation_id=violation_id)
        assert (finding.photograph_id, finding.kind) == (photograph, kind)

    theirs = record_finding(world, next_door, LAWN)
    assert theirs["opened"] is True
    assert UUID(theirs["violation_id"]) not in set(violations.values())
    assert Violation.objects.get(pk=theirs["violation_id"]).unit_id == neighbour
    assert Violation.objects.count() == 4


@pytest.mark.django_db
def test_a_finding_after_a_closing_opens_a_new_violation_that_names_it(
    world: World,
) -> None:
    """protects=criterion 12: a closed violation is never opened again: a
    finding of the kind after a closing opens a new violation, which
    names that closing, and after a violation was closed as withdrawn the
    finding is taken again on the same photograph, so a mistyped
    observation costs a closing and no more;
    fails_when=a finding after a closing is refused or is added to the
    closed violation; the new violation names no closing, or another than
    the closing of the home's latest violation of the kind; or the
    photograph of a withdrawn violation takes no second finding of the
    kind;
    no_claim=one home and the lawn: a first violation withdrawn, a second
    put right by a photograph of the next round, a third withdrawn and a
    fourth left open.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    april = start_round(world, APRIL)
    first = _photograph(world, february)
    cure = _photograph(world, march)
    after = _photograph(world, april)

    # A finding with a mistyped observation, taken back and taken again on
    # the same photograph.
    mistyped = record_finding(world, first, observation="The front lwan is not mown.")
    assert mistyped["opened"] is True
    withdrawn = close_as_withdrawn(world, mistyped["violation_id"])
    again = record_finding(world, first, observation=SEEN)
    assert again["opened"] is True
    assert again["violation_id"] != mistyped["violation_id"]
    second = Violation.objects.get(pk=again["violation_id"])
    assert second.previous_closing_id == withdrawn
    # The photograph holds both findings, each of its own violation.
    assert [
        (finding.observation, str(finding.violation_id))
        for finding in InspectionFinding.objects.filter(photograph_id=first).order_by(
            "id"
        )
    ] == [
        ("The front lwan is not mown.", mistyped["violation_id"]),
        (SEEN, again["violation_id"]),
    ]

    # Put right by the next round's photograph; a finding of a later round
    # opens a third violation, which names that closing and not the first.
    cured = close_as_cured(world, again["violation_id"], cure)
    third = record_finding(world, after)
    assert third["opened"] is True
    assert Violation.objects.get(pk=third["violation_id"]).previous_closing_id == cured

    # Withdrawn again, and taken again on the same photograph: the fourth
    # names the third's closing, the closing of the home's latest.
    taken_back = close_as_withdrawn(world, third["violation_id"])
    fourth = record_finding(world, after, observation="Weeds stand along the walk.")
    assert fourth["opened"] is True
    assert (
        Violation.objects.get(pk=fourth["violation_id"]).previous_closing_id
        == taken_back
    )
    assert len({withdrawn, cured, taken_back}) == 3
    assert [
        violation.previous_closing_id for violation in Violation.objects.order_by("id")
    ] == [None, withdrawn, cured, taken_back]
    # The closed violations are as they were: none was opened again.
    assert ViolationClosing.objects.count() == 3
    assert InspectionFinding.objects.count() == 4


@pytest.mark.django_db
def test_a_finding_names_the_rule_line_that_stood_when_it_was_recorded(
    world: World,
) -> None:
    """protects=a finding keeps the rule line it was held to: the line
    that stood and was in force when the finding was recorded, also after
    the line is recorded again;
    fails_when=a finding names another line than the one that stood for
    its kind when it was recorded, as the first line of the kind or the
    line of another kind, or an earlier finding's line changes when a
    line is recorded again;
    no_claim=the lawn, with a line for section 1, a second for section 2
    and a line for vehicles between them.
    """
    first_line = record_rule(world, LAWN, section_number="1")
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    first = record_finding(world, _photograph(world, february))
    record_rule(world, VEHICLES)
    second_line = record_rule(world, LAWN, section_number="2")
    assert first_line != second_line
    second = record_finding(world, _photograph(world, march))
    assert second["opened"] is False
    assert [
        InspectionFinding.objects.get(pk=result["finding_id"]).rule_id
        for result in (first, second)
    ] == [first_line, second_line]
    assert InspectionRule.objects.get(pk=second_line).section_number == "2"


# --- The five refusals ------------------------------------------------------------


@pytest.mark.django_db
def test_a_withdrawn_photograph_takes_no_finding(world: World) -> None:
    """protects=criterion 12, `withdrawn`: a photograph that was added by
    mistake and withdrawn is usable for nothing, so no violation rests on
    it;
    fails_when=a finding on a withdrawn photograph is carried out, or is
    refused with another code, or stores a row; or a photograph beside it
    that was not withdrawn is refused;
    no_claim=one withdrawn photograph, with the lawn's rule in force and
    no violation of the home.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    gone = _photograph(world, february)
    kept = _photograph(world, february)
    _withdraw(world, gone)
    _refused(world, gone, "withdrawn")
    assert record_finding(world, kept)["opened"] is True


@pytest.mark.django_db
def test_a_finding_needs_a_rule_in_force(world: World) -> None:
    """protects=criterion 12, `no_rule`: a kind with no rule line in force
    can hold no finding: a home is held only to a section of its own
    association's documents;
    fails_when=a finding is carried out for a kind that has no rule line,
    whose line was withdrawn by a later line, whose only line in force is
    another kind's or another association's, or is refused with another
    code; or a finding is still refused once a line of the kind is
    recorded in force again;
    no_claim=the lawn and vehicles of the fixture's first association,
    and a line for vehicles of its second.
    """
    february = start_round(world, FEBRUARY)
    photograph = _photograph(world, february)
    # No rule line of any kind.
    _refused(world, photograph, "no_rule")
    # A line in force for the lawn is none for vehicles.
    record_rule(world, LAWN)
    _refused(world, photograph, "no_rule", VEHICLES)
    # The second association's line for vehicles is not this one's.
    other = world.company.association_ids[1]
    document_id = executed(
        "record_document",
        {
            "association_id": str(other),
            "kind": "rules",
            "title": "Rules of Alder Association 2",
            "effective_date": "2021-01-01",
            "sections": [
                {
                    "number": "1",
                    "heading": "Vehicles",
                    "body": "A vehicle stands on a driveway and not on a lawn.",
                }
            ],
        },
        world.admin,
    )["document_id"]
    record_rule(world, VEHICLES, association_id=other, document_id=UUID(document_id))
    _refused(world, photograph, "no_rule", VEHICLES)
    # The lawn's line is withdrawn by a later line that is not in force.
    _withdraw_the_rule(world)
    _refused(world, photograph, "no_rule")
    # The row recorded last decides: in force again, the finding is taken.
    record_rule(world, LAWN)
    assert record_finding(world, photograph)["opened"] is True


@pytest.mark.django_db
def test_a_photograph_holds_one_finding_of_a_kind_that_stands(world: World) -> None:
    """protects=criterion 12, `already_recorded`: a photograph holds one
    finding of a kind that was not taken back, so one picture is not
    reported twice in a letter;
    fails_when=a second finding of the kind on the photograph is carried
    out while the first stands, with the same words or with others, or is
    refused with another code; or a finding of another kind on that
    photograph is refused;
    no_claim=an open violation and one that was put right; a finding that
    was taken back is the test of the closing above.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    photograph = _photograph(world, february)
    found = record_finding(world, photograph)
    _refused(world, photograph, "already_recorded")
    before = inspection_rows()
    other_words = _find(world, photograph, observation="Weeds stand along the walk.")
    assert (other_words.outcome, other_words.error_code) == (
        "rejected_invalid",
        "already_recorded",
    )
    assert inspection_rows() == before
    # Another kind on the same photograph is another finding.
    assert record_finding(world, photograph, VEHICLES)["opened"] is True
    # A finding of a violation that was put right still stands.
    close_as_cured(world, found["violation_id"], _photograph(world, march))
    _refused(world, photograph, "already_recorded")


@pytest.mark.django_db
def test_the_photograph_that_shows_it_put_right_takes_no_finding_of_the_kind(
    world: World,
) -> None:
    """protects=criterion 12, `shows_it_put_right`: the photograph a
    person judged to show a violation put right is not then made the
    evidence of that kind's next violation;
    fails_when=a finding of the kind on the photograph a closing names is
    carried out, or is refused with another code, as `not_after_cure`,
    which holds for it too; or a finding of another kind on it is
    refused;
    no_claim=one cure, of the lawn, with vehicles in force beside it.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    found = record_finding(world, _photograph(world, february))
    cure = _photograph(world, march)
    close_as_cured(world, found["violation_id"], cure)
    _refused(world, cure, "shows_it_put_right")
    # The closing was of the lawn: a vehicle on the same photograph is a
    # finding.
    assert record_finding(world, cure, VEHICLES)["opened"] is True


@pytest.mark.django_db
def test_no_finding_lands_on_an_old_photograph_after_a_cure(world: World) -> None:
    """protects=criterion 12, `not_after_cure`: once a violation of a kind
    was put right, no finding of that kind is taken on a photograph of a
    round that was not walked after the round of the cure's photograph,
    whatever the home's latest violation is: put right, open or
    withdrawn. So no old picture becomes a sighting after a cure;
    fails_when=a finding of the kind on a photograph of an earlier round,
    or of the cure's own round, is carried out in one of the three
    states, as when it is added to the open violation; the round of the
    first cure is asked and not that of the latest; a photograph of a
    later round is refused; or the cure stops another kind or another
    home;
    no_claim=one home with two cures of the lawn; the photographs asked
    hold no finding and close nothing, so that no earlier refusal applies.
    """
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    rounds = {
        day: start_round(world, day) for day in (FEBRUARY, MARCH, APRIL, MAY, JUNE)
    }
    neighbour = world.fresh_unit()
    first = _photograph(world, rounds[FEBRUARY])
    # Photographs that hold nothing: of the round before the cure, and of
    # the cure's own round.
    earlier = _photograph(world, rounds[FEBRUARY])
    same_round = _photograph(world, rounds[MARCH])
    old = (earlier, same_round)

    found = record_finding(world, first)
    close_as_cured(world, found["violation_id"], _photograph(world, rounds[MARCH]))
    # The home's latest violation of the kind was put right.
    for photograph_id in old:
        _refused(world, photograph_id, "not_after_cure")

    # It is open: a finding of the next round opened one.
    opened = record_finding(world, _photograph(world, rounds[APRIL]))
    assert opened["opened"] is True
    for photograph_id in old:
        _refused(world, photograph_id, "not_after_cure")
    assert (
        InspectionFinding.objects.filter(violation_id=opened["violation_id"]).count()
        == 1
    )

    # It was withdrawn.
    close_as_withdrawn(world, opened["violation_id"])
    for photograph_id in old:
        _refused(world, photograph_id, "not_after_cure")

    # The cure is of the lawn and of this home: a vehicle on the old
    # photograph is a finding, and so is the lawn of the home next door.
    assert record_finding(world, earlier, VEHICLES)["opened"] is True
    next_door = _photograph(world, rounds[FEBRUARY], neighbour)
    assert record_finding(world, next_door)["opened"] is True

    # A photograph of a round walked after the cure's is taken. Its
    # violation is put right in June, the home's second cure of the kind.
    spare_of_april = _photograph(world, rounds[APRIL])
    spare_of_may = _photograph(world, rounds[MAY])
    spare_of_june = _photograph(world, rounds[JUNE])
    third = record_finding(world, _photograph(world, rounds[MAY]))
    assert third["opened"] is True
    close_as_cured(world, third["violation_id"], _photograph(world, rounds[JUNE]))
    # The latest cure decides: a photograph of April or of May is after
    # the first cure's round and not after the second's.
    for photograph_id in (*old, spare_of_april, spare_of_may, spare_of_june):
        _refused(world, photograph_id, "not_after_cure")


@pytest.mark.django_db
def test_the_refusals_come_in_the_specs_order(world: World) -> None:
    """protects=criterion 12: where two refusals apply, a person is told
    the one the spec gives first: `withdrawn`, `no_rule`,
    `already_recorded`, `shows_it_put_right`, `not_after_cure`;
    fails_when=two of the five are asked in another order, so that a
    photograph for which both apply is refused with the later one;
    no_claim=the pairs written out here. A photograph that holds a
    finding or closes a violation cannot be withdrawn, so `withdrawn` is
    met with `no_rule` and `not_after_cure` alone. No command leaves a
    photograph that holds a finding that stands and is named by a closing
    of that kind, so that one pair is made with a closing stored by the
    test itself, which the command would have refused as `still_seen`.
    """
    unit_id = world.company.unit_ids[0]
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    april = start_round(world, APRIL)
    seen = _photograph(world, february)
    gone = _photograph(world, february)
    spare = _photograph(world, february)
    cure = _photograph(world, march)
    found = record_finding(world, seen)
    close_as_cured(world, found["violation_id"], cure)
    _withdraw(world, gone)

    # With the rule in force. Each of these photographs is of a round
    # that was not walked after the cure's, so `not_after_cure` applies to
    # all four, and is said only where nothing before it applies.
    _refused(world, gone, "withdrawn")
    _refused(world, seen, "already_recorded")
    _refused(world, cure, "shows_it_put_right")
    _refused(world, spare, "not_after_cure")

    # A photograph that holds a finding that stands and is named by a
    # closing of the kind: `already_recorded` comes before
    # `shows_it_put_right`.
    both = _photograph(world, april)
    second = record_finding(world, both)
    ViolationClosing.objects.create(
        company_id=world.company.id,
        violation_id=second["violation_id"],
        unit_id=unit_id,
        kind=LAWN,
        reason="cured",
        photograph_id=both,
        note="",
        closed_by_type="staff",
        closed_by_id=world.admin.id,
    )
    _refused(world, both, "already_recorded")

    # With the rule withdrawn, `no_rule` comes before the three after it,
    # and `withdrawn` before `no_rule`.
    _withdraw_the_rule(world)
    _refused(world, gone, "withdrawn")
    for photograph_id in (seen, cure, spare, both):
        _refused(world, photograph_id, "no_rule")


# --- What a payload may hold ------------------------------------------------------


@pytest.mark.django_db
def test_what_is_seen_is_one_to_three_hundred_characters(world: World) -> None:
    """protects=a finding says what is seen in one sentence of 1 to 300
    characters, of one of the three kinds, as the table stores it;
    fails_when=an observation of no character, of spaces alone or of 301
    characters is carried out, one of 300 is refused or is stored cut, a
    kind that is none of the three is carried out, or a call that is not
    valid stores a row;
    no_claim=the payload's own bounds; the table's are another part's.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    photograph = _photograph(world, february)
    longest = "The lawn " + "x" * 290 + "."
    assert len(longest) == 300
    before = inspection_rows()
    for kind, observation in (
        (LAWN, ""),
        (LAWN, "   "),
        (LAWN, longest + "x"),
        (LAWN, None),
        ("paint", SEEN),
        ("Lawn", SEEN),
        ("", SEEN),
    ):
        outcome = _find(world, photograph, kind, observation)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), (kind, observation)
    assert inspection_rows() == before
    taken = record_finding(world, photograph, observation=longest)
    assert InspectionFinding.objects.get(pk=taken["finding_id"]).observation == longest
