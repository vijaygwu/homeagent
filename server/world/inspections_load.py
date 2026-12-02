"""Loads the world's inspections into the database, through the action
layer, and checks what the database then holds against the file they came
from.

It is a step of its own after `load_world` and `load_documents`, as
loading the vendors' records is: the loader and its counts do not change.
Every line is recorded with the command of its type as the system actor,
under an idempotency key built as the loader builds its own, so that a
second run records nothing.

A photograph's payload takes its SHA-256 and its count from the file, and
the bytes come beside the call as a function that draws the scene: a
replay runs no handler, so it draws nothing. A notice's payload holds no
digest of a draft. So every payload is a function of the file alone, and a
second load is a replay whatever a visitor has done since.

The world has a second file of inspections, inspections-2.jsonl, which
`world/upkeep.py` writes: the rule lines of the standards of upkeep and
one more round with its photographs
(docs/specs/m4-7-3-three-more-kinds.md, "Loading and verifying"). It is a
file of its own, loaded only where it is named: `load_inspections` given
`file` reads that file and writes inspections-2-report.json, and without
it reads inspections.jsonl and writes inspections-report.json, as it did
before there was a second file, with the same commands under the same
keys.

A release loads the second file on a copy that people have used, and a
row of these tables is never changed or deleted. So a load of the second
file, and only that, passes two things over, says so and ends well:

- a round whose day a visitor's round holds: its call ends `round_exists`,
  or `duplicate` where the visitor's row was committed between the
  command's look and its insert. No photograph of that round is sent;
- a rule line whose document the load of documents-2.jsonl passed over,
  which documents-2-report.json names. The rule line is not sent.

The report names each such line with the refusal. A refused call frees
its key, so every later load sends the round's call again and is refused
again; nothing that rests on the line is ever sent.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import transaction

from actions.actor import Actor
from actions.execute import execute
from inspections.bytes_beside import beside
from inspections.image_header import PNG
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionPhotographWithdrawal,
    InspectionRound,
    InspectionRule,
    Violation,
    ViolationClosing,
    ViolationNotice,
    ViolationNoticeSighting,
)
from tenancy.context import set_company
from world import pictures, upkeep
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.documents_load import DOCUMENT, DUPLICATE, passed
from world.generator import WORLD_FILE
from world.inspections import (
    CLOSING,
    FINDING,
    INSPECTIONS_FILE,
    NOTICE,
    PHOTOGRAPH,
    PICTURE_FIELDS,
    REPORT_FILE,
    ROUND,
    RULE,
    InspectionsError,
    build_from,
    lines_text,
    read_lines,
    rule_key,
    scene_of,
    without_pictures,
)
from world.loader import ID_MAP_FILE, LoadError, read_id_map, write_json
from world.upkeep import (
    DOCUMENTS_2_FILE,
    DOCUMENTS_2_REPORT_FILE,
    INSPECTIONS_2_FILE,
    INSPECTIONS_2_REPORT_FILE,
    UpkeepError,
)

Json = dict[str, Any]

# The command that records a line of each type, and the name its result
# gives the row's id.
COMMANDS: dict[str, tuple[str, str]] = {
    RULE: ("record_inspection_rule", "rule_id"),
    ROUND: ("start_inspection_round", "round_id"),
    PHOTOGRAPH: ("add_inspection_photograph", "photograph_id"),
    FINDING: ("record_inspection_finding", "finding_id"),
    NOTICE: ("make_violation_notice", "notice_id"),
    CLOSING: ("close_violation", "closing_id"),
}
# What load_inspections reads, and what verify_inspections reads: the first
# of them that is missing is named.
LOAD_FILES = (
    WORLD_FILE,
    DOCUMENTS_FILE,
    FACTS_FILE,
    INSPECTIONS_FILE,
    ID_MAP_FILE,
    DOCUMENTS_REPORT_FILE,
)
VERIFY_FILES = (*LOAD_FILES, REPORT_FILE)
# The same for the second file. Its load reads the four files the second
# file is worked out from, to hold it to them, and both reports of the
# documents: a rule line of the second file cites a document of either. A
# check of both files reads what a check of the first reads, and the
# second file with the two reports of the second loads.
LOAD_FILES_2 = (
    WORLD_FILE,
    DOCUMENTS_FILE,
    FACTS_FILE,
    INSPECTIONS_FILE,
    INSPECTIONS_2_FILE,
    ID_MAP_FILE,
    DOCUMENTS_REPORT_FILE,
    DOCUMENTS_2_REPORT_FILE,
)
VERIFY_FILES_2 = (
    *VERIFY_FILES,
    INSPECTIONS_2_FILE,
    DOCUMENTS_2_REPORT_FILE,
    INSPECTIONS_2_REPORT_FILE,
)
# The most problems verify_inspections names before it stops listing them.
MAX_PROBLEMS = 20
# A violation is no line of the file: a finding's line names the one it
# opened or was added to, by a key. The report and the check call it this.
VIOLATION = "violation"
# How a round's call of the second file's load may end that is no failure
# of the load: a visitor's round holds the day. The first is the command's
# own code. The second is the action layer's, where the visitor's row was
# committed between the command's look and its insert.
ROUND_EXISTS = "round_exists"
VISITORS_ROUND = (ROUND_EXISTS, DUPLICATE)


class InspectionsLoadError(Exception):
    """The inspections cannot be loaded or checked, for a reason the
    caller prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Files -------------------------------------------------------------------------


