"""Which rule line stands, and what a rule line's words are
(docs/specs/m4-7-1-inspections.md, "One rule each" and the second
sentence of criterion 15): the row recorded last stands for each kind, a
line that is not in force is left out of the rules in force, and
`rule_text` gives the cited section's words, or an amendment's where one
stands in the section's place.

Every document here is made up, written for this test or by the shared
fixture: a declaration of two sections, "1" and "2", and an amendment
that replaces "2".
"""

from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World
from conftest import executed
from inspections.models import InspectionRule
from inspections.standing import (
    RuleText,
    rule_text,
    rules_in_force,
    standing_rules,
    stands_sql,
)
from inspections.tests.support import (
    LAWN,
    TRASH,
    VEHICLES,
    record_rule,
    run_sql,
)


def _document(
    world: World,
    title: str,
    sections: list[tuple[str, str, str]],
    *,
    association_id: UUID | None = None,
    amends: UUID | None = None,
    effective_date: str = "2021-06-01",
) -> UUID:
    """A document of the fixture's first association, or of another: its
    sections as number, heading and body. With `amends` it is an
    amendment to that document."""
    payload: dict[str, Any] = {
        "association_id": str(association_id or world.association_id),
        "kind": "rules" if amends is None else "amendment",
        "title": title,
        "effective_date": effective_date,
        "sections": [
            {"number": number, "heading": heading, "body": body}
            for number, heading, body in sections
        ],
    }
    if amends is not None:
        payload["amends_document_id"] = str(amends)
    return UUID(executed("record_document", payload, world.admin)["document_id"])


def _ids(rules: dict[str, InspectionRule]) -> dict[str, UUID]:
    return {kind: rule.id for kind, rule in rules.items()}


def _line(rule_id: UUID) -> InspectionRule:
    return InspectionRule.objects.get(pk=rule_id)


# --- Which rule line stands -------------------------------------------------------


@pytest.mark.django_db
def test_the_row_recorded_last_stands_for_each_kind(world: World) -> None:
    """protects=criterion 15: of an association's rule lines of one kind
    the row recorded last stands, so a line recorded wrongly is put right
    by a later one and every reader holds a home to the same line;
    fails_when=`standing_rules` gives an earlier line of a kind once a
    later one was recorded, a line of another kind or of another
    association, or a kind that has no line; the row it gives holds
    another section or pickup day than the line recorded last; or the
    condition for a statement selects other rows than the function
    gives;
    no_claim=the three kinds of the fixture's first association and one
    line of its second; that the greatest id is the row recorded last
    rests on the ids being given in time order, which this test meets
    and does not show apart.
    """
    association = world.association_id
    other = world.company.association_ids[1]
    assert standing_rules(association) == {}
    assert rules_in_force(association) == {}

    first_lawn = record_rule(world, LAWN, section_number="1")
    assert _ids(standing_rules(association)) == {LAWN: first_lawn}
    vehicles = record_rule(world, VEHICLES, section_number="2")
    assert _ids(standing_rules(association)) == {LAWN: first_lawn, VEHICLES: vehicles}
    second_lawn = record_rule(world, LAWN, section_number="2")
    thursday = record_rule(world, TRASH, pickup_weekday=3)
    monday = record_rule(world, TRASH, pickup_weekday=0)
    assert len({first_lawn, second_lawn, vehicles, thursday, monday}) == 5

    # The second association's line is its own.
    theirs = record_rule(
        world,
        VEHICLES,
        association_id=other,
        document_id=_document(
            world,
            "Rules of Alder Association 2",
            [("1", "Vehicles", "A vehicle stands on a driveway and not on a lawn.")],
            association_id=other,
        ),
    )

    stands = standing_rules(association)
    assert _ids(stands) == {LAWN: second_lawn, TRASH: monday, VEHICLES: vehicles}
    assert (stands[LAWN].section_number, stands[LAWN].pickup_weekday) == ("2", None)
    assert (stands[TRASH].kind, stands[TRASH].pickup_weekday) == (TRASH, 0)
    assert stands[VEHICLES].section_number == "2"
    assert _ids(rules_in_force(association)) == _ids(stands)
    assert _ids(standing_rules(other)) == {VEHICLES: theirs}

    # The condition for a statement is the same rule.
    for association_id, lines in (
        (association, {LAWN: second_lawn, TRASH: monday, VEHICLES: vehicles}),
        (other, {VEHICLES: theirs}),
    ):
        selected = run_sql(
            "SELECT line.kind, line.id FROM inspection_rule line "
            "WHERE line.association_id = %s AND " + stands_sql("line"),
            [association_id],
        )
        assert len(selected) == len(lines)
        assert dict(selected) == lines
    assert InspectionRule.objects.count() == 6


