"""The demo's new association, Quillmere Commons
(docs/specs/m5-1-association-onboarding.md, "The demo and the gate").

No test here has a database, and none calls a model.
"""

from typing import Any

from agents.onboarding import (
    FOUND,
    NOTHING_FOUND,
    TWO_ANSWERS,
    CheckedSheet,
    build_request,
    check_sheet,
    to_propose,
)
from agents.onboarding_stand_in import stand_in_reading
from agents.owner_reply import DocumentGiven, SectionGiven
from documents.commands.record_document import RecordDocumentSectionPayload
from onboarding.rules import SHEET_RULE_NAMES, Value
from onboarding.splitting import named_sections
from world import params, quillmere


def sheet(documents: list[dict[str, Any]]) -> CheckedSheet:
    """What the stand-in and the check make of the documents."""
    replaced = {
        (line["amends"], section["number"])
        for line in documents
        if line["amends"]
        for section in line["sections"]
    }
    request = build_request(
        [
            DocumentGiven(
                line["key"],
                line["kind"],
                line["title"],
                tuple(
                    SectionGiven(
                        section["number"],
                        section["heading"],
                        section["body"],
                        (line["key"], section["number"]) in replaced,
                    )
                    for section in line["sections"]
                ),
            )
            for line in documents
        ]
    )
    return check_sheet(stand_in_reading(request), request)


def test_its_sheet_is_what_the_spec_shows() -> None:
    """protects=the moment to show: 29 rules found, a late fee an amendment
    changed, one contradiction, two rules on which nothing was found, and a
    count of homes that is off by two;
    fails_when=a template or a figure changes what the visitor sees;
    no_claim=nothing says that a real association's documents read so.
    """
    checked = sheet(quillmere.documents())
    answers = {name: checked.answer(name) for name in SHEET_RULE_NAMES}
    by_state = {
        state: [name for name, answer in answers.items() if answer.state == state]
        for state in (FOUND, TWO_ANSWERS, NOTHING_FOUND)
    }
    assert len(by_state[FOUND]) == 29
    assert by_state[TWO_ANSWERS] == ["fine_first_cents"]
    assert by_state[NOTHING_FOUND] == [
        "hearing_notice_days",
        "maintenance_heating_and_cooling",
    ]
    fines = answers["fine_first_cents"].given
    assert {
        (one.value, one.sources[0].document_id, one.sources[0].section_number)
        for one in fines
    } == {
        (Value("cents", number=5_000), "quillmere:rules", "8"),
        (Value("cents", number=2_500), "quillmere:declaration", "9.1"),
    }
    late_fee = answers["late_fee"]
    assert late_fee.value == Value("cents", number=5_000)
    assert late_fee.given[0].sources[0].document_id == "quillmere:amendment"
    assert checked.answer("unit_count").value == Value("count", number=84)
    assert checked.answer("state").value == Value("choice", choice=quillmere.STATE)
    assert sum(map(len, to_propose(checked).values())) == 29


def test_its_documents_can_be_recorded() -> None:
    """protects=five documents and one amendment, the last, which replaces
    the section on late fees of $35.00 by itself;
    fails_when=a number stands twice or is skipped, a text is one the command
    refuses, or the amendment names another section;
    no_claim=nothing is recorded here.
    """
    documents = quillmere.documents()
    assert [line["kind"] for line in documents] == [
        *("declaration", "bylaws", "rules", "insurance_summary", "reserve_study"),
        "amendment",
    ]
    declaration, amendment = documents[0], documents[-1]
    assert amendment["amends"] == declaration["key"]
    assert len({line["title"] for line in documents}) == 6
    for line in documents:
        numbers = [section["number"] for section in line["sections"]]
        assert len(set(numbers)) == len(numbers)
        for section in line["sections"]:
            RecordDocumentSectionPayload(**section)
    upkeep = [
        section["number"]
        for section in declaration["sections"]
        if section["heading"].startswith("Maintenance: ")
    ]
    assert upkeep == [f"5.{place}" for place in range(1, 9)]
    ((replaced,), (changed,)) = (
        [one for one in line["sections"] if one["number"] == "4.3"]
        for line in (declaration, amendment)
    )
    assert "$35.00" in replaced["body"] and "$50.00" in changed["body"]
    (named,) = named_sections(changed["body"])
    assert named.number == changed["number"]


def test_it_has_82_homes_and_a_name_of_its_own() -> None:
    """protects=two homes fewer than the declaration says, each with a label
    of its own, and a name the made-up world gives no association;
    fails_when=a home is added or a label stands twice;
    no_claim=no owner and no balance is made up for them.
    """
    assert len(quillmere.HOMES) == 82 == quillmere.HOMES_IN_THE_DECLARATION - 2
    assert len({label for label, _ in quillmere.HOMES}) == 82
    assert len({street for _, street in quillmere.HOMES}) == 82
    # The world's names end in the words of their kind.
    assert not quillmere.NAME.endswith(tuple(params.KIND_SUFFIX.values()))
    assert quillmere.documents() == quillmere.documents()