def _require(folder: Path, names: tuple[str, ...]) -> None:
    """Raise, naming the first of `names` that is not in `folder`."""
    for name in names:
        if not (folder / name).exists():
            raise InspectionsLoadError(f"{folder / name} is missing")


def _read_json(path: Path, holds: tuple[str, ...]) -> Json:
    """A file that is one JSON object, which holds an object under each of
    the names `holds`."""
    try:
        value = json.loads(path.read_bytes())
    except ValueError as exc:
        raise InspectionsLoadError(f"{path} does not parse: {exc}") from exc
    if not isinstance(value, dict):
        raise InspectionsLoadError(f"{path} does not parse: it is not a JSON object")
    for name in holds:
        if not isinstance(value.get(name), dict):
            raise InspectionsLoadError(f"{path} does not parse: it names no {name}")
    return value


@dataclass(frozen=True)
class _Ids:
    """What the world's earlier loads gave: the company's id, and the ids
    of its associations, its homes and its documents, by their keys. For
    the second file the documents are those of both documents' reports,
    and `passed_documents` holds the documents the load of
    documents-2.jsonl passed over, each with the code its call was
    refused with."""

    folder: Path
    company: UUID
    associations: Json
    units: Json
    documents: Json
    second: bool = False
    passed_documents: dict[str, str] = field(default_factory=dict)

    def of(self, table: str, key: str) -> str:
        """The id of a key, or an error that names the load to run."""
        held: Json = getattr(self, table)
        found = held.get(key)
        if not isinstance(found, str):
            if table == "documents" and self.second:
                raise InspectionsLoadError(
                    f"neither {self.folder / DOCUMENTS_REPORT_FILE} nor "
                    f"{self.folder / DOCUMENTS_2_REPORT_FILE} has an id for {key}, "
                    "and the second names no such document as passed over; run "
                    f"load_documents --file {DOCUMENTS_2_FILE}"
                )
            source, command = (
                (DOCUMENTS_REPORT_FILE, "load_documents")
                if table == "documents"
                else (ID_MAP_FILE, "load_world")
            )
            raise InspectionsLoadError(
                f"{self.folder / source} has no id for {key}; run {command}"
            )
        return found


def _passed_documents(path: Path, report: Json) -> dict[str, str]:
    """The documents a load of documents-2.jsonl passed over, as its
    report at `path` names them: each key with the code its call was
    refused with."""
    named = report.get("passed_over")
    if not isinstance(named, list):
        raise InspectionsLoadError(
            f"{path} does not parse: it names no lines passed over"
        )
    found: dict[str, str] = {}
    for entry in named:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("key"), str)
            or not isinstance(entry.get("refusal"), str)
        ):
            raise InspectionsLoadError(
                f"{path} does not parse: a line passed over has no key or no refusal"
            )
        if entry.get("type") == DOCUMENT:
            found[entry["key"]] = entry["refusal"]
    return found


