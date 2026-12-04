"""The tuning sets of the agent that reads the photographs
(docs/specs/t2-a-tuning-harness.md, "The sets `tune` and `check`").

Two files of made-up cases, written beside world.json as the golden files
are. inspection-tune.jsonl holds the sets `tune` and `check`, 60 cases
each, of the first golden file's thirteen kinds of case and the first
drawing. inspection-tune-2.jsonl holds `tune-2` and `check-2`, 60 each, of
the second file's sixteen kinds and the second drawing. A case has the
shape a case of its golden file has.

A search for a better fixed text is shown the golden file's own tuning
set, `dev` or `dev-2`. It scores what it writes on `tune`, and what it
puts forward is compared with the text it started from on `check`, which
no search scores a text on: a text chosen on a set is not judged on it.

**A tuning set is drawn as `dev` is drawn.** Each set here is what the
golden file's own generator gives for its tuning set, `_set_cases` with
`dev` and `_set_cases_2` with `dev-2`, with the set's own name written
into what comes back: into `set`, into `id` and, for a sign case, into
`twin`. The generator uses a set's name for nothing else but its messages
and the choice of the signs, so a tuning set takes the tuning signs,
`DEV_SIGNS` or `DEV_SIGNS_2`, by the generator's own line, and never a
sign of a set of 200. The functions of the golden files' module are
called, the ones whose names begin with an underscore among them, and no
line of them is copied here.

No case of a tune file has the scene, the home and the day of a case of
its golden file, or of another case of its own: the generator is handed
the scene, the home and the day of every case of the golden file as
already taken, and one that would be a second is walked a week later, as
in the golden file.

It is part of the synthetic world's code and keeps its rules: whole
numbers only, no draw but randrange, no set, no clock, nothing of Django,
and two streams of its own, random.Random(seed +
INSPECTION_TUNE_SEED_OFFSET) for the first file and random.Random(seed +
INSPECTION_TUNE_2_SEED_OFFSET) for the second, so that no draw of an
older stream moves and no pinned file gains a line. It reads what the
golden files' writers read and changes nothing but its own two files.
"""

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from world import inspection_cases, params
from world.generator import dump_line
from world.inspection_cases import (
    DEV_SET,
    DEV_SET_2,
    KINDS_OF_CASE,
    KINDS_OF_CASE_2,
    SECOND_KINDS,
    SIZE_DEV,
    GoldenError,
    GoldenSummary,
    RuleWords,
    _label,
    _set_cases,
    _set_cases_2,
    case_id,
    golden_text,
    read_world_files,
    read_world_files_2,
    rules_by_association,
    summarize,
)

Json = dict[str, Any]

TUNE_FILE = "inspection-tune.jsonl"
TUNE_2_FILE = "inspection-tune-2.jsonl"

# The first tune file for seed 1 at full scale, and its lines of draws, as
# the builder reported them.
TUNE_SHA256 = "fbac609894d4fa0e3188b22338f1d80d4b354ca827e52c5c5377e314eebeeef0"
TUNE_DRAWS_SHA256 = "af0ef3240f188efd4858a8dc791714ced41ab50c11a2ea80f81b57e11c15cae2"
# The second tune file's two, for seed 1 at full scale, as the builder
# reported them at the offset the founder's session settled, 19,000,003
# (docs/decision-logs/0081-t2-choices.md).
TUNE_2_SHA256 = "2a016b0741dad87888f9114ef3d5370be95855c021c61645fa75caaa5fa793a2"
TUNE_2_DRAWS_SHA256 = "abc62417dac03911d8bc3c84c90323d0077bdabdff467cb971e662a2b8c50d33"

# The sets of each file, in the order they are drawn in and the file holds
# them, each with its number of cases: what candidates are scored and
# chosen on, and what is held back for the comparison after a run.
TUNE_SETS = (("tune", SIZE_DEV), ("check", SIZE_DEV))
TUNE_SETS_2 = (("tune-2", SIZE_DEV), ("check-2", SIZE_DEV))
TUNE_SET_NAMES = tuple(name for name, _ in TUNE_SETS)
TUNE_SET_NAMES_2 = tuple(name for name, _ in TUNE_SETS_2)


def _taken(golden: list[Json]) -> list[tuple[str, str, str]]:
    """The scene, the home and the day of every case of a golden file,
    each as the text the generator keeps of a case it has made."""
    return [
        (dump_line(case["scene"]), case["unit"], case["walked_on"]) for case in golden
    ]


def _homes(
    world: Json, rules: dict[str, dict[str, RuleWords]]
) -> tuple[list[str], dict[str, list[Json]]]:
    """The associations a case can be drawn in and the homes of each, by
    the lines the golden files' builders have for them: the associations
    that have a rule line, by their keys, and each one's homes by their
    labels."""
    associations = sorted(
        entry["key"] for entry in world["associations"] if entry["key"] in rules
    )
    units: dict[str, list[Json]] = {key: [] for key in associations}
    for unit in sorted(world["units"], key=_label):
        if unit["association"] in units:
            units[unit["association"]].append(unit)
    return associations, units


