"""The loads of the world's second files on a copy a person has used
("Where a visitor's row stands in the way" and criterion 11 of
docs/specs/m4-7-3-three-more-kinds.md): a release runs the loads on a
hosted copy whose visitors start rounds and record documents, and a row
of these tables is never changed or deleted. A load of a second file
passes over the line whose place a visitor's row has taken, with what
rests on it, says so and ends well; every other refusal, and every
refusal of a load of a first file, stops the load as before.

Every test loads seed 1's small world into a company of its own, inside
the test's transaction, with the first files' documents and inspections
recorded where the test needs them, and runs the commands the way
`manage.py` does. Every test here is rolled back. Every name and text a
visitor writes here is made up.
"""

from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import executed, staff_actor
from documents.models import Document
from inspections.models import InspectionPhotograph, InspectionRound, InspectionRule
from tenancy.context import set_company
from world import demo
from world.documents import DOCUMENTS_FILE
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.generator import WORLD_FILE, dump_line
from world.inspections import INSPECTIONS_FILE
from world.inspections import REPORT_FILE as INSPECTIONS_REPORT_FILE
from world.loader import ID_MAP_FILE
from world.tests.conftest import Written
from world.tests.inspecting import LOADER, WALKED, Draws
from world.tests.loading import Ran, read_id_map, read_json, read_world, run
from world.tests.replaying import loaded_dir
from world.tests.upkeeping import (
    DOCUMENTS_2_REPORT,
    INSPECTIONS_2_REPORT,
    NEW_KINDS,
    ROUND_FROM,
    ROUND_KEY,
    Json,
    counted,
    ended_well,
    first_files_loaded,
    load_round,
    load_standards,
    passed,
    read_lines,
    standards_title,
    verify_both_documents,
    verify_both_inspections,
    with_built_files,
    write_built_files,
)
from world.upkeep import DOCUMENTS_2_FILE, INSPECTIONS_2_FILE

RECORD = "record_document"
START = "start_inspection_round"
ADD = "add_inspection_photograph"
RULE = "record_inspection_rule"
# The standards of the walked association, which a visitor's document
# stands in the way of, and those of the other association that has them.
OWN = f"{WALKED}:upkeep"
OTHER = "assoc-002:upkeep"
# The manager the world assigns its associations: a person.
MANAGER = "staff-manager-1"
DEAD = "01960000-0000-7000-8000-00000000dead"
# The keys the loads send the two calls under that a visitor's row can
# stand in the way of.
OWN_KEY = f"world:1:small:{RECORD}:{OWN}"
ROUND_CALL = f"world:1:small:{START}:{ROUND_KEY}"


@pytest.fixture(scope="session")
def built(tmp_path_factory: pytest.TempPathFactory, small_world: Written) -> Path:
    """Seed 1's small world.json with the five files the commands write
    beside it, the two second files among them. No test writes here."""
    return write_built_files(
        tmp_path_factory.mktemp("upkeep-copies-built"), small_world.folder / WORLD_FILE
    )


@pytest.fixture
def fresh(
    tmp_path: Path, small_world: Written, built: Path, staff_password: str, db: None
) -> Path:
    """A folder with seed 1's small world, loaded, and its five files
    beside it: nothing but the world is in the database."""
    return with_built_files(loaded_dir(tmp_path, small_world), built)


@pytest.fixture
def loaded(fresh: Path) -> Path:
    """The same folder with the documents and the inspections of the
    first files recorded: what a hosted copy holds before the release
    that brings the second files."""
    return first_files_loaded(fresh)


def person(ids: Json) -> Actor:
    """The manager of the world's associations, as a person who is signed
    in. The company is set."""
    set_company(ids["company"])
    return staff_actor(UUID(ids["staff"][MANAGER]))


def a_visitors_round(ids: Json, walked_on: str = ROUND_FROM) -> str:
    """A person starts a round of the walked association for a day, by
    the product's own command. Returns the round's id."""
    started = executed(
        START,
        {"association_id": ids["associations"][WALKED], "walked_on": walked_on},
        person(ids),
    )
    round_id: str = started["round_id"]
    return round_id


def a_visitors_document(ids: Json, association: str, title: str) -> str:
    """A person records a document of an association under a title, by
    the product's own command. Returns the document's id."""
    recorded = executed(
        RECORD,
        {
            "association_id": ids["associations"][association],
            "kind": "rules",
            "title": title,
            "effective_date": "2025-04-01",
            "sections": [
                {"number": "1", "heading": "A made-up heading", "body": "By hand."}
            ],
        },
        person(ids),
    )
    document_id: str = recorded["document_id"]
    return document_id


