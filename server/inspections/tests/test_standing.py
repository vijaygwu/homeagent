"""Which rule line stands, and what a rule line's words are
(docs/specs/m4-7-1-inspections.md, "One rule each" and the second
sentence of criterion 15): the row recorded last stands for each kind, a
line that is not in force is left out of the rules in force, and
`rule_text` gives the cited section's words, or an amendment's where one
stands in the section's place.

Every document here is made up, written for this test or by the shared
fixture: a declaration of two sections, "1" and "2", and an amendment
that replaces "2".

The last two tests hold the digest of a rule's words
(docs/specs/m4-7-2-photograph-reading.md): what it is of, and that a
line's digest follows its words as they stand.
"""

import hashlib
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World
from conftest import executed
from inspections.models import InspectionRule
from inspections.standing import (
    RuleText,
    lines_in_force,
    rule_text,
    rule_words_sha256,
    rules_in_force,
    standing_rules,
    stands_sql,
    words_sha256,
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


# --- The digest of a rule's words -------------------------------------------------
# (docs/specs/m4-7-2-photograph-reading.md, "Tables")

# The SHA-256 of three sections' words, each worked out apart from the
# code: of the number, the heading and the body with one line feed between
# them, in UTF-8.
LAWNS_DIGEST = "81b33ede7b3175c1c9fae381fe38e97933637c498349c7af219604a300c03ada"
TRASH_DIGEST = "9a03602f2965a0f25ea7c0eaa34ddf681f697ad1f293b2c0a85296489d951bb3"
CONTAINERS_DIGEST = "9294c7838806250096061279d1c63ad5f610debe066ab2031cdc49752c3884b3"


def test_the_digest_is_of_a_sections_number_heading_and_body() -> None:
    """protects=a reading holds, beside the rule line it was held
    against, which words stood: one digest, of the section's number, its
    heading and its body, each on a line of its own, and of nothing else;
    fails_when=`words_sha256` gives another digest than the SHA-256 of
    the three texts with one line feed between them, as with a line feed
    at the end, another divider or another order; the digest does not
    change with each of the three; two sections whose texts are divided
    at other places give one digest; or it is not 64 hexadecimal
    characters in lower case;
    no_claim=the texts written out here; no database is asked.
    """
    number, heading, body = "3", "Lawns", "The owner of a home keeps its lawn mown."
    digest = words_sha256(number, heading, body)
    assert digest == LAWNS_DIGEST
    assert digest == hashlib.sha256(f"{number}\n{heading}\n{body}".encode()).hexdigest()
    assert len(digest) == 64 and digest == digest.lower()
    # Each of the three is in it, in its place.
    assert words_sha256("4", heading, body) != digest
    assert words_sha256(number, "Lawn", body) != digest
    assert words_sha256(number, heading, body + " ") != digest
    assert words_sha256(heading, number, body) != digest
    assert words_sha256(number, body, heading) != digest
    # With a line feed at the end it is another.
    assert digest != "e56f4cc101d1e340e5f806add8efa3a561caba37cefe3d0cb07760de8ba2c320"
    # Not the texts run together: where one ends is part of it.
    assert words_sha256("3", "Lawns The", "owner") != words_sha256(
        "3", "Lawns", "The owner"
    )
    assert words_sha256("3", "é", "中") == (
        hashlib.sha256("3\né\n中".encode()).hexdigest()
    )


@pytest.mark.django_db
def test_a_rule_lines_digest_is_of_its_words_as_they_stand(world: World) -> None:
    """protects=inspection rule 22 and the closing rule: a rule line's id
    does not say which words stood, so a reading holds the digest of the
    words beside the line, by one maker: `rule_words_sha256`, of what
    `rule_text` gives for the line now;
    fails_when=a line's digest is not the digest of its section's
    number, heading and body as `rule_text` gives them; the title of the
    document is in it, so that two documents with the same section under
    two titles give two digests; it does not change, for the same row,
    once an amendment has replaced the cited section; it changes for an
    amendment to another section; or `lines_in_force` gives a kind that is
    not in force, another line than the one that stands, another digest
    than the line's, or the kinds in another order than lawn, trash
    containers, vehicles;
    no_claim=two documents written here, and the fixture's declaration;
    which amendment stands in a section's place is the documents
    piece's rule.
    """
    association = world.association_id
    sections = [
        ("3", "Lawns", "The owner of a home keeps its lawn mown."),
        ("7", "Trash", "Bins are kept out of sight from the street."),
    ]
    rules = _document(world, "Rules of Alder Association 1", sections)
    other_title = _document(world, "Community Standards, as restated", sections)
    lawn = record_rule(world, LAWN, document_id=rules, section_number="3")
    assert rule_words_sha256(_line(lawn)) == LAWNS_DIGEST
    words = rule_text(_line(lawn))
    assert rule_words_sha256(_line(lawn)) == words_sha256(
        words.number, words.heading, words.body
    )
    # The same section under another title: the same digest.
    restated = record_rule(world, LAWN, document_id=other_title, section_number="3")
    assert rule_text(_line(restated)).title != words.title
    assert rule_words_sha256(_line(restated)) == LAWNS_DIGEST

    trash = record_rule(world, TRASH, document_id=rules, section_number="7")
    assert rule_words_sha256(_line(trash)) == TRASH_DIGEST
    # The lines in force with their digests, in the order of the kinds,
    # each the line that stands.
    declared = record_rule(world, VEHICLES, section_number="1")
    held = lines_in_force(association)
    assert list(held) == [LAWN, TRASH, VEHICLES]
    assert {kind: (line.rule.id, line.text_sha256) for kind, line in held.items()} == {
        LAWN: (restated, LAWNS_DIGEST),
        TRASH: (trash, TRASH_DIGEST),
        VEHICLES: (
            declared,
            "bddae63570549685d4249affcccb72b43c1ff1293932bedd6553e400c930202c",
        ),
    }

    # An amendment replaces the trash section: the row is the same, and
    # its digest is of the amendment's words. The lawn's is as it was.
    _document(
        world,
        "First Amendment to the Rules of Alder Association 1",
        [("7", "Containers", "Bins and bags are kept behind the home.")],
        amends=rules,
        effective_date="2023-01-01",
    )
    assert rule_words_sha256(_line(trash)) == CONTAINERS_DIGEST
    after = lines_in_force(association)
    assert (after[TRASH].rule.id, after[TRASH].text_sha256) == (
        trash,
        CONTAINERS_DIGEST,
    )
    assert after[LAWN].text_sha256 == LAWNS_DIGEST

    # A kind whose line is not in force is not among them.
    record_rule(world, TRASH, document_id=rules, section_number="7", in_force=False)
    assert list(lines_in_force(association)) == [LAWN, VEHICLES]
    assert lines_in_force(world.company.association_ids[1]) == {}