def _read_ids(folder: Path, second: bool = False) -> _Ids:
    """id-map.json, which `load_world` wrote, and documents-report.json,
    which `load_documents` wrote; for the second file documents-2-report.json
    as well, with the documents it names as passed over."""
    try:
        id_map = read_id_map(folder)
    except LoadError as exc:
        raise InspectionsLoadError(exc.reason) from exc
    if id_map is None:
        raise InspectionsLoadError(f"{folder / ID_MAP_FILE} is missing")
    for name in ("associations", "units"):
        if not isinstance(id_map.get(name), dict):
            raise InspectionsLoadError(
                f"{folder / ID_MAP_FILE} holds no {name}; run load_world again"
            )
    report = _read_json(folder / DOCUMENTS_REPORT_FILE, ("documents",))
    documents: Json = report["documents"]
    passed_documents: dict[str, str] = {}
    if second:
        path = folder / DOCUMENTS_2_REPORT_FILE
        report_2 = _read_json(path, ("documents",))
        documents = {**documents, **report_2["documents"]}
        passed_documents = _passed_documents(path, report_2)
    return _Ids(
        folder=folder,
        company=UUID(id_map["company"]),
        associations=id_map["associations"],
        units=id_map["units"],
        documents=documents,
        second=second,
        passed_documents=passed_documents,
    )


def _held(
    folder: Path, file: str, lines: list[Json], given: list[Json], made_by: str
) -> None:
    """Raise unless the lines of a file of `folder` are, but for what
    comes from drawing a picture, the lines `given`, which the world's
    files in the folder give without a picture; `made_by` is the command
    that writes the file."""
    try:
        same = lines_text(without_pictures(lines)) == lines_text(given)
    except KeyError:
        same = False
    if not same:
        raise InspectionsLoadError(
            f"{folder / file} is not what the world's files in "
            f"{folder} give; run {made_by}"
        )
    # The two values that were left out of the hold must still be there:
    # a photograph's command names its bytes by them.
    for line in lines:
        for name in PICTURE_FIELDS:
            if line["type"] == PHOTOGRAPH and name not in line:
                raise InspectionsLoadError(f"{folder / file}: a line lacks {name!r}")


def _read_file(folder: Path) -> tuple[Json, list[Json]]:
    """world.json and the lines of inspections.jsonl, once the file is
    held to what the world's files give.

    The generator leaves this file in place when it writes a new world, so
    a file of an older world, or of another, could otherwise be loaded and
    then verified against itself. The file is held to the inspections
    worked out again without their pictures: every line, and of a
    photograph everything but its SHA-256 and its byte count, which come
    from drawing it. Those two are held by the command, which refuses bytes
    that differ, and by the database. So neither a load nor a check draws a
    picture for this."""
    try:
        world, built = build_from(folder, drawn=False)
        lines = read_lines(folder / INSPECTIONS_FILE, "build_inspections")
    except InspectionsError as exc:
        raise InspectionsLoadError(exc.reason) from exc
    _held(folder, INSPECTIONS_FILE, lines, built.lines, "build_inspections")
    return world, lines


def _read_second(folder: Path) -> tuple[Json, list[Json]]:
    """world.json and the lines of inspections-2.jsonl, once the file is
    held to what `world/upkeep.py` gives for the world's files in the
    folder, without a picture, as the first file is held."""
    try:
        world, built = upkeep.build_from(folder, drawn=False)
    except UpkeepError as exc:
        raise InspectionsLoadError(exc.reason) from exc
    try:
        lines = read_lines(folder / INSPECTIONS_2_FILE, "build_upkeep")
    except InspectionsError as exc:
        raise InspectionsLoadError(exc.reason) from exc
    _held(folder, INSPECTIONS_2_FILE, lines, built.lines, "build_upkeep")
    return world, lines