def audit_count() -> int:
    return AuditEntry.objects.count()


def calls_under(key: str) -> list[tuple[str, str, str | None, str]]:
    """Every call the audit log holds under an idempotency key, oldest
    first: its command, how it ended, the code it was refused with and
    the type of its actor."""
    return [
        (entry.command_name, entry.outcome, entry.error_code, entry.actor_type)
        for entry in AuditEntry.objects.filter(idempotency_key=key).order_by("id")
    ]


def sent_for(key: str) -> int:
    """How many calls the audit log holds under the keys the loads give
    the lines that rest on a line: those that begin with `key`."""
    return AuditEntry.objects.filter(idempotency_key__startswith=key).count()


def executed_said(folder: Path, report: str) -> int | None:
    """What `load_demo --expect-replay` reads of a step's report: how
    many commands the step says it executed."""
    return demo.commands_executed(demo.run_recorded(folder, report, 0))


class Blind:
    """Stands in the place of a command's own look for a row that holds
    its place, for the length of a test: the look sees no row, as where a
    visitor's row is committed between the look and the insert. The
    insert then meets the unique key, and the action layer ends the call
    `duplicate`. Every other reading of the model is the model's own.

    The handler of `record_document` looks for a document of the
    association under the title, and that of `start_inspection_round`
    for a round of the association on the day, each by `filter` with
    those two names and `exists`."""

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, model: Any, names: set[str]
    ) -> None:
        self.asked = 0
        real = model.objects.filter
        blind = self

        class NoRow:
            def exists(self) -> bool:
                blind.asked += 1
                return False

        def looked(*given: Any, **named: Any) -> Any:
            if not given and set(named) == names:
                return NoRow()
            return real(*given, **named)

        # Put in the manager's own values, where it was not before, so
        # that it is taken out again whole when the test lets go of it.
        assert "filter" not in vars(model.objects)
        monkeypatch.setitem(vars(model.objects), "filter", looked)


# --- A round a person started for the round's day -----------------------------------------