@pytest.mark.django_db
def test_a_line_that_is_not_in_force_is_left_out_of_the_rules_in_force(
    world: World,
) -> None:
    """protects=criterion 15: a kind's rule is in force when the row
    recorded last says so: a line withdrawn by a later line that is not
    in force is no rule to hold a home to, though an earlier line of the
    kind was in force, and the kind is in force again once a later line
    says so;
    fails_when=`rules_in_force` holds a kind whose latest line is not in
    force, as when an earlier line that was in force is found; leaves out
    a kind whose latest line is in force; or `standing_rules` leaves out
    the line that stands and is not in force;
    no_claim=the three kinds of one association.
    """
    association = world.association_id
    lawn = record_rule(world, LAWN)
    vehicles = record_rule(world, VEHICLES)
    # A kind whose only line is not in force.
    trash = record_rule(world, TRASH, in_force=False)
    assert _ids(rules_in_force(association)) == {LAWN: lawn, VEHICLES: vehicles}
    assert _ids(standing_rules(association)) == {
        LAWN: lawn,
        TRASH: trash,
        VEHICLES: vehicles,
    }

    withdrawn = record_rule(world, LAWN, in_force=False)
    assert _ids(rules_in_force(association)) == {VEHICLES: vehicles}
    stands = standing_rules(association)
    assert _ids(stands) == {LAWN: withdrawn, TRASH: trash, VEHICLES: vehicles}
    assert [stands[kind].in_force for kind in (LAWN, TRASH, VEHICLES)] == [
        False,
        False,
        True,
    ]

    again = record_rule(world, LAWN)
    collected = record_rule(world, TRASH)
    assert _ids(rules_in_force(association)) == {
        LAWN: again,
        TRASH: collected,
        VEHICLES: vehicles,
    }
    assert _ids(standing_rules(association)) == _ids(rules_in_force(association))


# --- What a rule line's words are -------------------------------------------------


@pytest.mark.django_db
def test_a_rule_lines_words_are_the_cited_sections(world: World) -> None:
    """protects=criterion 15: a rule line's text is the title of its
    document, the section's number, its heading and its body, as they
    stand, so a person holds a picture to the very words a notice then
    quotes;
    fails_when=`rule_text` gives another section's heading or body, as
    the document's first; another document's title; a number other than
    the line's; or names an amendment for a section none has replaced,
    though the document has an amendment to another of its sections;
    no_claim=a document written here with sections 3 and 4.2, and
    section 1 of the fixture's declaration, whose amendment replaces
    section 2 alone.
    """
    document_id = _document(
        world,
        "Rules of Alder Association 1",
        [
            ("3", "Lawns", "The owner of a home keeps its lawn mown."),
            ("4.2", "Vehicles", "A vehicle stands on a driveway and not on a lawn."),
        ],
    )
    lawn = record_rule(world, LAWN, document_id=document_id, section_number="3")
    vehicles = record_rule(
        world, VEHICLES, document_id=document_id, section_number="4.2"
    )
    assert rule_text(_line(lawn)) == RuleText(
        document_id=document_id,
        document_title="Rules of Alder Association 1",
        title="Rules of Alder Association 1",
        number="3",
        heading="Lawns",
        body="The owner of a home keeps its lawn mown.",
        replaced_by_id=None,
        replaced_by_title=None,
    )
    assert rule_text(_line(vehicles)) == RuleText(
        document_id=document_id,
        document_title="Rules of Alder Association 1",
        title="Rules of Alder Association 1",
        number="4.2",
        heading="Vehicles",
        body="A vehicle stands on a driveway and not on a lawn.",
        replaced_by_id=None,
        replaced_by_title=None,
    )
    # Section 1 of the fixture's declaration: its amendment replaces
    # section 2 and leaves this one as it is.
    declared = record_rule(world, LAWN, section_number="1")
    assert rule_text(_line(declared)) == RuleText(
        document_id=world.company.document_id,
        document_title="Declaration of Alder Association 1",
        title="Declaration of Alder Association 1",
        number="1",
        heading="Name",
        body="The community is known as Alder Association 1.",
        replaced_by_id=None,
        replaced_by_title=None,
    )


