"""`record_inspection_rule` (docs/specs/m4-7-1-inspections.md, "Commands"):
a rule line says that one section of one of an association's documents is
the rule for one kind. A newer line of a kind is another row, the row
recorded last stands, and a line that is not in force withdraws the kind's
rule.

The fixture's first association has a declaration of two sections, "1"
and "2", and an amendment with one section, "2". Who may call the command
is in test_only_a_person.py, and a rule line's words are another part's.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World, audit_entry_of, table_counts
from conftest import TwoCompanies, run_command
from inspections.models import InspectionRule
from inspections.standing import standing_rules
from inspections.tests import files
from inspections.tests.support import (
    FINDING,
    KINDS,
    LAWN,
    RULE,
    TRASH,
    VEHICLES,
    added,
    inspection_rows,
    record_rule,
    start_round,
    system,
)

# Thursday, with Monday as 0.
THURSDAY = 3


def _payload(world: World, kind: str, **changes: Any) -> dict[str, Any]:
    """A payload the command carries out: the first section of the
    fixture's declaration as the rule of `kind` for the fixture's first
    association, in force, with Thursday as the pickup day of trash
    containers and none for another kind. `changes` replace its values."""
    payload: dict[str, Any] = {
        "association_id": str(world.association_id),
        "kind": kind,
        "document_id": str(world.company.document_id),
        "section_number": "1",
        "pickup_weekday": THURSDAY if kind == TRASH else None,
        "in_force": True,
    }
    return {**payload, **changes}


def _row(rule_id: str | UUID) -> tuple[Any, ...]:
    """A rule line as it is stored, but for its id and its time."""
    rule = InspectionRule.objects.get(pk=rule_id)
    return (
        rule.company_id,
        rule.association_id,
        rule.kind,
        rule.document_id,
        rule.section_number,
        rule.pickup_weekday,
        rule.in_force,
        rule.recorded_by_type,
        rule.recorded_by_id,
    )


def _refused(world: World, payload: dict[str, Any], code: str) -> None:
    """The admin's call of the command with `payload` is refused with
    `code`, and stores nothing but its audit entry."""
    rows, counts = inspection_rows(), table_counts()
    outcome = run_command(RULE, payload, world.admin)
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
@pytest.mark.parametrize("kind", KINDS)
def test_a_rule_line_is_recorded_for_each_kind(world: World, kind: str) -> None:
    """protects=an association's rule for each of the six kinds, the lawn,
    trash containers, vehicles, weeds, mildew and the mailbox, can be
    recorded, as the section a person named, under the name of the person
    who recorded it;
    fails_when=the admin's call for one of the six kinds is not carried
    out; its result holds anything but the rule's id; it stores more or
    less than one row of `inspection_rule`; or the row does not hold the
    association, the kind, the document, the section's number, the pickup
    day, given for trash containers and for no other kind, that it is in
    force, and the admin as the one who recorded it;
    no_claim=the first section of the fixture's declaration stands for
    every kind; a rule line's words are another part's.
    """
    rows, counts = inspection_rows(), table_counts()
    payload = _payload(world, kind)
    outcome = run_command(RULE, payload, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"rule_id"}
    rule_id = outcome.result["rule_id"]
    assert _row(rule_id) == (
        world.company.id,
        world.association_id,
        kind,
        world.company.document_id,
        "1",
        THURSDAY if kind == "trash_containers" else None,
        True,
        "staff",
        world.admin.id,
    )
    after = inspection_rows()
    assert {table: len(found) for table, found in after.items()} == {
        table: len(found) + (1 if table == "inspection_rule" else 0)
        for table, found in rows.items()
    }
    assert table_counts() == {
        **counts,
        "inspection_rule": counts["inspection_rule"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.association_id) == (
        RULE,
        "executed",
        world.association_id,
    )


@pytest.mark.django_db
def test_every_weekday_is_a_pickup_day_and_the_system_actor_records_one(
    world: World,
) -> None:
    """protects=the day the containers are collected can be any day of the
    week, Monday as 0 to Sunday as 6, and the world's loader can record
    the made-up company's rule lines;
    fails_when=a line for trash containers with one of the seven days is
    not carried out or stores another day; or the system actor's line is
    not carried out, or its row names anyone as the one who recorded it;
    no_claim=the same section stands for all eight lines.
    """
    for weekday in range(7):
        rule_id = record_rule(world, TRASH, pickup_weekday=weekday)
        assert InspectionRule.objects.get(pk=rule_id).pickup_weekday == weekday
    by_system = record_rule(world, LAWN, actor=system(world))
    assert _row(by_system)[-2:] == ("system", None)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("kind", "changes"),
    [
        (LAWN, {"pickup_weekday": THURSDAY}),
        (LAWN, {"pickup_weekday": 0}),
        (VEHICLES, {"pickup_weekday": THURSDAY}),
        (TRASH, {"pickup_weekday": None}),
        (TRASH, {"pickup_weekday": 7}),
        (TRASH, {"pickup_weekday": -1}),
        (TRASH, {"pickup_weekday": "3"}),
        (LAWN, {"kind": "paint"}),
        (LAWN, {"section_number": ""}),
        (LAWN, {"section_number": "1" * 21}),
        (LAWN, {"in_force": "yes"}),
    ],
    ids=[
        "a pickup day for the lawn",
        "Monday as the pickup day for the lawn",
        "a pickup day for vehicles",
        "no pickup day for trash containers",
        "an eighth weekday",
        "a weekday before Monday",
        "a weekday as text",
        "a kind that is none of the six",
        "an empty section number",
        "a section number of 21 characters",
        "in force as a word",
    ],
)
def test_a_payload_that_is_not_valid_stores_no_rule_line(
    world: World, kind: str, changes: dict[str, Any]
) -> None:
    """protects=a rule line says what it means: a pickup day goes with
    trash containers and with no other kind, a weekday is one of seven, a
    kind is one of six, and a section's number is 1 to 20 characters;
    fails_when=a payload with a pickup day for the lawn or for vehicles,
    Monday's 0 among them, with none for trash containers, with a weekday
    of 7 or of -1 or written as text, with a kind that is none of the
    six, with a section number of no character or of 21, or with
    `in_force` as a word ends as anything but `rejected_invalid` with
    `validation_error`, or stores anything but its audit entry;
    no_claim=the refusal's text is not held; the same payload without
    the change is carried out, which the first test of this file shows.
    A pickup day for weeds, for mildew and for the mailbox is
    test_six_kinds.py's.
    """
    _refused(world, {**_payload(world, kind), **changes}, "validation_error")


@pytest.mark.django_db
@pytest.mark.parametrize("left_out", ["pickup_weekday", "in_force"])
def test_a_payload_that_leaves_a_value_out_stores_no_rule_line(
    world: World, left_out: str
) -> None:
    """protects=a rule line for trash containers always names the day they
    are collected, and every line says whether it is in force: neither is
    taken as said when it is left out;
    fails_when=a payload for trash containers with no `pickup_weekday` at
    all, or one with no `in_force`, ends as anything but
    `rejected_invalid` with `validation_error`, or stores anything but its
    audit entry;
    no_claim=the kind is trash containers in both.
    """
    payload = _payload(world, TRASH)
    del payload[left_out]
    _refused(world, payload, "validation_error")


@pytest.mark.django_db
def test_a_document_of_another_association_is_no_rule(world: World) -> None:
    """protects=an association's rule is a section of its own documents:
    a line that cites another association's document is refused with
    `wrong_association`;
    fails_when=a line for the fixture's second association that cites the
    first association's declaration, or its amendment, ends as anything
    but `rejected_invalid` with `wrong_association`, also where the
    section named is one the document does not have, which must end with
    the earlier code and not with `no_such_section`; or such a call
    stores anything but its audit entry;
    no_claim=both associations are of one company; the second has no
    document of its own.
    """
    other = str(world.company.association_ids[1])
    for kind in KINDS:
        _refused(
            world, _payload(world, kind, association_id=other), "wrong_association"
        )
    _refused(
        world,
        _payload(
            world,
            LAWN,
            association_id=other,
            document_id=str(world.company.amendment_id),
            section_number="2",
        ),
        "wrong_association",
    )
    # Two things wrong: the earlier code.
    _refused(
        world,
        _payload(world, LAWN, association_id=other, section_number="9"),
        "wrong_association",
    )


@pytest.mark.django_db
def test_a_section_the_document_does_not_have_is_no_rule(world: World) -> None:
    """protects=a rule line cites words that exist: a section's number the
    cited document does not hold is refused with `no_such_section`;
    fails_when=a line that cites section "3" of the declaration, which has
    "1" and "2", or section "1" of the amendment, which has "2" alone,
    ends as anything but `rejected_invalid` with `no_such_section`, as
    when a section is looked for in another document of the association;
    such a call stores anything but its audit entry; or a line that cites
    section "2" of either document is not carried out;
    no_claim=a number is compared as it is written: "1" and "1.0" are two
    numbers, which is not shown here.
    """
    amendment = str(world.company.amendment_id)
    _refused(world, _payload(world, LAWN, section_number="3"), "no_such_section")
    _refused(
        world,
        _payload(world, LAWN, document_id=amendment, section_number="1"),
        "no_such_section",
    )
    for document_id in (str(world.company.document_id), amendment):
        outcome = run_command(
            RULE,
            _payload(world, LAWN, document_id=document_id, section_number="2"),
            world.admin,
        )
        assert outcome.outcome == "executed", outcome


@pytest.mark.django_db
def test_a_rule_line_names_no_row_of_another_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=no rule line reaches across companies: another company's
    association and another company's document are as rows that do not
    exist;
    fails_when=a line for another company's association, or one that
    cites another company's document, ends as anything but
    `rejected_invalid` with `not_found`, or stores anything but its audit
    entry;
    no_claim=the fence itself is another part's.
    """
    theirs = two_companies.b
    _refused(
        world,
        _payload(
            world,
            LAWN,
            association_id=str(theirs.association_ids[0]),
            document_id=str(theirs.document_id),
        ),
        "not_found",
    )
    _refused(
        world, _payload(world, LAWN, document_id=str(theirs.document_id)), "not_found"
    )


