"""`verify_owner_emails` (criterion 16 of
docs/specs/m4-2-1-owner-emails.md): the check of the world's owners'
emails in the database against the file they were loaded from, on a
freshly loaded small world.

The three tables refuse a change, so a row that differs from its line is
shown by a copy of the folder whose file, documents or report was changed
by hand: the check holds the database to the file as it stands, and it is
the load that holds the file to the world's files. A row more is shown by
what a person does on the copy, inside a savepoint that is rolled back.
Every test here is rolled back.
"""

from pathlib import Path
from uuid import UUID

import pytest

from agents.tests.close_world import rolled_back
from conftest import run_command
from world import owner_mail_load
from world.documents import DOCUMENTS_FILE
from world.generator import EVENTS_FILE, dump_line
from world.owner_mail import OWNER_EMAILS_FILE, REPORT_FILE
from world.tests.conftest import Written
from world.tests.loading import read_id_map
from world.tests.owner_mailing import (
    ADMIN,
    DEAD,
    LEFT,
    MANAGER,
    RECEIVE,
    REPLIED,
    SET_ASIDE_EMAIL,
    VERIFY_FILES,
    Json,
    a_reply,
    load,
    person,
    place,
    prepared,
    read_lines,
    reply_to,
    report_of,
    set_aside,
    take_in,
    taken_in_as_the_load_takes_it,
    verify,
    visitors_part,
    write_lines,
    write_report,
    written,
)
from world.tests.replaying import copy_dir

NO_LINE_NAMES = f"of the company that no line of {OWNER_EMAILS_FILE} names"


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder with seed 1's small world, loaded, its documents recorded
    and the file of its owners' emails built."""
    return prepared(tmp_path, small_world)


