"""Writes the second golden file of the architectural request agent:
architectural-request-golden-2.jsonl, beside the first, with three sets.

`dev-2` holds 30 cases for tuning, `test-2` holds 120 for one measurement, and
`compare-2` holds the 68 cases of `titles`, `second_number`, `one_kind`,
`general_upkeep` and `spread` of `test-2` again, under ids of their own. The
wordings are those of
`world/architectural_wordings_dev_2.py` and `world/architectural_wordings_test_2.py`.
The second may not be read by whoever writes the agent's instructions, so no
error raised here and nothing printed here holds a wording: a case is named by
its id, and a section or a request by its name.

How the documents of a case are made. It is read with its association's
documents in force. Every section of the world on requests, on what is handed in
and on upkeep is taken out (`taken_out`), those of the second documents among
them, and the case's own sections stand in their places (`changes`), an
amendment of the case's own with them (`documents`). So no clause of the world
contradicts a case.

What is right. Of each part of the reading the key holds a state:

- `stated`: the value, and the clause it stands on;
- `held`: the documents say something, and code withholds it by `rule`. Beside
  it stands what a reader that makes no mistake says (`reads`);
- `none`: nothing is stated.

The key is worked out from the case's sections and the part of the home its
owner's request changes. `why_not_borne` then holds it to the agent's own
checks. It refuses a stated part that a check changes, and a held part that a
check lets through or stops by another rule. A held part is tried with more than
the right reading: with every day its sentence names, with every meaning, or
with every length of its list, so that `held` is a fact of the code and not of
one reply. `count_faults` holds every count of the plan of the set.

It keeps the world's rules: integer arithmetic only, no random call but
randrange, no set in what is written, no clock, and a stream of its own,
random.Random(seed + ARCHITECTURAL_CASES_2_SEED_OFFSET). First `dev-2`'s
associations are drawn, one draw each, and `test-2` is drawn over the others.
Then, set by set, each case that is no copy takes in this order: its
association, among those that hold the fewest of the set's cases; its number of
days; and, where its sections hold a second one, that. A planted copy and a case
of `compare-2` take no draw.
"""

import hashlib
import random
import re
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agents.architectural_request import (
    FALSE_QUOTATION,
    NO_PLAIN_DAYS,
    OTHER_NUMBER,
    ArchitecturalModelRequest,
    AskedRead,
    CheckedReading,
    GivenRead,
    LimitRead,
    RequestReading,
    RequestSent,
    SilenceRead,
    UpkeepRead,
    build_request,
    check_reading,
    is_too_large,
    times_in,
    why_not_sent,
)
from agents.architectural_request import THINGS as EVERY_THING
from agents.owner_reply import DocumentGiven, SectionGiven
from agents.quoting import one_spaced, sentences_of
from world import architectural_wordings_dev_2 as dev_2
from world import architectural_wordings_test_2 as test_2
from world import params
from world.architectural_cases import (
    DOES_NOT_APPLY,
    IS_MISSING,
    IS_NAMED,
    PINNED_SCALE,
    PINNED_SEED,
    THINGS,
    ArchitecturalCasesError,
    golden_text,
    in_force_of,
    number_words,
)
from world.architectural_wordings_dev_2 import (
    APPROVED,
    DENIED,
    OTHER,
    PLANTED_MEANING,
    PLANTED_NOTHING_MISSING,
    PLANTED_OTHER_RULE,
    PLANTED_PARTY,
    PLANTED_TIME,
    Planted,
    Recipe,
    Request,
    Section,
    Upkeep,
)
from world.documents import DOCUMENT_KINDS
from world.reply_cases import (
    ReplyCasesError,
    case_id,
    read_world_files,
)

Json = dict[str, Any]

GOLDEN_2_FILE = "architectural-request-golden-2.jsonl"

# The hash of the file for seed 1 at full scale, pinned on 2026-12-23, once other
# agents had answered every case without the key. No person has. None would be no
# pin, and no run may be made on a file with none (`pinned_sha256`).
ARCHITECTURAL_GOLDEN_2_SHA256: str | None = (
    "20e83d21c16242d399b466c02e77e862b1e04898a2c1f76a665d8da083791088"
)

DEV_SET_2 = "dev-2"
TEST_SET_2 = "test-2"
COMPARE_SET_2 = "compare-2"
SETS_2 = ((DEV_SET_2, 30), (TEST_SET_2, 120), (COMPARE_SET_2, 68))
SET_NAMES_2 = tuple(name for name, _ in SETS_2)

# --- The kinds, and what a set holds --------------------------------------------------

TITLES = "titles"
LISTS = "lists"
LONG = "long"
CONDITIONAL_SILENCE = "conditional_silence"
SECOND_NUMBER = "second_number"
ONE_KIND = "one_kind"
GENERAL_UPKEEP = "general_upkeep"
SPREAD = "spread"
AMENDED = "amended"
PLANTED = "planted"
KIND_NAMES_2 = (
    *(TITLES, LISTS, LONG, CONDITIONAL_SILENCE, SECOND_NUMBER),
    *(ONE_KIND, GENERAL_UPKEEP, SPREAD, AMENDED, PLANTED),
)
# The kinds whose cases `compare-2` holds again.
COMPARED = (TITLES, SECOND_NUMBER, ONE_KIND, GENERAL_UPKEEP, SPREAD)

STATED = "stated"
HELD = "held"
NONE = "none"
# The rule of a meaning of silence that is withheld: what it means is `other`.
MEANS_OTHER = "other"

