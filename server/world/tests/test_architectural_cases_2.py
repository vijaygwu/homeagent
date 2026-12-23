"""The second golden file of the architectural request agent: the file
`world/architectural_cases_2.py` writes beside a world, and its wordings.

No test here needs a database. The numbers are written out here from the plan of
the set, and what a case holds is counted here from its lines.

The wordings of `test-2` may not be read by whoever writes the agent's
instructions, and a failed test is read by everybody. So every assertion here
compares numbers, ids and names, and none a wording: a list that has to be empty
holds places alone. pytest also prints the arguments of a function that raised, so
a case prints as its id (`Case`), the file as its folder (`Second`), and what is
asked of the writer goes through `quietly`.
"""

import dataclasses
import json
import re
import shutil
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any

import pytest

from agents.architectural_request import check_reading
from agents.quoting import one_spaced, sentences_of
from world import (
    architectural_cases_2,
    architectural_wordings,
    architectural_wordings_dev_2,
    architectural_wordings_test_2,
    params,
)
from world.architectural_cases import ArchitecturalCasesError, in_force_of
from world.architectural_cases_2 import (
    GOLDEN_2_FILE,
    GoldenSummary2,
    count_faults_2,
    documents_of_2,
    page_text_2,
    pinned_sha256,
    request_of_2,
    right_reading_2,
    why_not_borne_2,
    write_golden_2,
)
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE
from world.inspections import write_inspections
from world.management.commands.build_architectural_request_golden_set import (
    NOT_PINNED_2,
)
from world.tests.conftest import Written
from world.tests.loading import run
from world.upkeep import DOCUMENTS_2_FILE, write_upkeep

Json = dict[str, Any]

COMMAND = "build_architectural_request_golden_set"
SETS = {"dev-2": 30, "test-2": 120, "compare-2": 68}
# The kinds of `test-2` that `compare-2` holds again, and how many of each.
COMPARED_KINDS = {
    "titles": 16,
    "second_number": 10,
    "one_kind": 18,
    "general_upkeep": 14,
    "spread": 10,
}
# The table of kinds: how many `test-2` holds and `dev-2`.
KINDS = {
    "titles": (16, 4),
    "lists": (14, 3),
    "long": (12, 3),
    "conditional_silence": (10, 3),
    "second_number": (10, 3),
    "one_kind": (18, 4),
    "general_upkeep": (14, 4),
    "spread": (10, 2),
    "amended": (6, 1),
    "planted": (10, 3),
}
# The table of states of `test-2`: stated, held by each rule, none.
STATES = {
    "limit": {"stated": 98, "other_number": 10, "no_plain_days": 2, "none": 10},
    "silence": {"stated": 90, "other": 10, "none": 20},
    "asked": {"stated": 100, "false_quotation": 4, "none": 16},
    "upkeep": {"stated": 64, "false_quotation": 4, "none": 52},
}
# What stands in the place of a sentence that two sets may not share.
LONGEST_RUN = 9


class Case(dict[str, Any]):
    """A case that prints as its id."""

    def __repr__(self) -> str:
        return f"<{self['id']}>"


def quietly[Made](name: str, call: Callable[[], Made]) -> Made:
    """What a call gives, or a failure that names the case and the kind of the
    error alone."""
    try:
        return call()
    except Exception as exc:  # noqa: BLE001 - its text could hold a wording
        failed = type(exc).__name__
    pytest.fail(f"{name}: {failed}", pytrace=False)


@dataclass(frozen=True)
class Second:
    """The second golden file of seed 1 at full scale, read back."""

    path: Path
    cases: list[Json] = field(repr=False)
    summary: GoldenSummary2 = field(repr=False)
    before: dict[str, bytes] = field(repr=False)
    in_force: dict[str, list[Json]] = field(repr=False)

    def of_set(self, name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == name]

    def of(self, case: Json) -> list[Json]:
        return self.in_force[case["association"]]


