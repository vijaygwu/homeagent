"""Loads the world's documents into the database, through the action layer,
and checks what the database then holds against the file they came from.

It is a step of its own after `load_world`, as adopting the world's budget
is: the loader and its counts do not change. Every document is recorded
with `record_document` as the system actor, under an idempotency key built
as the loader builds its own, so that a second run records nothing.

The world has a second file of documents, documents-2.jsonl, the standards
of upkeep that `world/upkeep.py` writes
(docs/specs/m4-7-3-three-more-kinds.md, "Loading and verifying"). It is a
file of its own, loaded only where it is named: `load_documents` given
`file` reads that file and writes documents-2-report.json, and without it
reads documents.jsonl and writes documents-report.json, as it did before
there was a second file, with the same commands under the same keys.

A release loads the second file on a copy that people have used, and a
document is never changed or deleted. So a load of the second file, and
only that, passes over a document whose title a visitor's document holds:
its call ends `title_taken`, or `duplicate` where the visitor's row was
committed between the command's look and its insert. The report names the
line with the refusal, and the load ends well. A refused call frees its
key, so every later load sends that call again and is refused again.
"""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import transaction

from actions.actor import Actor
from actions.execute import execute
from documents.models import Document, DocumentSection
from tenancy.context import set_company
from world import upkeep
from world.documents import (
    DOCUMENTS_FILE,
    FACTS_FILE,
    REPORT_FILE,
    DocumentsError,
    build,
    lines_text,
    read_world_file,
)
from world.generator import WORLD_FILE
from world.inspections import INSPECTIONS_FILE
from world.loader import ID_MAP_FILE, LoadError, read_id_map, write_json
from world.upkeep import DOCUMENTS_2_FILE, DOCUMENTS_2_REPORT_FILE, UpkeepError

Json = dict[str, Any]

COMMAND = "record_document"
# What load_documents reads, and what verify_documents reads: the first of
# them that is missing is named.
LOAD_FILES = (WORLD_FILE, DOCUMENTS_FILE, ID_MAP_FILE)
VERIFY_FILES = (*LOAD_FILES, REPORT_FILE)
# The same for the second file. Its load reads the four files the second
# file is worked out from, to hold it to them, and a check of both files
# reads what a check of the first reads and the second file with its
# report.
LOAD_FILES_2 = (
    WORLD_FILE,
    DOCUMENTS_FILE,
    FACTS_FILE,
    INSPECTIONS_FILE,
    DOCUMENTS_2_FILE,
    ID_MAP_FILE,
)
VERIFY_FILES_2 = (*VERIFY_FILES, DOCUMENTS_2_FILE, DOCUMENTS_2_REPORT_FILE)
# The most problems verify_documents names before it stops listing them.
MAX_PROBLEMS = 20

# What a line of the second file is called where it is passed over.
DOCUMENT = "document"
# How a call of the second file's load may end that is no failure of the
# load: a visitor's document holds the title. The first is the command's
# own code. The second is the action layer's, where the visitor's row was
# committed between the command's look and its insert.
TITLE_TAKEN = "title_taken"
DUPLICATE = "duplicate"
VISITORS_ROW = (TITLE_TAKEN, DUPLICATE)