@pytest.mark.django_db
def test_an_amendments_words_stand_in_a_replaced_sections_place(world: World) -> None:
    """protects=criterion 15: where an amendment has replaced the cited
    section, a rule line's text is the amendment's: its title, and the
    heading and the body of its section of the same number, with the
    cited document still named, so no notice quotes words that no longer
    stand;
    fails_when=`rule_text` gives the replaced section's heading or body,
    or the cited document's title as the title the words stand under;
    drops the cited document or the amendment; does not change for a
    line that was recorded before the amendment; gives an earlier
    amendment's words where a later one has a section of that number; or
    changes for an amendment that has no section of that number;
    no_claim=the fixture's declaration and its amendment, and a document
    written here with two amendments of its own. Which amendment has
    replaced a section is the documents piece's rule and is asked there.
    """
    # The fixture's declaration: section 2 is replaced by its amendment.
    pets = record_rule(world, LAWN, section_number="2")
    assert rule_text(_line(pets)) == RuleText(
        document_id=world.company.document_id,
        document_title="Declaration of Alder Association 1",
        title="First Amendment to Declaration of Alder Association 1",
        number="2",
        heading="Pets",
        body="A home may keep a cat, a dog or a caged bird.",
        replaced_by_id=world.company.amendment_id,
        replaced_by_title="First Amendment to Declaration of Alder Association 1",
    )

    # A line recorded before its section is replaced, by an amendment
    # whose section has another heading.
    document_id = _document(
        world,
        "Rules of Alder Association 1",
        [
            ("7", "Trash", "Bins are kept out of sight from the street."),
            ("8", "Vehicles", "A vehicle stands on a driveway and not on a lawn."),
        ],
    )
    trash = record_rule(world, TRASH, document_id=document_id, section_number="7")
    vehicles = record_rule(world, VEHICLES, document_id=document_id, section_number="8")
    as_recorded = RuleText(
        document_id=document_id,
        document_title="Rules of Alder Association 1",
        title="Rules of Alder Association 1",
        number="7",
        heading="Trash",
        body="Bins are kept out of sight from the street.",
        replaced_by_id=None,
        replaced_by_title=None,
    )
    assert rule_text(_line(trash)) == as_recorded
    first = _document(
        world,
        "First Amendment to the Rules of Alder Association 1",
        [("7", "Containers", "Bins and bags are kept behind the home.")],
        amends=document_id,
        effective_date="2023-01-01",
    )
    replaced = RuleText(
        document_id=document_id,
        document_title="Rules of Alder Association 1",
        title="First Amendment to the Rules of Alder Association 1",
        number="7",
        heading="Containers",
        body="Bins and bags are kept behind the home.",
        replaced_by_id=first,
        replaced_by_title="First Amendment to the Rules of Alder Association 1",
    )
    assert rule_text(_line(trash)) == replaced
    assert replaced != as_recorded
    # The other section of the document is as it was.
    untouched = rule_text(_line(vehicles))
    assert (untouched.title, untouched.heading, untouched.replaced_by_id) == (
        "Rules of Alder Association 1",
        "Vehicles",
        None,
    )

    # A later amendment with a section of that number stands in its
    # place; one with no such section changes nothing.
    second = _document(
        world,
        "Second Amendment to the Rules of Alder Association 1",
        [("7", "Bins", "Bins stand in a garage or behind a fence.")],
        amends=document_id,
        effective_date="2024-01-01",
    )
    _document(
        world,
        "Third Amendment to the Rules of Alder Association 1",
        [("9", "Signs", "One sign may stand in a yard.")],
        amends=document_id,
        effective_date="2025-01-01",
    )
    assert rule_text(_line(trash)) == RuleText(
        document_id=document_id,
        document_title="Rules of Alder Association 1",
        title="Second Amendment to the Rules of Alder Association 1",
        number="7",
        heading="Bins",
        body="Bins stand in a garage or behind a fence.",
        replaced_by_id=second,
        replaced_by_title="Second Amendment to the Rules of Alder Association 1",
    )
    assert rule_text(_line(vehicles)) == untouched