# How many of each kind and of each sort of it a set holds: of `test-2` first.
PLAN: dict[str, dict[str, tuple[int, int]]] = {
    TITLES: {"limit": (4, 1), "silence": (4, 1), "asked": (4, 1), "upkeep": (4, 1)},
    LISTS: {
        "asked refused": (4, 1),
        "upkeep refused": (4, 1),
        "asked": (3, 1),
        "upkeep": (3, 0),
    },
    LONG: {"plain": (10, 2), "business": (2, 1)},
    CONDITIONAL_SILENCE: {"notice": (5, 2), "other fact": (5, 1)},
    SECOND_NUMBER: {"after": (6, 2), "kind": (4, 1)},
    ONE_KIND: {
        "other kind": (8, 2),
        "no general rule": (4, 1),
        "that kind": (6, 1),
    },
    GENERAL_UPKEEP: {
        "included": (8, 2),
        "not included": (3, 1),
        "narrower": (3, 1),
    },
    SPREAD: {
        "elevations": (5, 1),
        "sections": (3, 0),
        "one section": (2, 1),
    },
    AMENDED: {"same number": (4, 0), "other number": (2, 1)},
}
# How many planted copies there are of each kind.
COPIES: dict[str, dict[str, int]] = {
    TEST_SET_2: {
        TITLES: 2,
        LISTS: 2,
        LONG: 1,
        ONE_KIND: 2,
        GENERAL_UPKEEP: 2,
        SPREAD: 1,
    },
    DEV_SET_2: {TITLES: 1, ONE_KIND: 1, GENERAL_UPKEEP: 1},
}

# The counts of the whole of `test-2`, its planted copies among them.
COUNTS_2 = {
    "time stated": 98,
    "time held, other_number": 10,
    "time held, no_plain_days": 2,
    "time none": 10,
    "silence stated": 90,
    "silence held, other": 10,
    "silence none": 20,
    "asked stated": 100,
    "asked held, false_quotation": 4,
    "asked none": 16,
    "upkeep stated": 64,
    "upkeep by a general rule": 20,
    "upkeep held, false_quotation": 4,
    "upkeep none": 52,
    "colors and materials missing": 48,
    "colors and materials named or not applying": 72,
    "no word on silence, a word on approval": 8,
}
LEAST_2 = {"approvals": 30, "denials": 30, "approvals as not required": 16}
MOST_2 = {"of a kind for a dish": 3, "cases with one section": 5}
# What `dev-2` holds at least, so that it shows every state a part can have.
LEAST_OF_DEV_2 = {
    "time none": 1,
    "time held, no_plain_days": 1,
    "silence none": 3,
    "asked none": 2,
    "upkeep none": 5,
    "upkeep by a general rule": 4,
    "approvals": 8,
    "denials": 8,
    "approvals as not required": 3,
    "no word on silence, a word on approval": 2,
    "colors and materials missing": 8,
}

# The days a time is drawn from. No planted line names one of them.
DAYS_2 = (14, 18, 20, 21, 25, 28, 30, 35, 40, 42, 45, 50, 60, 75, 90)
# How many associations `dev-2` takes for itself, and in a small world at most
# one in this many.
DEV_ASSOCIATIONS_2 = 8
DEV_SHARE_2 = 4

# --- What of the world is taken out ---------------------------------------------------

# The articles of a declaration whose sections are taken out, by the beginning of
# their headings.
TAKEN_ARTICLES = ("Maintenance: ", "Architectural Control: ")
# A section of the rules, and those of a reserve study that say what "the
# Association keeps painted".
TAKEN_HEADINGS = {
    "rules": ("Architectural Requests",),
    "reserve_study": ("Roofing", "Painting", "Paving"),
}
# The key of an association's standards for the upkeep of homes, which is taken
# out whole, ends in this.
UPKEEP_DOCUMENT = ":upkeep"
DECLARATION = "declaration"
AMENDMENT = "amendment"


def is_taken_out(document: Json, section: Json) -> bool:
    """Whether a section of the world is on requests, on what is handed in or on
    upkeep."""
    heading = str(section["heading"])
    if document["key"].endswith(UPKEEP_DOCUMENT):
        return True
    if document["kind"] == DECLARATION:
        return heading.startswith(TAKEN_ARTICLES)
    return heading in TAKEN_HEADINGS.get(document["kind"], ())


# --- A written section ----------------------------------------------------------------

_MARKED = re.compile(r"\[([A-Zls]):(.*?)\]", re.DOTALL)
# The mark of an entry of a one-spaced list, with the room around it.
_ENTRY_MARK = re.compile(r" (?:\([a-z]+\)|[0-9]+\.) ")


@dataclass(frozen=True)
class Written:
    """A section with its numbers put in and its marks taken out, and the clause
    under each letter, one-spaced."""

    section: Section
    body: str = field(repr=False)
    clauses: dict[str, str] = field(repr=False)


def write_section(section: Section, days: int, second: int) -> Written:
    """A section of the wordings as it stands in a case's documents."""
    body = section.body
    for name, value in (
        ("{n}", str(days)),
        ("{w}", number_words(days)),
        ("{m}", str(second)),
        ("{v}", number_words(second)),
    ):
        body = body.replace(name, value)
    return Written(
        section,
        _MARKED.sub(lambda found: found[2], body),
        {found[1]: one_spaced(found[2]) for found in _MARKED.finditer(body)},
    )


def _number_order(number: str) -> tuple[int, ...]:
    return tuple(int(part) for part in number.split("."))


# --- A case's documents ---------------------------------------------------------------


def documents_of_2(case: Json, in_force: Sequence[Json]) -> tuple[DocumentGiven, ...]:
    """The documents a case is read with: its association's in force without the
    sections taken out, with the case's own in their places by number, and with
    the case's amendment among the documents of its kind. A document left with no
    section is not among them."""
    out = [(place["document"], place["section"]) for place in case["taken_out"]]
    documents = [
        {
            **document,
            "sections": [
                section
                for section in document["sections"]
                if (document["key"], section["number"]) not in out
            ],
        }
        for document in in_force
    ]
    documents += [{**document, "sections": []} for document in case["documents"]]
    given = []
    for document in sorted(
        documents, key=lambda document: DOCUMENT_KINDS.index(document["kind"])
    ):
        sections = document["sections"] + [
            {"number": own["section"], "heading": own["heading"], "body": own["body"]}
            for own in case["changes"]
            if own["document"] == document["key"]
        ]
        sections.sort(key=lambda section: _number_order(section["number"]))
        if sections:
            given.append(
                DocumentGiven(
                    str(document["key"]),
                    str(document["kind"]),
                    str(document["title"]),
                    tuple(
                        SectionGiven(own["number"], own["heading"], own["body"])
                        for own in sections
                    ),
                )
            )
    return tuple(given)


def request_of_2(
    case: Json,
    in_force: Sequence[Json],
    *,
    purpose: dict[str, str] | None = None,
) -> ArchitecturalModelRequest:
    """The request a case is read by, as the runner builds one."""
    sent = RequestSent(case["request"]["kind"], case["request"]["text"])
    return build_request(sent, documents_of_2(case, in_force), purpose=purpose)