class DocumentsLoadError(Exception):
    """The documents cannot be loaded or checked, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Files -------------------------------------------------------------------------


def _require(folder: Path, names: tuple[str, ...]) -> None:
    """Raise, naming the first of `names` that is not in `folder`."""
    for name in names:
        if not (folder / name).exists():
            raise DocumentsLoadError(f"{folder / name} is missing")


def _read_lines(path: Path) -> list[Json]:
    """The lines of a file of one JSON object a line."""
    lines = []
    for number, line in enumerate(path.read_bytes().splitlines(), start=1):
        try:
            value = json.loads(line)
        except ValueError as exc:
            raise DocumentsLoadError(
                f"{path} does not parse at line {number}: {exc}"
            ) from exc
        if not isinstance(value, dict):
            raise DocumentsLoadError(f"{path} does not parse at line {number}")
        lines.append(value)
    return lines


def _read_ids(folder: Path) -> Json:
    """id-map.json, which `load_world` wrote."""
    try:
        id_map = read_id_map(folder)
    except LoadError as exc:
        raise DocumentsLoadError(exc.reason) from exc
    if id_map is None:
        raise DocumentsLoadError(f"{folder / ID_MAP_FILE} is missing")
    if not isinstance(id_map.get("associations"), dict):
        raise DocumentsLoadError(
            f"{folder / ID_MAP_FILE} holds no associations; run load_world again"
        )
    return id_map


def _read_report(folder: Path, name: str = REPORT_FILE) -> Json:
    """documents-report.json, which the last `load_documents` wrote, or
    the report of the second file under its `name`."""
    path = folder / name
    try:
        report = json.loads(path.read_bytes())
    except ValueError as exc:
        raise DocumentsLoadError(f"{path} does not parse: {exc}") from exc
    if not isinstance(report, dict) or not isinstance(report.get("documents"), dict):
        raise DocumentsLoadError(f"{path} does not parse: it names no documents")
    return report


def _names_the_second(name: str | None, option: str) -> bool:
    """Whether an option names the world's second file of documents:
    false where it is left out. It takes that one name and no other, and a
    load or a check that is given another reads nothing."""
    if name is None:
        return False
    if name != DOCUMENTS_2_FILE:
        raise DocumentsLoadError(
            f"{option} takes the name {DOCUMENTS_2_FILE} and no other: "
            f"{name!r} was given"
        )
    return True


def _read_first(folder: Path) -> tuple[Json, list[Json]]:
    """world.json and the documents of documents.jsonl, once the file is
    held to what world.json gives."""
    try:
        world = read_world_file(folder)
        expected = lines_text(build(world).documents)
    except DocumentsError as exc:
        raise DocumentsLoadError(exc.reason) from exc
    path = folder / DOCUMENTS_FILE
    if path.read_bytes() != expected.encode("ascii"):
        raise DocumentsLoadError(
            f"{path} is not what {folder / WORLD_FILE} gives; run build_documents"
        )
    return world, _read_lines(path)


def _read_second(folder: Path) -> tuple[Json, list[Json]]:
    """world.json and the documents of documents-2.jsonl, once the file is
    held, byte for byte, to what `world/upkeep.py` gives for the world's
    files in the folder. No picture is drawn for that."""
    try:
        world, built = upkeep.build_from(folder, drawn=False)
    except UpkeepError as exc:
        raise DocumentsLoadError(exc.reason) from exc
    path = folder / DOCUMENTS_2_FILE
    if path.read_bytes() != upkeep.lines_text(built.documents).encode("ascii"):
        raise DocumentsLoadError(
            f"{path} is not what the world's files in {folder} give; run build_upkeep"
        )
    return world, _read_lines(path)


def _association_id(id_map: Json, folder: Path, association_key: str) -> str:
    association_id = id_map["associations"].get(association_key)
    if not isinstance(association_id, str):
        raise DocumentsLoadError(
            f"{folder / ID_MAP_FILE} has no id for {association_key}; run load_world"
        )
    return association_id


def idempotency_key(world: Json, document_key: str) -> str:
    """`world:<seed>:<scale>:record_document:<document key>`, as the loader
    builds its own. The same world gives the same key on every run, which
    is what makes a second run a replay."""
    return f"world:{world['seed']}:{world['scale']}:{COMMAND}:{document_key}"


# --- Loading -----------------------------------------------------------------------


def passed(
    number: int, kind: str, key: str, refusal: str, rests_on: str | None
) -> Json:
    """A line a load of a second file passed over, as its report names
    it: its place in the file, counted from 1, its type, its key, the
    code its call was refused with and no `rests_on`, or, for a line that
    was not sent, the key of the line it rests on and the code that
    line's call was refused with."""
    return {
        "line": number,
        "type": kind,
        "key": key,
        "refusal": refusal,
        "rests_on": rests_on,
    }