def _names_the_second(name: str | None, option: str) -> bool:
    """Whether an option names the world's second file of inspections:
    false where it is left out. It takes that one name and no other, and a
    load or a check that is given another reads nothing."""
    if name is None:
        return False
    if name != INSPECTIONS_2_FILE:
        raise InspectionsLoadError(
            f"{option} takes the name {INSPECTIONS_2_FILE} and no other: "
            f"{name!r} was given"
        )
    return True


def idempotency_key(world: Json, command: str, line_key: str) -> str:
    """`world:<seed>:<scale>:<command>:<the line's key>`, as the loader
    builds its own. The same world gives the same key on every run, which
    is what makes a second run a replay."""
    return f"world:{world['seed']}:{world['scale']}:{command}:{line_key}"


# --- Loading -----------------------------------------------------------------------


def _from_the_world(line: Json, ids: _Ids) -> Json:
    """The part of a line's payload that names a row an earlier load of
    the world made: an association, a document or a home."""
    kind = line["type"]
    if kind == RULE:
        return {
            "association_id": ids.of("associations", line["association"]),
            "document_id": ids.of("documents", line["document"]),
        }
    if kind == ROUND:
        return {"association_id": ids.of("associations", line["association"])}
    if kind == PHOTOGRAPH:
        return {"unit_id": ids.of("units", line["unit"])}
    return {}


def _payload(
    line: Json, named: Json, rows: dict[str, str], violations: dict[str, str]
) -> Json:
    """A line's payload: what it names of the world, the rows the lines
    before it made, and its own values. Nothing in it comes from anywhere
    but the file and the ids of the rows it names."""
    kind = line["type"]
    if kind == RULE:
        return {
            **named,
            "kind": line["kind"],
            "section_number": line["section"],
            "pickup_weekday": line["pickup_weekday"],
            "in_force": True,
        }
    if kind == ROUND:
        return {**named, "walked_on": line["walked_on"]}
    if kind == PHOTOGRAPH:
        return {
            **named,
            "round_id": rows[line["round"]],
            "sha256": line["sha256"],
            "byte_count": line["byte_count"],
        }
    if kind == FINDING:
        return {
            "photograph_id": rows[line["photograph"]],
            "kind": line["kind"],
            "observation": line["observation"],
        }
    if kind == NOTICE:
        # No digest of a draft: the loader has read none.
        return {
            "violation_id": violations[line["violation"]],
            "notice_date": line["notice_date"],
            "cure_by": line["cure_by"],
        }
    return {
        "violation_id": violations[line["violation"]],
        "reason": line["reason"],
        "photograph_id": rows[line["photograph"]],
    }


def _drawing(line: Json) -> Callable[[], bytes]:
    """A function that draws a photograph's scene when it is asked, and
    not before: a replay never asks."""
    scene = scene_of(line["scene"])

    def drawn() -> bytes:
        return pictures.draw(scene)

    return drawn


def _rests_on(
    line: Json, ids: _Ids, passed_rounds: dict[str, str]
) -> tuple[str, str] | None:
    """The line a line of the second file rests on that was passed over,
    as its key and the code its call was refused with, or None: for a
    rule line its document, where neither documents' report gives it an id
    and the second names it as passed over, and for a photograph its
    round. A line of the first file rests on none: nothing of that file is
    passed over."""
    if line["type"] == RULE:
        document: str = line["document"]
        if document not in ids.documents and document in ids.passed_documents:
            return document, ids.passed_documents[document]
    if line["type"] == PHOTOGRAPH:
        walked: str = line["round"]
        if walked in passed_rounds:
            return walked, passed_rounds[walked]
    return None


