"""The world's owners' emails in the database (criterion 16 of
docs/specs/m4-2-1-owner-emails.md): `load_owner_emails` on a freshly
loaded small world whose documents are recorded, twice, with
`verify_owner_emails` after each, and what stops a load.

Every test loads seed 1's small world into a company of its own, inside
the test's transaction, and runs the commands the way `manage.py` does.
Every test here is rolled back. What the database is to hold is worked
out in `owner_mailing.py` from the file's lines, documents.jsonl and the
ids the earlier loads gave, and not by the loader or the check under test.
"""

import shutil
from pathlib import Path
from uuid import UUID

import pytest

from agents.tests.close_world import rolled_back
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReply
from correspondence.status import owner_emails_with_status
from portal.ownership import database_date
from tenancy.context import set_company
from world import owner_mail_load
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.generator import EVENTS_FILE, WORLD_FILE, dump_line
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE
from world.owner_mail import OWNER_EMAILS_FILE, REPORT_FILE
from world.tests.conftest import Written
from world.tests.loading import load as load_world
from world.tests.loading import (
    read_id_map,
    read_json,
    read_world,
    run,
    write_world_file,
)
from world.tests.owner_mailing import (
    COMMANDS,
    DEAD,
    FINALIZE,
    LOAD_FILES,
    MANAGER,
    NO_ROWS,
    NOT_THE_WORLDS,
    RECEIVE,
    REPLIED,
    REPLIED_ASSOCIATION,
    SET_ASIDE,
    SET_ASIDE_EMAIL,
    SMALL_COMMANDS,
    SMALL_LINES,
    SMALL_ROWS,
    Json,
    as_stored,
    build,
    counts,
    document_ids,
    entries,
    finished,
    load,
    of_type,
    prepared,
    report_of,
    row_counts,
    sha256,
    stored,
    table_rows,
    verify,
    write_lines,
    written,
)
from world.tests.replaying import copy_dir

# The full scale's read-only member, who may not reply to an owner.
READ_ONLY = {
    "key": "staff-readonly",
    "email": "readonly@example.com",
    "role": "read_only",
}
# The first reply of the made-up company, written out: its one part
# quotes the declaration of the first association and cites its section.
FIRST_ANSWER = (
    'In the declaration: "the windows and doors are maintained by the owner of '
    'the home"'
)
FIRST_LETTER = (
    f"{FIRST_ANSWER}\n"
    "Source: Declaration of Covenants, Conditions and Restrictions of Taylor "
    "Townhomes, section 5.3, Maintenance: Windows and Doors."
)


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder with seed 1's small world, loaded, its documents recorded
    and the file of its owners' emails built."""
    return prepared(tmp_path, small_world)


# --- A load, twice, and the check ----------------------------------------------------------


