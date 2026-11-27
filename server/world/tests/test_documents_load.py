"""The world's documents in the database (D1-18, D1-19): `build_documents`,
`load_documents` and `verify_documents` on a freshly loaded small world.

Every test loads seed 1's small world into a company of its own, inside the
test's transaction, and runs the three commands the way `manage.py` does.
"""

import json
import shutil
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import table_counts
from audit.models import AuditEntry
from conftest import executed
from documents.models import Document, DocumentSection
from ledger.tests.actors import system_actor
from tenancy.context import set_company
from world.documents import DOCUMENTS_FILE, FACTS_FILE, REPORT_FILE, write_documents
from world.generator import EVENTS_FILE, WORLD_FILE, dump_line, write_world
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE
from world.tests.conftest import Written
from world.tests.loading import (
    Ran,
    expected_counts,
    read_id_map,
    read_json,
    read_world,
    run,
)
from world.tests.replaying import copy_dir, loaded_dir

Json = dict[str, Any]


def build(folder: Path) -> Ran:
    return run("build_documents", folder)


def load(folder: Path) -> Ran:
    return run("load_documents", folder)


def verify(folder: Path, *flags: str) -> Ran:
    return run("verify_documents", folder, *flags)


def written(folder: Path) -> list[Json]:
    """The lines of documents.jsonl in `folder`."""
    lines = (folder / DOCUMENTS_FILE).read_bytes().splitlines()
    return [json.loads(line) for line in lines]


def write_lines(folder: Path, lines: list[Json]) -> None:
    (folder / DOCUMENTS_FILE).write_text(
        "".join(dump_line(line) for line in lines), encoding="ascii"
    )


