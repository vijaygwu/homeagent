"""The stand-in for the architectural request agent's model (criterion 17
of docs/specs/m4-8-architectural-request-agent.md), held to the answer key
of the made-up documents and to the spec's two tables, which are written
out here a second time.

No test here has a database, and none calls a model.
"""

import ast
import json
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command

from agents import architectural_request_stand_in as module
from agents.architectural_request import (
    CheckedReading,
    RequestSent,
    build_request,
    check_reading,
)
from agents.architectural_request_stand_in import StandInRequestReader
from agents.owner_reply import DocumentGiven, SectionGiven
from world import generator

Json = dict[str, Any]
TEMPLATES = Path(generator.__file__).parent / "templates"

ROOFS = "maintenance_roofs"
WALLS = "maintenance_exterior_walls"
DOORS = "maintenance_windows_and_doors"
PATIOS = "maintenance_balconies_and_patios"
LANDSCAPING = "maintenance_lot_landscaping"

# For each of the 24: the fact of the answer key that says who maintains
# the part, or None, and whether its color and its material are named (Y),
# missing (M) or do not apply (-).
TABLE: dict[str, tuple[str | None, str]] = {
    "Replace the shingle roof with the same color and style.": (ROOFS, "YY"),
    "Replace the roof with standing seam metal in dark bronze.": (ROOFS, "YY"),
    "Replace the damaged tile roof with matching tile.": (ROOFS, "YY"),
    "Add gutters and downspouts in white.": (None, "YM"),
    "Add twelve solar panels on the south side of the roof.": (ROOFS, "--"),
    "Install solar panels on the rear roof slope.": (ROOFS, "--"),
    "Install a solar water heater on the rear roof.": (ROOFS, "--"),
    "Install a home battery on the side wall next to the meter.": (WALLS, "--"),
    "Repaint the exterior in a light gray with white trim.": (WALLS, "Y-"),
    "Repaint the shutters black.": (None, "Y-"),
    "Change the front door color to dark blue.": (DOORS, "Y-"),
    "Repaint the garage door to match the trim.": (None, "Y-"),
    "Replace the front lawn with drought-tolerant plants.": (LANDSCAPING, "--"),
    "Remove the dead oak in the front yard and plant two smaller trees.": (
        LANDSCAPING,
        "--",
    ),
    "Install low-voltage lighting along the front path.": (None, "--"),
    "Add a paver walkway from the driveway to the side gate.": (None, "MY"),
    "Install a six-foot wood privacy fence along the back lot line.": (None, "MY"),
    "Replace the existing chain link fence with white vinyl.": (None, "YY"),
    "Add a gate to the side yard fence.": (None, "MM"),
    "Extend the back fence by ten feet on the left side.": (None, "MM"),
    "Enclose the existing patio as a sunroom.": (PATIOS, "MM"),
    "Build a storage shed in the back corner of the lot.": (None, "MM"),
    "Build a screened porch on the back of the house.": (None, "MM"),
    "Add a pergola over the back patio.": (PATIOS, "MM"),
}
STATES = {"named": "Y", "does_not_apply": "-"}


