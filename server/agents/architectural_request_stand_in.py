"""The stand-in for the architectural request agent's model: code that reads
the made-up documents and calls nothing
(docs/specs/m4-8-architectural-request-agent.md, "The stand-in").

For any text of an owner it finds the time to decide, what silence means and
what the rules ask for, each in the section in force under the heading the
made-up documents give it and in the sentence that holds their own clause.
What the request names, and who maintains the part of the home it changes,
it knows for the 24 made-up requests alone, by the table below. For any
other text it says that what the owner named was not read.

What it returns is checked as a model's reply is. This module imports no
model client.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from agents.architectural_request import (
    ArchitecturalModelRequest,
    AskedRead,
    GivenRead,
    LimitRead,
    NamedThing,
    ReaderReply,
    SilenceRead,
    StandInReading,
    State,
    Thing,
    UpkeepRead,
)
from agents.model import STAND_IN_MODEL
from agents.quoting import one_spaced, sentences_of

LIMIT_HEADING = "Architectural Control: Review of Requests"
SILENCE_HEADING = "Architectural Control: Requests Left Unanswered"
ASKED_HEADING = "Architectural Requests"

# The clauses the made-up documents state each fact in.
LIMIT_CLAUSE = re.compile(r"\ba written decision within ([0-9]{1,3}) days\b")
SILENCE_CLAUSE = re.compile(
    r"\ba request the committee fails to answer in time is treated as "
    r"(approved|denied)\b"
)
ASKED_CLAUSES: tuple[tuple[re.Pattern[str], tuple[Thing, ...]], ...] = (
    (re.compile(r"\bplans, colors and materials\b"), ("plans", "colors", "materials")),
    (re.compile(r"\bdrawings and samples\b"), ("drawings", "samples")),
)
UPKEEP_CLAUSE = (
    r"\b{part} (?:is|are) maintained by the (Association|owner of the home)\b"
)


@dataclass(frozen=True)
class HomePart:
    """A part of a home: the heading of the section that says who maintains
    it, and how the section's clause names it."""

    heading: str
    named: str


ROOFS = HomePart("Maintenance: Roofs", "the roofs")
WALLS = HomePart("Maintenance: Exterior Walls", "the exterior walls")
DOORS = HomePart("Maintenance: Windows and Doors", "the windows and doors")
PATIOS = HomePart("Maintenance: Balconies and Patios", "the balconies and patios")
LANDSCAPING = HomePart("Maintenance: Landscaping of a Lot", "the landscaping of a lot")


@dataclass(frozen=True)
class KnownRequest:
    """What one of the 24 names. `colors` and `materials` are the owner's
    own words, `NO_SUCH` where the change has none, or None where the
    request does not name it, which is then missing."""

    part: HomePart | None
    colors: str | None
    materials: str | None


NO_SUCH = ""

KNOWN: dict[str, KnownRequest] = {
    # Roofs.
    "Replace the shingle roof with the same color and style.": KnownRequest(
        ROOFS, "the same color", "shingle"
    ),
    "Replace the roof with standing seam metal in dark bronze.": KnownRequest(
        ROOFS, "dark bronze", "standing seam metal"
    ),
    "Replace the damaged tile roof with matching tile.": KnownRequest(
        ROOFS, "matching tile", "tile"
    ),
    "Add gutters and downspouts in white.": KnownRequest(None, "white", None),
    # Solar.
    "Install solar panels on the rear roof slope.": KnownRequest(
        ROOFS, NO_SUCH, NO_SUCH
    ),
    "Add twelve solar panels on the south side of the roof.": KnownRequest(
        ROOFS, NO_SUCH, NO_SUCH
    ),
    "Install a solar water heater on the rear roof.": KnownRequest(
        ROOFS, NO_SUCH, NO_SUCH
    ),
    "Install a home battery on the side wall next to the meter.": KnownRequest(
        WALLS, NO_SUCH, NO_SUCH
    ),
    # Paint.
    "Repaint the exterior in a light gray with white trim.": KnownRequest(
        WALLS, "light gray", NO_SUCH
    ),
    "Change the front door color to dark blue.": KnownRequest(
        DOORS, "dark blue", NO_SUCH
    ),
    "Repaint the garage door to match the trim.": KnownRequest(
        None, "match the trim", NO_SUCH
    ),
    "Repaint the shutters black.": KnownRequest(None, "black", NO_SUCH),
    # Landscaping.
    "Remove the dead oak in the front yard and plant two smaller trees.": (
        KnownRequest(LANDSCAPING, NO_SUCH, NO_SUCH)
    ),
    "Replace the front lawn with drought-tolerant plants.": KnownRequest(
        LANDSCAPING, NO_SUCH, NO_SUCH
    ),
    "Add a paver walkway from the driveway to the side gate.": KnownRequest(
        None, None, "paver"
    ),
    "Install low-voltage lighting along the front path.": KnownRequest(
        None, NO_SUCH, NO_SUCH
    ),
    # Fences.
    "Install a six-foot wood privacy fence along the back lot line.": KnownRequest(
        None, None, "wood"
    ),
    "Replace the existing chain link fence with white vinyl.": KnownRequest(
        None, "white", "vinyl"
    ),
    "Add a gate to the side yard fence.": KnownRequest(None, None, None),
    "Extend the back fence by ten feet on the left side.": KnownRequest(
        None, None, None
    ),
    # Additions.
    "Build a screened porch on the back of the house.": KnownRequest(None, None, None),
    "Add a pergola over the back patio.": KnownRequest(PATIOS, None, None),
    "Enclose the existing patio as a sunroom.": KnownRequest(PATIOS, None, None),
    "Build a storage shed in the back corner of the lot.": KnownRequest(
        None, None, None
    ),
}


