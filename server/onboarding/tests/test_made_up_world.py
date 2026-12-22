"""The table, the splitter and the stand-in on the whole made-up world
(criteria 1, 4 and 12 of docs/specs/m5-1-association-onboarding.md): its 303
documents and the answer key of its 50 associations.

No test here has a database, and none calls a model.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command

from agents.onboarding import (
    FOUND,
    NO_RULE_SET,
    NOT_CERTAIN,
    CheckedSheet,
    FoundRead,
    SheetModelRequest,
    SheetReading,
    build_request,
    check_sheet,
)
from agents.onboarding_stand_in import stand_in_reading
from agents.owner_reply import DocumentGiven, SectionGiven
from onboarding.rules import RULES, Value
from onboarding.splitting import named_sections, split_sections

Json = dict[str, Any]


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The world of seed 1 at the full scale with both files of its documents
    and their answer key, by the commands that write them, which read no
    database."""
    folder = tmp_path_factory.mktemp("onboarding-world")
    call_command(
        "generate_world", "--seed", "1", "--scale", "full", "--out", str(folder)
    )
    for command in ("build_documents", "build_inspections", "build_upkeep"):
        call_command(command, "--dir", str(folder))
    return folder


def lines_of(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def documents_of(world: Path) -> list[Json]:
    return lines_of(world / "documents.jsonl") + lines_of(world / "documents-2.jsonl")


def given(lines: list[Json]) -> list[DocumentGiven]:
    """Documents as whoever builds a request hands them in: a section an
    amendment replaced is marked."""
    replaced = {
        (line["amends"], section["number"])
        for line in lines
        if line["amends"]
        for section in line["sections"]
    }
    return [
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
        for line in lines
    ]


def sheets(world: Path) -> list[tuple[Json, SheetModelRequest, SheetReading]]:
    """Each association's facts, with its request and what the stand-in reads
    in it."""
    lines = documents_of(world)
    made = []
    for facts in lines_of(world / "document-facts.jsonl"):
        own = [line for line in lines if line["association"] == facts["association"]]
        request = build_request(given(own))
        made.append((facts, request, stand_in_reading(request)))
    return made


def key_value(fact: Any, kind: str) -> Value:
    """A value of the answer key as the table writes it."""
    if fact is None:
        return Value("no_rule")
    if isinstance(fact, dict):
        if fact["kind"] == "flat":
            return Value("cents", number=fact["cents"])
        return Value("percent", number=fact["percent"])
    if isinstance(fact, str):
        return Value("choice", choice=fact)
    return Value(kind, number=fact)


def misses(facts: Json, checked: CheckedSheet) -> list[tuple[Any, ...]]:
    """Each answer that is not the key's, with its sentences."""
    wrong = []
    for rule in RULES:
        fact = facts["facts"][rule.name]
        right = key_value(fact["value"], rule.kinds[0])
        answer = checked.answer(rule.name)
        state = NO_RULE_SET if fact["value"] is None else FOUND
        places = [(one["document"], one["section"]) for one in fact["sources"]]
        if fact["speaks_of"]:
            spoken = fact["speaks_of"]
            places = [(spoken["document"], spoken["section"])]
        held = (
            (answer.state, answer.value) == (state, right)
            and answer.given[0].sources[0].document_id
            and all(
                (one.document_id, one.section_number) in places
                for one in answer.given[0].sources
            )
        )
        if not held:
            wrong.append((facts["association"], rule.name, right, answer))
    return wrong


def test_the_stand_ins_sheet_is_the_answer_key_in_every_association(
    world: Path,
) -> None:
    """protects=each of the 34 answers of each of the 50 associations is the
    answer key's, by the stand-in and the check, from the section the key
    names and never from one an amendment replaced;
    fails_when=an answer is missed, another, not certain, or from another
    section;
    no_claim=these are the world's own wordings, which the stand-in knows.
    """
    made = sheets(world)
    assert len(made) == 50
    found = [
        miss
        for facts, request, reading in made
        for miss in misses(facts, check_sheet(reading, request))
    ]
    assert found == []
    # What an amendment changed is read from the amendment.
    assert sum(facts["amendment"] is not None for facts, _, _ in made) == 18


def test_a_lease_given_for_short_stays_too_leaves_them_found(world: Path) -> None:
    """protects=criterion 13's exemption: in the associations whose shortest
    lease rules short stays out, that sentence given for short-term rentals
    too does not make the rule uncertain;
    fails_when=one of the 36 is not certain, or the exemption covers another
    rule;
    no_claim=nothing says that a real document means it so.
    """
    count = 0
    for facts, request, reading in sheets(world):
        if not facts["facts"]["short_term_rentals"]["also_supported_by"]:
            continue
        count += 1
        (lease,) = (one for one in reading.found if one.rule == "minimum_lease_months")
        said = lease.model_dump() | {
            "rule": "short_term_rentals",
            "kind": "choice",
            "number": None,
            "choice": "prohibited",
        }
        more = SheetReading(found=[*reading.found, FoundRead.model_validate(said)])
        checked = check_sheet(more, request)
        assert [one.broke for one in checked.dropped] == ["value_not_quoted"]
        assert misses(facts, checked) == []
        # The same sentence given for a rule that is not on the list.
        said |= {"rule": "maintenance_roofs", "choice": "owner"}
        more = SheetReading(found=[*reading.found, FoundRead.model_validate(said)])
        answer = check_sheet(more, request).answer("maintenance_roofs")
        assert answer.state == NOT_CERTAIN
    assert count == 36


def test_every_document_of_the_world_splits_back_to_its_sections(world: Path) -> None:
    """protects=each of the 303 documents, written out as text in three ways,
    gives back exactly its sections, with no question, nothing missing and no
    line named, and what stands above them as text in no section;
    fails_when=a number, a heading or a text differs in one of them;
    no_claim=these texts have no list, no contents and no wrapped line.
    """
    lines = documents_of(world)
    assert len(lines) == 303
    begins = 0
    for line in lines:
        is_amendment = line["kind"] == "amendment"
        own = [(one["number"], one["heading"], one["body"]) for one in line["sections"]]
        begins += is_amendment and own[0][2].startswith("Section ")
        for form in ("{} {}\n{}", "Section {}. {}\n{}\n", "{}. {}\n\n{}\n"):
            text = "\n".join([line["title"], *(form.format(*one) for one in own)])
            split = split_sections(text, is_amendment=is_amendment)
            made = [(one.number, one.heading, one.body) for one in split.sections]
            assert made == own, line["key"]
            assert split.question is None and not split.begins_again
            assert [one.text for one in split.outside] == [line["title"]]
            assert not any(one.missing or one.numbers_in_text for one in split.sections)
    assert begins == 11


def test_each_amendment_of_the_world_suggests_its_own_number(world: Path) -> None:
    """protects=each of the 18 amendments names in its text the section of
    its own number and no other;
    fails_when=one of them suggests another number, or none;
    no_claim=a real amendment is worded in more ways.
    """
    amendments = [line for line in documents_of(world) if line["amends"]]
    assert len(amendments) == 18
    for line in amendments:
        for section in line["sections"]:
            named = [one.number for one in named_sections(section["body"])]
            assert named == [section["number"]], line["key"]