@pytest.mark.django_db
def test_world_owner_emails_load_and_verify(folder: Path) -> None:
    """protects=the world's owners' emails are in the database exactly as
    written, once: each email as the system took it in, each reply as the
    letter of its parts by the staff member the world assigns, and the
    one email set aside; and a hosted copy's next load executes nothing;
    fails_when=a load executes another number of commands than the file
    has lines, an email is taken in by anyone but the system or holds
    another value than its line, a reply is not its staff member's, names
    a home, holds other parts or another letter than the one written out
    here, an email the file does not answer is finished, a command is
    sent under another key than `world:1:small:<command>:<the email's
    key>`, a reply is sent before every email is taken in, the report is
    not written or names another id, a second load executes or writes
    anything or sends a call for a reply, the check fails after either
    load, or `--expect-replay` passes after the first;
    no_claim=seed 1, small scale, which has no `assoc-004` and so sixteen
    of the seventeen emails; the day a reply was finalized on is read
    from the database, as the command reads it.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    manager = ids["staff"][MANAGER]
    lines = written(folder)
    assert len(lines) == SMALL_COMMANDS == 21
    assert {kind: len(of_type(lines, kind)) for kind in COMMANDS} == SMALL_LINES
    # The file holds its emails first: no reply stands before an email.
    assert [line["type"] for line in lines] == (
        ["email"] * 16 + ["reply"] * 4 + ["set_aside"]
    )
    assert [line["email"] for line in of_type(lines, "reply")] == REPLIED
    assert [line["email"] for line in of_type(lines, "set_aside")] == [SET_ASIDE_EMAIL]
    earlier_files = {
        name: (folder / name).read_bytes()
        for name in (ID_MAP_FILE, LOAD_REPORT_FILE, DOCUMENTS_REPORT_FILE)
    }
    before = counts(company)
    assert {table: before[table] for table in NO_ROWS} == NO_ROWS
    # On a fresh folder nothing is verified: no load has written a report.
    fresh = verify(folder, "--expect-replay")
    assert fresh.exit_code == 1
    assert f"{folder / REPORT_FILE} is missing" in fresh.output

    first = load(folder)
    assert first.exit_code == 0, first.output
    assert (
        f"{folder}: 21 lines: issued 21 commands, executed 21, replayed 0, "
        "refused 0; held 0 lines and passed over 0, in "
    ) in first.output
    assert "passed over:" not in first.output
    report = report_of(folder)
    assert set(report) == {
        "lines",
        "commands_issued",
        "commands_executed",
        "commands_replayed",
        "commands_refused",
        "lines_held",
        "passed_over",
        "emails",
        "replies",
        "set_aside",
    }
    told = {name: value for name, value in report.items() if name[0] in "lcp"}
    assert told == {
        "lines": 21,
        "commands_issued": 21,
        "commands_executed": 21,
        "commands_replayed": 0,
        "commands_refused": 0,
        "lines_held": 0,
        "passed_over": [],
    }
    # The report maps every email's key to its row's id, and the key of
    # each email that was replied to or set aside to the id of that row.
    assert sorted(report["emails"]) == [line["key"] for line in of_type(lines, "email")]
    assert sorted(report["replies"]) == REPLIED
    assert sorted(report["set_aside"]) == [SET_ASIDE_EMAIL]

    # The rows stored are the lines of the file, and no row more.
    rows = stored(company)
    held = as_stored(folder, lines, report)
    assert rows["owner_email"] == held["owner_email"]
    assert rows["owner_reply"] == held["owner_reply"]
    assert finished(rows) == held["finished"]
    assert row_counts() == SMALL_ROWS
    # An email was taken in by the system and by no person.
    assert set(
        OwnerEmail.objects.values_list("received_by_type", "received_by_id")
    ) == {("system", None)}
    # Each type's rows were recorded in file order.
    recorded = [UUID(report["emails"][line["key"]]) for line in of_type(lines, "email")]
    assert recorded == sorted(recorded)
    recorded = [UUID(report["replies"][key]) for key in REPLIED]
    assert recorded == sorted(recorded)
    # The first reply, written out: the letter of its one part, its
    # digest, its association and no home, by the manager, on the
    # database's own day.
    reply = OwnerReply.objects.get(pk=report["replies"]["owner-mail-001"])
    assert reply.letter == FIRST_LETTER
    assert reply.letter_sha256 == sha256(FIRST_LETTER)
    assert reply.parts == [
        {
            "point": None,
            "answer": FIRST_ANSWER,
            "sources": [
                {
                    "kind": "section",
                    "document_id": document_ids(folder)["assoc-001:declaration"],
                    "section": "5.3",
                }
            ],
        }
    ]
    assert str(reply.association_id) == ids["associations"][REPLIED_ASSOCIATION]
    assert reply.unit_id is None
    assert str(reply.staff_user_id) == manager
    assert str(reply.email_id) == report["emails"]["owner-mail-001"]
    assert reply.as_of == database_date()
    # What finished it names the reply, by the same person.
    handling = OwnerEmailHandling.objects.get(email_id=reply.email_id)
    assert (handling.kind, handling.reply_id, handling.reason, handling.note) == (
        "replied",
        reply.id,
        None,
        None,
    )
    assert str(handling.staff_user_id) == manager
    # The one email set aside, with the file's reason and no note.
    aside = OwnerEmailHandling.objects.get(pk=report["set_aside"][SET_ASIDE_EMAIL])
    assert (aside.kind, aside.reply_id, aside.reason, aside.note) == (
        "set_aside",
        None,
        "no_reply_needed",
        None,
    )
    assert str(aside.email_id) == report["emails"][SET_ASIDE_EMAIL]
    assert str(aside.staff_user_id) == manager
    # By the status's own rule: four replied, one set aside, eleven new.
    assert {
        status: OwnerEmail.objects.filter(owner_emails_with_status(status)).count()
        for status in ("replied", "set_aside", "new")
    } == {"replied": 4, "set_aside": 1, "new": 11}

    verified = verify(folder)
    assert verified.exit_code == 0, verified.output
    assert (
        f"{folder}: 16 emails, 4 replies and 1 set aside are in the database as "
        "written, and 0 lines were passed over"
    ) in verified.output

    # One audit entry for each line, under the key the loader's own keys
    # are built like, with the command of the line's type: an email's as
    # the system, a reply's and the setting aside's as the manager.
    actors = {
        RECEIVE: ("system", None),
        FINALIZE: ("staff", UUID(manager)),
        SET_ASIDE: ("staff", UUID(manager)),
    }
    for kind, command in COMMANDS.items():
        of_kind = of_type(lines, kind)
        made = entries(command)
        assert len(made) == len(of_kind), command
        assert {
            (entry.actor_type, entry.actor_id, entry.outcome) for entry in made
        } == {(*actors[command], "executed")}, command
        # In file order, each under its own key.
        assert [entry.idempotency_key for entry in made] == [
            f"world:1:small:{command}:{line.get('key', line.get('email'))}"
            for line in of_kind
        ], command
    # The emails were taken in before any reply: every entry of an email
    # is older than every entry of a reply and of the setting aside.
    last_email = max(entry.id for entry in entries(RECEIVE))
    assert all(
        entry.id > last_email for entry in (*entries(FINALIZE), *entries(SET_ASIDE))
    )
    # A first load is not a replay.
    not_a_replay = verify(folder, "--expect-replay")
    assert not_a_replay.exit_code == 1
    assert (
        "the last load_owner_emails executed 21 commands: it was to execute none"
    ) in not_a_replay.output
    assert "1 problems" in not_a_replay.output

    # What the earlier loads made is as it was, and only the owners'
    # emails and their commands are new.
    after_first = counts(company)
    assert after_first == {
        **before,
        **SMALL_ROWS,
        "command_result": before["command_result"] + 21,
        "audit_entry": before["audit_entry"] + 21,
    }
    for name, content in earlier_files.items():
        assert (folder / name).read_bytes() == content, name
    every_row = table_rows()

    # A second load executes nothing and writes nothing to the database:
    # an email's call is a replay, and for a reply and the setting aside
    # nothing is sent, since each is found to have finished its email.
    second = load(folder)
    assert second.exit_code == 0, second.output
    assert (
        f"{folder}: 21 lines: issued 16 commands, executed 0, replayed 16, "
        "refused 0; held 5 lines and passed over 0, in "
    ) in second.output
    assert counts(company) == after_first
    assert table_rows() == every_row
    assert report_of(folder) == {
        "lines": 21,
        "commands_issued": 16,
        "commands_executed": 0,
        "commands_replayed": 16,
        "commands_refused": 0,
        "lines_held": 5,
        "passed_over": [],
        "emails": report["emails"],
        "replies": report["replies"],
        "set_aside": report["set_aside"],
    }
    replayed = verify(folder, "--expect-replay")
    assert replayed.exit_code == 0, replayed.output
    assert verify(folder).exit_code == 0
    # A third is the same.
    assert load(folder).exit_code == 0
    assert counts(company) == after_first
    assert verify(folder, "--expect-replay").exit_code == 0
    # Building again removes the report, which a new file makes stale, and
    # does not change the file.
    content = (folder / OWNER_EMAILS_FILE).read_bytes()
    assert build(folder).exit_code == 0
    assert not (folder / REPORT_FILE).exists()
    assert (folder / OWNER_EMAILS_FILE).read_bytes() == content


@pytest.mark.django_db
def test_the_load_sends_no_home_and_no_figure(folder: Path) -> None:
    """protects=a reply of the world cites sections alone: nothing the
    load sends names a home or a figure of an account, so the file is one
    for every copy, whatever a copy has replayed;
    fails_when=a stored payload of a reply names a home, holds a source
    that is not a section, or holds a name more than the five of the
    command; an email's payload holds a name more than the five of the
    line, or an association; the setting aside's holds a note; or a reply
    of the load has a home;
    no_claim=seed 1, small scale; the payloads are read from the audit
    entries, which hold what each call was sent.
    """
    ids = read_id_map(folder)
    set_company(ids["company"])
    lines = written(folder)
    assert load(folder).exit_code == 0
    report = report_of(folder)

    sent = entries(RECEIVE)
    assert len(sent) == 16
    for entry, line in zip(sent, of_type(lines, "email"), strict=True):
        assert entry.payload == {
            "source_key": line["key"],
            "received_date": line["received_date"],
            "from_address": line["from_address"],
            "subject": line["subject"],
            "body": line["body"],
        }
        # An email names no association.
        assert entry.association_id is None
    sent = entries(FINALIZE)
    assert len(sent) == 4
    for entry, line in zip(sent, of_type(lines, "reply"), strict=True):
        assert set(entry.payload) == {
            "email_id",
            "association_id",
            "unit_id",
            "parts",
            "letter_sha256",
        }
        assert entry.payload["unit_id"] is None
        assert entry.payload["email_id"] == report["emails"][line["email"]]
        assert (
            entry.payload["association_id"]
            == ids["associations"][line["association"]]
            == str(entry.association_id)
        )
        for part in entry.payload["parts"]:
            assert set(part) == {"point", "answer", "sources"}
            assert part["point"] is None
            assert part["sources"]
            for source in part["sources"]:
                assert set(source) == {"kind", "document_id", "section"}
                assert source["kind"] == "section"
        assert "figure" not in dump_line(entry.payload)
    (aside,) = entries(SET_ASIDE)
    assert aside.payload == {
        "email_id": report["emails"][SET_ASIDE_EMAIL],
        "reason": "no_reply_needed",
        "note": None,
    }
    assert not OwnerReply.objects.filter(unit__isnull=False).exists()


# --- What stops a load -------------------------------------------------------------------


@pytest.mark.django_db
def test_load_owner_emails_needs_its_files_and_the_worlds_own_file(
    folder: Path,
) -> None:
    """protects=nothing is sent from a folder that lacks a file, from a
    file that is not what the world's files give, or for a world that was
    not loaded whole or whose documents are not recorded: an email taken
    in can never be taken back;
    fails_when=`load_owner_emails` sends a command, or writes a report,
    with one of its six files missing, with a file whose one line was
    changed, taken out or added, with a staff member, an association or a
    document that has no id, or with a document's id that the database
    does not hold or holds for another association; or it does not say
    which;
    no_claim=seed 1, small scale; one fault at a time, each put right
    before the next.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    before = counts(company)
    kept = {name: (folder / name).read_bytes() for name in LOAD_FILES}

    def refused(*naming: str) -> None:
        ran = load(folder)
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output
        assert ran.output.count("\n") == 0, ran.output
        assert not (folder / REPORT_FILE).exists()
        # Nothing was sent: no row, no stored command and no audit entry.
        assert counts(company) == before

    def put_back() -> None:
        for name, content in kept.items():
            (folder / name).write_bytes(content)

    # A file taken away is named, and of two the first.
    for name in LOAD_FILES:
        (folder / name).unlink()
        refused(f"{folder / name} is missing")
        put_back()
    for first, second in ((0, 5), (3, 4), (1, 2), (4, 5)):
        (folder / LOAD_FILES[first]).unlink()
        (folder / LOAD_FILES[second]).unlink()
        refused(f"{folder / LOAD_FILES[first]} is missing")
        put_back()

    # A file that is not what the world's files give: one value of an
    # email changed, a reply's answer changed, the reason of the setting
    # aside changed, a line taken out, and a line added.
    not_the_worlds = f"{folder / OWNER_EMAILS_FILE} {NOT_THE_WORLDS} {folder} give"

    def changed(at: int, name: str, value: object) -> list[Json]:
        return [
            {**line, name: value} if number == at else line
            for number, line in enumerate(lines)
        ]

    for name in ("subject", "body", "from_address", "received_date"):
        value = "2025-03-15" if name == "received_date" else lines[2][name] + " x"
        write_lines(folder, changed(2, name, value))
        refused(not_the_worlds)
    answered = [{**lines[16]["parts"][0], "answer": "Another answer."}]
    write_lines(folder, changed(16, "parts", answered))
    refused(not_the_worlds)
    write_lines(folder, changed(20, "reason", "not_for_us"))
    refused(not_the_worlds)
    write_lines(folder, lines[:5] + lines[6:])
    refused(not_the_worlds)
    write_lines(folder, [*lines, {**lines[15], "key": "owner-mail-017"}])
    refused(not_the_worlds)
    put_back()

    id_map = read_json(folder / ID_MAP_FILE)

    def with_id_map(change: Json) -> None:
        """The file as `load_world` wrote it, but for one of its tables."""
        (folder / ID_MAP_FILE).write_text(
            dump_line({**id_map, **change}), encoding="ascii"
        )

    # A world that was not loaded whole: the staff member of the replies,
    # and the association, with no id.
    with_id_map(
        {"staff": {key: row for key, row in id_map["staff"].items() if key != MANAGER}}
    )
    refused(f"{folder / ID_MAP_FILE} has no id for {MANAGER}; run load_world")
    with_id_map(
        {
            "associations": {
                key: row
                for key, row in id_map["associations"].items()
                if key != REPLIED_ASSOCIATION
            }
        }
    )
    refused(
        f"{folder / ID_MAP_FILE} has no id for {REPLIED_ASSOCIATION}; run load_world"
    )
    # A staff member's id that is no staff member's.
    with_id_map({"staff": {**id_map["staff"], MANAGER: DEAD}})
    refused(f"{folder / ID_MAP_FILE} gives {MANAGER} an id that is no staff member's")
    put_back()

    recorded = document_ids(folder)
    report = read_json(folder / DOCUMENTS_REPORT_FILE)

    def with_documents(held: Json) -> None:
        """The report as `load_documents` wrote it, but for the ids."""
        (folder / DOCUMENTS_REPORT_FILE).write_text(
            dump_line({**report, "documents": held}), encoding="ascii"
        )

    # An association's documents that are not recorded: a document the
    # report of `load_documents` gives no id.
    with_documents(
        {key: row for key, row in recorded.items() if key != "assoc-001:bylaws"}
    )
    refused(
        f"{folder / DOCUMENTS_REPORT_FILE} has no id for assoc-001:bylaws; "
        "run load_documents"
    )
    # An id the database holds no document for.
    not_recorded = (
        "the reply to owner-mail-001: the database holds no section 5.3 of "
        "assoc-001:declaration for assoc-001, under the id "
        f"{folder / DOCUMENTS_REPORT_FILE} gives it: the association's documents "
        "are not recorded; run load_documents"
    )
    with_documents({**recorded, "assoc-001:declaration": DEAD})
    refused(not_recorded)
    # The id of another association's declaration, which holds a section
    # of the same number.
    with_documents(
        {**recorded, "assoc-001:declaration": recorded["assoc-002:declaration"]}
    )
    refused(not_recorded)
    # The id of a document of the association that holds no such section.
    with_documents({**recorded, "assoc-001:declaration": recorded["assoc-001:rules"]})
    refused(not_recorded)
    put_back()

    # With its own files back, it loads.
    loaded = load(folder)
    assert loaded.exit_code == 0, loaded.output
    assert "executed 21" in loaded.output
    assert verify(folder).exit_code == 0