def _sentences(
    request: ArchitecturalModelRequest, heading: str
) -> Iterator[tuple[dict[str, Any], str]]:
    """Each sentence of the sections that were sent under a heading, with
    the three fields a part names it by."""
    for document in request.documents:
        for section in document.sections:
            if section.heading != heading:
                continue
            for sentence in sentences_of(section.body):
                source = {
                    "document": document.reference,
                    "section": section.number,
                    "quotation": sentence,
                }
                yield source, sentence


def _limit(request: ArchitecturalModelRequest) -> LimitRead | None:
    for source, sentence in _sentences(request, LIMIT_HEADING):
        if clause := LIMIT_CLAUSE.search(sentence):
            return LimitRead(**source, days=int(clause[1]))
    return None


def _silence(request: ArchitecturalModelRequest) -> SilenceRead | None:
    for source, sentence in _sentences(request, SILENCE_HEADING):
        if clause := SILENCE_CLAUSE.search(sentence):
            return SilenceRead.model_validate({**source, "means": clause[1]})
    return None


def _asked(request: ArchitecturalModelRequest) -> list[AskedRead]:
    for source, sentence in _sentences(request, ASKED_HEADING):
        for clause, things in ASKED_CLAUSES:
            if clause.search(sentence):
                return [AskedRead(**source, things=list(things))]
    return []


def _given(known: KnownRequest) -> list[GivenRead]:
    named: tuple[tuple[NamedThing, str | None], ...] = (
        ("colors", known.colors),
        ("materials", known.materials),
    )
    given = []
    for thing, words in named:
        if words is None:
            continue
        state: State = "does_not_apply" if words == NO_SUCH else "named"
        given.append(GivenRead(thing=thing, state=state, words=words or None))
    return given


def _upkeep(request: ArchitecturalModelRequest, part: HomePart) -> UpkeepRead | None:
    pattern = re.compile(UPKEEP_CLAUSE.format(part=re.escape(part.named)))
    for source, sentence in _sentences(request, part.heading):
        if clause := pattern.search(sentence):
            who = "association" if clause[1] == "Association" else "owner"
            return UpkeepRead.model_validate({**source, "who": who})
    return None


def stand_in_reading(request: ArchitecturalModelRequest) -> StandInReading:
    """What the stand-in makes of a request. A text that is not, word for
    word, one of the 24 has `given` as null and no upkeep."""
    known = KNOWN.get(one_spaced(request.request.text))
    return StandInReading(
        limit=_limit(request),
        silence=_silence(request),
        asked=_asked(request),
        given=None if known is None else _given(known),
        upkeep=(
            None
            if known is None or known.part is None
            else _upkeep(request, known.part)
        ),
    )


class StandInRequestReader:
    """Calls nothing. It exists so that the everyday checks, the demo and a
    hosted copy cost nothing."""

    model_id = STAND_IN_MODEL

    def read(self, request: ArchitecturalModelRequest) -> ReaderReply:
        return ReaderReply(reading=stand_in_reading(request), no_reply=None)