def load_documents(folder: Path, file: str | None = None) -> Json:
    """Record every document of documents.jsonl in `folder`, in file order,
    or find it recorded already. Returns the report it wrote.

    Raises DocumentsLoadError, before any command, when a file is missing
    or documents.jsonl is not, byte for byte, what world.json gives when
    the documents are worked out again: the generator leaves this file in
    place when it writes a new world, so a file of an older world, or of
    another, could otherwise be loaded and then verified against itself.
    Raises it as well at the first command that ends in anything but
    `executed`. Each command commits on its own, so the documents before
    that one stay, and so does the audit entry of the call that was
    refused; no report is written.

    With `file`, which takes the name of the second file and no other, it
    records the documents of documents-2.jsonl in the same way, under the
    keys a document is given today, once that file is held to what
    `world/upkeep.py` gives, and writes documents-2-report.json: what the
    first report holds, and with it how many calls were refused, how many
    lines were passed over, and each such line with its refusal. A
    document whose call ends `rejected_invalid` with `title_taken` or
    `duplicate` is passed over and is counted as neither executed nor
    replayed; every other ending raises, as without `file`. Another name
    raises before anything is read.
    """
    second = _names_the_second(file, "--file")
    _require(folder, LOAD_FILES_2 if second else LOAD_FILES)
    world, documents = _read_second(folder) if second else _read_first(folder)
    id_map = _read_ids(folder)
    company_id = UUID(id_map["company"])
    # Every id is looked up before the first command, so that a world that
    # was not loaded whole stops here.
    association_ids = {
        document["association"]: _association_id(
            id_map, folder, document["association"]
        )
        for document in documents
    }

    actor = Actor.system(company_id)
    ids: dict[str, str] = {}
    passed_over: list[Json] = []
    replayed = 0
    for issued, document in enumerate(documents, start=1):
        key: str = document["key"]
        payload = {
            "association_id": association_ids[document["association"]],
            "kind": document["kind"],
            "title": document["title"],
            "effective_date": document["effective_date"],
            # The amended document's id comes from the result of its own
            # command in this run. The second file holds no amendment.
            "amends_document_id": (
                None if document["amends"] is None else ids[document["amends"]]
            ),
            "sections": document["sections"],
        }
        with transaction.atomic():
            set_company(company_id)
            outcome = execute(COMMAND, payload, idempotency_key(world, key), actor)
        # The command's transaction is committed by now, a refusal's audit
        # entry with it.
        if (
            second
            and outcome.outcome == "rejected_invalid"
            and outcome.error_code in VISITORS_ROW
        ):
            # A visitor's document holds the title: the line is passed
            # over, and the load goes on.
            passed_over.append(passed(issued, DOCUMENT, key, outcome.error_code, None))
            continue
        if outcome.outcome != "executed" or outcome.result is None:
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            executed = issued - 1 - replayed - len(passed_over)
            before = (
                f"{executed} were executed, {replayed} replayed and "
                f"{len(passed_over)} passed over before it"
                if second
                else f"{executed} were executed and {replayed} replayed before it"
            )
            raise DocumentsLoadError(
                f"{key}: {COMMAND} ended {outcome.outcome}{code}, as command "
                f"{issued} of {len(documents)}; {before}"
            )
        if outcome.replayed:
            replayed += 1
        ids[key] = outcome.result["document_id"]

    report: Json = {
        "commands_issued": len(documents),
        "commands_executed": len(documents) - replayed - len(passed_over),
        "commands_replayed": replayed,
        "documents": ids,
    }
    if second:
        # Every line's call was sent, and the lines passed over are those
        # whose call was refused: no line of this file rests on another.
        report["commands_refused"] = len(passed_over)
        report["lines_passed_over"] = len(passed_over)
        report["passed_over"] = passed_over
    write_json(folder / (DOCUMENTS_2_REPORT_FILE if second else REPORT_FILE), report)
    return report


# --- Checking ----------------------------------------------------------------------