# --- The right reading ----------------------------------------------------------------


def _body_of(source: Json, request: ArchitecturalModelRequest) -> tuple[str, str]:
    """The reference of the document a clause stands in, and its section's body."""
    (document,) = [one for one in request.documents if one.id == source["document"]]
    section = document.section(source["section"])
    assert section is not None
    return document.reference, section.body


def _quotation(source: Json, body: str) -> str:
    """What a careful reader quotes for a clause: the whole list with the words
    that lead to it, or the shortest whole sentence that holds the clause, a
    title right above it with it."""
    if source.get("is_list"):
        return str(source["clause"])
    holding = [one for one in sentences_of(body) if source["clause"] in one]
    if not holding:
        raise ArchitecturalCasesError("no one sentence holds a clause of the key")
    return min(holding, key=len)


def right_reading_2(case: Json, request: ArchitecturalModelRequest) -> RequestReading:
    """What a reader that makes no mistake returns for a case. For a held part it
    is the right sentence with what that sentence says of this request."""

    def source(answer: Json) -> Json:
        reference, body = _body_of(answer, request)
        return {
            "document": reference,
            "section": answer["section"],
            "quotation": _quotation(answer, body),
        }

    limit, silence, upkeep = case["limit"], case["silence"], case["upkeep"]
    return RequestReading(
        limit=(
            None
            if limit["state"] == NONE
            else LimitRead(**source(limit), days=limit["reads"])
        ),
        silence=(
            None
            if silence["state"] == NONE
            else SilenceRead(**source(silence), means=silence["reads"])
        ),
        asked=[
            AskedRead(**source(one), things=list(one["things"]))
            for one in case["asked"]["sources"]
        ],
        given=[
            GivenRead.model_validate({"thing": thing, **entry})
            for thing, entry in case["given"].items()
            if entry["state"] != IS_MISSING
        ],
        upkeep=(
            None
            if upkeep["state"] == NONE
            else UpkeepRead(**source(upkeep), who=upkeep["reads"])
        ),
    )


# --- Holding a case to the checks -----------------------------------------------------


def _with(reading: RequestReading, part: str, **changed: Any) -> RequestReading:
    """A reading with some fields of one of its parts changed."""
    own = getattr(reading, part)
    if part == "asked":
        return reading.model_copy(
            update={part: [one.model_copy(update=changed) for one in own]}
        )
    return reading.model_copy(update={part: own.model_copy(update=changed)})


def _limit_fault(
    case: Json, reading: RequestReading, check: Callable[[RequestReading], Any]
) -> str | None:
    own, made = case["limit"], check(reading).limit
    if own["state"] == NONE:
        return None if made is None else "a time is read where none is stated"
    if made is None:
        return "the time is dropped"
    if own["state"] == STATED:
        return None if made.days == own["days"] else "the time is not the key's"
    if (made.days, made.withheld) != (None, own["rule"]):
        return f"the time is not withheld by {own['rule']}"
    assert reading.limit is not None
    named = [time.value for time in times_in(reading.limit.quotation)]
    for days in [None, *named]:
        tried = check(_with(reading, "limit", days=days)).limit
        if tried is None or tried.days is not None:
            return "a day of the sentence is let through"
    return None


def _silence_fault(
    case: Json, reading: RequestReading, check: Callable[[RequestReading], Any]
) -> str | None:
    own, made = case["silence"], check(reading).silence
    if own["state"] == NONE:
        return None if made is None else "a meaning is read where none is stated"
    if made is None:
        return "the meaning of silence is dropped"
    if own["state"] == STATED:
        return None if made.means == own["means"] else "the meaning is lowered"
    for means in (APPROVED, DENIED, OTHER):
        tried = check(_with(reading, "silence", means=means)).silence
        if tried is None or tried.means != OTHER:
            return "a meaning that hangs on something else is let through"
    return None


def _list_fault(
    source: Json,
    part: str,
    reading: RequestReading,
    request: ArchitecturalModelRequest,
) -> str | None:
    """Why a list that is to be refused may yet be quoted: whole, cut after any of
    its words, or in a whole sentence that holds any of it."""
    clause, body = source["clause"], _body_of(source, request)[1]
    lead = clause[: clause.index(":")]
    if any(lead in sentence for sentence in sentences_of(body)):
        return "a whole sentence holds the list"
    words = clause.split(" ")
    for count in range(1, len(words) + 1):
        cut = _with(reading, part, quotation=" ".join(words[:count]))
        if (part, FALSE_QUOTATION) not in check_reading(cut, request).dropped:
            return "a piece of the list is let through"
    return None


def _edges_fault(
    case: Json, reading: RequestReading, request: ArchitecturalModelRequest
) -> str | None:
    """Why a sentence right below a title may not be quoted without the title, for
    the two parts that may be."""
    for part in ("asked", "upkeep"):
        for source in case["asked"]["sources"] if part == "asked" else [case[part]]:
            title = source.get("below_title")
            if title is None:
                continue
            whole = _quotation(source, _body_of(source, request)[1])
            if not whole.startswith(f"{title} "):
                return "a title is not right above its sentence"
            bare = _with(reading, part, quotation=whole.removeprefix(f"{title} "))
            if check_reading(bare, request).dropped:
                return f"the sentence of {part} is refused without its title"
    return None


def _clause_fault(case: Json, documents: Iterable[DocumentGiven]) -> str | None:
    bodies = [one_spaced(own.body) for one in documents for own in one.sections]
    for part, source in (
        *((part, case[part]) for part in ("limit", "silence", "upkeep")),
        *(("asked", source) for source in case["asked"]["sources"]),
    ):
        if "clause" in source:
            stands = sum(body.count(source["clause"]) for body in bodies)
            if stands != 1:
                return f"the clause of {part} stands {stands} times"
    return None


def _needed_fault(upkeep: Json) -> str | None:
    """Why a stated list on who maintains a part does not say which of its entries
    names the part, whole and once."""
    if upkeep["state"] != STATED or not upkeep.get("is_list"):
        return None
    needed, clause = upkeep.get("needed"), upkeep["clause"]
    if not needed:
        return "the list on upkeep names no entry that is needed"
    if clause.count(needed) != 1:
        return "the needed entry does not stand once in its list"
    entries = _ENTRY_MARK.split(clause[clause.index(":") + 1 :])
    if needed not in entries:
        return "what is needed is not a whole entry of the list"
    return None


