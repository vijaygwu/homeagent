"""Loads the world's documents into the database, through the action layer,
and checks what the database then holds against the file they came from.

It is a step of its own after `load_world`, as adopting the world's budget
is: the loader and its counts do not change. Every document is recorded
with `record_document` as the system actor, under an idempotency key built
as the loader builds its own, so that a second run records nothing.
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
from world.documents import (
    DOCUMENTS_FILE,
    REPORT_FILE,
    DocumentsError,
    build,
    lines_text,
    read_world_file,
)
from world.generator import WORLD_FILE
from world.loader import ID_MAP_FILE, LoadError, read_id_map, write_json

Json = dict[str, Any]

COMMAND = "record_document"
# What load_documents reads, and what verify_documents reads: the first of
# them that is missing is named.
LOAD_FILES = (WORLD_FILE, DOCUMENTS_FILE, ID_MAP_FILE)
VERIFY_FILES = (*LOAD_FILES, REPORT_FILE)
# The most problems verify_documents names before it stops listing them.
MAX_PROBLEMS = 20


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


def _read_report(folder: Path) -> Json:
    """documents-report.json, which the last `load_documents` wrote."""
    path = folder / REPORT_FILE
    try:
        report = json.loads(path.read_bytes())
    except ValueError as exc:
        raise DocumentsLoadError(f"{path} does not parse: {exc}") from exc
    if not isinstance(report, dict) or not isinstance(report.get("documents"), dict):
        raise DocumentsLoadError(f"{path} does not parse: it names no documents")
    return report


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


def load_documents(folder: Path) -> Json:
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
    """
    _require(folder, LOAD_FILES)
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
    documents = _read_lines(path)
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
    replayed = 0
    for issued, document in enumerate(documents, start=1):
        key: str = document["key"]
        payload = {
            "association_id": association_ids[document["association"]],
            "kind": document["kind"],
            "title": document["title"],
            "effective_date": document["effective_date"],
            # The amended document's id comes from the result of its own
            # command in this run.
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
        if outcome.outcome != "executed" or outcome.result is None:
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            raise DocumentsLoadError(
                f"{key}: {COMMAND} ended {outcome.outcome}{code}, as command "
                f"{issued} of {len(documents)}; {issued - 1 - replayed} were "
                f"executed and {replayed} replayed before it"
            )
        if outcome.replayed:
            replayed += 1
        ids[key] = outcome.result["document_id"]

    report = {
        "commands_issued": len(documents),
        "commands_executed": len(documents) - replayed,
        "commands_replayed": replayed,
        "documents": ids,
    }
    write_json(folder / REPORT_FILE, report)
    return report


# --- Checking ----------------------------------------------------------------------


def verify_documents(folder: Path, expect_replay: bool = False) -> tuple[int, int]:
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
    """
    _require(folder, VERIFY_FILES)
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
        f"{row.title!r}: a document of the world's associations that "
        f"{DOCUMENTS_FILE} does not hold"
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

    if problems:
        listed = "; ".join(problems[:MAX_PROBLEMS])
        more = len(problems) - MAX_PROBLEMS
        raise DocumentsLoadError(
            f"{folder}: {len(problems)} problems: {listed}"
            + (f"; and {more} more" if more > 0 else "")
        )
    return len(written), section_count