def verify_documents(
    folder: Path, expect_replay: bool = False, also: str | None = None
) -> tuple[int, int]:
    """Check that the database holds, for every association of the world in
    `folder`, exactly the documents of documents.jsonl, and that
    documents-report.json names them by their ids. Returns how many
    documents and how many sections were checked.

    Raises DocumentsLoadError naming the first file that is missing, or
    listing what differs: a document that is missing, one more than the
    file has, a kind, a title, a date, an amended document or a section
    that is not as written, or an id the report gets wrong. With
    `expect_replay` it also requires that the last `load_documents`
    executed no command, as the report says.

    With `also`, which takes the name of the second file and no other, it
    holds the database to the documents of both files together, each file
    with its own report, and with `expect_replay` requires of both reports
    that nothing was executed. A document a load passed over is reported
    as missing: the check is for a copy no visitor has used. Without
    `also` the database is held to documents.jsonl alone, so a document
    of the second file is one that file does not hold. Another name
    raises before anything is read.
    """
    second = _names_the_second(also, "--also")
    _require(folder, VERIFY_FILES_2 if second else VERIFY_FILES)
    try:
        world = read_world_file(folder)
    except DocumentsError as exc:
        raise DocumentsLoadError(exc.reason) from exc
    written = _read_lines(folder / DOCUMENTS_FILE)
    id_map = _read_ids(folder)
    report = _read_report(folder)
    recorded_ids: Json = report["documents"]
    association_ids = [
        _association_id(id_map, folder, association["key"])
        for association in world["associations"]
    ]

    problems: list[str] = []
    keys = [document["key"] for document in written]
    if sorted(recorded_ids) != sorted(keys):
        problems.append(
            f"{REPORT_FILE} names {len(recorded_ids)} documents and "
            f"{DOCUMENTS_FILE} holds {len(keys)}, or their keys differ"
        )
    # The files the database is held to, as a problem names them.
    held_by = f"{DOCUMENTS_FILE} does not hold"
    if second:
        # The second file and its report, held as the first two are. The
        # documents of both files are then looked for together, each
        # under the id its own report gives it.
        written_2 = _read_lines(folder / DOCUMENTS_2_FILE)
        report_2 = _read_report(folder, DOCUMENTS_2_REPORT_FILE)
        keys_2 = [document["key"] for document in written_2]
        if sorted(report_2["documents"]) != sorted(keys_2):
            problems.append(
                f"{DOCUMENTS_2_REPORT_FILE} names {len(report_2['documents'])} "
                f"documents and {DOCUMENTS_2_FILE} holds {len(keys_2)}, or their "
                "keys differ"
            )
        written = [*written, *written_2]
        recorded_ids = {**recorded_ids, **report_2["documents"]}
        held_by = f"neither {DOCUMENTS_FILE} nor {DOCUMENTS_2_FILE} holds"

    with transaction.atomic():
        set_company(UUID(id_map["company"]))
        stored = {
            str(document.id): document
            for document in Document.objects.filter(association_id__in=association_ids)
        }
        sections: dict[str, list[tuple[str, str, str]]] = {}
        for document_id, number, heading, body in (
            DocumentSection.objects.filter(association_id__in=association_ids)
            .order_by("document_id", "position")
            .values_list("document_id", "number", "heading", "body")
        ):
            sections.setdefault(str(document_id), []).append((number, heading, body))

    section_count = 0
    for document in written:
        key = document["key"]
        recorded_id = recorded_ids.get(key)
        row = stored.pop(recorded_id, None) if isinstance(recorded_id, str) else None
        if row is None or not isinstance(recorded_id, str):
            problems.append(f"{key}: the database holds no document with its id")
            continue
        expected_association = id_map["associations"].get(document["association"])
        amends = document["amends"]
        expected = (
            expected_association,
            document["kind"],
            document["title"],
            document["effective_date"],
            None if amends is None else recorded_ids.get(amends),
        )
        found = (
            str(row.association_id),
            row.kind,
            row.title,
            row.effective_date.isoformat(),
            None if row.amends_id is None else str(row.amends_id),
        )
        if found != expected:
            problems.append(f"{key}: expected {expected}, found {found}")
        expected_sections = [
            (section["number"], section["heading"], section["body"])
            for section in document["sections"]
        ]
        found_sections = sections.get(recorded_id, [])
        section_count += len(expected_sections)
        if found_sections != expected_sections:
            problems.append(
                f"{key}: its {len(found_sections)} sections in the database are "
                f"not the {len(expected_sections)} written"
            )
    # What is left is in the database and not in the file.
    problems += [
        f"{row.title!r}: a document of the world's associations that {held_by}"
        for row in stored.values()
    ]

    if expect_replay:
        issued = report.get("commands_issued")
        if (
            report.get("commands_executed") != 0
            or report.get("commands_replayed") != issued
            or issued != len(keys)
        ):
            problems.append(
                f"the last load_documents issued {issued} commands, executed "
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
                    f"the last load_documents of {DOCUMENTS_2_FILE} issued "
                    f"{issued} commands, executed "
                    f"{report_2.get('commands_executed')} and replayed "
                    f"{report_2.get('commands_replayed')}: it was to execute none"
                )

    if problems:
        listed = "; ".join(problems[:MAX_PROBLEMS])
        more = len(problems) - MAX_PROBLEMS
        raise DocumentsLoadError(
            f"{folder}: {len(problems)} problems: {listed}"
            + (f"; and {more} more" if more > 0 else "")
        )
    return len(written), section_count