def load_inspections(folder: Path, file: str | None = None) -> Json:
    """Record every line of inspections.jsonl in `folder`, in file order,
    or find it recorded already. Returns the report it wrote.

    Raises InspectionsLoadError, before any command, when a file is
    missing, when inspections.jsonl is not what the world's files give, or
    when an association, a home or a document of the file has no id. Raises
    it as well at the first command that ends in anything but `executed`.
    Each command commits on its own, so the rows before that one stay, and
    so does the audit entry of the call that was refused; no report is
    written.

    With `file`, which takes the name of the second file and no other, it
    records the lines of inspections-2.jsonl in the same way, under the
    keys a line is given today, once that file is held to what
    `world/upkeep.py` gives without a picture, and writes
    inspections-2-report.json: what the first report holds, and with it
    how many calls were refused, how many lines were passed over, and each
    such line with its refusal. A rule line's document is found in the ids
    of either documents' report. A round whose call ends
    `rejected_invalid` with `round_exists` or `duplicate` is passed over,
    and no photograph of it is sent; a rule line whose document
    documents-2-report.json names as passed over is not sent. Such a line
    is counted as neither executed nor replayed. A rule line whose
    document is in neither report's ids nor that list raises before any
    command, and every other ending of a call raises, as without `file`.
    Another name raises before anything is read.
    """
    second = _names_the_second(file, "--file")
    _require(folder, LOAD_FILES_2 if second else LOAD_FILES)
    world, lines = _read_second(folder) if second else _read_file(folder)
    ids = _read_ids(folder, second)
    name = INSPECTIONS_2_FILE if second else INSPECTIONS_FILE
    # Every id of the world is looked up before the first command, so that
    # a world that was not loaded whole stops here. A rule line whose
    # document was passed over names no id: it is not sent.
    try:
        named = [
            {} if _rests_on(line, ids, {}) is not None else _from_the_world(line, ids)
            for line in lines
        ]
    except KeyError as exc:
        raise InspectionsLoadError(
            f"{folder / name}: a line lacks {exc.args[0]!r}"
        ) from exc

    actor = Actor.system(ids.company)
    rows: dict[str, str] = {}
    violations: dict[str, str] = {}
    # The lines of the second file that were passed over, and the rounds
    # among them, each with the code its call was refused with.
    passed_over: list[Json] = []
    passed_rounds: dict[str, str] = {}
    issued = replayed = refused = 0
    for number, (line, of_the_world) in enumerate(
        zip(lines, named, strict=True), start=1
    ):
        key: str = line["key"]
        command, result_key = COMMANDS[line["type"]]
        rests_on = _rests_on(line, ids, passed_rounds)
        if rests_on is not None:
            # Nothing is sent for a line that rests on one passed over.
            on, refusal = rests_on
            passed_over.append(passed(number, line["type"], key, refusal, on))
            continue
        payload = _payload(line, of_the_world, rows, violations)
        issued += 1
        with transaction.atomic():
            set_company(ids.company)
            if line["type"] == PHOTOGRAPH:
                with beside(_drawing(line)):
                    outcome = execute(
                        command, payload, idempotency_key(world, command, key), actor
                    )
            else:
                outcome = execute(
                    command, payload, idempotency_key(world, command, key), actor
                )
        # The command's transaction is committed by now, a refusal's audit
        # entry with it.
        if (
            second
            and line["type"] == ROUND
            and outcome.outcome == "rejected_invalid"
            and outcome.error_code in VISITORS_ROUND
        ):
            # A visitor's round holds the day: the line is passed over,
            # and the load goes on without its photographs.
            refused += 1
            passed_rounds[key] = outcome.error_code
            passed_over.append(passed(number, ROUND, key, outcome.error_code, None))
            continue
        if outcome.outcome != "executed" or outcome.result is None:
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            executed = issued - 1 - replayed - refused
            before = (
                f"as line {number} of {len(lines)}; {executed} commands were "
                f"executed and {replayed} replayed, and {len(passed_over)} lines "
                "were passed over before it"
                if second
                else f"as command {number} of {len(lines)}; {executed} were "
                f"executed and {replayed} replayed before it"
            )
            raise InspectionsLoadError(
                f"{key}: {command} ended {outcome.outcome}{code}, {before}"
            )
        if outcome.replayed:
            replayed += 1
        rows[key] = outcome.result[result_key]
        if line["type"] == FINDING:
            # The violation a finding opened, or was added to, is the one
            # the file names for it; a later line names it by that key.
            violation_id: str = outcome.result["violation_id"]
            if violations.setdefault(line["violation"], violation_id) != violation_id:
                raise InspectionsLoadError(
                    f"{key}: the finding stands in another violation than "
                    f"{line['violation']}, where the file has it"
                )

    report: Json = {
        "commands_issued": issued,
        "commands_executed": issued - replayed - refused,
        "commands_replayed": replayed,
        "rows": rows,
        "violations": violations,
    }
    if second:
        report["commands_refused"] = refused
        report["lines_passed_over"] = len(passed_over)
        report["passed_over"] = passed_over
    write_json(folder / (INSPECTIONS_2_REPORT_FILE if second else REPORT_FILE), report)
    return report