@pytest.mark.django_db
def test_a_round_a_person_started_for_the_rounds_day_is_passed_over_with_its_photographs(
    loaded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 11 and hosting rule 4: on a copy where a person
    started a round of `assoc-001` for 2025-05-12 before the release, the
    loads of the second files end well, list the round and its ten
    photographs as passed over and load everything else, the 2 documents
    and the 5 rule lines; and every later release ends well, executes
    nothing and sends nothing that rests on the round;
    fails_when=either load fails; the round's call ends otherwise than
    `rejected_invalid` with `round_exists`, or is not named with its
    refusal in the report and in a printed line; a photograph of the
    round is sent, drawn or stored, or is not named with the round it
    rests on; a document or a rule line is not loaded; the first load of
    the round's file counts other than 6 commands issued, 5 executed,
    none replayed, 1 refused and 11 lines passed over, or the second
    other than 6 issued, none executed, 5 replayed, 1 refused and 11
    passed over; a line passed over is counted as executed or as
    replayed, so that `load_demo --expect-replay` would read another
    number than 5 and then 0; the first loads gain other than 2 and 6
    audit entries; the second gain other than the one refused call of
    the round; the visitor's round is changed or gains a photograph; or
    `verify_inspections --also` passes on that copy, or does not name
    the round and each photograph as missing;
    no_claim=seed 1, small scale. The round is a manager's, started by
    `start_inspection_round` before the loads; the pictures are counted
    by a stand-in for `world.pictures.draw`.
    """
    ids = read_id_map(loaded)
    set_company(ids["company"])
    lines = read_lines(loaded / INSPECTIONS_2_FILE)
    photographs = [line for line in lines if line["type"] == "photograph"]
    rules = [line["key"] for line in lines if line["type"] == "rule"]
    assert (len(rules), len(photographs)) == (5, 10)
    visitors = a_visitors_round(ids)
    audits = audit_count()
    draws = Draws(monkeypatch)
    over = [
        passed(6, "round", ROUND_KEY, "round_exists"),
        *(
            passed(7 + at, "photograph", line["key"], "round_exists", ROUND_KEY)
            for at, line in enumerate(photographs)
        ),
    ]

    # The first loads: the standards, and then everything but the round.
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 2, 0, 0, 0))
    assert audit_count() == audits + 2
    ended_well(load_round(loaded), INSPECTIONS_2_FILE, counted(6, 5, 0, 1, 11), *over)
    report = read_json(loaded / INSPECTIONS_2_REPORT)
    assert {name: held for name, held in report.items() if name != "rows"} == {
        "commands_issued": 6,
        "commands_executed": 5,
        "commands_replayed": 0,
        "commands_refused": 1,
        "lines_passed_over": 11,
        "passed_over": over,
        "violations": {},
    }
    # The report names the rows of the five rule lines, and no round.
    assert sorted(report["rows"]) == sorted(rules)
    assert executed_said(loaded, DOCUMENTS_2_REPORT) == 2
    assert executed_said(loaded, INSPECTIONS_2_REPORT) == 5
    # Six entries: five rule lines carried out, and the round's call
    # refused. Nothing was sent, and nothing drawn, for a photograph.
    assert audit_count() == audits + 2 + 6
    assert calls_under(ROUND_CALL) == [
        (START, "rejected_invalid", "round_exists", "system")
    ]
    assert sent_for(f"world:1:small:{ADD}:{ROUND_KEY}:") == 0
    assert draws.callers == []
    # Everything else is loaded, and the visitor's round stands alone on
    # its day, a person's, with no photograph.
    assert Document.objects.filter(title__startswith="Standards for").count() == 2
    assert InspectionRule.objects.filter(kind__in=NEW_KINDS).count() == 5
    (walked,) = InspectionRound.objects.filter(walked_on=ROUND_FROM)
    assert (str(walked.id), walked.started_by_type) == (visitors, "staff")
    assert not InspectionPhotograph.objects.filter(round_id=walked.id).exists()
    assert InspectionPhotograph.objects.count() == 200

    # The next release: the round's call is sent again and refused again,
    # one more entry in the log, and nothing that rests on it is sent.
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 0, 2, 0, 0))
    assert audit_count() == audits + 8
    ended_well(load_round(loaded), INSPECTIONS_2_FILE, counted(6, 0, 5, 1, 11), *over)
    again = read_json(loaded / INSPECTIONS_2_REPORT)
    assert again == {**report, "commands_executed": 0, "commands_replayed": 5}
    assert executed_said(loaded, DOCUMENTS_2_REPORT) == 0
    assert executed_said(loaded, INSPECTIONS_2_REPORT) == 0
    assert audit_count() == audits + 8 + 1
    refused = (START, "rejected_invalid", "round_exists", "system")
    assert calls_under(ROUND_CALL) == [refused, refused]
    assert sent_for(f"world:1:small:{ADD}:{ROUND_KEY}:") == 0
    assert draws.callers == []
    assert InspectionPhotograph.objects.count() == 200

    # The checks are for a copy no visitor has used: the lines passed
    # over are reported as missing, and the visitor's round as a row no
    # file holds.
    assert verify_both_documents(loaded).exit_code == 0
    checked = verify_both_inspections(loaded)
    assert checked.exit_code == 1
    assert (
        "inspections-2-report.json names 5 rows and inspections-2.jsonl holds 16 "
        "lines, or their keys differ"
    ) in checked.output
    assert f"{ROUND_KEY}: the database holds no round with its id" in checked.output
    for line in photographs:
        assert (
            f"{line['key']}: the database holds no photograph with its id"
            in checked.output
        )
    assert (
        f"{visitors}: a round of the company that neither inspections.jsonl nor "
        "inspections-2.jsonl holds"
    ) in checked.output
    assert "13 problems" in checked.output


# --- A document a person recorded under the standards' title ------------------------------


@pytest.mark.django_db
def test_a_document_a_person_recorded_under_the_standards_title_is_passed_over(
    loaded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 11 and hosting rule 4: on a copy where a person
    recorded a document of `assoc-001` under the title of its standards
    before the release, the loads of the second files end well, list that
    document and the two rule lines of `assoc-001` that cite it as passed
    over and load everything else, the other association's standards with
    their 3 rule lines, the round and its 10 photographs; and every later
    release ends well, executes nothing and sends nothing that rests on
    the document;
    fails_when=either load fails; the document's call ends otherwise than
    `rejected_invalid` with `title_taken`, or is not named with its
    refusal in the documents' report and in a printed line; a rule line
    that cites it is sent or stored, or is not named in the inspections'
    report with the document it rests on and the document's refusal; the
    other document, its rule lines, the round or a photograph is not
    loaded; the first loads count other than 2 issued, 1 executed, 1
    refused and 1 passed over for the documents and 14 issued, 14
    executed, none refused and 2 passed over for the inspections, or the
    second other than 2 issued, 1 replayed, 1 refused and 1 passed over
    and 14 issued, 14 replayed and 2 passed over; a line passed over is
    counted as executed or as replayed; the first loads gain other than
    2 and 14 audit entries; the second gain other than the one refused
    call of the document; the visitor's document is changed; or the
    checks with `--also` pass on that copy, or do not name the document
    and each of its two rule lines as missing;
    no_claim=seed 1, small scale, where `assoc-001` keeps its walls
    itself and so has two rule lines in the second file. The document is
    a manager's, recorded by `record_document` before the loads.
    """
    world = read_world(loaded)
    ids = read_id_map(loaded)
    set_company(ids["company"])
    title = standards_title(world, WALKED)
    assert title == "Standards for the Upkeep of Homes of Taylor Townhomes"
    visitors = a_visitors_document(ids, WALKED, title)
    audits = audit_count()
    draws = Draws(monkeypatch)
    over = [passed(1, "document", OWN, "title_taken")]
    resting = [
        passed(1, "rule", f"{WALKED}:rule:weeds", "title_taken", OWN),
        passed(2, "rule", f"{WALKED}:rule:mailbox", "title_taken", OWN),
    ]

    # The first loads: the other association's standards, and then
    # everything but the two rule lines.
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 1, 0, 1, 1), *over)
    report = read_json(loaded / DOCUMENTS_2_REPORT)
    assert {name: held for name, held in report.items() if name != "documents"} == {
        "commands_issued": 2,
        "commands_executed": 1,
        "commands_replayed": 0,
        "commands_refused": 1,
        "lines_passed_over": 1,
        "passed_over": over,
    }
    assert sorted(report["documents"]) == [OTHER]
    assert audit_count() == audits + 2
    assert calls_under(OWN_KEY) == [
        (RECORD, "rejected_invalid", "title_taken", "system")
    ]
    ended_well(
        load_round(loaded), INSPECTIONS_2_FILE, counted(14, 14, 0, 0, 2), *resting
    )
    round_report = read_json(loaded / INSPECTIONS_2_REPORT)
    assert {name: held for name, held in round_report.items() if name != "rows"} == {
        "commands_issued": 14,
        "commands_executed": 14,
        "commands_replayed": 0,
        "commands_refused": 0,
        "lines_passed_over": 2,
        "passed_over": resting,
        "violations": {},
    }
    assert len(round_report["rows"]) == 14
    assert not [key for key in round_report["rows"] if key.startswith(f"{WALKED}:rule")]
    assert executed_said(loaded, DOCUMENTS_2_REPORT) == 1
    assert executed_said(loaded, INSPECTIONS_2_REPORT) == 14
    # Fourteen entries, each carried out: nothing was sent for a rule
    # line of the walked association.
    assert audit_count() == audits + 2 + 14
    assert sent_for(f"world:1:small:{RULE}:{WALKED}:rule:weeds") == 0
    assert sent_for(f"world:1:small:{RULE}:{WALKED}:rule:mailbox") == 0
    assert draws.callers == [LOADER] * 10
    # Everything else is loaded: the other standards with their three
    # rule lines, the round and its ten photographs. The visitor's
    # document stands alone under the title, a person's.
    (held,) = Document.objects.filter(title=title)
    assert (str(held.id), held.recorded_by_type) == (visitors, "staff")
    assert Document.objects.filter(title__startswith="Standards for").count() == 2
    new_rules = InspectionRule.objects.filter(kind__in=NEW_KINDS)
    assert sorted(str(rule.document_id) for rule in new_rules) == (
        [report["documents"][OTHER]] * 3
    )
    (walked,) = InspectionRound.objects.filter(walked_on=ROUND_FROM)
    assert walked.started_by_type == "system"
    assert InspectionPhotograph.objects.filter(round_id=walked.id).count() == 10

    # The next release: the document's call is sent again and refused
    # again, one more entry in the log, and no rule line of it is sent.
    draws.clear()
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 0, 1, 1, 1), *over)
    assert read_json(loaded / DOCUMENTS_2_REPORT) == {
        **report,
        "commands_executed": 0,
        "commands_replayed": 1,
    }
    assert audit_count() == audits + 16 + 1
    ended_well(
        load_round(loaded), INSPECTIONS_2_FILE, counted(14, 0, 14, 0, 2), *resting
    )
    assert read_json(loaded / INSPECTIONS_2_REPORT) == {
        **round_report,
        "commands_executed": 0,
        "commands_replayed": 14,
    }
    assert executed_said(loaded, DOCUMENTS_2_REPORT) == 0
    assert executed_said(loaded, INSPECTIONS_2_REPORT) == 0
    assert audit_count() == audits + 16 + 1
    refused = (RECORD, "rejected_invalid", "title_taken", "system")
    assert calls_under(OWN_KEY) == [refused, refused]
    assert sent_for(f"world:1:small:{RULE}:{WALKED}:rule:weeds") == 0
    assert draws.callers == []
    assert InspectionRule.objects.filter(kind__in=NEW_KINDS).count() == 3

    # The checks are for a copy no visitor has used: the document passed
    # over is reported as missing, and the visitor's as one no file holds.
    checked = verify_both_documents(loaded)
    assert checked.exit_code == 1
    assert f"{OWN}: the database holds no document with its id" in checked.output
    assert (
        f"{title!r}: a document of the world's associations that neither "
        "documents.jsonl nor documents-2.jsonl holds"
    ) in checked.output
    assert "3 problems" in checked.output
    checked = verify_both_inspections(loaded)
    assert checked.exit_code == 1
    assert (
        "inspections-2-report.json names 14 rows and inspections-2.jsonl holds 16 "
        "lines, or their keys differ"
    ) in checked.output
    for kind in ("weeds", "mailbox"):
        assert (
            f"{WALKED}:rule:{kind}: the database holds no rule with its id"
            in checked.output
        )
    assert "3 problems" in checked.output