@pytest.mark.django_db
def test_a_line_equal_to_the_one_that_stands_is_not_refused(world: World) -> None:
    """protects=a person can record a rule line again as it stands, as the
    browser file does for vehicles: the command does not refuse it, and
    the newer row stands;
    fails_when=a second call with the payload of the line that stands,
    under a key of its own, is not carried out, gives the first line's
    id, or leaves fewer than two rows; or the row that stands is not the
    second;
    no_claim=the same payload under the same key is a replay, as for
    every command, and stores nothing.
    """
    payload = _payload(world, VEHICLES)
    first = run_command(RULE, payload, world.admin)
    second = run_command(RULE, payload, world.admin)
    assert (first.outcome, second.outcome) == ("executed", "executed"), (first, second)
    assert first.result is not None and second.result is not None
    assert first.result["rule_id"] != second.result["rule_id"]
    assert _row(first.result["rule_id"]) == _row(second.result["rule_id"])
    assert InspectionRule.objects.filter(kind=VEHICLES).count() == 2
    stands = standing_rules(world.association_id)
    assert set(stands) == {VEHICLES}
    assert str(stands[VEHICLES].id) == second.result["rule_id"]


@pytest.mark.django_db
def test_the_line_recorded_last_stands_for_its_kind_and_its_association(
    world: World,
) -> None:
    """protects=a rule line recorded wrongly is put right by a later one:
    of an association's lines of one kind the one recorded last stands,
    and a line of another kind or of another association displaces
    nothing;
    fails_when=`standing_rules` gives an earlier line of a kind where a
    later one was recorded, also where the later line cites a section
    with a smaller number or was recorded by the system actor; gives a
    line for a kind that has none; or a line for vehicles, or a line of a
    second association, changes which line stands for the lawn of the
    first;
    no_claim=the lines are recorded one after another in one transaction;
    two lines recorded at the same moment are not shown.
    """
    first_association = world.association_id
    assert standing_rules(first_association) == {}
    earliest = record_rule(world, LAWN, section_number="2")
    assert standing_rules(first_association)[LAWN].id == earliest
    later = record_rule(world, LAWN, section_number="1")
    assert standing_rules(first_association)[LAWN].id == later
    latest = record_rule(world, LAWN, section_number="2", actor=system(world))
    assert standing_rules(first_association)[LAWN].id == latest

    # Another kind, and another association with a document of its own.
    vehicles = record_rule(world, VEHICLES)
    second_association = world.company.association_ids[1]
    document_id = _a_document_of(world, second_association)
    elsewhere = record_rule(
        world, LAWN, association_id=second_association, document_id=document_id
    )
    stands = standing_rules(first_association)
    assert {kind: rule.id for kind, rule in stands.items()} == {
        LAWN: latest,
        VEHICLES: vehicles,
    }
    assert {
        kind: rule.id for kind, rule in standing_rules(second_association).items()
    } == {LAWN: elsewhere}
    # Nothing was changed or taken away: every line is still a row.
    assert InspectionRule.objects.count() == 5