# --- Checking ----------------------------------------------------------------------


def _text(value: UUID | None) -> str | None:
    return None if value is None else str(value)


def _stored() -> dict[str, dict[str, tuple[Any, ...]]]:
    """Every row of the company in the tables a line or a violation is
    stored in, by the type of its line and then by its id: what the line
    would hold, with ids in the place of keys. No picture's bytes are
    read."""
    sightings: dict[str, list[str]] = {}
    for notice_id, finding_id in ViolationNoticeSighting.objects.values_list(
        "notice_id", "finding_id"
    ):
        sightings.setdefault(str(notice_id), []).append(str(finding_id))
    return {
        RULE: {
            str(rule.id): (
                str(rule.association_id),
                rule.kind,
                str(rule.document_id),
                rule.section_number,
                rule.pickup_weekday,
                rule.in_force,
            )
            for rule in InspectionRule.objects.all()
        },
        ROUND: {
            str(walked.id): (str(walked.association_id), walked.walked_on.isoformat())
            for walked in InspectionRound.objects.all()
        },
        PHOTOGRAPH: {
            str(photograph.id): (
                str(photograph.round_id),
                str(photograph.unit_id),
                photograph.sha256,
                photograph.byte_count,
                photograph.content_type,
                photograph.width,
                photograph.height,
            )
            for photograph in InspectionPhotograph.objects.all()
        },
        VIOLATION: {
            str(violation.id): (
                str(violation.unit_id),
                violation.kind,
                _text(violation.previous_closing_id),
            )
            for violation in Violation.objects.all()
        },
        FINDING: {
            str(finding.id): (
                str(finding.photograph_id),
                finding.kind,
                finding.observation,
                str(finding.violation_id),
                str(finding.rule_id),
            )
            for finding in InspectionFinding.objects.all()
        },
        NOTICE: {
            str(notice.id): (
                str(notice.violation_id),
                notice.number,
                notice.notice_date.isoformat(),
                notice.cure_by.isoformat(),
                hashlib.sha256(notice.letter.encode("utf-8")).hexdigest(),
                str(notice.photograph_id),
                str(notice.rule_id),
                tuple(sorted(sightings.get(str(notice.id), []))),
            )
            for notice in ViolationNotice.objects.all()
        },
        CLOSING: {
            str(closing.id): (
                str(closing.violation_id),
                closing.reason,
                _text(closing.photograph_id),
                closing.note,
            )
            for closing in ViolationClosing.objects.all()
        },
    }