@pytest.mark.django_db
def test_load_owner_emails_stops_at_a_call_that_is_refused_otherwise(
    tmp_path: Path, small_world: Written, staff_password: str, db: None
) -> None:
    """protects=a load that is refused for anything but an email a visitor
    has finished or taken in stops where it is and says so: the emails
    before the refusal stay, and no report says that the load ended well;
    fails_when=`load_owner_emails` passes over a reply that was refused
    as not allowed, goes on after it, writes a report, loses the emails
    before it, or does not leave the refusal in the audit log;
    no_claim=the one refusal tried is a reply by a staff member who may
    not reply: a small world whose first association is assigned the
    read-only member before it is loaded. The world of seed 1 assigns
    every association a manager.
    """
    for name in (WORLD_FILE, EVENTS_FILE):
        shutil.copy(small_world.folder / name, tmp_path / name)
    world = read_world(tmp_path)
    world["staff"] = [*world["staff"], READ_ONLY]
    world["staff_assignments"] = [
        {**entry, "staff": READ_ONLY["key"]}
        if entry["association"] == REPLIED_ASSOCIATION
        else entry
        for entry in world["staff_assignments"]
    ]
    write_world_file(tmp_path, world)
    assert load_world(tmp_path).exit_code == 0
    for command in ("build_documents", "load_documents", "build_owner_emails"):
        ran = run(command, tmp_path)
        assert ran.exit_code == 0, ran.output
    folder = tmp_path
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    assert {line["staff"] for line in of_type(lines, "reply")} == {READ_ONLY["key"]}
    before = counts(company)

    ran = load(folder)
    assert ran.exit_code == 1, ran.output
    assert (
        f"the reply to owner-mail-001: {FINALIZE} ended denied_permission "
        "(forbidden), at line 17 of 21; 16 commands were executed, 0 replayed "
        "and 0 refused before it"
    ) in ran.output
    assert not (folder / REPORT_FILE).exists()
    # The sixteen emails are taken in, none is finished, and the refusal
    # is in the audit log.
    assert row_counts() == {**NO_ROWS, "owner_email": 16}
    assert counts(company) == {
        **before,
        "owner_email": 16,
        "command_result": before["command_result"] + 16,
        "audit_entry": before["audit_entry"] + 17,
    }
    (refusal,) = entries(FINALIZE)
    assert (refusal.actor_type, refusal.outcome, refusal.error_code) == (
        "staff",
        "denied_permission",
        "forbidden",
    )
    assert str(refusal.actor_id) == ids["staff"][READ_ONLY["key"]]
    # Nothing is verified without a report.
    checked = verify(folder)
    assert checked.exit_code == 1
    assert f"{folder / REPORT_FILE} is missing" in checked.output
    # Running it again replays the emails and stops at the same place.
    again = load(folder)
    assert again.exit_code == 1
    assert "0 commands were executed, 16 replayed and 0 refused before it" in (
        again.output
    )
    assert row_counts() == {**NO_ROWS, "owner_email": 16}