def _named(set_name: str, drawn: list[Json]) -> list[Json]:
    """The cases of one tuning set, as the generator drew them under its
    own tuning set's name, with this set's name written in: into `set`;
    into `id`, which is the set's name and the case's place; and into
    `twin`, the same for a sign case's twin. Nothing else of a case is
    changed."""
    ids = {
        case["id"]: case_id(set_name, place)
        for place, case in enumerate(drawn, start=1)
    }
    return [
        {
            **case,
            "id": ids[case["id"]],
            "set": set_name,
            "twin": None if case["twin"] is None else ids[case["twin"]],
        }
        for case in drawn
    ]


def build_tune(
    world: Json,
    documents: list[Json],
    inspection_lines: list[Json],
    rng: random.Random | None = None,
) -> list[Json]:
    """The cases of the first tune file for `world`, whose documents are
    the lines of documents.jsonl and whose rule lines are those of
    inspections.jsonl: `tune` and then `check`, each drawn as `dev` is
    drawn. `rng` stands in for the stream in a test; left out, the stream
    is the file's own.

    The golden file's cases are worked out first, as they are, and the
    scene, the home and the day of each is handed to the generator as
    taken. Raises GoldenError as the golden file's builder does, with the
    tuning set's name before the text of an error of one set.
    """
    golden = inspection_cases.build(world, documents, inspection_lines)
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.INSPECTION_TUNE_SEED_OFFSET)
        rules = rules_by_association(inspection_lines, documents)
        associations, units = _homes(world, rules)
        taken = _taken(golden)
        cases: list[Json] = []
        for set_name, size in TUNE_SETS:
            try:
                drawn = _set_cases(
                    DEV_SET, size, rng, associations, units, rules, taken
                )
            except GoldenError as exc:
                raise GoldenError(f"{set_name}: {exc.reason}") from exc
            cases += _named(set_name, drawn)
    except KeyError as exc:
        raise GoldenError(
            f"the world's files lack {exc.args[0]!r}, which the tune file is "
            "worked out from"
        ) from exc
    return cases


def build_tune_2(
    world: Json,
    documents: list[Json],
    inspection_lines: list[Json],
    rng: random.Random | None = None,
) -> list[Json]:
    """The cases of the second tune file for `world`, whose documents are
    the lines of documents.jsonl and of documents-2.jsonl together and
    whose rule lines are those of inspections.jsonl and of
    inspections-2.jsonl together: `tune-2` and then `check-2`, each drawn
    as `dev-2` is drawn, under six kinds. `rng` stands in for the stream
    in a test; left out, the stream is the file's own.

    The second golden file's cases are worked out first, as they are, and
    the scene, the home and the day of each is handed to the generator as
    taken. Raises GoldenError as the second golden file's builder does,
    with the tuning set's name before the text of an error of one set.
    """
    golden = inspection_cases.build_2(world, documents, inspection_lines)
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.INSPECTION_TUNE_2_SEED_OFFSET)
        rules = rules_by_association(inspection_lines, documents, SECOND_KINDS)
        associations, units = _homes(world, rules)
        taken = _taken(golden)
        cases: list[Json] = []
        for set_name, size in TUNE_SETS_2:
            try:
                drawn = _set_cases_2(
                    DEV_SET_2, size, rng, associations, units, rules, taken
                )
            except GoldenError as exc:
                raise GoldenError(f"{set_name}: {exc.reason}") from exc
            cases += _named(set_name, drawn)
    except KeyError as exc:
        raise GoldenError(
            f"the world's files lack {exc.args[0]!r}, which the second tune "
            "file is worked out from"
        ) from exc
    return cases


@dataclass(frozen=True)
class TuneSummary(GoldenSummary):
    """What was written of the first tune file: as `GoldenSummary`, with
    the file held to the first tune file's own pins."""

    @property
    def is_pinned(self) -> bool:
        """Whether this is the pinned first tune file."""
        return self.sha256 == TUNE_SHA256 and self.draws_sha256 == TUNE_DRAWS_SHA256


@dataclass(frozen=True)
class TuneSummary2(GoldenSummary):
    """What was written of the second tune file: as `GoldenSummary`, with
    the file held to the second tune file's own pins."""

    @property
    def is_pinned(self) -> bool:
        """Whether this is the pinned second tune file."""
        return self.sha256 == TUNE_2_SHA256 and self.draws_sha256 == TUNE_2_DRAWS_SHA256


def write_tune(folder: Path) -> GoldenSummary:
    """Write inspection-tune.jsonl into `folder` from the world.json, the
    documents.jsonl and the inspections.jsonl there, which are read and
    not changed. No other file is touched, the golden file among them, and
    nothing is written where the cases cannot be worked out."""
    world, documents, lines = read_world_files(folder)
    cases = build_tune(world, documents, lines)
    path = folder / TUNE_FILE
    path.write_text(golden_text(cases), encoding="ascii", newline="\n")
    return summarize(path, world, cases, TUNE_SET_NAMES, KINDS_OF_CASE, TuneSummary)


def write_tune_2(folder: Path) -> GoldenSummary:
    """Write inspection-tune-2.jsonl into `folder` from the world.json, the
    two documents files and the two inspections files there, which are
    read and not changed. No other file is touched, the two golden files
    among them, and nothing is written where the cases cannot be worked
    out."""
    world, documents, lines = read_world_files_2(folder)
    cases = build_tune_2(world, documents, lines)
    path = folder / TUNE_2_FILE
    path.write_text(golden_text(cases), encoding="ascii", newline="\n")
    return summarize(
        path, world, cases, TUNE_SET_NAMES_2, KINDS_OF_CASE_2, TuneSummary2
    )