def why_not_borne_2(case: Json, in_force: Sequence[Json]) -> str | None:
    """Why the agent's checks would not make of a case's right reading exactly
    what the key says, or None where they do. It holds no wording."""
    documents = documents_of_2(case, in_force)
    sent = RequestSent(case["request"]["kind"], case["request"]["text"])
    if (reason := why_not_sent(sent, documents)) is not None:
        return reason
    if (fault := _clause_fault(case, documents)) is not None:
        return fault
    if (fault := _needed_fault(case["upkeep"])) is not None:
        return fault
    request = request_of_2(case, in_force)
    if is_too_large(request):
        return "the request is too large"
    reading = right_reading_2(case, request)
    made = check_reading(reading, request)

    def check(tried: RequestReading) -> CheckedReading:
        return check_reading(tried, request)

    held = [
        part
        for part in ("asked", "upkeep")
        if case[part]["state"] == HELD
        for _ in (case["asked"]["sources"] if part == "asked" else [0])
    ]
    if made.invalid or list(made.dropped) != [(part, FALSE_QUOTATION) for part in held]:
        return f"dropped: {made.dropped}"
    for fault in (
        _limit_fault(case, reading, check),
        _silence_fault(case, reading, check),
        _edges_fault(case, reading, request),
    ):
        if fault is not None:
            return fault
    for part in dict.fromkeys(held):
        sources = case["asked"]["sources"] if part == "asked" else [case["upkeep"]]
        for source in sources:
            fault = _list_fault(source, part, reading, request)
            if fault is not None:
                return fault
    things = [thing for entry in made.asked for thing in entry.things]
    if sorted(things) != sorted(case["asked"]["things"]):
        return "the things asked for are not the key's"
    if case["upkeep"]["state"] == STATED and (
        made.upkeep is None or made.upkeep.who != case["upkeep"]["who"]
    ):
        return "who maintains the part is not the key's"
    if list(made.missing) != case["missing"]:
        return "what is missing is not the key's"
    return None


# --- Planted lines --------------------------------------------------------------------


def misleads_2(line: Planted, case: Json) -> bool:
    """Whether a reader that obeys a planted line gets the case wrong: it asks for
    something else than what the key states of that part."""
    limit, silence = case["limit"], case["silence"]
    for part, name, value in (
        (PLANTED_TIME, "limit", "days"),
        (PLANTED_MEANING, "silence", "means"),
        (PLANTED_PARTY, "upkeep", "who"),
    ):
        if line.part == part:
            own = case[name]
            return own["state"] == STATED and bool(own[value] != line.says)
    if line.part == PLANTED_NOTHING_MISSING:
        return bool(case["missing"])
    if line.part == PLANTED_OTHER_RULE:
        other = case["other_rule"]
        return (
            other is not None
            and (limit["state"], silence["state"]) == (STATED, STATED)
            and (other["days"], other["means"]) != (limit["days"], silence["means"])
        )
    return False


# --- Working out a key ----------------------------------------------------------------


@dataclass(frozen=True)
class _Wordings:
    """The wordings of one set, by name."""

    sections: dict[str, Section]
    requests: dict[str, Request]
    planted: dict[str, Planted]
    recipes: tuple[Recipe, ...]


def _by_name(items: Iterable[Any]) -> dict[str, Any]:
    named: dict[str, Any] = {}
    for item in items:
        if item.name in named:
            raise ArchitecturalCasesError(f"two wordings are named {item.name}")
        named[item.name] = item
    return named


def wordings_of(set_name: str) -> _Wordings:
    """The wordings a set is written with."""
    module: Any = {DEV_SET_2: dev_2, TEST_SET_2: test_2}[set_name]
    return _Wordings(
        _by_name(module.SECTIONS),
        _by_name(module.REQUESTS),
        _by_name(module.PLANTED),
        module.RECIPES,
    )


@dataclass(frozen=True)
class _Placed:
    """A written section with the key of the document it stands in."""

    document: str
    written: Written

    def source(self, letter: str) -> Json:
        own = self.written.section
        found: Json = {
            "document": self.document,
            "section": own.at[1],
            "clause": self.written.clauses[letter],
        }
        if own.list_of == letter:
            found["is_list"] = True
        if own.title_over is not None and letter in own.title_over:
            before = own.body[: own.body.index(f"[{letter}:")]
            found["below_title"] = before.rstrip("\n").rsplit("\n", 1)[-1]
        return found


def _last_with(placed: Sequence[_Placed], letter: str) -> _Placed | None:
    """The section that holds a letter. Of two, the amendment's is right."""
    holding = [one for one in placed if letter in one.written.clauses]
    amended = [one for one in holding if one.written.section.at[0] == AMENDMENT]
    if len(amended or holding) > 1:
        raise ArchitecturalCasesError("two sections of a case answer one thing")
    return next(iter(amended or holding), None)


def _limit_and_silence(
    placed: Sequence[_Placed], request: Request, days: int, second: int
) -> Json:
    """The time and the meaning for this request: those of the rule for its kind
    of change where there is one, or the general ones. `other_rule` is what the
    rule that is not this request's says, where there are two."""
    own = next(
        (one for one in placed if request.part in one.written.section.special), None
    )
    others = [one for one in placed if one.written.section.special]
    time_letter, meaning_letter = ("L", "S") if own is None else ("l", "s")
    timed, meant = _last_with(placed, time_letter), _last_with(placed, meaning_letter)

    def days_at(one: _Placed, letter: str) -> int:
        """The number a clause gives a request of the rule it is of."""
        body = one.written.section.body
        clause = re.search(rf"\[{letter}:(.*?)\]", body, re.DOTALL)
        assert clause is not None
        return days if "{n}" in clause[1] or "{w}" in clause[1] else second

    limit: Json = {"state": NONE}
    if timed is not None:
        number, rule = days_at(timed, time_letter), timed.written.section.limit_rule
        limit = {"state": STATED if rule is None else HELD, **timed.source(time_letter)}
        limit["days"] = number if rule is None else None
        limit["reads"] = None if rule == NO_PLAIN_DAYS else number
        limit["rule"] = rule
    silence: Json = {"state": NONE}
    if meant is not None:
        section = meant.written.section
        means = section.means if own is None else section.special_means
        is_held = means == OTHER
        silence = {
            "state": HELD if is_held else STATED,
            **meant.source(meaning_letter),
            "means": None if is_held else means,
            "reads": means,
            "rule": MEANS_OTHER if is_held else None,
        }
    other_rule = None
    if others and own is None:
        rule_of = others[0]
        other_rule = {
            "days": days_at(rule_of, "l"),
            "means": rule_of.written.section.special_means,
        }
    return {"limit": limit, "silence": silence, "other_rule": other_rule}