@pytest.mark.django_db
def test_a_reply_refused_for_another_reason_stops_the_load(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=only four endings of a call are no failure of a load,
    `duplicate`, `already_finished`, `key_reuse_mismatch` and, of a reply
    whose section an amendment replaced after the load looked,
    `replaced_source`: a reply the command refuses for any other reason is
    not passed over in silence;
    fails_when=a load whose reply is refused as `another_letter` exits 0,
    names the line as passed over, writes a report or goes on to the
    next line;
    no_claim=seed 1, small scale. The refusal is brought about by a
    stand-in that writes another letter than `reply_letter` does, in the
    place of the loader's own letter: the loader reads the sections it
    cites from the database, so no copy gives it another letter than the
    command's.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    before = counts(company)
    letter = owner_mail_load.world_letter
    with monkeypatch.context() as another:
        another.setattr(
            owner_mail_load,
            "world_letter",
            lambda parts, cited: letter(parts, cited) + "\nOne line more.",
        )
        ran = load(folder)
    assert ran.exit_code == 1, ran.output
    assert (
        f"the reply to owner-mail-001: {FINALIZE} ended rejected_invalid "
        "(another_letter), at line 17 of 21; 16 commands were executed, 0 "
        "replayed and 0 refused before it"
    ) in ran.output
    assert "passed over" not in ran.output
    assert not (folder / REPORT_FILE).exists()
    # The emails are in, no reply was made, and the one refusal is in the
    # audit log: the load did not go on to the next reply.
    assert row_counts() == {**NO_ROWS, "owner_email": 16}
    assert counts(company)["audit_entry"] == before["audit_entry"] + 17
    assert [(entry.outcome, entry.error_code) for entry in entries(FINALIZE)] == [
        ("rejected_invalid", "another_letter")
    ]
    # With the loader's own letter the load goes on from there.
    again = load(folder)
    assert again.exit_code == 0, again.output
    assert "issued 21 commands, executed 5, replayed 16, refused 0" in again.output
    assert verify(folder).exit_code == 0


@pytest.mark.django_db
def test_a_folder_copied_from_a_loaded_one_loads_as_a_replay(
    folder: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=a release's new disk: a folder that holds the world's
    files and no report finds the company's emails loaded, executes
    nothing and writes the report the first load wrote;
    fails_when=a load from a copy of the folder without its report
    executes a command, sends a call for a reply or the setting aside,
    or writes a report that names another id than the first load's;
    no_claim=seed 1, small scale; the copy holds id-map.json and
    documents-report.json, which a release's earlier steps write again.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    assert load(folder).exit_code == 0
    report = report_of(folder)
    after_first = counts(company)
    copy = copy_dir(folder, tmp_path_factory.mktemp("copies") / "new-disk")
    (copy / REPORT_FILE).unlink()
    with rolled_back(UUID(company)):
        ran = load(copy)
        assert ran.exit_code == 0, ran.output
        assert "executed 0, replayed 16, refused 0; held 5 lines" in ran.output
        assert counts(company) == after_first
        assert report_of(copy) == {
            **report,
            "commands_issued": 16,
            "commands_executed": 0,
            "commands_replayed": 16,
            "lines_held": 5,
        }
        assert verify(copy, "--expect-replay").exit_code == 0