def stored(company_id: str) -> dict[str, Json]:
    """Every document of the company, by id, as the file would write it."""
    set_company(company_id)
    sections: dict[UUID, list[Json]] = {}
    for document_id, number, heading, body in DocumentSection.objects.order_by(
        "document_id", "position"
    ).values_list("document_id", "number", "heading", "body"):
        sections.setdefault(document_id, []).append(
            {"number": number, "heading": heading, "body": body}
        )
    return {
        str(document.id): {
            "association_id": str(document.association_id),
            "kind": document.kind,
            "title": document.title,
            "effective_date": document.effective_date.isoformat(),
            "amends_id": None
            if document.amends_id is None
            else str(document.amends_id),
            "recorded_by": (document.recorded_by_type, document.recorded_by_id),
            "sections": sections[document.id],
        }
        for document in Document.objects.all()
    }


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder with seed 1's small world, loaded, and the two files of its
    documents built: what `make documents` leaves after `make load-world`."""
    path = loaded_dir(tmp_path, small_world)
    built = build(path)
    assert built.exit_code == 0, built.output
    return path


# --- D1-18 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_world_documents_load_and_verify(folder: Path) -> None:
    """protects=the world's documents are in the database exactly as
    written, once;
    fails_when=a document is missing, doubled or altered, or a second load
    writes anything;
    no_claim=seed 1, small scale.
    """
    world = read_world(folder)
    ids = read_id_map(folder)
    lines = written(folder)
    section_count = sum(len(line["sections"]) for line in lines)
    # Three associations: five documents each, and an amendment for some.
    assert 15 <= len(lines) <= 18
    loader_files = {
        name: (folder / name).read_bytes() for name in (ID_MAP_FILE, LOAD_REPORT_FILE)
    }
    assert _counts(ids["company"]) == expected_counts(world)

    first = load(folder)
    assert first.exit_code == 0, first.output
    assert (
        f"issued {len(lines)} commands, executed {len(lines)}, replayed 0"
        in first.output
    )
    report = read_json(folder / REPORT_FILE)
    assert set(report) == {
        "commands_issued",
        "commands_executed",
        "commands_replayed",
        "documents",
    }
    assert (
        report["commands_issued"],
        report["commands_executed"],
        report["commands_replayed"],
    ) == (len(lines), len(lines), 0)

    # The number of documents stored equals the lines of the file, and the
    # report maps every document's key to the id it has in the database.
    rows = stored(ids["company"])
    assert len(rows) == len(lines)
    assert list(report["documents"]) == sorted(line["key"] for line in lines)
    assert sorted(report["documents"].values()) == sorted(rows)
    for line in lines:
        row = rows[report["documents"][line["key"]]]
        assert row == {
            "association_id": ids["associations"][line["association"]],
            "kind": line["kind"],
            "title": line["title"],
            "effective_date": line["effective_date"],
            "amends_id": (
                None if line["amends"] is None else report["documents"][line["amends"]]
            ),
            # Recorded by the system actor.
            "recorded_by": ("system", None),
            "sections": line["sections"],
        }
    verified = verify(folder)
    assert verified.exit_code == 0, verified.output
    assert (
        f"{len(lines)} documents and {section_count} sections are in the database "
        "as written" in verified.output
    )
    # One audit entry per document, by the system actor, under the key the
    # loader's own keys are built like.
    entries = AuditEntry.objects.filter(command_name="record_document")
    assert entries.count() == len(lines)
    assert set(entries.values_list("actor_type", "outcome")) == {("system", "executed")}
    assert sorted(
        key or "" for key in entries.values_list("idempotency_key", flat=True)
    ) == sorted(f"world:1:small:record_document:{line['key']}" for line in lines)
    # A first load is not a replay.
    assert verify(folder, "--expect-replay").exit_code == 1

    # `load_world`'s own counts and report are unchanged: what the loader
    # made is as it was, and only the documents and their commands are new.
    after_first = _counts(ids["company"])
    assert after_first == {
        **expected_counts(world),
        "document": len(lines),
        "document_section": section_count,
        "command_result": expected_counts(world)["command_result"] + len(lines),
        "audit_entry": expected_counts(world)["audit_entry"] + len(lines),
    }
    for name, content in loader_files.items():
        assert (folder / name).read_bytes() == content, name

    # A second load executes nothing, and writes nothing to the database.
    second = load(folder)
    assert second.exit_code == 0, second.output
    assert f"issued {len(lines)} commands, executed 0, replayed {len(lines)}" in (
        second.output
    )
    assert _counts(ids["company"]) == after_first
    assert stored(ids["company"]) == rows
    again = read_json(folder / REPORT_FILE)
    assert again == {
        "commands_issued": len(lines),
        "commands_executed": 0,
        "commands_replayed": len(lines),
        "documents": report["documents"],
    }
    replayed = verify(folder, "--expect-replay")
    assert replayed.exit_code == 0, replayed.output
    assert verify(folder).exit_code == 0
    # Building again removes the report, which a new pair of files makes
    # stale, and changes neither file.
    files = {
        name: (folder / name).read_bytes() for name in (DOCUMENTS_FILE, FACTS_FILE)
    }
    assert build(folder).exit_code == 0
    assert not (folder / REPORT_FILE).exists()
    for name, content in files.items():
        assert (folder / name).read_bytes() == content


def _counts(company_id: str) -> dict[str, int]:
    set_company(company_id)
    return table_counts()


@pytest.mark.django_db
def test_load_documents_needs_its_files_and_the_worlds_own_documents(
    folder: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """With id-map.json taken away `load_documents` exits 1 and names it;
    with documents.jsonl taken away as well it names that, and with
    world.json gone too, that. With the documents.jsonl of another seed at
    the same scale, and with its own file after one word of one body was
    changed, it exits 1 and records nothing."""
    ids = read_id_map(folder)
    before = _counts(ids["company"])
    kept = {
        name: (folder / name).read_bytes()
        for name in (WORLD_FILE, DOCUMENTS_FILE, ID_MAP_FILE)
    }

    def refused(naming: str) -> None:
        ran = load(folder)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output and ran.output.count("\n") == 0, ran.output
        assert not (folder / REPORT_FILE).exists()
        assert _counts(ids["company"]) == before

    # The first of the three that is missing is named, in the stated order.
    (folder / ID_MAP_FILE).unlink()
    refused(f"{folder / ID_MAP_FILE} is missing")
    (folder / DOCUMENTS_FILE).unlink()
    refused(f"{folder / DOCUMENTS_FILE} is missing")
    (folder / WORLD_FILE).unlink()
    refused(f"{folder / WORLD_FILE} is missing")
    # `build_documents` on a folder with no world.json exits 1, names it
    # and writes nothing.
    names = sorted(path.name for path in folder.iterdir())
    built = build(folder)
    assert built.exit_code == 1 and str(folder / WORLD_FILE) in built.output
    assert sorted(path.name for path in folder.iterdir()) == names
    for name, content in kept.items():
        (folder / name).write_bytes(content)

    # The documents of another seed at the same scale: a file that parses,
    # names the same association keys, and is not this world's.
    other = tmp_path_factory.mktemp("other-seed")
    write_world(other, 2, "small")
    write_documents(other)
    assert [line["key"] for line in written(other)][:5] == [
        line["key"] for line in written(folder)
    ][:5]
    shutil.copy(other / DOCUMENTS_FILE, folder / DOCUMENTS_FILE)
    refused("is not what")
    # Its own file after one word of one body was changed.
    lines = [json.loads(line) for line in kept[DOCUMENTS_FILE].splitlines()]
    body = lines[3]["sections"][2]["body"]
    lines[3]["sections"][2]["body"] = body.replace(" the ", " that ", 1)
    assert lines[3]["sections"][2]["body"] != body
    write_lines(folder, lines)
    refused("is not what")
    # A world that was not loaded whole: an association with no id.
    (folder / DOCUMENTS_FILE).write_bytes(kept[DOCUMENTS_FILE])
    id_map = json.loads(kept[ID_MAP_FILE])
    del id_map["associations"]["assoc-002"]
    (folder / ID_MAP_FILE).write_text(dump_line(id_map), encoding="ascii")
    refused("has no id for assoc-002")
    # With its own files back, it loads.
    (folder / ID_MAP_FILE).write_bytes(kept[ID_MAP_FILE])
    assert load(folder).exit_code == 0
    assert verify(folder).exit_code == 0


# --- D1-19 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_load_documents_stops_at_a_refusal(folder: Path) -> None:
    """With a document recorded by hand beforehand under the title the file
    gives to one association's bylaws, `load_documents` exits 1 at those
    bylaws, naming `title_taken`, with the documents before them stored,
    none after them, one audit entry for the refused call and no report
    written."""
    ids = read_id_map(folder)
    lines = written(folder)
    keys = [line["key"] for line in lines]
    at = keys.index("assoc-002:bylaws")
    assert 0 < at < len(lines) - 1
    set_company(ids["company"])
    by_hand = executed(
        "record_document",
        {
            "association_id": ids["associations"]["assoc-002"],
            "kind": "rules",
            "title": lines[at]["title"],
            "effective_date": "2001-01-01",
            "sections": [{"number": "1", "heading": "Taken", "body": "By hand."}],
        },
        system_actor(UUID(ids["company"])),
    )["document_id"]
    audits = AuditEntry.objects.count()

    ran = load(folder)
    assert ran.exit_code == 1, ran.output
    assert "assoc-002:bylaws: record_document ended rejected_invalid (title_taken)" in (
        ran.output
    )
    assert f"as command {at + 1} of {len(lines)}" in ran.output
    assert not (folder / REPORT_FILE).exists()
    # The documents before the bylaws are stored, in file order, and none
    # after them: what is there is those and the one made by hand.
    rows = stored(ids["company"])
    assert len(rows) == at + 1
    titles = sorted(
        (row["association_id"], row["title"])
        for row_id, row in rows.items()
        if row_id != by_hand
    )
    assert titles == sorted(
        (ids["associations"][line["association"]], line["title"]) for line in lines[:at]
    )
    assert rows[by_hand]["kind"] == "rules"
    # One audit entry for each call: those that were carried out, and one
    # for the refused call.
    set_company(ids["company"])
    assert AuditEntry.objects.count() == audits + at + 1
    refusals = AuditEntry.objects.filter(
        command_name="record_document", outcome="rejected_invalid"
    )
    assert [
        (entry.error_code, entry.idempotency_key, entry.actor_type)
        for entry in refusals
    ] == [("title_taken", "world:1:small:record_document:assoc-002:bylaws", "system")]
    # Nothing is verified without a report.
    checked = verify(folder)
    assert checked.exit_code == 1
    assert f"{folder / REPORT_FILE} is missing" in checked.output
    # Running it again replays what was stored and stops at the same place.
    again = load(folder)
    assert again.exit_code == 1
    assert f"0 were executed and {at} replayed before it" in again.output
    assert len(stored(ids["company"])) == at + 1


@pytest.mark.django_db
def test_verify_documents_sees_each_difference(
    folder: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """With two of its four files taken away, `verify_documents` names the
    first of them in the stated order. It exits 1 when one word is changed
    in one body of a copy of documents.jsonl after the load; when one
    document's line is removed from such a copy; when one more document is
    recorded in the database for an association of the folder; when two ids
    are swapped in a copy of documents-report.json; and when that file is
    taken away."""
    ids = read_id_map(folder)
    assert load(folder).exit_code == 0
    assert verify(folder).exit_code == 0
    lines = written(folder)
    report = read_json(folder / REPORT_FILE)
    copies = tmp_path_factory.mktemp("copies")
    order = (WORLD_FILE, DOCUMENTS_FILE, ID_MAP_FILE, REPORT_FILE)

    def failing(copy: Path, naming: str) -> None:
        ran = verify(copy)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output, ran.output
        # The folder it was copied from still verifies.
        assert verify(folder).exit_code == 0

    def a_copy(label: str) -> Path:
        # The events are not read, and are large: they stay behind.
        copy = copy_dir(folder, copies / label)
        (copy / EVENTS_FILE).unlink()
        return copy

    # Two of the four files taken away: the first of them is named.
    for first, second in ((0, 3), (1, 2), (2, 3), (1, 3), (0, 1)):
        copy = a_copy(f"missing-{first}-{second}")
        (copy / order[first]).unlink()
        (copy / order[second]).unlink()
        ran = verify(copy)
        assert ran.exit_code == 1 and ran.output.count("\n") == 0
        assert f"{copy / order[first]} is missing" in ran.output
        assert order[second] not in ran.output
    # The report alone taken away.
    copy = a_copy("no-report")
    (copy / REPORT_FILE).unlink()
    failing(copy, f"{copy / REPORT_FILE} is missing")

    # One word changed in one body.
    copy = a_copy("one-word")
    changed = written(copy)
    body = changed[4]["sections"][1]["body"]
    changed[4]["sections"][1]["body"] = body.replace(" the ", " that ", 1)
    assert changed[4]["sections"][1]["body"] != body
    write_lines(copy, changed)
    failing(copy, f"{changed[4]['key']}: its ")
    # A heading, a number, a title, a date and a kind changed, one at a
    # time: each is seen.
    for field, value in (("title", "Another title"), ("effective_date", "1999-12-31")):
        copy = a_copy(f"changed-{field}")
        changed = written(copy)
        changed[0][field] = value
        write_lines(copy, changed)
        failing(copy, f"{changed[0]['key']}: expected")
    for field, value in (("heading", "Another heading"), ("number", "99.9")):
        copy = a_copy(f"changed-{field}")
        changed = written(copy)
        changed[0]["sections"][0][field] = value
        write_lines(copy, changed)
        failing(copy, f"{changed[0]['key']}: its ")
    # Two sections in the other order.
    copy = a_copy("reordered")
    changed = written(copy)
    changed[1]["sections"][0], changed[1]["sections"][1] = (
        changed[1]["sections"][1],
        changed[1]["sections"][0],
    )
    write_lines(copy, changed)
    failing(copy, f"{changed[1]['key']}: its ")

    # One document's line removed: the database then holds one more than
    # the file, and the report names one more.
    copy = a_copy("one-line-less")
    write_lines(copy, lines[:2] + lines[3:])
    failing(copy, "does not hold")

    # Two ids swapped in the report.
    copy = a_copy("swapped")
    swapped = {**report, "documents": dict(report["documents"])}
    first_key, second_key = lines[0]["key"], lines[1]["key"]
    swapped["documents"][first_key] = report["documents"][second_key]
    swapped["documents"][second_key] = report["documents"][first_key]
    (copy / REPORT_FILE).write_text(dump_line(swapped), encoding="ascii")
    failing(copy, f"{first_key}: expected")
    # A key the file does not have, and an id that names nothing.
    copy = a_copy("another-key")
    other = {**report, "documents": {**report["documents"], "assoc-001:minutes": "x"}}
    (copy / REPORT_FILE).write_text(dump_line(other), encoding="ascii")
    failing(copy, "or their keys differ")
    copy = a_copy("no-such-id")
    other = {
        **report,
        "documents": {
            **report["documents"],
            first_key: "01960000-0000-7000-8000-00000000dead",
        },
    }
    (copy / REPORT_FILE).write_text(dump_line(other), encoding="ascii")
    failing(copy, f"{first_key}: the database holds no document with its id")

    # One more document recorded in the database for an association of the
    # folder: the folder itself no longer verifies.
    set_company(ids["company"])
    executed(
        "record_document",
        {
            "association_id": ids["associations"]["assoc-003"],
            "kind": "rules",
            "title": "Pool Rules for the Summer",
            "effective_date": "2026-06-01",
            "sections": [{"number": "1", "heading": "Hours", "body": "As posted."}],
        },
        system_actor(UUID(ids["company"])),
    )
    ran = verify(folder)
    assert ran.exit_code == 1
    assert "'Pool Rules for the Summer': a document of the world's associations" in (
        ran.output
    )