# --- A visitor's row committed between the look and the insert ----------------------------


@pytest.mark.django_db
def test_a_call_that_ends_duplicate_is_passed_over_as_the_refusal_is(
    loaded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 11: where a visitor's row is committed between
    the command's own look and its insert, the call ends `rejected_invalid`
    with the action layer's code `duplicate` and not with the command's,
    and a load of a second file passes that line over all the same, with
    what rests on it, and ends well, at the first release and at the
    next;
    fails_when=with a visitor's document under the standards' title and a
    visitor's round on the round's day, and each command's look blind,
    either load fails; a call ends otherwise than `duplicate`; the
    document or the round is not named with `duplicate` in its report and
    in a printed line; a rule line of that document or a photograph of
    that round is sent; the other document and its three rule lines are
    not loaded; the counts are other than 2 issued, 1 executed, 1 refused
    and 1 passed over, and 4 issued, 3 executed, 1 refused and 13 passed
    over; or a second load does not send each of the two calls again and
    gain exactly their two refused entries;
    no_claim=seed 1, small scale. No second connection commits a row
    between the look and the insert: the visitor's rows are there first,
    and for the length of the loads the handler's own look, `filter` by
    the association and the title, or by the association and the day, is
    replaced by one that sees no row, so that the insert meets the unique
    key as it would. The test fails if a look is not asked.
    """
    world = read_world(loaded)
    ids = read_id_map(loaded)
    set_company(ids["company"])
    lines = read_lines(loaded / INSPECTIONS_2_FILE)
    photographs = [line for line in lines if line["type"] == "photograph"]
    a_visitors_document(ids, WALKED, standards_title(world, WALKED))
    a_visitors_round(ids)
    audits = audit_count()
    draws = Draws(monkeypatch)
    over = [passed(1, "document", OWN, "duplicate")]
    round_over = [
        passed(1, "rule", f"{WALKED}:rule:weeds", "duplicate", OWN),
        passed(2, "rule", f"{WALKED}:rule:mailbox", "duplicate", OWN),
        passed(6, "round", ROUND_KEY, "duplicate"),
        *(
            passed(7 + at, "photograph", line["key"], "duplicate", ROUND_KEY)
            for at, line in enumerate(photographs)
        ),
    ]

    with monkeypatch.context() as patched:
        titles = Blind(patched, Document, {"association_id", "title"})
        days = Blind(patched, InspectionRound, {"association_id", "walked_on"})
        ended_well(
            load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 1, 0, 1, 1), *over
        )
        # Both documents' looks were blind: one insert met the key.
        assert titles.asked == 2
        assert read_json(loaded / DOCUMENTS_2_REPORT)["passed_over"] == over
        assert calls_under(OWN_KEY) == [
            (RECORD, "rejected_invalid", "duplicate", "system")
        ]
        ended_well(
            load_round(loaded),
            INSPECTIONS_2_FILE,
            counted(4, 3, 0, 1, 13),
            *round_over,
        )
        assert days.asked == 1
        report = read_json(loaded / INSPECTIONS_2_REPORT)
        assert report["passed_over"] == round_over
        assert (report["commands_refused"], report["lines_passed_over"]) == (1, 13)
        assert sorted(report["rows"]) == [
            f"assoc-002:rule:{kind}" for kind in sorted(NEW_KINDS)
        ]
        assert calls_under(ROUND_CALL) == [
            (START, "rejected_invalid", "duplicate", "system")
        ]
        # Two entries of the documents and four of the inspections.
        assert audit_count() == audits + 2 + 4
        assert executed_said(loaded, DOCUMENTS_2_REPORT) == 1
        assert executed_said(loaded, INSPECTIONS_2_REPORT) == 3

        # The next release, with the looks still blind: each of the two
        # calls is sent again and refused again.
        ended_well(
            load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 0, 1, 1, 1), *over
        )
        ended_well(
            load_round(loaded),
            INSPECTIONS_2_FILE,
            counted(4, 0, 3, 1, 13),
            *round_over,
        )
        assert audit_count() == audits + 6 + 2
        no_title = (RECORD, "rejected_invalid", "duplicate", "system")
        no_day = (START, "rejected_invalid", "duplicate", "system")
        assert calls_under(OWN_KEY) == [no_title, no_title]
        assert calls_under(ROUND_CALL) == [no_day, no_day]
        assert executed_said(loaded, DOCUMENTS_2_REPORT) == 0
        assert executed_said(loaded, INSPECTIONS_2_REPORT) == 0
    # Nothing that rests on either line was sent, and nothing drawn.
    assert sent_for(f"world:1:small:{ADD}:{ROUND_KEY}:") == 0
    assert sent_for(f"world:1:small:{RULE}:{WALKED}:rule:weeds") == 0
    assert sent_for(f"world:1:small:{RULE}:{WALKED}:rule:mailbox") == 0
    assert draws.callers == []
    assert InspectionRule.objects.filter(kind__in=NEW_KINDS).count() == 3


# --- Without the option ---------------------------------------------------------------------


@pytest.mark.django_db
def test_without_the_option_each_of_these_refusals_stops_the_load(
    fresh: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 11 and the piece's rule 4: only a load of a
    second file passes a line over. A load of a first file stops at a
    document whose title is taken and at a round whose day is taken, as
    it did before this piece, whichever of the two codes the call ends
    with;
    fails_when=`load_documents` without `--file` exits 0, writes a report
    or names another line than the bylaws of `assoc-002`, where a
    person's document holds their title and the call ends `title_taken`,
    or `duplicate` with the command's look blind; or `load_inspections`
    without `--file` exits 0, writes a report or names another line than
    the first round, where a person's round holds its day and the call
    ends `round_exists`, or `duplicate` with the look blind;
    no_claim=seed 1, small scale; each case is one savepoint on from a
    loaded world, rolled back. The looks are made blind as in the test
    above.
    """
    ids = read_id_map(fresh)
    company = UUID(ids["company"])
    set_company(ids["company"])
    documents = read_lines(fresh / DOCUMENTS_FILE)
    at = [document["key"] for document in documents].index("assoc-002:bylaws")
    assert 0 < at

    def stopped(ran: Ran, report: str, said: str) -> None:
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        assert "passed over" not in ran.output
        assert not (fresh / report).exists()

    for code in ("title_taken", "duplicate"):
        with rolled_back(company), monkeypatch.context() as patched:
            a_visitors_document(ids, "assoc-002", documents[at]["title"])
            if code == "duplicate":
                looked = Blind(patched, Document, {"association_id", "title"})
            stopped(
                run("load_documents", fresh),
                DOCUMENTS_REPORT_FILE,
                f"assoc-002:bylaws: {RECORD} ended rejected_invalid ({code}), as "
                f"command {at + 1} of 17; {at} were executed and 0 replayed before "
                "it",
            )
            if code == "duplicate":
                assert looked.asked == at + 1

    # The documents recorded, as the inspections need them.
    assert run("load_documents", fresh).exit_code == 0
    lines = read_lines(fresh / INSPECTIONS_FILE)
    first = next(line for line in lines if line["type"] == "round")
    assert lines.index(first) == 8
    for code in ("round_exists", "duplicate"):
        with rolled_back(company), monkeypatch.context() as patched:
            a_visitors_round(ids, first["walked_on"])
            if code == "duplicate":
                looked = Blind(
                    patched, InspectionRound, {"association_id", "walked_on"}
                )
            stopped(
                run("load_inspections", fresh),
                INSPECTIONS_REPORT_FILE,
                f"{first['key']}: {START} ended rejected_invalid ({code}), as "
                "command 9 of 243; 8 were executed and 0 replayed before it",
            )
            if code == "duplicate":
                assert looked.asked == 1
    # With no visitor's row in its way, it loads.
    assert run("load_inspections", fresh).exit_code == 0


# --- A rule line whose document no report names ---------------------------------------------


@pytest.mark.django_db
def test_a_rule_line_whose_document_is_in_neither_report_nor_list_raises(
    loaded: Path,
) -> None:
    """protects=criterion 11: `load_inspections --file` finds a rule line's
    document in the ids of either documents' report, passes the line over
    where the second report names the document as passed over, and stops
    before any command where the document is in none of the three, as a
    missing id does today;
    fails_when=with the standards of `assoc-001` taken out of the ids of
    documents-2-report.json and named nowhere, the load exits 0, sends a
    command, writes a report, or does not name the document and the load
    to run; with a second report that names no lines passed over, or one
    without a key, it does not say so; with the document named in the
    list of lines passed over, the load does not end well with the two
    rule lines passed over; or with the standards' ids moved to
    documents-report.json, the load does not carry out all sixteen
    commands;
    no_claim=seed 1, small scale; the reports are changed by hand, one
    change at a time, each in a savepoint that is rolled back.
    """
    ids = read_id_map(loaded)
    company = UUID(ids["company"])
    set_company(ids["company"])
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 2, 0, 0, 0))
    audits = audit_count()
    kept = {
        name: (loaded / name).read_bytes()
        for name in (DOCUMENTS_REPORT_FILE, DOCUMENTS_2_REPORT)
    }
    report = read_json(loaded / DOCUMENTS_2_REPORT)
    without = {
        **report,
        "documents": {
            key: row_id for key, row_id in report["documents"].items() if key != OWN
        },
    }

    def write(name: str, changed: Json) -> None:
        (loaded / name).write_text(dump_line(changed), encoding="ascii")

    def stopped(said: str) -> None:
        ran = load_round(loaded)
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        assert ran.output.count("\n") == 0, ran.output
        assert not (loaded / INSPECTIONS_2_REPORT).exists()
        assert audit_count() == audits

    # In neither report's ids, and not in the list.
    write(DOCUMENTS_2_REPORT, without)
    stopped(
        f"neither {loaded / DOCUMENTS_REPORT_FILE} nor {loaded / DOCUMENTS_2_REPORT} "
        f"has an id for {OWN}, and the second names no such document as passed "
        "over; run load_documents --file documents-2.jsonl"
    )
    # A list that names another document does not help.
    write(
        DOCUMENTS_2_REPORT,
        {**without, "passed_over": [passed(2, "document", OTHER, "title_taken")]},
    )
    stopped(f"has an id for {OWN}")
    # A second report with no list, and one whose entry has no key.
    write(
        DOCUMENTS_2_REPORT,
        {name: held for name, held in report.items() if name != "passed_over"},
    )
    stopped(
        f"{loaded / DOCUMENTS_2_REPORT} does not parse: it names no lines passed over"
    )
    write(DOCUMENTS_2_REPORT, {**report, "passed_over": [{"line": 1}]})
    stopped(
        f"{loaded / DOCUMENTS_2_REPORT} does not parse: a line passed over has no "
        "key or no refusal"
    )

    # In the list: the two rule lines are passed over, and the load ends
    # well.
    with rolled_back(company):
        write(
            DOCUMENTS_2_REPORT,
            {**without, "passed_over": [passed(1, "document", OWN, "title_taken")]},
        )
        ended_well(
            load_round(loaded),
            INSPECTIONS_2_FILE,
            counted(14, 14, 0, 0, 2),
            passed(1, "rule", f"{WALKED}:rule:weeds", "title_taken", OWN),
            passed(2, "rule", f"{WALKED}:rule:mailbox", "title_taken", OWN),
        )
    (loaded / INSPECTIONS_2_REPORT).unlink()
    # In the ids of the first report alone: the rule lines are sent.
    with rolled_back(company):
        first = read_json(loaded / DOCUMENTS_REPORT_FILE)
        write(
            DOCUMENTS_REPORT_FILE,
            {**first, "documents": {**first["documents"], **report["documents"]}},
        )
        write(DOCUMENTS_2_REPORT, {**report, "documents": {}})
        ended_well(load_round(loaded), INSPECTIONS_2_FILE, counted(16, 16, 0, 0, 0))
        assert InspectionRule.objects.filter(kind__in=NEW_KINDS).count() == 5
    for name, content in kept.items():
        (loaded / name).write_bytes(content)