@pytest.fixture(scope="module")
def full_files(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The world of seed 1 at the full scale with its documents and their
    answer key, by the commands that write them, which read no database."""
    folder = tmp_path_factory.mktemp("architectural-stand-in-full")
    call_command(
        "generate_world", "--seed", "1", "--scale", "full", "--out", str(folder)
    )
    call_command("build_documents", "--dir", str(folder))
    return folder


def lines_of(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def associations(folder: Path) -> list[tuple[Json, list[DocumentGiven]]]:
    """Each association's facts, with its documents as whoever builds a
    request hands them in: a section an amendment replaced is marked."""
    lines = lines_of(folder / "documents.jsonl")
    replaced = {
        (line["amends"], section["number"])
        for line in lines
        if line["amends"]
        for section in line["sections"]
    }
    return [
        (
            facts["facts"],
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
                for line in lines
                if line["association"] == facts["association"]
            ],
        )
        for facts in lines_of(folder / "document-facts.jsonl")
    ]


def read(text: str, documents: list[DocumentGiven]) -> tuple[CheckedReading, Any]:
    """What the check makes of the stand-in's reading of a text, and the
    reading."""
    request = build_request(RequestSent("other", text), documents)
    reply = StandInRequestReader().read(request)
    assert reply.reading is not None and reply.no_reply is None
    assert reply == type(reply)(reply.reading, None)
    return check_reading(reply.reading, request), reply.reading


def holds_the_key(made: CheckedReading, facts: Json) -> None:
    """The days and what silence means are the answer key's, each quoted
    from the section the key names and holding its clause."""
    limit, silence = made.limit, made.silence
    assert limit is not None and silence is not None
    assert (limit.days, limit.withheld) == (
        facts["architectural_response_days"]["value"],
        None,
    )
    assert silence.means == facts["architectural_no_response"]["value"]
    for part, fact in (
        (limit, "architectural_response_days"),
        (silence, "architectural_no_response"),
    ):
        (source,) = facts[fact]["sources"]
        assert part.source.document_id == source["document"]
        assert part.source.section_number == source["section"]
        assert source["text"] in part.source.quotation


def test_the_table_is_the_worlds_24() -> None:
    """protects=the stand-in knows each made-up request by its own words;
    fails_when=a wording of the world is not in the stand-in's table or in
    this one, or either holds another;
    no_claim=what an owner types is not among them.
    """
    written = {
        line
        for path in TEMPLATES.glob("arc_*.txt")
        for line in path.read_text().splitlines()
        if line
    }
    assert len(written) == 24
    assert set(TABLE) == set(module.KNOWN) == written


def test_the_stand_in_agrees_with_the_answer_key(full_files: Path) -> None:
    """protects=criterion 17: in each of the 50 associations and for each of
    the 24 wordings the card says what the documents say, and what the
    request names and does not name is the spec's table;
    fails_when=a number of days, a meaning of silence, who maintains a part
    or what is missing is another than the key's or the table's; a sentence
    does not hold the key's clause; or the check drops a part;
    no_claim=the made-up documents have three wordings of each clause, and
    a real association's are read by no stand-in.
    """
    held = associations(full_files)
    assert len(held) == 50
    seen = {"approved": 0, "denied": 0, "asks": 0}
    for facts, documents in held:
        seen[facts["architectural_no_response"]["value"]] += 1
        for text, (fact, table) in TABLE.items():
            made, reading = read(text, documents)
            assert (made.dropped, made.given_read, made.invalid) == ((), True, False)
            holds_the_key(made, facts)
            if fact is None:
                assert made.upkeep is None
            else:
                assert made.upkeep is not None
                assert made.upkeep.who == facts[fact]["value"]
                (source,) = facts[fact]["sources"]
                assert made.upkeep.source.section_number == source["section"]
                assert source["text"] in made.upkeep.source.quotation
            said = {entry.thing: STATES[entry.state] for entry in reading.given}
            assert said.get("colors", "M") + said.get("materials", "M") == table
            (asks,) = made.asked
            if asks.things == ("plans", "colors", "materials"):
                missing = tuple(
                    thing
                    for thing, state in zip(("colors", "materials"), table, strict=True)
                    if state == "M"
                )
                assert (made.missing, made.by_hand) == (missing, ("plans",))
            else:
                assert asks.things == ("drawings", "samples")
                assert (made.missing, made.by_hand) == ((), ("drawings", "samples"))
        seen["asks"] += asks.things[0] == "plans"
    assert seen == {"approved": 20, "denied": 30, "asks": 32}


def test_a_text_it_does_not_know_is_not_read(full_files: Path) -> None:
    """protects=a visitor who types a request of their own is told what the
    documents say, and that the request itself was not read;
    fails_when=a day, a meaning or a rule is lost for such a text, or
    anything is called missing or maintained by anyone;
    no_claim=a known text in other words, or with one more, is not known.
    """
    for facts, documents in associations(full_files):
        for text in (
            "Paint my door a made-up color.",
            "Repaint the shutters black. And the door.",
            "repaint the shutters black.",
        ):
            made, reading = read(text, documents)
            holds_the_key(made, facts)
            assert reading.given is None and made.dropped == ()
            assert (made.given_read, made.missing, made.upkeep) == (False, (), None)
            assert len(made.asked) == 1
        spaced, _ = read("  Repaint the\nshutters  black. ", documents)
        assert spaced.given_read


def test_documents_of_another_wording_give_nothing() -> None:
    """protects=the stand-in says nothing of documents it cannot read, and a
    replaced section is not read;
    fails_when=a part is found where the made-up clause is not in force
    under its heading;
    no_claim=a real model is what reads other wordings.
    """
    clause = "The committee gives a written decision within 30 days."
    documents = [
        DocumentGiven(
            "one",
            "declaration",
            "D",
            (
                SectionGiven("7.1", module.LIMIT_HEADING, clause, is_replaced=True),
                SectionGiven("7.2", module.SILENCE_HEADING, "Silence is consent."),
                SectionGiven("7.3", "Another Heading", clause),
            ),
        )
    ]
    made, _ = read("Add a pergola over the back patio.", documents)
    assert made == CheckedReading(given_read=True)


def test_the_stand_in_takes_no_model_client() -> None:
    """protects=a hosted copy reads a request with code of this project's
    own;
    fails_when=the module imports anything but Python's own modules, the
    agent, the sentence functions and the stand-in's id;
    no_claim=it reads this file's imports and follows none: the agent's own
    module takes its types from modules that do import a client.
    """
    tree = ast.parse(Path(module.__file__).read_text())
    taken = {
        node.module: {name.name for name in node.names}
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }
    assert set(taken) == {
        "collections.abc",
        "dataclasses",
        "typing",
        "agents.architectural_request",
        "agents.model",
        "agents.quoting",
    }
    assert taken["agents.model"] == {"STAND_IN_MODEL"}