@pytest.mark.django_db
def test_verify_owner_emails_sees_each_difference(
    folder: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=`verify_owner_emails` passes only when the database, the
    file and the report agree, so that a demo that lost an email, holds
    another reply or another letter than the world wrote is not released;
    fails_when=it exits 0, or does not name what differs, with a file or
    the report gone; with a copy of the file in which an email's subject,
    body, sender's line or day, a reply's answer, its source's section,
    its staff member or its association, or the setting aside's reason or
    staff member was changed, a line was taken out or a line was added;
    with documents that give another letter for the same parts; with an
    id in the report that the database does not hold, two ids swapped, a
    key more, a line called passed over whose row is in the database, a
    passed-over line that is no line of the file, counts that do not add
    up, or a last load that executed a command under `--expect-replay`;
    or it prints a character of an email's body;
    no_claim=seed 1, small scale; one change at a time. A row of the
    three tables cannot be changed, so no test changes one.
    """
    assert load(folder).exit_code == 0
    assert verify(folder).exit_code == 0
    lines = written(folder)
    report = report_of(folder)
    copies = tmp_path_factory.mktemp("copies")

    def a_copy(label: str) -> Path:
        # The events are not read, and are large: they stay behind.
        copy = copy_dir(folder, copies / label)
        (copy / EVENTS_FILE).unlink()
        return copy

    def failing(copy: Path, *naming: str) -> str:
        ran = verify(copy)
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output
        assert ran.output.count("\n") == 0, ran.output
        # The folder it was copied from still verifies.
        assert verify(folder).exit_code == 0
        return ran.output

    def with_line(label: str, at: int, change: Json) -> Path:
        """A copy whose file holds one line with other values."""
        copy = a_copy(label)
        write_lines(
            copy,
            [
                {**line, **change} if number == at else line
                for number, line in enumerate(lines, start=1)
            ],
        )
        return copy

    # A file taken away is named, and of two the first.
    for name in VERIFY_FILES:
        copy = a_copy(f"missing-{name}")
        (copy / name).unlink()
        failing(copy, f"{copy / name} is missing")
    for first, second in ((0, 4), (1, 2), (2, 3), (3, 4)):
        copy = a_copy(f"missing-{first}-{second}")
        (copy / VERIFY_FILES[first]).unlink()
        (copy / VERIFY_FILES[second]).unlink()
        said = failing(copy, f"{copy / VERIFY_FILES[first]} is missing")
        assert VERIFY_FILES[second] not in said

    # An email's line changed in a copy of the file: its subject, its
    # body, its sender's line and its day, one at a time. The check names
    # the email and what differs, and prints nothing of the text.
    email = lines[2]
    assert email["key"] == "owner-mail-003"
    for name, value in (
        ("subject", "Another subject"),
        ("body", "Another body, written by nobody.\n\nA resident"),
        ("from_address", "Another Sender <another-sender@example.com>"),
        ("received_date", "2025-03-04"),
    ):
        assert email[name] != value
        said = failing(
            with_line(f"email-{name}", 3, {name: value}),
            f"owner-mail-003: the database holds another {name} than the line",
            "1 problems",
        )
        assert value not in said and email["body"] not in said
        assert email["subject"] not in said and email["from_address"] not in said
    # Two of them at once are named together.
    failing(
        with_line(
            "email-two", 3, {"subject": "Another", "received_date": "2025-03-04"}
        ),
        "owner-mail-003: the database holds another received_date, subject than",
        "1 problems",
    )

    # A reply's line changed: its answer, the section it cites, its staff
    # member and its association.
    at = place(lines, "reply", "owner-mail-001")
    assert at == 17
    reply = lines[at - 1]
    (part,) = reply["parts"]
    assert part["sources"] == [{"document": "assoc-001:declaration", "section": "5.3"}]
    another_parts_and_letter = (
        "the reply to owner-mail-001: the database holds another parts, letter "
        "than the line"
    )
    failing(
        with_line("answer", at, {"parts": [{**part, "answer": "Another answer."}]}),
        another_parts_and_letter,
        "1 problems",
    )
    another_section = [{"document": "assoc-001:declaration", "section": "5.4"}]
    failing(
        with_line("section", at, {"parts": [{**part, "sources": another_section}]}),
        another_parts_and_letter,
        "1 problems",
    )
    # A point, which a letter does not hold: the parts alone differ.
    failing(
        with_line("point", at, {"parts": [{**part, "point": "Windows"}]}),
        "the reply to owner-mail-001: the database holds another parts than the",
        "1 problems",
    )
    # A section the documents do not hold.
    no_section = [{"document": "assoc-001:declaration", "section": "99.9"}]
    failing(
        with_line("no-section", at, {"parts": [{**part, "sources": no_section}]}),
        f"the reply to owner-mail-001: {DOCUMENTS_FILE} does not hold a section "
        "the line cites",
        "1 problems",
    )
    failing(
        with_line("reply-staff", at, {"staff": ADMIN}),
        "the reply to owner-mail-001: the database holds another staff member "
        "than the line",
        "1 problems",
    )
    failing(
        with_line("reply-association", at, {"association": "assoc-002"}),
        "the reply to owner-mail-001: the database holds another association "
        "than the line",
        "1 problems",
    )
    # The setting aside's line changed: its reason and its staff member.
    at = place(lines, "set_aside", SET_ASIDE_EMAIL)
    assert at == 21
    failing(
        with_line("aside-reason", at, {"reason": "not_for_us"}),
        f"the setting aside of {SET_ASIDE_EMAIL}: the database holds another "
        "reason than the line",
        "1 problems",
    )
    failing(
        with_line("aside-staff", at, {"staff": ADMIN}),
        f"the setting aside of {SET_ASIDE_EMAIL}: the database holds another "
        "staff member than the line",
        "1 problems",
    )
    # A staff member the world does not have.
    failing(
        with_line("aside-nobody", at, {"staff": "staff-nobody"}),
        "has no id for staff-nobody; run load_world",
    )

    # A line taken out: the database holds a row that no line names. An
    # email the file does not answer, a reply, and the setting aside.
    def without(label: str, at: int) -> Path:
        copy = a_copy(label)
        write_lines(copy, lines[: at - 1] + lines[at:])
        return copy

    failing(
        without("no-email", place(lines, "email", LEFT)),
        f"{report['emails'][LEFT]}: an email {NO_LINE_NAMES}",
        f"{REPORT_FILE} names 16 rows under emails and {OWNER_EMAILS_FILE} holds "
        "15 such lines that were not passed over, or their keys differ",
        f"{REPORT_FILE} does not add up",
        "3 problems",
    )
    failing(
        without("no-reply", place(lines, "reply", "owner-mail-002")),
        f"{report['replies']['owner-mail-002']}: a reply {NO_LINE_NAMES}",
        f": a row that finished an email {NO_LINE_NAMES}",
        "4 problems",
    )
    failing(
        without("no-aside", place(lines, "set_aside", SET_ASIDE_EMAIL)),
        f"{report['set_aside'][SET_ASIDE_EMAIL]}: a row that finished an email "
        f"{NO_LINE_NAMES}",
        "3 problems",
    )
    # A line added: the database holds no row for it. An email, and a
    # reply to an email the made-up company left.
    copy = a_copy("an-email-more")
    write_lines(copy, [*lines, {**lines[15], "key": "owner-mail-017"}])
    failing(
        copy,
        "owner-mail-017: the database holds no row of the line with its id",
        "3 problems",
    )
    copy = a_copy("a-reply-more")
    write_lines(copy, [*lines, {**reply, "email": LEFT}])
    failing(
        copy,
        f"the reply to {LEFT}: the database holds no row of the line with its id",
        "3 problems",
    )
    # A line that lacks a value, and one of no type.
    copy = a_copy("no-subject")
    write_lines(
        copy,
        [{name: line[name] for name in line if name != "subject"} for line in lines],
    )
    failing(copy, f"{copy / OWNER_EMAILS_FILE}: a line lacks 'subject'")
    copy = with_line("no-type", 3, {"type": "note"})
    failing(
        copy,
        f"{copy / OWNER_EMAILS_FILE}: line 3 is of none of the types email, "
        "reply, set_aside",
    )

    # A letter that differs, with the same parts: the documents of a copy
    # give the cited section another heading, and the document another
    # title. The stored letter is held to the one the world's files give.
    def with_documents(label: str, key: str, change: Json, number: str = "") -> Path:
        copy = a_copy(label)
        held = read_lines(copy / DOCUMENTS_FILE)
        for document in held:
            if document["key"] != key:
                continue
            if not number:
                document.update(change)
            for section in document["sections"]:
                if section["number"] == number:
                    section.update(change)
        (copy / DOCUMENTS_FILE).write_text(
            "".join(dump_line(document) for document in held), encoding="ascii"
        )
        return copy

    another_letter = "the database holds another letter than the line"
    failing(
        with_documents(
            "another-heading", "assoc-001:declaration", {"heading": "Doors"}, "5.3"
        ),
        f"the reply to owner-mail-001: {another_letter}",
        "1 problems",
    )
    failing(
        with_documents("another-title", "assoc-001:bylaws", {"title": "The Bylaws"}),
        f"the reply to owner-mail-002: {another_letter}",
        "1 problems",
    )
    # The declaration is cited by three of the four replies.
    said = failing(
        with_documents(
            "another-title-of-three", "assoc-001:declaration", {"title": "The Deed"}
        ),
        "3 problems",
    )
    for key in ("owner-mail-001", "owner-mail-003", "owner-mail-004"):
        assert f"the reply to {key}: {another_letter}" in said

    def with_report(label: str, changed: Json) -> Path:
        copy = a_copy(label)
        write_report(copy, changed)
        return copy

    # A row that is missing: the report names an id the database does not
    # hold, for a line of each type.
    for name, key, what in (
        ("emails", LEFT, LEFT),
        ("replies", "owner-mail-003", "the reply to owner-mail-003"),
        ("set_aside", SET_ASIDE_EMAIL, f"the setting aside of {SET_ASIDE_EMAIL}"),
    ):
        said = failing(
            with_report(
                f"no-such-{name}", {**report, name: {**report[name], key: DEAD}}
            ),
            f"{what}: the database holds no row of the line with its id",
        )
        # The row the report no longer names is then a row no line names.
        assert f"{report[name][key]}: " in said and NO_LINE_NAMES in said
    # Two ids swapped, of two emails that were replied to: each email
    # holds another row than its line, and each reply another email.
    swapped = dict(report["emails"])
    swapped["owner-mail-001"], swapped["owner-mail-002"] = (
        swapped["owner-mail-002"],
        swapped["owner-mail-001"],
    )
    failing(
        with_report("swapped", {**report, "emails": swapped}),
        "owner-mail-001: the database holds another source_key, received_date, "
        "from_address, subject, body than the line",
        "owner-mail-002: the database holds another source_key, ",
        "the reply to owner-mail-001: the database holds another email than the",
        "the reply to owner-mail-002: the database holds another email than the",
        "4 problems",
    )
    # A key the file does not have.
    failing(
        with_report(
            "another-key",
            {**report, "emails": {**report["emails"], "owner-mail-017": DEAD}},
        ),
        f"{REPORT_FILE} names 17 rows under emails and {OWNER_EMAILS_FILE} holds "
        "16 such lines that were not passed over, or their keys differ",
        "1 problems",
    )
    # A line the report calls passed over, whose row is in the database:
    # a passed-over line's email holds no row of the world's for it.
    passed = {
        "line": 17,
        "type": "reply",
        "email": "owner-mail-001",
        "reason": "replaced_source",
    }
    called_passed = {
        **report,
        "commands_issued": 20,
        "commands_executed": 20,
        "passed_over": [passed],
        "replies": {key: report["replies"][key] for key in REPLIED[1:]},
    }
    failing(
        with_report("called-passed-over", called_passed),
        f"{report['replies']['owner-mail-001']}: a reply {NO_LINE_NAMES}",
        f": a row that finished an email {NO_LINE_NAMES}",
        "2 problems",
    )
    # A passed-over line that is no line of the file: a place past its
    # end, a place whose line is of another type or another email, and a
    # place named twice.
    for label, entries in (
        ("past-the-end", [{**passed, "line": 22}]),
        ("another-type", [{**passed, "type": "set_aside"}]),
        ("another-email", [{**passed, "email": "owner-mail-002"}]),
        ("twice", [passed, passed]),
        ("no-reason", [{name: passed[name] for name in ("line", "type", "email")}]),
    ):
        failing(
            with_report(f"passed-{label}", {**called_passed, "passed_over": entries}),
            f"{REPORT_FILE} names a line as passed over that is no line of "
            f"{OWNER_EMAILS_FILE}, or names one twice",
        )
    # Counts that do not add up.
    for count, told in (
        ("lines", 20),
        ("commands_issued", 20),
        ("commands_replayed", 1),
        ("commands_refused", 1),
        ("lines_held", 1),
        ("commands_executed", None),
    ):
        failing(
            with_report(f"counts-{count}", {**report, count: told}),
            f"{REPORT_FILE} does not add up",
            "1 problems",
        )
    # A report that says the last load executed a command.
    copy = a_copy("not-a-replay")
    assert load(copy).exit_code == 0
    assert verify(copy, "--expect-replay").exit_code == 0
    again = report_of(copy)
    assert (again["commands_executed"], again["commands_replayed"]) == (0, 16)
    write_report(copy, {**again, "commands_executed": 1, "commands_replayed": 15})
    assert verify(copy).exit_code == 0
    ran = verify(copy, "--expect-replay")
    assert ran.exit_code == 1
    assert (
        "the last load_owner_emails executed 1 commands: it was to execute none"
    ) in ran.output
    assert "1 problems" in ran.output


@pytest.mark.django_db
def test_verify_owner_emails_fails_for_a_row_a_person_made(folder: Path) -> None:
    """protects=`verify_owner_emails` is a check for a copy no person has
    used: the gate and the production check read from its pass that the
    company holds the world's emails and nothing else;
    fails_when=it exits 0, or does not name the row, once a person has
    taken an email in, replied to an email the file does not answer, or
    set one aside;
    no_claim=seed 1, small scale; each row is made by the world's admin
    or its manager through the command, inside a savepoint that is rolled
    back, and the folder verifies again after each.
    """
    ids = read_id_map(folder)
    company = UUID(ids["company"])
    assert load(folder).exit_code == 0
    assert verify(folder).exit_code == 0
    report = report_of(folder)
    left = report["emails"][LEFT]

    def failing(*naming: str) -> str:
        ran = verify(folder)
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output
        return ran.output

    # An email a person took in.
    with rolled_back(company):
        taken = take_in(ids, "a-visitors-own-key")
        assert taken.outcome == "executed" and taken.result is not None
        said = failing(
            f"{taken.result['email_id']}: an email {NO_LINE_NAMES}", "1 problems"
        )
        # Nothing of the email's text is printed.
        assert "pool" not in said and "visitor" not in said
    assert verify(folder).exit_code == 0
    # A reply of a person to one of the emails the file does not answer:
    # the reply, and the row that says it finished its email. By the
    # admin, and by the manager, who made the world's own replies.
    for staff in (ADMIN, MANAGER):
        with rolled_back(company):
            result = a_reply(
                folder, ids, left, [visitors_part("assoc-001:bylaws", "2.1")], staff
            )
            failing(
                f"{result['reply_id']}: a reply {NO_LINE_NAMES}",
                f": a row that finished an email {NO_LINE_NAMES}",
                "2 problems",
            )
        assert verify(folder).exit_code == 0
    # A setting aside by a person of one of those emails.
    for staff in (ADMIN, MANAGER):
        with rolled_back(company):
            result = set_aside(ids, left, staff)
            failing(
                f"{result['handling_id']}: a row that finished an email "
                f"{NO_LINE_NAMES}",
                "1 problems",
            )
        assert verify(folder).exit_code == 0


@pytest.mark.django_db
def test_verify_owner_emails_holds_what_only_a_persons_row_differs_in(
    folder: Path,
) -> None:
    """protects=an email of the world is one the system took in, and a
    reply of the world names no home: a person's email with the same key
    and the same text, and a person's reply with the same parts for the
    sender's home, are not taken for the world's;
    fails_when=`verify_owner_emails` exits 0, or does not name who took
    the email in, or the home, as what differs, for a report that names a
    person's row as the row of a line;
    no_claim=seed 1, small scale. The load itself passes such a row over
    and its report does not name it: the report is changed by hand here,
    to one that adds up, so that the check alone is asked.
    """
    ids = read_id_map(folder)
    company = UUID(ids["company"])
    lines = written(folder)

    def failing(*naming: str) -> None:
        ran = verify(folder)
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output

    # The world's admin takes the first email in, value for value, before
    # the load.
    line = lines[0]
    assert line["key"] == "owner-mail-001"
    with rolled_back(company):
        taken = run_command(
            RECEIVE,
            {
                name: line[name]
                for name in ("received_date", "from_address", "subject", "body")
            }
            | {"source_key": line["key"]},
            person(ids, ADMIN),
        )
        assert taken.outcome == "executed" and taken.result is not None
        email_id = taken.result["email_id"]
        assert load(folder).exit_code == 0
        report = report_of(folder)
        email_over, reply_over = report["passed_over"]
        assert (email_over["line"], email_over["reason"]) == (1, "duplicate")
        assert (reply_over["line"], reply_over["type"]) == (17, "reply")
        assert "owner-mail-001" not in report["emails"]
        # As the load wrote it, the report is true of the copy: what
        # fails the check is the person's email, which no line names.
        failing(f"{email_id}: an email {NO_LINE_NAMES}", "1 problems")
        # A report that calls the person's email the line's row.
        write_report(
            folder,
            {
                **report,
                "commands_issued": 20,
                "commands_executed": 20,
                "commands_refused": 0,
                "passed_over": [reply_over],
                "emails": {**report["emails"], "owner-mail-001": email_id},
            },
        )
        failing(
            "owner-mail-001: the database holds another received_by_type, "
            "received_by_id than the line",
            "1 problems",
        )

    # The world's manager replies to the second email with the parts of
    # the world's own reply, for the sender's home, before the load
    # reaches that reply.
    line = lines[1]
    assert line["key"] == "owner-mail-002"
    (home,) = line["homes"]
    with rolled_back(company):
        made = a_reply(
            folder,
            ids,
            taken_in_as_the_load_takes_it(ids, line),
            reply_to(lines, "owner-mail-002")["parts"],
            MANAGER,
            home,
        )
        assert load(folder).exit_code == 0
        report = report_of(folder)
        (reply_over,) = report["passed_over"]
        assert (reply_over["line"], reply_over["reason"]) == (18, "finished_otherwise")
        assert "owner-mail-002" not in report["replies"]
        failing(
            f"{made['reply_id']}: a reply {NO_LINE_NAMES}",
            f": a row that finished an email {NO_LINE_NAMES}",
            "2 problems",
        )
        # A report that calls the person's reply the line's row, as if
        # the load had held the line.
        write_report(
            folder,
            {
                **report,
                "lines_held": 1,
                "passed_over": [],
                "replies": {**report["replies"], "owner-mail-002": made["reply_id"]},
            },
        )
        failing(
            "the reply to owner-mail-002: the database holds another home than "
            "the line",
            "1 problems",
        )


# The ids of made-up rows, for a check that is handed its rows.
AN_EMAIL = "01960000-0000-7000-8000-00000000e001"
A_REPLY = "01960000-0000-7000-8000-00000000e002"
AN_ASSOCIATION = "01960000-0000-7000-8000-00000000e003"
A_STAFF_MEMBER = "01960000-0000-7000-8000-00000000e004"
A_DOCUMENT = "01960000-0000-7000-8000-00000000e005"
A_HANDLING = "01960000-0000-7000-8000-00000000e006"


def test_the_row_that_says_a_reply_finished_its_email_is_held_too() -> None:
    """protects=the check holds every row of the three tables: a reply's
    line is two rows, the reply and the row that says it finished its
    email, by the same person;
    fails_when=the check takes a reply as written whose finishing row is
    missing, names another email or another reply, is of another kind,
    holds a reason or a note, or is another staff member's; or leaves the
    finishing row of a reply among the rows no line names;
    no_claim=the three tables refuse a change and the command writes a
    reply and its finishing row together, so no copy can be brought to
    hold a reply whose finishing row differs: the rows are written out
    here and handed to the check's own function, which the command's
    check calls for every line.
    """
    line = {
        "type": "reply",
        "email": "owner-mail-001",
        "association": "assoc-001",
        "staff": MANAGER,
        "parts": [
            {
                "point": None,
                "answer": "A made-up answer.",
                "sources": [{"document": "assoc-001:rules", "section": "1"}],
            }
        ],
    }
    named = owner_mail_load._Named(
        staff=A_STAFF_MEMBER, association=AN_ASSOCIATION, cited=((A_DOCUMENT, "1"),)
    )
    letter = "A made-up answer.\nSource: Made-Up Rules, section 1, Pets."
    reply = (
        AN_EMAIL,
        AN_ASSOCIATION,
        None,
        A_STAFF_MEMBER,
        [
            {
                "point": None,
                "answer": "A made-up answer.",
                "sources": [
                    {"kind": "section", "document_id": A_DOCUMENT, "section": "1"}
                ],
            }
        ],
        letter,
    )
    finishing = (AN_EMAIL, "replied", A_REPLY, None, None, A_STAFF_MEMBER)

    def checked(handling: tuple[object, ...] | None) -> str | None:
        """What the check says of the reply's line for a finishing row,
        which it must take out of the rows that are left."""
        stored = owner_mail_load._Stored(
            emails={},
            replies={A_REPLY: reply},
            handlings={} if handling is None else {A_HANDLING: handling},
            finishing={} if handling is None else {A_REPLY: A_HANDLING},
        )
        problem = owner_mail_load._differs(
            line, named, letter, AN_EMAIL, A_REPLY, stored
        )
        assert (stored.replies, stored.handlings) == ({}, {})
        return problem

    assert checked(finishing) is None
    assert checked(None) == (
        "the database holds no row that says the reply finished its email"
    )
    for at, name, value in (
        (0, "email", A_DOCUMENT),
        (1, "kind", "set_aside"),
        (2, "reply", A_DOCUMENT),
        (3, "reason", "no_reply_needed"),
        (4, "note", "A made-up note."),
        (5, "staff member", A_DOCUMENT),
    ):
        changed = (*finishing[:at], value, *finishing[at + 1 :])
        assert checked(changed) == (
            "the row that says the reply finished its email holds another "
            f"{name} than the line"
        ), name