# --- Any other refusal ----------------------------------------------------------------------


@pytest.mark.django_db
def test_any_other_refusal_stops_a_load_of_a_second_file(loaded: Path) -> None:
    """protects=criterion 11: a load of a second file passes over a
    document whose title is taken and a round whose day is taken, and
    nothing else. Every other refusal stops it where it is, as a load of
    a first file stops, with the rows before it stored and no report
    written; and a photograph's SHA-256 and byte count are held when its
    command is carried out;
    fails_when=`load_documents --file` exits 0, or writes a report, where
    a document's call ends `not_found`; or `load_inspections --file`
    exits 0, names a line as passed over or writes a report where a rule
    line's call ends `wrong_association`, or where a photograph's line
    names another SHA-256 or another byte count than its drawing has and
    its call ends `bytes_differ`; or the refused photograph, or one after
    it, is stored;
    no_claim=seed 1, small scale; each case is one savepoint on, rolled
    back. A document's `not_found` is reached by an id-map that names an
    association the company does not hold, and a rule line's
    `wrong_association` by a second report that gives the standards of
    one association the id of the other's. The changed photograph's line
    still passes the loader's hold, which leaves those two values to the
    command.
    """
    ids = read_id_map(loaded)
    company = UUID(ids["company"])
    set_company(ids["company"])
    lines = read_lines(loaded / INSPECTIONS_2_FILE)
    kept = {
        name: (loaded / name).read_bytes() for name in (ID_MAP_FILE, INSPECTIONS_2_FILE)
    }

    def stopped(ran: Ran, report: str, said: str) -> None:
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        assert "passed over:" not in ran.output
        assert ran.output.count("\n") == 0, ran.output
        assert not (loaded / report).exists()

    # A document whose association the company does not hold.
    with rolled_back(company):
        (loaded / ID_MAP_FILE).write_text(
            dump_line(
                {**ids, "associations": {**ids["associations"], "assoc-002": DEAD}}
            ),
            encoding="ascii",
        )
        stopped(
            load_standards(loaded),
            DOCUMENTS_2_REPORT,
            f"{OTHER}: {RECORD} ended rejected_invalid (not_found), as command 2 "
            "of 2; 1 were executed, 0 replayed and 0 passed over before it",
        )
        assert Document.objects.filter(title__startswith="Standards for").count() == 1
    (loaded / ID_MAP_FILE).write_bytes(kept[ID_MAP_FILE])

    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 2, 0, 0, 0))
    report = read_json(loaded / DOCUMENTS_2_REPORT)
    # A rule line that cites a document of another association.
    with rolled_back(company):
        (loaded / DOCUMENTS_2_REPORT).write_text(
            dump_line(
                {
                    **report,
                    "documents": {
                        **report["documents"],
                        OTHER: report["documents"][OWN],
                    },
                }
            ),
            encoding="ascii",
        )
        stopped(
            load_round(loaded),
            INSPECTIONS_2_REPORT,
            f"assoc-002:rule:weeds: {RULE} ended rejected_invalid "
            "(wrong_association), as line 3 of 16; 2 commands were executed and 0 "
            "replayed, and 0 lines were passed over before it",
        )
        assert InspectionRule.objects.filter(kind__in=NEW_KINDS).count() == 2
    (loaded / DOCUMENTS_2_REPORT).write_text(dump_line(report), encoding="ascii")

    # A photograph whose line names other bytes than its drawing has: the
    # third photograph, with five rule lines, the round and two
    # photographs before it.
    at = [place for place, line in enumerate(lines) if line["type"] == "photograph"][2]
    assert at == 8
    for name, value in (
        ("sha256", "0" * 64),
        ("byte_count", lines[at]["byte_count"] + 1),
    ):
        with rolled_back(company):
            (loaded / INSPECTIONS_2_FILE).write_text(
                "".join(
                    dump_line(line)
                    for line in [
                        *lines[:at],
                        {**lines[at], name: value},
                        *lines[at + 1 :],
                    ]
                ),
                encoding="ascii",
            )
            stopped(
                load_round(loaded),
                INSPECTIONS_2_REPORT,
                f"{lines[at]['key']}: {ADD} ended rejected_invalid (bytes_differ), "
                "as line 9 of 16; 8 commands were executed and 0 replayed, and 0 "
                "lines were passed over before it",
            )
            (walked,) = InspectionRound.objects.filter(walked_on=ROUND_FROM)
            assert InspectionPhotograph.objects.filter(round_id=walked.id).count() == 2
            assert not InspectionPhotograph.objects.filter(
                unit_id=ids["units"][lines[at]["unit"]]
            ).exists()
    (loaded / INSPECTIONS_2_FILE).write_bytes(kept[INSPECTIONS_2_FILE])
    # With the file as it was written, it loads.
    ended_well(load_round(loaded), INSPECTIONS_2_FILE, counted(16, 16, 0, 0, 0))