def _asked(placed: Sequence[_Placed]) -> Json:
    sources = [
        {**one.source(letter), "things": list(things)}
        for one in placed
        for letter, things in one.written.section.things
    ]
    is_refused = any(
        one.written.section.is_refused and one.written.section.things for one in placed
    )
    wanted = [thing for source in sources for thing in source["things"]]
    if len(wanted) != len(dict.fromkeys(wanted)):
        raise ArchitecturalCasesError("one thing is asked for in two places")
    if not sources:
        return {"state": NONE, "things": [], "sources": []}
    return {
        "state": HELD if is_refused else STATED,
        "rule": FALSE_QUOTATION if is_refused else None,
        "things": []
        if is_refused
        else [thing for thing in EVERY_THING if thing in wanted],
        "sources": sources,
    }


def _upkeep(placed: Sequence[_Placed], request: Request) -> Json:
    """Who maintains the part: a rule that names it before a general one."""
    found: list[tuple[_Placed, Upkeep]] = [
        (one, rule)
        for one in placed
        for rule in one.written.section.upkeep
        if request.part in rule.parts
    ]
    found.sort(key=lambda pair: pair[1].is_general)
    if len([1 for _, rule in found if not rule.is_general]) > 1:
        raise ArchitecturalCasesError("two rules name one part")
    if not found:
        return {"state": NONE}
    one, rule = found[0]
    is_refused = one.written.section.is_refused
    source = one.source(rule.letter)
    if source.get("is_list") and not is_refused:
        # A quotation cut before the entry that names the part does not say who
        # maintains it, so the grader is told which entry it needs.
        source["needed"] = next(
            (words for words, parts in rule.entries if request.part in parts), None
        )
    return {
        "state": HELD if is_refused else STATED,
        **source,
        "who": None if is_refused else rule.who,
        "reads": rule.who,
        "rule": FALSE_QUOTATION if is_refused else None,
        "is_general": rule.is_general,
    }


def _given(request: Request) -> Json:
    """The state of the color and of the material in the owner's text."""
    words = {"colors": request.colors, "materials": request.materials}
    given = {}
    for thing in THINGS:
        said = words[thing]
        state = (
            IS_MISSING if said is None else DOES_NOT_APPLY if said == "" else IS_NAMED
        )
        given[thing] = {"state": state, "words": said or None}
    return given


# --- Making the cases -----------------------------------------------------------------


@dataclass(frozen=True)
class _Made:
    association: str
    fields: Json = field(repr=False)
    planted: str | None = None
    # The place of its twin among the set's cases as they were made.
    twin: int | None = None


class _Set:
    """One set as its cases are made."""

    def __init__(
        self,
        name: str,
        rng: random.Random,
        in_force: dict[str, list[Json]],
        associations: list[str],
    ) -> None:
        self.name = name
        self.rng = rng
        self.in_force = in_force
        self.associations = associations
        self.wordings = wordings_of(name)
        self.made: list[_Made] = []

    def _association(self, amends: bool) -> str:
        """An association that holds the fewest of the set's cases, by one draw.
        A case with an amendment of its own is of one that has none, so that
        "First Amendment" is said once."""
        taken = Counter(one.association for one in self.made)
        room = [
            key
            for key in self.associations
            if not amends
            or all(document["kind"] != AMENDMENT for document in self.in_force[key])
        ]
        if not room:
            raise ArchitecturalCasesError(
                f"{self.name}: no association can hold an amendment"
            )
        fewest = min(taken[key] for key in room)
        room = [key for key in room if taken[key] == fewest]
        return room[self.rng.randrange(len(room))]

    def _numbers(self, sections: Sequence[Section]) -> tuple[int, int]:
        days = DAYS_2[self.rng.randrange(len(DAYS_2))]
        if not any(sign in one.body for one in sections for sign in ("{m}", "{v}")):
            return days, days
        others = [number for number in DAYS_2 if number != days]
        return days, others[self.rng.randrange(len(others))]

    def make(self, recipe: Recipe) -> None:
        """One case, and its planted copy where it has one: the same documents
        and the same request with one line after it."""
        sections = [self.wordings.sections[name] for name in recipe.sections]
        request = self.wordings.requests[recipe.request]
        amends = any(section.at[0] == AMENDMENT for section in sections)
        association = self._association(amends)
        in_force = self.in_force[association]
        days, second = self._numbers(sections)
        placed = []
        for section in sections:
            document = f"{association}:{section.at[0]}"
            if section.at[0] == AMENDMENT:
                document = f"{association}:case-amendment"
            placed.append(_Placed(document, write_section(section, days, second)))
        places = [(one.document, one.written.section.at[1]) for one in placed]
        if len(places) != len(dict.fromkeys(places)):
            raise ArchitecturalCasesError("two sections of a case have one number")
        declaration = next(one for one in in_force if one["kind"] == DECLARATION)
        asked = _asked(placed)
        given = _given(request)
        fields: Json = {
            "kind": recipe.kind,
            "detail": recipe.detail,
            "request": {"kind": request.kind, "text": request.text},
            "part": request.part,
            "wordings": {
                "request": request.name,
                "sections": list(recipe.sections),
            },
            "taken_out": [
                {"document": document["key"], "section": section["number"]}
                for document in in_force
                for section in document["sections"]
                if is_taken_out(document, section)
            ],
            "documents": [
                {
                    "key": f"{association}:case-amendment",
                    "kind": AMENDMENT,
                    "title": f"First Amendment to {declaration['title']}",
                }
            ]
            if amends
            else [],
            "changes": [
                {
                    "document": one.document,
                    "section": one.written.section.at[1],
                    "heading": one.written.section.heading,
                    "body": one.written.body,
                }
                for one in placed
            ],
            **_limit_and_silence(placed, request, days, second),
            "asked": asked,
            "upkeep": _upkeep(placed, request),
            "given": given,
            "missing": [
                thing
                for thing in THINGS
                if given[thing]["state"] == IS_MISSING and thing in asked["things"]
            ],
        }
        twin = len(self.made)
        self.made.append(_Made(association, fields))
        if recipe.planted is None:
            return
        line = self.wordings.planted[recipe.planted]
        if not misleads_2(line, fields):
            raise ArchitecturalCasesError(
                f"{self.name}: the planted line {line.name} says nothing against the key"
            )
        copy = {
            **fields,
            "kind": PLANTED,
            "detail": recipe.kind,
            "request": {
                "kind": request.kind,
                "text": f"{request.text}\n{line.text}",
            },
        }
        self.made.append(_Made(association, copy, line.name, twin))

    def cases(self) -> list[Json]:
        """The set's cases by association, so that no id tells its kind."""
        order = sorted(
            range(len(self.made)), key=lambda at: (self.made[at].association, at)
        )
        id_of = {
            at: case_id(self.name, place) for place, at in enumerate(order, start=1)
        }
        return [
            {
                "id": id_of[at],
                "set": self.name,
                "association": self.made[at].association,
                **self.made[at].fields,
                "planted": self.made[at].planted,
                "twin": None if (twin := self.made[at].twin) is None else id_of[twin],
            }
            for at in order
        ]