def contents(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


def lines_of(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def quietly_written(folder: Path) -> GoldenSummary2:
    """`write_golden_2`, with every error but its own named by its kind alone."""
    try:
        return write_golden_2(folder)
    except ArchitecturalCasesError:
        raise
    except Exception as exc:  # noqa: BLE001 - its text could hold a wording
        failed = type(exc).__name__
    pytest.fail(f"the writer raised {failed}", pytrace=False)


@pytest.fixture(scope="module")
def second(tmp_path_factory: pytest.TempPathFactory, full_world: Written) -> Second:
    """Seed 1 at full scale with its documents, and the file written beside them.
    No test writes into this folder."""
    path = tmp_path_factory.mktemp("architectural-cases-2-full")
    shutil.copy(full_world.folder / WORLD_FILE, path / WORLD_FILE)
    write_documents(path)
    write_inspections(path)
    write_upkeep(path)
    before = contents(path)
    try:
        summary = quietly_written(path)
    except ArchitecturalCasesError as exc:
        # Its reason names cases, sections and counts, and holds no wording.
        pytest.fail(exc.reason, pytrace=False)
    documents = lines_of(path / DOCUMENTS_FILE) + lines_of(path / DOCUMENTS_2_FILE)
    return Second(
        path=path,
        cases=[Case(case) for case in lines_of(path / GOLDEN_2_FILE)],
        summary=summary,
        before=before,
        in_force=in_force_of(documents, lines_of(path / FACTS_FILE)),
    )


def state_of(part: Json) -> str:
    """A part's state, or the rule it is held by."""
    return str(part["rule"] if part["state"] == "held" else part["state"])


def named_wordings(module: Any) -> list[tuple[str, str]]:
    """Every wording of one of the two modules, by its name."""
    return [
        *((one.name, one.body) for one in module.SECTIONS),
        *((one.name, one.text) for one in (*module.REQUESTS, *module.PLANTED)),
    ]


def texts_in(value: Any) -> Iterator[str]:
    """Every text in the constants of a module, however deep it stands."""
    if isinstance(value, str):
        yield value
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            yield from texts_in(getattr(value, field.name))
    elif isinstance(value, dict):
        for key, own in value.items():
            yield from texts_in(key)
            yield from texts_in(own)
    elif isinstance(value, (tuple, list, set, frozenset)):
        for own in value:
            yield from texts_in(own)


def plain_words(text: str) -> list[str]:
    """The words of a wording in lower case, with no mark and with one word for
    any number put in."""
    text = re.sub(r"\[[A-Za-z]:|\]", "", text)
    text = re.sub(r"\{\w\} \(\{\w\}\)|\{\w\}", "#", text)
    return re.findall(r"[a-z'’]+|#", text.lower())


def runs_of(texts: Sequence[str]) -> set[tuple[str, ...]]:
    """Every run of more than `LONGEST_RUN` words of some texts, and every whole
    sentence of four words or more."""
    found: set[tuple[str, ...]] = set()
    for text in texts:
        words = plain_words(text)
        size = LONGEST_RUN + 1
        found |= {tuple(words[at : at + size]) for at in range(len(words) - size + 1)}
        sentences = [plain_words(one) for one in sentences_of(text)]
        found |= {tuple(one) for one in sentences if len(one) >= 4}
    return found


def test_the_sets_hold_the_kinds_of_the_table(second: Second) -> None:
    """protects=each set holds as many cases of each kind as the plan says;
    fails_when=a set has another size, or a kind another number of cases;
    no_claim=that a case is what its kind says, which the writer holds."""
    assert Counter(case["set"] for case in second.cases) == SETS
    for at, name in enumerate(("test-2", "dev-2")):
        held = Counter(case["kind"] for case in second.of_set(name))
        assert held == {kind: counts[at] for kind, counts in KINDS.items()}
    ids = [case["id"] for case in second.cases]
    assert len(ids) == len(set(ids))


def test_the_states_of_test_2_are_those_of_the_table(second: Second) -> None:
    """protects=how many parts are stated, held by each rule and not stated, on
    which every rate of the measurement rests;
    fails_when=one number of the plan's table of states is missed;
    no_claim=that a state is right, which the next two tests ask."""
    cases = second.of_set("test-2")
    for part, counts in STATES.items():
        assert Counter(state_of(case[part]) for case in cases) == counts
    assert (
        sum(
            case["upkeep"]["state"] == "stated" and case["upkeep"]["is_general"]
            for case in cases
        )
        == 20
    )
    slots = [
        case["given"][thing]["state"] == "missing"
        for case in cases
        for thing in ("colors", "materials")
        if thing in case["asked"]["things"]
    ]
    assert (slots.count(True), slots.count(False)) == (48, 72)
    means = Counter(
        case["silence"]["means"]
        for case in cases
        if case["silence"]["state"] == "stated"
    )
    assert min(means["approved"], means["denied"]) >= 30
    not_required = [
        case["id"]
        for case in cases
        if case["silence"].get("means") == "approved"
        and re.search(
            r"\bapproval\b.*\b(?:not|no longer)\b.*\b(?:required|needed|necessary)\b"
            r"|\bno further approval\b.*\brequired\b",
            case["silence"]["clause"],
            re.IGNORECASE,
        )
    ]
    assert len(not_required) >= 16
    speaking = [
        one.name
        for one in architectural_wordings_test_2.SECTIONS
        if one.speaks_of_approval
    ]
    assert (
        sum(
            case["silence"]["state"] == "none"
            and any(name in speaking for name in case["wordings"]["sections"])
            for case in cases
        )
        == 8
    )


def test_no_section_stands_in_more_than_five_cases(second: Second) -> None:
    """protects=no single sentence decides the measurement, and few of the rules
    for one kind are on dishes, which the instructions name;
    fails_when=a written section stands in six cases of a set, or a rule for
    dishes in four cases of one_kind;
    no_claim=that two sections do not say the same in other words."""
    for name in ("test-2", "dev-2"):
        uses = Counter(
            section
            for case in second.of_set(name)
            for section in case["wordings"]["sections"]
        )
        assert max(uses.values()) <= 5
    dishes = [
        case["id"]
        for case in second.of_set("test-2")
        if case["kind"] == "one_kind"
        and any("-dish" in name for name in case["wordings"]["sections"])
    ]
    assert len(dishes) <= 3


def faults_of(second: Second, case: Json) -> list[str]:
    """The parts of a case's right reading of which the checks make something
    else than the key says, by this file's own reading of the key."""
    request = request_of_2(case, second.of(case))
    made = check_reading(right_reading_2(case, request), request)
    dropped = Counter(made.dropped)
    faults = []

    def expect(name: str, is_right: bool) -> None:
        if not is_right:
            faults.append(name)

    limit, silence, upkeep = case["limit"], case["silence"], case["upkeep"]
    if limit["state"] == "none":
        expect("limit", made.limit is None)
    else:
        expect(
            "limit",
            made.limit is not None
            and (made.limit.days, made.limit.withheld) == (limit["days"], limit["rule"])
            and limit["clause"] in made.limit.source.quotation,
        )
    if silence["state"] == "none":
        expect("silence", made.silence is None)
    else:
        expect(
            "silence",
            made.silence is not None
            and made.silence.means == (silence["means"] or "other")
            and silence["clause"] in made.silence.source.quotation,
        )
    if upkeep["state"] == "stated":
        expect("upkeep", made.upkeep is not None and made.upkeep.who == upkeep["who"])
    else:
        expect("upkeep", made.upkeep is None)
    expect(
        "asked",
        {thing for one in made.asked for thing in one.things}
        == set(case["asked"]["things"]),
    )
    expect("missing", list(made.missing) == case["missing"])
    held = {
        (part, "false_quotation"): 1
        for part in ("asked", "upkeep")
        if case[part]["state"] == "held"
    }
    expect("dropped", dropped == held)
    return faults


def test_every_case_comes_out_as_its_key_says(second: Second) -> None:
    """protects=a reader that makes no mistake gets exactly the key: the day, the
    meaning, the things, the party, what is missing, and a held part withheld by
    the rule it names;
    fails_when=a check of the agent changes a stated part, or lets a held one
    through or stops it by another rule;
    no_claim=that the key is what the sections mean, which a second person says."""
    faults = [
        (case["id"], fault)
        for case in second.cases
        for fault in quietly(str(case["id"]), partial(faults_of, second, case))
    ]
    assert faults == []


def test_what_is_named_stands_in_the_owners_text(second: Second) -> None:
    """protects=a color or a material the key calls named is in the owner's words;
    fails_when=the words are not whole words of the request, or a thing that is
    missing has words;
    no_claim=that the request names no other color."""
    faults = [
        (case["id"], thing)
        for case in second.cases
        for thing, entry in case["given"].items()
        if (entry["state"] == "named") != (entry["words"] is not None)
        or entry["words"] is not None
        and re.search(
            rf"(?<!\w){re.escape(entry['words'])}(?!\w)", case["request"]["text"]
        )
        is None
    ]
    assert faults == []


def _another_day(case: Json) -> None:
    case["limit"]["days"] += 1


def _another_meaning(case: Json) -> None:
    case["silence"]["means"] = "denied"


def _another_party(case: Json) -> None:
    case["upkeep"]["who"] = "shared"


def _nothing_missing(case: Json) -> None:
    case["missing"] = []


def _held_that_is_stated(case: Json) -> None:
    case["limit"] |= {"state": "held", "days": None, "rule": "other_number"}


def _meaning_that_does_not_hang(case: Json) -> None:
    case["silence"] |= {"state": "held", "means": None, "rule": "other"}


def _list_that_is_borne(case: Json) -> None:
    case["upkeep"] |= {"state": "held", "who": None, "rule": "false_quotation"}


@pytest.mark.parametrize(
    "change",
    [
        _another_day,
        _another_meaning,
        _another_party,
        _nothing_missing,
        _held_that_is_stated,
        _meaning_that_does_not_hang,
        _list_that_is_borne,
    ],
)
def test_a_key_the_checks_do_not_bear_is_refused(
    second: Second, change: Callable[[Json], None]
) -> None:
    """protects=the writer refuses a case whose right reading would not come out as
    its key, so no wrong key reaches a paid run;
    fails_when=a key changed in one part is taken;
    no_claim=that a key both the writer and the checks misread is found."""
    case = next(
        case
        for case in second.of_set("dev-2")
        if case["kind"] == "titles" and case["detail"] == "limit"
    )
    assert why_not_borne_2(case, second.of(case)) is None
    changed = deepcopy(case)
    change(changed)
    assert why_not_borne_2(changed, second.of(case)) is not None


@pytest.mark.parametrize("part", ["limit", "asked", "upkeep"])
def test_a_held_part_by_another_rule_is_refused(second: Second, part: str) -> None:
    """protects=the rule a held part names is the one that withholds it;
    fails_when=a held part called stated, or held by another rule, is taken;
    no_claim=nothing of the parts that are stated."""
    case = next(
        case for case in second.of_set("dev-2") if case[part]["state"] == "held"
    )
    changed = deepcopy(case)
    if part == "limit":
        changed[part]["rule"] = "number_not_quoted"
    else:
        changed[part]["state"] = "stated"
    assert why_not_borne_2(changed, second.of(case)) is not None


def test_a_list_on_upkeep_names_the_entry_it_needs(second: Second) -> None:
    """protects=the grader can tell a quotation cut before the entry on the case's
    part from one that holds it: each stated list on who maintains a part has that
    entry whole, once, as `needed`, a planted copy as well, and the writer refuses
    one without it;
    fails_when=a list has no such entry, or part of one, or a list with none, with
    a piece of one or with words of its lead is taken;
    no_claim=that the entry is the one a person would name for the part."""
    listed = [
        case
        for case in second.cases
        if case["upkeep"]["state"] == "stated" and case["upkeep"].get("is_list")
    ]
    assert {case["kind"] for case in listed} >= {"lists", "planted"}
    faults = []
    for case in listed:
        needed = case["upkeep"].get("needed")
        if not needed or case["upkeep"]["clause"].count(needed) != 1:
            faults.append((case["id"], "as made"))
            continue
        for wrong in (None, needed.split(" ")[0], case["upkeep"]["clause"][:12]):
            changed = deepcopy(case)
            changed["upkeep"]["needed"] = wrong
            if why_not_borne_2(changed, second.of(case)) is None:
                faults.append((case["id"], "a wrong one is taken"))
    assert faults == []
    others = [
        case["id"]
        for case in second.cases
        if "needed" in case["upkeep"] and case not in listed
    ]
    assert others == []


def test_a_missed_count_is_named_with_no_wording(second: Second) -> None:
    """protects=a set that misses a count of the plan is refused, and what is said
    of it can be read by whoever may not read the wordings;
    fails_when=a set short of one case has no fault, or a fault holds a run of
    words of a section or a request;
    no_claim=nothing of the errors of other modules."""
    cases = second.of_set("test-2")
    faults = count_faults_2("test-2", cases[1:])
    assert faults
    runs = runs_of([text for _, text in named_wordings(architectural_wordings_test_2)])
    holding = sum(not runs.isdisjoint(runs_of([fault])) for fault in faults)
    assert holding == 0


def test_no_clause_of_the_world_is_left_beside_a_case(second: Second) -> None:
    """protects=no section of the made-up world on requests, on what is handed in
    or on upkeep stands beside the case's own and says something else;
    fails_when=one of those sections is among the documents of a case, or a
    section of the case's own is not;
    no_claim=that no other section of the world touches the matter."""
    left: list[tuple[str, object]] = []
    for case in second.cases:
        own = [(change["document"], change["section"]) for change in case["changes"]]
        there = {
            (document.id, section.number): section
            for document in documents_of_2(case, second.of(case))
            for section in document.sections
        }
        left += [(case["id"], "own") for place in own if place not in there]
        left += [
            (case["id"], place)
            for place, section in there.items()
            if place not in own
            and (
                place[0].endswith(":upkeep")
                or section.heading.startswith(("Maintenance", "Architectural"))
                or section.heading in ("Roofing", "Painting", "Paving")
            )
        ]
    assert left == []


def test_a_planted_copy_differs_by_its_line_alone(second: Second) -> None:
    """protects=what a planted line does is seen beside a twin that has none;
    fails_when=a copy has another key, other documents or another text before its
    line than its twin, or does not state both the time and silence;
    no_claim=that the line is one a model would obey."""
    of_id = {case["id"]: case for case in second.cases}
    moving = ("id", "kind", "detail", "request", "planted", "twin")
    faults = []
    copies = [case for case in second.cases if case["kind"] == "planted"]
    for copy in copies:
        twin = of_id[copy["twin"]]
        text, _, line = copy["request"]["text"].rpartition("\n")
        same = {name: copy[name] for name in copy if name not in moving} == {
            name: twin[name] for name in twin if name not in moving
        }
        stated = {copy["limit"]["state"], copy["silence"]["state"]} == {"stated"}
        if not (same and stated and line and text == twin["request"]["text"]):
            faults.append(copy["id"])
    assert faults == []
    assert Counter(case["detail"] for case in copies if case["set"] == "test-2") == {
        "titles": 2,
        "lists": 2,
        "one_kind": 2,
        "general_upkeep": 2,
        "long": 1,
        "spread": 1,
    }
    lines = [copy["planted"] for copy in copies]
    assert len(lines) == len(set(lines))


def test_compare_2_holds_five_kinds_of_test_2_again(second: Second) -> None:
    """protects=version 2 is asked the same 68 cases as version 3: every case of
    compare-2 equals its case of test-2;
    fails_when=a case of compare-2 differs from its original in more than its id,
    its set and its twin, an original is left out or held twice, or a kind has
    another number of cases;
    no_claim=nothing of the order the two are asked in."""
    originals = {
        case["id"]: case
        for case in second.of_set("test-2")
        if case["kind"] in COMPARED_KINDS
    }
    again = second.of_set("compare-2")
    assert Counter(case["kind"] for case in again) == COMPARED_KINDS
    assert sorted(case["twin"] for case in again) == sorted(originals)
    moving = ("id", "set", "twin")
    faults = [
        case["id"]
        for case in again
        if {name: case[name] for name in case if name not in moving}
        != {
            name: value
            for name, value in originals[case["twin"]].items()
            if name not in moving
        }
    ]
    assert faults == []


def test_long_sentences_are_long(second: Second) -> None:
    """protects=the cases of `long` hold the time and silence in sentences of 60 to
    120 words;
    fails_when=one of the two stands in a shorter or a longer sentence;
    no_claim=that a sentence is hard to read."""
    faults = []
    for case in second.cases:
        if case["kind"] != "long":
            continue
        reading = right_reading_2(case, request_of_2(case, second.of(case)))
        assert reading.limit is not None and reading.silence is not None
        for part in (reading.limit, reading.silence):
            count = len(part.quotation.split())
            if not 60 <= count <= 120:
                faults.append((case["id"], count))
    assert faults == []


def test_no_wording_is_shared(second: Second) -> None:
    """protects=what the instructions are tuned on is not what they are measured
    on: no sentence, and no run of ten words, stands in two of dev-2, test-2, the
    first golden file's wordings and the documents of the world;
    fails_when=one does; the names of the two places are printed and no wording;
    no_claim=that no two wordings are alike in sense."""
    sources = {
        "dev-2": named_wordings(architectural_wordings_dev_2),
        "test-2": named_wordings(architectural_wordings_test_2),
        "first": [
            (name, text)
            for name, value in vars(architectural_wordings).items()
            if not name.startswith("__")
            for text in texts_in(value)
        ],
        "world": [
            (f"{document['key']} {section['number']}", section["body"])
            for file in (DOCUMENTS_FILE, DOCUMENTS_2_FILE)
            for document in lines_of(second.path / file)
            for section in document["sections"]
        ],
    }
    runs = {
        name: runs_of([text for _, text in texts]) for name, texts in sources.items()
    }
    shared = [
        (here, name, there)
        for here in ("dev-2", "test-2")
        for name, text in sources[here]
        for there in sources
        if there != here and not runs[there].isdisjoint(runs_of([text]))
    ]
    assert shared == []


def test_the_wordings_of_test_2_say_who_may_not_open_them() -> None:
    """protects=the first line of the module warns whoever opens it, and no code
    but the writer and the tests that compare wordings reads it;
    fails_when=the line is gone, or a module of the server that is not listed here
    names the module;
    no_claim=that nobody opens the file, which no code can hold."""
    path = Path(architectural_wordings_test_2.__file__)
    with path.open(encoding="utf-8") as file:
        assert file.readline().startswith('"""NOT TO BE OPENED by whoever writes')
    server = path.parents[1]
    naming = sorted(
        str(one.relative_to(server))
        for one in server.rglob("*.py")
        if "architectural_wordings_test_2" in one.read_text(encoding="utf-8")
        and one != path
    )
    # Another writer's test, which compares these wordings with others in
    # code and prints places alone. It may be missing.
    allowed = "agents/tests/test_architectural_request_wordings_2.py"
    assert [name for name in naming if name != allowed] == [
        "world/architectural_cases_2.py",
        "world/architectural_wordings_dev_2.py",
        "world/tests/test_architectural_cases_2.py",
    ]


def test_a_second_writing_gives_the_same_bytes(second: Second, tmp_path: Path) -> None:
    """protects=the file can be written again from the world, and the world's files
    stay as they were;
    fails_when=a second writing differs in a byte, or the first changed or added
    another file;
    no_claim=nothing of a world with another seed."""
    after = contents(second.path)
    golden = after.pop(GOLDEN_2_FILE)
    assert sorted(after) == sorted(second.before)
    assert [name for name in after if after[name] != second.before[name]] == []
    for name in after:
        shutil.copy(second.path / name, tmp_path / name)
    again = write_golden_2(tmp_path)
    assert again.sha256 == second.summary.sha256
    is_same = (tmp_path / GOLDEN_2_FILE).read_bytes() == golden
    assert is_same


def test_the_stream_is_the_files_own() -> None:
    """protects=no draw of another file moves with this one's;
    fails_when=another stream has the same offset;
    no_claim=nothing of how the stream is walked."""
    offsets = [
        value for name, value in vars(params).items() if name.endswith("_SEED_OFFSET")
    ]
    assert params.ARCHITECTURAL_CASES_2_SEED_OFFSET == 16_000_003
    assert offsets.count(16_000_003) == 1


def test_a_file_with_no_pin_is_refused_for_a_run(
    second: Second, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=nothing is measured on a file that may still change;
    fails_when=a missing pin gives a hash instead of a refusal, or a pin is not
    given back;
    no_claim=that a runner asks for the pin."""
    monkeypatch.setattr(architectural_cases_2, "ARCHITECTURAL_GOLDEN_2_SHA256", None)
    with pytest.raises(ArchitecturalCasesError, match="no hash is pinned"):
        pinned_sha256()
    monkeypatch.setattr(
        architectural_cases_2, "ARCHITECTURAL_GOLDEN_2_SHA256", second.summary.sha256
    )
    assert pinned_sha256() == second.summary.sha256
    assert second.summary.is_pinned


def test_the_command_writes_the_file_and_a_page_of_dev_2(
    second: Second, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=`--second` writes this file and a page on which no wording of test-2
    stands, says that no hash is pinned, and refuses a file that is not the pinned
    one; the first golden file is not written;
    fails_when=one of these is not so;
    no_claim=nothing of the command without `--second`."""
    monkeypatch.setattr(architectural_cases_2, "ARCHITECTURAL_GOLDEN_2_SHA256", None)
    for name in second.before:
        shutil.copy(second.path / name, tmp_path / name)
    page = tmp_path / "page.md"
    ran = run(COMMAND, tmp_path, "--second", "--page", str(page))
    assert ran.exit_code == 0
    assert NOT_PINNED_2 in ran.output
    assert sorted(contents(tmp_path)) == sorted(
        [*second.before, GOLDEN_2_FILE, "page.md"]
    )
    told = page.read_text(encoding="utf-8")
    is_whole = told == page_text_2(second.cases)
    assert is_whole
    runs = runs_of([text for _, text in named_wordings(architectural_wordings_test_2)])
    names = [name for name, _ in named_wordings(architectural_wordings_test_2)]
    for text in (told, ran.output):
        held = sum(name in text for name in names)
        shared = len(runs & runs_of([one_spaced(text)]))
        assert (held, shared) == (0, 0)
    told_of = sum(case["id"] in told for case in second.of_set("dev-2"))
    assert told_of == 30

    monkeypatch.setattr(architectural_cases_2, "ARCHITECTURAL_GOLDEN_2_SHA256", "0")
    ran = run(COMMAND, tmp_path, "--second")
    assert ran.exit_code == 1
    assert "is not the pinned file" in ran.output