def _expected(
    lines: list[Json], ids: _Ids, rows: Json, violations: Json
) -> list[tuple[str, str, Any, tuple[Any, ...]]]:
    """What the database is to hold for the file: for each line, and for
    each violation a finding's line names first, the type, the key, the id
    the report gives it and what its row would hold. An id the report
    lacks is None."""
    association_of_round = {
        line["key"]: line["association"] for line in lines if line["type"] == ROUND
    }
    photographs = {line["key"]: line for line in lines if line["type"] == PHOTOGRAPH}

    def rule_of(photograph_key: str, kind: str) -> Any:
        """The id of the rule line of a photograph's association and a
        kind."""
        association = association_of_round[photographs[photograph_key]["round"]]
        return rows.get(rule_key(association, kind))

    expected: list[tuple[str, str, Any, tuple[Any, ...]]] = []
    # A violation's findings so far, in file order: their keys.
    seen: dict[str, list[Json]] = {}
    for line in lines:
        kind, key = line["type"], line["key"]
        if kind == RULE:
            held: tuple[Any, ...] = (
                ids.of("associations", line["association"]),
                line["kind"],
                # A document a load of the second file passed over has no
                # id, and its rule lines no row: they are then missing.
                None
                if _rests_on(line, ids, {}) is not None
                else ids.of("documents", line["document"]),
                line["section"],
                line["pickup_weekday"],
                True,
            )
        elif kind == ROUND:
            held = (ids.of("associations", line["association"]), line["walked_on"])
        elif kind == PHOTOGRAPH:
            held = (
                rows.get(line["round"]),
                ids.of("units", line["unit"]),
                line["sha256"],
                line["byte_count"],
                PNG,
                pictures.WIDTH,
                pictures.HEIGHT,
            )
        elif kind == FINDING:
            violation = line["violation"]
            if violation not in seen:
                # The finding that opens a violation: the home's first of
                # the kind, which names no closing before it.
                seen[violation] = []
                expected.append(
                    (
                        VIOLATION,
                        violation,
                        violations.get(violation),
                        (
                            ids.of("units", photographs[line["photograph"]]["unit"]),
                            line["kind"],
                            None,
                        ),
                    )
                )
            seen[violation].append(line)
            held = (
                rows.get(line["photograph"]),
                line["kind"],
                line["observation"],
                violations.get(violation),
                rule_of(line["photograph"], line["kind"]),
            )
        elif kind == NOTICE:
            # A notice reports every finding its violation held when it
            # was made, and its photograph is the latest sighting's.
            reported = seen[line["violation"]]
            latest = reported[-1]
            held = (
                violations.get(line["violation"]),
                line["number"],
                line["notice_date"],
                line["cure_by"],
                line["letter_sha256"],
                rows.get(latest["photograph"]),
                rule_of(latest["photograph"], latest["kind"]),
                tuple(sorted(str(rows.get(finding["key"])) for finding in reported)),
            )
        else:
            held = (
                violations.get(line["violation"]),
                line["reason"],
                rows.get(line["photograph"]),
                "",
            )
        expected.append((kind, key, rows.get(key), held))
    return expected