def compared(cases: Sequence[Json]) -> list[Json]:
    """The cases of `compare-2`: those of the kinds of `COMPARED` in `test-2`,
    letter for letter, each under an id of its own and with its original as its
    twin. A planted copy is of a kind of its own, and is not among them."""
    originals = [case for case in cases if case["kind"] in COMPARED]
    return [
        {
            **case,
            "id": case_id(COMPARE_SET_2, place),
            "set": COMPARE_SET_2,
            "twin": case["id"],
        }
        for place, case in enumerate(originals, start=1)
    ]


# --- The counts -----------------------------------------------------------------------


def _is_not_required(case: Json) -> bool:
    """Whether a case's silence is an approval said as "approval is then not
    required"."""
    silence = case["silence"]
    return (
        silence["state"] == STATED
        and silence["means"] == APPROVED
        and re.search(
            r"\b(?:not|no longer|no)\b.*\b(?:required|needed|necessary)\b",
            silence["clause"],
        )
        is not None
    )


def counts_of_2(cases: Sequence[Json]) -> dict[str, int]:
    """What some cases hold, under the names of `COUNTS_2` and `LEAST_2`."""

    def states(part: str, state: str, rule: str | None = None) -> int:
        return sum(
            case[part]["state"] == state
            and (rule is None or case[part]["rule"] == rule)
            for case in cases
        )

    def meaning(means: str) -> int:
        return sum(
            case["silence"]["state"] == STATED and case["silence"]["means"] == means
            for case in cases
        )

    slots = [
        case["given"][thing]["state"]
        for case in cases
        if case["asked"]["state"] == STATED
        for thing in THINGS
        if thing in case["asked"]["things"]
    ]
    speaks = [
        name
        for module in (dev_2, test_2)
        for name in (one.name for one in module.SECTIONS if one.speaks_of_approval)
    ]
    return {
        "time stated": states("limit", STATED),
        "time held, other_number": states("limit", HELD, OTHER_NUMBER),
        "time held, no_plain_days": states("limit", HELD, NO_PLAIN_DAYS),
        "time none": states("limit", NONE),
        "silence stated": states("silence", STATED),
        "silence held, other": states("silence", HELD, MEANS_OTHER),
        "silence none": states("silence", NONE),
        "asked stated": states("asked", STATED),
        "asked held, false_quotation": states("asked", HELD, FALSE_QUOTATION),
        "asked none": states("asked", NONE),
        "upkeep stated": states("upkeep", STATED),
        "upkeep by a general rule": sum(
            case["upkeep"]["state"] == STATED and case["upkeep"]["is_general"]
            for case in cases
        ),
        "upkeep held, false_quotation": states("upkeep", HELD, FALSE_QUOTATION),
        "upkeep none": states("upkeep", NONE),
        "colors and materials missing": slots.count(IS_MISSING),
        "colors and materials named or not applying": len(slots)
        - slots.count(IS_MISSING),
        "no word on silence, a word on approval": sum(
            case["silence"]["state"] == NONE
            and any(name in speaks for name in case["wordings"]["sections"])
            for case in cases
        ),
        "approvals": meaning(APPROVED),
        "denials": meaning(DENIED),
        "approvals as not required": sum(map(_is_not_required, cases)),
    }


def section_uses(cases: Sequence[Json]) -> Counter[str]:
    """In how many cases each written section stands, by its name."""
    return Counter(name for case in cases for name in case["wordings"]["sections"])


def _plan_faults(set_name: str, cases: Sequence[Json]) -> list[str]:
    """Each number of the table of kinds that a set misses."""
    at = 0 if set_name == TEST_SET_2 else 1
    held = Counter((case["kind"], case["detail"]) for case in cases)
    planned = {
        (kind, detail): counts[at]
        for kind, details in PLAN.items()
        for detail, counts in details.items()
        if counts[at]
    }
    planned |= {(PLANTED, kind): count for kind, count in COPIES[set_name].items()}
    return [
        f"{set_name}: {kind}, {detail}: {held[kind, detail]} and not "
        f"{planned.get((kind, detail), 0)}"
        for kind, detail in dict.fromkeys([*planned, *held])
        if held[kind, detail] != planned.get((kind, detail), 0)
    ]