def _a_document_of(world: World, association_id: UUID) -> UUID:
    """A document of one section, "1", recorded for an association."""
    outcome = run_command(
        "record_document",
        {
            "association_id": str(association_id),
            "kind": "declaration",
            "title": "Declaration of the second association",
            "effective_date": "2020-01-01",
            "sections": [
                {
                    "number": "1",
                    "heading": "Lawns",
                    "body": "Each owner keeps the lawn of the home mowed.",
                }
            ],
        },
        world.admin,
    )
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    return UUID(outcome.result["document_id"])


@pytest.mark.django_db
def test_a_line_that_is_not_in_force_withdraws_the_kinds_rule(world: World) -> None:
    """protects=a kind's rule can be withdrawn, and a kind with no rule
    line in force can hold no finding: a line with `in_force` false stands
    in the place of the one before it, and a finding of that kind is then
    refused with `no_rule`;
    fails_when=a line that is not in force is refused; the line that
    stands for the kind is then not that line, or says it is in force; a
    finding of the kind is taken on a photograph while that line stands,
    or ends with another code than `no_rule`; the withdrawal of the lawn's
    rule stops a finding for vehicles; or, once a later line of the kind
    is in force again, a finding of the kind is still refused;
    no_claim=the findings are recorded on photographs the system actor
    added; what else stops a finding is another part's.
    """
    home = world.company.unit_ids[0]
    round_id = start_round(world, "2025-02-12")
    photograph_id = added(system(world), round_id, home, files.PNG_8_BY_6)
    in_force = record_rule(world, LAWN)
    record_rule(world, VEHICLES)

    withdrawn = record_rule(world, LAWN, in_force=False)
    stands = standing_rules(world.association_id)
    assert (stands[LAWN].id, stands[LAWN].in_force) == (withdrawn, False)
    assert withdrawn != in_force
    assert InspectionRule.objects.get(pk=in_force).in_force is True

    def find(kind: str) -> tuple[str, str | None]:
        outcome = run_command(
            FINDING,
            {
                "photograph_id": str(photograph_id),
                "kind": kind,
                "observation": "Seen from the street.",
            },
            world.admin,
        )
        return outcome.outcome, outcome.error_code

    assert find(LAWN) == ("rejected_invalid", "no_rule")
    assert find(VEHICLES) == ("executed", None)

    again = record_rule(world, LAWN)
    stands = standing_rules(world.association_id)
    assert (stands[LAWN].id, stands[LAWN].in_force) == (again, True)
    assert find(LAWN) == ("executed", None)