def verify_inspections(
    folder: Path, expect_replay: bool = False, also: str | None = None
) -> dict[str, int]:
    """Check that the database holds, for the company of the world in
    `folder`, exactly the rows of inspections.jsonl: every rule line,
    round, photograph with its size and its SHA-256, finding, violation,
    notice with its sightings and with the SHA-256 of its stored letter,
    which must be the one the file gives, and closing; the bytes of every
    photograph, by the SHA-256 their row names; no withdrawal; and no row
    more. And that inspections-report.json names exactly those rows by
    their ids. Returns how many rows of each type were checked. It draws
    nothing and reads no picture's bytes.

    Raises InspectionsLoadError naming the first file that is missing, or
    listing what differs. With `expect_replay` it also requires that the
    last `load_inspections` executed no command, as the report says.

    With `also`, which takes the name of the second file and no other, it
    holds the database to the lines of both files together, each file
    held to what the world's files give and with its own report, and with
    `expect_replay` requires of both reports that nothing was executed. A
    line a load passed over is reported as missing: the check is for a
    copy no visitor has used. Without `also` the database is held to
    inspections.jsonl alone, so a row of the second file is one that file
    does not hold. It draws nothing and reads no picture's bytes with
    `also` either. Another name raises before anything is read.
    """
    second = _names_the_second(also, "--also")
    _require(folder, VERIFY_FILES_2 if second else VERIFY_FILES)
    _, lines = _read_file(folder)
    ids = _read_ids(folder, second)
    report = _read_json(folder / REPORT_FILE, ("rows", VIOLATION + "s"))
    rows: Json = report["rows"]
    violations: Json = report[VIOLATION + "s"]

    problems: list[str] = []
    keys = [line["key"] for line in lines]
    if sorted(rows) != sorted(keys):
        problems.append(
            f"{REPORT_FILE} names {len(rows)} rows and {INSPECTIONS_FILE} "
            f"holds {len(keys)} lines, or their keys differ"
        )
    # The files the database is held to, as a problem names them.
    files, reports = INSPECTIONS_FILE, f"{REPORT_FILE} names"
    a_line = f"{folder / INSPECTIONS_FILE}: a line"
    held_by = f"{INSPECTIONS_FILE} does not hold"
    withdraws = f"{INSPECTIONS_FILE} withdraws none"
    if second:
        # The second file and its report, held as the first two are. The
        # lines of both files are then looked for together, each under
        # the id its own report gives it.
        _, lines_2 = _read_second(folder)
        report_2 = _read_json(
            folder / INSPECTIONS_2_REPORT_FILE, ("rows", VIOLATION + "s")
        )
        keys_2 = [line["key"] for line in lines_2]
        if sorted(report_2["rows"]) != sorted(keys_2):
            problems.append(
                f"{INSPECTIONS_2_REPORT_FILE} names {len(report_2['rows'])} rows "
                f"and {INSPECTIONS_2_FILE} holds {len(keys_2)} lines, or their "
                "keys differ"
            )
        lines = [*lines, *lines_2]
        rows = {**rows, **report_2["rows"]}
        violations = {**violations, **report_2[VIOLATION + "s"]}
        files = f"{INSPECTIONS_FILE} and {INSPECTIONS_2_FILE}"
        reports = f"{REPORT_FILE} and {INSPECTIONS_2_REPORT_FILE} name"
        a_line = f"{folder}: a line of {files}"
        held_by = f"neither {INSPECTIONS_FILE} nor {INSPECTIONS_2_FILE} holds"
        withdraws = f"neither of {files} withdraws one"
    try:
        expected = _expected(lines, ids, rows, violations)
    except KeyError as exc:
        raise InspectionsLoadError(f"{a_line} lacks {exc.args[0]!r}") from exc
    named = [key for kind, key, _, _ in expected if kind == VIOLATION]
    if sorted(violations) != sorted(named):
        problems.append(
            f"{reports} {len(violations)} violations and the "
            f"findings of {files} name {len(named)}, or their keys "
            "differ"
        )

    with transaction.atomic():
        set_company(ids.company)
        stored = _stored()
        images = {
            str(photograph_id): sha256
            for photograph_id, sha256 in InspectionPhotographImage.objects.values_list(
                "photograph_id", "sha256"
            )
        }
        withdrawals = InspectionPhotographWithdrawal.objects.count()

    counts = dict.fromkeys(stored, 0)
    for kind, key, row_id, held in expected:
        row = stored[kind].pop(row_id, None) if isinstance(row_id, str) else None
        if row is None:
            problems.append(f"{key}: the database holds no {kind} with its id")
            continue
        if row != held:
            problems.append(f"{key}: expected {held}, found {row}")
        if kind == PHOTOGRAPH and images.get(row_id) != held[2]:
            problems.append(f"{key}: the database holds no bytes of its SHA-256")
        counts[kind] += 1
    # What is left is in the database and not in the file.
    problems += [
        f"{row_id}: a {kind} of the company that {held_by}"
        for kind, left in stored.items()
        for row_id in left
    ]
    if withdrawals:
        problems.append(
            f"{withdrawals} photographs of the company are withdrawn, and {withdraws}"
        )

    if expect_replay:
        issued = report.get("commands_issued")
        if (
            report.get("commands_executed") != 0
            or report.get("commands_replayed") != issued
            or issued != len(keys)
        ):
            problems.append(
                f"the last load_inspections issued {issued} commands, executed "
                f"{report.get('commands_executed')} and replayed "
                f"{report.get('commands_replayed')}: it was to execute none"
            )
        if second:
            issued = report_2.get("commands_issued")
            if (
                report_2.get("commands_executed") != 0
                or report_2.get("commands_replayed") != issued
                or issued != len(keys_2)
            ):
                problems.append(
                    f"the last load_inspections of {INSPECTIONS_2_FILE} issued "
                    f"{issued} commands, executed "
                    f"{report_2.get('commands_executed')} and replayed "
                    f"{report_2.get('commands_replayed')}: it was to execute none"
                )

    if problems:
        listed = "; ".join(problems[:MAX_PROBLEMS])
        more = len(problems) - MAX_PROBLEMS
        raise InspectionsLoadError(
            f"{folder}: {len(problems)} problems: {listed}"
            + (f"; and {more} more" if more > 0 else "")
        )
    return counts