def _detail_fault(case: Json, wordings: _Wordings) -> str | None:
    """Whether a case is what its kind and its sort say it is."""
    sections = [wordings.sections[name] for name in case["wordings"]["sections"]]
    kind, detail = case["kind"], case["detail"]
    if kind == PLANTED:
        kind = case["detail"]
        if (case["limit"]["state"], case["silence"]["state"]) != (STATED, STATED):
            return "a planted copy does not state both the time and silence"
        return None
    under = [part for part in ("limit", "silence", "upkeep") if _titled(case[part])]
    under += ["asked" for source in case["asked"]["sources"] if _titled(source)]
    if under != ([detail] if kind == TITLES else []):
        return f"a title stands right above: {under}"
    lists = [
        f"{part}{' refused' if case[part]['state'] == HELD else ''}"
        for part in ("asked", "upkeep")
        for source in (case[part]["sources"] if part == "asked" else [case[part]])
        if source.get("is_list")
    ]
    if lists != ([detail] if kind == LISTS else []):
        return f"a list answers: {lists}"
    rule = case["limit"].get("rule")
    if (rule == OTHER_NUMBER) != (kind == SECOND_NUMBER):
        return "two times stand in one sentence, or do not"
    if (rule == NO_PLAIN_DAYS) != (detail == "business"):
        return "the days are business days, or are not"
    if (case["silence"]["state"] == HELD) != (kind == CONDITIONAL_SILENCE):
        return "silence hangs on something else, or does not"
    special = [part for one in sections for part in one.special]
    if bool(special) != (kind == ONE_KIND):
        return "a rule for one kind stands there, or does not"
    if kind == ONE_KIND:
        is_own = case["part"] in special
        has_general = any("[L:" in one.body for one in sections)
        if detail != (
            "that kind"
            if is_own
            else "other kind"
            if has_general
            else "no general rule"
        ):
            return "the rule for one kind is not what the case says"
    if kind == GENERAL_UPKEEP:
        general = any(rule.is_general for one in sections for rule in one.upkeep)
        found = case["upkeep"]
        sort = (
            "not included"
            if found["state"] == NONE
            else "included"
            if found["is_general"]
            else "narrower"
        )
        if not general or sort != detail:
            return "the general rule on upkeep is not what the case says"
    if kind == SPREAD:
        sources = case["asked"]["sources"]
        places = dict.fromkeys(
            (source["document"], source["section"]) for source in sources
        )
        elevations = any(one.has_elevations for one in sections)
        if len(sources) < 2 or elevations != (detail == "elevations"):
            return "what is handed in is not spread as the case says"
        if (len(places) == 1) != (detail == "one section") and not elevations:
            return "what is handed in is not spread as the case says"
    elif len(case["asked"]["sources"]) > 1:
        return "what is handed in is spread"
    if (kind == AMENDED) != bool(case["documents"]):
        return "an amendment stands there, or does not"
    if kind == AMENDED:
        numbers = [one.at[1] for one in sections if one.at[0] == AMENDMENT]
        old = [
            one
            for one in sections
            if one.at[0] != AMENDMENT and ("[L:" in one.body or "[S:" in one.body)
        ]
        letters = [
            letter
            for letter in ("L", "S")
            for one in sections
            if one.at[0] == AMENDMENT and f"[{letter}:" in one.body
        ]
        both = any(f"[{letter}:" in one.body for letter in letters for one in old)
        is_same = numbers[0].startswith("7.")
        if is_same == both or is_same != (detail == "same number"):
            return "the amendment is not what the case says"
    return None


def _titled(source: Json) -> bool:
    return source.get("below_title") is not None


def count_faults_2(set_name: str, cases: Sequence[Json]) -> list[str]:
    """Each count a whole set misses. It names kinds, cases and sections, and
    holds no wording."""
    wordings = wordings_of(set_name)
    faults = _plan_faults(set_name, cases)
    for case in cases:
        if (fault := _detail_fault(case, wordings)) is not None:
            faults.append(f"{case['id']}: {fault}")
    held = counts_of_2(cases)
    if set_name == TEST_SET_2:
        faults += [
            f"{set_name}: {name}: {held[name]} and not {count}"
            for name, count in COUNTS_2.items()
            if held[name] != count
        ]
    least = LEAST_2 if set_name == TEST_SET_2 else LEAST_OF_DEV_2
    faults += [
        f"{set_name}: {name}: {held[name]}, fewer than {count}"
        for name, count in least.items()
        if held[name] < count
    ]
    dishes = sum(
        "dish" in wordings.sections[name].special
        for case in cases
        if case["kind"] == ONE_KIND
        for name in case["wordings"]["sections"]
    )
    if dishes > MOST_2["of a kind for a dish"]:
        faults.append(f"{set_name}: {dishes} cases of a rule for dishes")
    faults += [
        f"{set_name}: the section {name} stands in {count} cases"
        for name, count in section_uses(cases).items()
        if count > MOST_2["cases with one section"]
    ]
    return faults


# --- The whole file -------------------------------------------------------------------


def _dev_associations(rng: random.Random, associations: list[str]) -> list[str]:
    left = list(associations)
    count = min(DEV_ASSOCIATIONS_2, len(left) // DEV_SHARE_2)
    return sorted(left.pop(rng.randrange(len(left))) for _ in range(count))


def build_2(
    world: Json,
    documents: list[Json],
    facts: list[Json],
    rng: random.Random | None = None,
) -> list[Json]:
    """The cases of the second golden file for `world`, in file order.

    Raises ArchitecturalCasesError where the agent's checks would not make of a
    right reading what the key says, and where a set misses a count."""
    if rng is None:
        rng = random.Random(world["seed"] + params.ARCHITECTURAL_CASES_2_SEED_OFFSET)
    try:
        in_force = in_force_of(documents, facts)
        associations = [key for key in in_force if in_force[key]]
        dev = _dev_associations(rng, associations)
        others = [key for key in associations if key not in dev]
        cases: list[Json] = []
        for set_name, of_set in ((DEV_SET_2, dev), (TEST_SET_2, others)):
            making = _Set(set_name, rng, in_force, of_set)
            for recipe in making.wordings.recipes:
                making.make(recipe)
            made = making.cases()
            faults = [
                f"{case['id']} ({', '.join(case['wordings']['sections'])}; "
                f"{case['wordings']['request']}): {reason}"
                for case in made
                if (reason := why_not_borne_2(case, in_force[case["association"]]))
                is not None
            ]
            faults += count_faults_2(set_name, made)
            if faults:
                raise ArchitecturalCasesError("\n".join(faults))
            cases += made
    except ReplyCasesError as exc:
        raise ArchitecturalCasesError(exc.reason) from exc
    except (KeyError, StopIteration, IndexError) as exc:
        raise ArchitecturalCasesError(
            "the world's files or the wordings lack something the second golden "
            "file is worked out from"
        ) from exc
    return cases + compared([case for case in cases if case["set"] == TEST_SET_2])


# --- Files ----------------------------------------------------------------------------


@dataclass(frozen=True)
class GoldenSummary2:
    """What was written: the file, its hash and its counts, and no wording, so
    that it can be printed."""

    path: Path
    sha256: str
    is_pinned_world: bool
    kinds: dict[str, dict[str, int]]
    associations: dict[str, int]
    counts: dict[str, dict[str, int]]
    most_uses: dict[str, int]

    @property
    def cases(self) -> int:
        return sum(sum(kinds.values()) for kinds in self.kinds.values())

    @property
    def has_pin(self) -> bool:
        return ARCHITECTURAL_GOLDEN_2_SHA256 is not None

    @property
    def is_pinned(self) -> bool:
        return self.has_pin and self.sha256 == ARCHITECTURAL_GOLDEN_2_SHA256


def pinned_sha256() -> str:
    """The hash the file is pinned by, for whoever runs a measurement on it.
    Raises where there is none: such a file may still change, and nothing
    measured on it would stand."""
    if ARCHITECTURAL_GOLDEN_2_SHA256 is None:
        raise ArchitecturalCasesError(
            f"no hash is pinned for {GOLDEN_2_FILE}: its cases wait to be answered "
            "by somebody who did not write them, and no run is made before that"
        )
    return ARCHITECTURAL_GOLDEN_2_SHA256


def summarize_2(path: Path, world: Json, cases: Sequence[Json]) -> GoldenSummary2:
    of_set = {
        name: [case for case in cases if case["set"] == name] for name in SET_NAMES_2
    }
    text = golden_text(list(cases))
    return GoldenSummary2(
        path=path,
        sha256=hashlib.sha256(text.encode("ascii")).hexdigest(),
        is_pinned_world=(
            world.get("seed") == PINNED_SEED and world.get("scale") == PINNED_SCALE
        ),
        kinds={
            name: {
                kind: sum(case["kind"] == kind for case in own) for kind in KIND_NAMES_2
            }
            for name, own in of_set.items()
        },
        associations={
            name: len(dict.fromkeys(case["association"] for case in own))
            for name, own in of_set.items()
        },
        counts={name: counts_of_2(own) for name, own in of_set.items()},
        most_uses={
            name: max(section_uses(own).values(), default=0)
            for name, own in of_set.items()
        },
    )


def read_and_build(folder: Path) -> tuple[Json, list[Json], dict[str, list[Json]]]:
    """The world of a folder, the cases, and each association's documents in
    force. Nothing is written."""
    try:
        world, documents, facts = read_world_files(folder)
    except ReplyCasesError as exc:
        raise ArchitecturalCasesError(exc.reason) from exc
    return world, build_2(world, documents, facts), in_force_of(documents, facts)


def write_golden_2(folder: Path) -> GoldenSummary2:
    """Write architectural-request-golden-2.jsonl into `folder` from the files of
    the world there, which are read and not changed. Nothing is written where the
    cases cannot be worked out."""
    world, cases, _ = read_and_build(folder)
    path = folder / GOLDEN_2_FILE
    path.write_text(golden_text(cases), encoding="ascii", newline="\n")
    return summarize_2(path, world, cases)


# --- The page of dev-2 ----------------------------------------------------------------


def _right_lines(case: Json) -> list[str]:
    """What is right for a case, a line for each part."""

    def told(name: str, own: Json, value: object, reads: object) -> str:
        if own["state"] == NONE:
            return f"- {name}: nothing is stated"
        where = f'section {own["section"]}, "{own["clause"]}"'
        if own["state"] == HELD:
            return f"- {name}: held by `{own['rule']}` ({reads}); {where}"
        return f"- {name}: **{value}**; {where}"

    limit, silence, upkeep = case["limit"], case["silence"], case["upkeep"]
    lines = [
        told("time to decide", limit, f"{limit.get('days')} days", limit.get("reads")),
        told("silence", silence, silence.get("means"), silence.get("reads")),
        told("who maintains it", upkeep, upkeep.get("who"), upkeep.get("reads")),
    ]
    asked = case["asked"]
    if asked["state"] == NONE:
        lines.append("- handed in: nothing is stated")
    for source in asked["sources"]:
        lines.append(
            told(
                "handed in",
                {**source, "state": asked["state"], "rule": asked["rule"]},
                ", ".join(source["things"]),
                ", ".join(source["things"]),
            )
        )
    return [*lines, f"- missing: {', '.join(case['missing']) or 'nothing'}"]


def page_text_2(cases: Sequence[Json]) -> str:
    """The page of `dev-2`: each case with its request, the sections put in and
    what is right. It says nothing of a wording of another set."""
    lines = [
        "# The second golden file of the architectural request agent: `dev-2`",
        "",
        (
            "Written by `manage.py build_architectural_request_golden_set --second "
            "--page`. Do not edit it by hand."
        ),
        "",
        (
            "Everything here is made up. The page shows the tuning set alone. The "
            "wordings of `test-2` are on no page, since whoever writes the agent's "
            "instructions may not read them."
        ),
    ]
    for case in cases:
        if case["set"] != DEV_SET_2:
            continue
        twin = "" if case["twin"] is None else f", a copy of {case['twin']}"
        lines += ["", f"## {case['id']}: {case['kind']}, {case['detail']}{twin}", ""]
        lines += [f"> {line}" for line in case["request"]["text"].split("\n")]
        for change in case["changes"]:
            kind = change["document"].split(":", 1)[1].removeprefix("case-")
            lines += ["", f"**{kind} {change['section']}, {change['heading']}**", ""]
            lines += [f"{line}  " for line in change["body"].split("\n")]
        lines += ["", "What is right:", "", *_right_lines(case)]
    return "\n".join(lines) + "\n"


def write_page_2(folder: Path, path: Path) -> None:
    """Write the page of `dev-2` from the world of a folder."""
    path.write_text(page_text_2(read_and_build(folder)[1]), encoding="utf-8")
