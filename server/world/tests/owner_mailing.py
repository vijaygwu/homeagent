"""Test support for the tests of the load and the check of the world's
owners' emails ("The world's file" and criteria 16 and 17 of
docs/specs/m4-2-1-owner-emails.md): a folder made ready for a load, its
files read back, the rows a load leaves, a letter written out a second
time, and what a visitor of a copy does.

Not a test module. Nothing here is taken from `world/owner_mail_load.py`:
what a line's row holds, what a letter says, which key a call is sent
under and what a load of the small world leaves are written out here, so
that a test does not take the module's word for them. Every name and text
a visitor writes here is made up.
"""

import hashlib
import json
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import connection

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import table_counts
from audit.models import AuditEntry
from conftest import executed, run_command, staff_actor
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReply
from ledger.tests.actors import system_actor
from tenancy.context import set_company
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.generator import WORLD_FILE, dump_line
from world.loader import ID_MAP_FILE
from world.owner_mail import OWNER_EMAILS_FILE, REPORT_FILE
from world.tests.conftest import Written
from world.tests.loading import Ran, read_id_map, read_json, run
from world.tests.replaying import loaded_dir

Json = dict[str, Any]

RECEIVE = "receive_owner_email"
FINALIZE = "finalize_owner_reply"
SET_ASIDE = "set_owner_email_aside"
# The command that records a line of each type.
COMMANDS = {"email": RECEIVE, "reply": FINALIZE, "set_aside": SET_ASIDE}
# The three tables of owners' emails.
TABLES = ("owner_email", "owner_reply", "owner_email_handling")
NO_ROWS = dict.fromkeys(TABLES, 0)

# The files a load reads and a check reads, in the order the first of them
# that is missing is named.
LOAD_FILES = (
    WORLD_FILE,
    DOCUMENTS_FILE,
    FACTS_FILE,
    OWNER_EMAILS_FILE,
    ID_MAP_FILE,
    DOCUMENTS_REPORT_FILE,
)
VERIFY_FILES = (
    DOCUMENTS_FILE,
    OWNER_EMAILS_FILE,
    ID_MAP_FILE,
    DOCUMENTS_REPORT_FILE,
    REPORT_FILE,
)

# What the file of seed 1 at the small scale holds: the table's seventeen
# emails but the one of `assoc-004`, which a small world does not have,
# the four replies and the one setting aside.
SMALL_LINES = {"email": 16, "reply": 4, "set_aside": 1}
SMALL_COMMANDS = 16 + 4 + 1
# The rows a load of that file leaves: a reply and the setting aside each
# finish an email.
SMALL_ROWS = {"owner_email": 16, "owner_reply": 4, "owner_email_handling": 4 + 1}
# The emails the made-up company replied to, in file order, the one it
# set aside, and one of the eleven it left for a person.
REPLIED = ["owner-mail-001", "owner-mail-002", "owner-mail-003", "owner-mail-004"]
SET_ASIDE_EMAIL = "owner-mail-014"
LEFT = "owner-mail-005"
# The staff member the small world assigns every association, who replies
# and sets aside for the made-up company, and the other one, an admin.
MANAGER = "staff-manager-1"
ADMIN = "staff-admin"
# The association the four replies are of.
REPLIED_ASSOCIATION = "assoc-001"

NOT_THE_WORLDS = "is not what the world's files in"
DEAD = "01960000-0000-7000-8000-00000000dead"


# --- A folder's files ----------------------------------------------------------------


def prepared(folder: Path, small_world: Written) -> Path:
    """Seed 1's small world in `folder`, loaded, its documents written and
    recorded, and the file of its owners' emails built: what `make
    owner-emails` leaves after `make load-documents`. HA_STAFF_PASSWORD
    must be set."""
    path = loaded_dir(folder, small_world)
    for command in ("build_documents", "load_documents"):
        ran = run(command, path)
        assert ran.exit_code == 0, ran.output
    built = build(path)
    assert built.exit_code == 0, built.output
    assert "no hash is pinned for this seed and scale" in built.output
    return path


def build(folder: Path) -> Ran:
    return run("build_owner_emails", folder)


def load(folder: Path) -> Ran:
    return run("load_owner_emails", folder)


def verify(folder: Path, *flags: str) -> Ran:
    return run("verify_owner_emails", folder, *flags)


def read_lines(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def written(folder: Path) -> list[Json]:
    """The lines of owner-emails.jsonl in `folder`."""
    return read_lines(folder / OWNER_EMAILS_FILE)


def write_lines(folder: Path, lines: list[Json]) -> None:
    """Rewrite owner-emails.jsonl in `folder` in the generator's own form."""
    (folder / OWNER_EMAILS_FILE).write_text(
        "".join(dump_line(line) for line in lines), encoding="ascii", newline="\n"
    )


def of_type(lines: list[Json], kind: str) -> list[Json]:
    """The lines of one type, in file order."""
    return [line for line in lines if line["type"] == kind]


def place(lines: list[Json], kind: str, email: str) -> int:
    """The place in the file, counted from 1, of the line of a type that
    is about an email."""
    (found,) = [
        number
        for number, line in enumerate(lines, start=1)
        if line["type"] == kind and line.get("key", line.get("email")) == email
    ]
    return found


def reply_to(lines: list[Json], email: str) -> Json:
    """The reply's line that names an email."""
    return lines[place(lines, "reply", email) - 1]


def documents(folder: Path) -> dict[str, Json]:
    """The documents of documents.jsonl, by their keys."""
    return {line["key"]: line for line in read_lines(folder / DOCUMENTS_FILE)}


def document_ids(folder: Path) -> Json:
    """The ids `load_documents` gave the documents, by their keys."""
    ids: Json = read_json(folder / DOCUMENTS_REPORT_FILE)["documents"]
    return ids


def report_of(folder: Path) -> Json:
    report: Json = read_json(folder / REPORT_FILE)
    return report


def write_report(folder: Path, report: Json) -> None:
    (folder / REPORT_FILE).write_text(dump_line(report), encoding="ascii")


# --- A letter, written out a second time ---------------------------------------------


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def cited(folder: Path, document_key: str, number: str) -> tuple[str, str]:
    """The title of a document of documents.jsonl and the heading of its
    section of a number."""
    document = documents(folder)[document_key]
    (heading,) = [
        section["heading"]
        for section in document["sections"]
        if section["number"] == number
    ]
    return document["title"], heading


def letter_by_hand(folder: Path, parts: list[Json]) -> str:
    """The letter of parts that cite sections by their document's key:
    for each part its answer and then one line for each source, with an
    empty line between two parts. Written here apart from
    `correspondence/letter.py`."""
    written_parts = []
    for part in parts:
        lines = [part["answer"]]
        for source in part["sources"]:
            title, heading = cited(folder, source["document"], source["section"])
            lines.append(f"Source: {title}, section {source['section']}, {heading}.")
        written_parts.append("\n".join(lines))
    return "\n\n".join(written_parts)


def parts_as_stored(folder: Path, parts: list[Json]) -> list[Json]:
    """Parts that cite sections by their document's key, as a reply's row
    stores them: each source by the document's id, as text, with the kind
    `section`, and the point as it was given."""
    ids = document_ids(folder)
    return [
        {
            "point": part["point"],
            "answer": part["answer"],
            "sources": [
                {
                    "kind": "section",
                    "document_id": ids[source["document"]],
                    "section": source["section"],
                }
                for source in part["sources"]
            ],
        }
        for part in parts
    ]


# --- The rows a load leaves ------------------------------------------------------------


def counts(company_id: str) -> dict[str, int]:
    """Rows of every fenced table of the company."""
    set_company(company_id)
    return table_counts()


def table_rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each of the three tables that the company that is set
    holds, by id."""
    rows = {}
    with connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute(f"SELECT * FROM {table} ORDER BY id")
            rows[table] = list(cursor.fetchall())
    return rows


def row_counts() -> dict[str, int]:
    return {table: len(rows) for table, rows in table_rows().items()}


def _text(value: UUID | None) -> str | None:
    return None if value is None else str(value)


def stored(company_id: str) -> dict[str, dict[str, tuple[Any, ...]]]:
    """Every row of the company in the three tables, by the table and
    then by the row's id: what the row holds and who made it."""
    set_company(company_id)
    return {
        "owner_email": {
            str(row.id): (
                row.source_key,
                row.received_date.isoformat(),
                row.from_address,
                row.subject,
                row.body,
                row.received_by_type,
                row.received_by_id,
            )
            for row in OwnerEmail.objects.all()
        },
        "owner_reply": {
            str(row.id): (
                str(row.email_id),
                str(row.association_id),
                row.unit_id,
                row.parts,
                row.letter,
                row.letter_sha256,
                str(row.staff_user_id),
            )
            for row in OwnerReply.objects.all()
        },
        "owner_email_handling": {
            str(row.id): (
                str(row.email_id),
                row.kind,
                _text(row.reply_id),
                row.reason,
                row.note,
                str(row.staff_user_id),
            )
            for row in OwnerEmailHandling.objects.all()
        },
    }


def as_stored(folder: Path, lines: list[Json], report: Json) -> dict[str, Any]:
    """What the rows of a load hold once every line was recorded: an
    email as the system took it in, a reply of its association, for no
    home, with its parts and the letter written out here, by its staff
    member, and the setting aside, with its reason and no note. A row
    that finished an email by a reply is found by its reply, since the
    report names no id for it."""
    ids = read_id_map(folder)
    emails, replies = report["emails"], report["replies"]
    held: dict[str, Any] = {"owner_email": {}, "owner_reply": {}, "finished": {}}
    for line in lines:
        if line["type"] == "email":
            held["owner_email"][emails[line["key"]]] = (
                line["key"],
                line["received_date"],
                line["from_address"],
                line["subject"],
                line["body"],
                "system",
                None,
            )
        elif line["type"] == "reply":
            letter = letter_by_hand(folder, line["parts"])
            held["owner_reply"][replies[line["email"]]] = (
                emails[line["email"]],
                ids["associations"][line["association"]],
                None,
                parts_as_stored(folder, line["parts"]),
                letter,
                sha256(letter),
                ids["staff"][line["staff"]],
            )
            held["finished"][emails[line["email"]]] = (
                "replied",
                replies[line["email"]],
                None,
                None,
                ids["staff"][line["staff"]],
            )
        else:
            held["finished"][emails[line["email"]]] = (
                "set_aside",
                None,
                line["reason"],
                None,
                ids["staff"][line["staff"]],
            )
    return held


def finished(rows: dict[str, dict[str, tuple[Any, ...]]]) -> dict[str, tuple[Any, ...]]:
    """What finished each email, by the email's id: the kind, the reply,
    the reason, the note and the staff member."""
    by_email = {row[0]: row[1:] for row in rows["owner_email_handling"].values()}
    assert len(by_email) == len(rows["owner_email_handling"])
    return by_email


def entries(command: str) -> list[AuditEntry]:
    """The audit entries of a command of the company that is set, oldest
    first."""
    return list(AuditEntry.objects.filter(command_name=command).order_by("id"))


# --- What a visitor of a copy does ---------------------------------------------------


def person(ids: Json, key: str) -> Actor:
    """A staff member of the world, as a person who is signed in."""
    set_company(ids["company"])
    return staff_actor(UUID(ids["staff"][key]))


def taken_in_as_the_load_takes_it(ids: Json, line: Json) -> str:
    """An email's line taken in exactly as the load takes it: as the
    system actor, under the key `world:1:small:receive_owner_email:<the
    email's key>`, written out here. It is what a load that was stopped
    after this line leaves, and what a release has done for an email by
    the time a visitor of the serving app opens it. Returns the email's
    id."""
    set_company(ids["company"])
    taken = run_command(
        RECEIVE,
        {
            "source_key": line["key"],
            "received_date": line["received_date"],
            "from_address": line["from_address"],
            "subject": line["subject"],
            "body": line["body"],
        },
        system_actor(UUID(ids["company"])),
        f"world:1:small:{RECEIVE}:{line['key']}",
    )
    assert taken.outcome == "executed" and taken.result is not None, taken
    email_id: str = taken.result["email_id"]
    return email_id


def take_in(ids: Json, source_key: str, key: str | None = None) -> CommandOutcome:
    """The world's admin adds an email through the form, under a source
    key, and where one is given under that idempotency key."""
    return run_command(
        RECEIVE,
        {
            "source_key": source_key,
            "received_date": "2025-03-17",
            "from_address": "A Visitor <visitor@example.com>",
            "subject": "A made-up question",
            "body": "Is the pool open in May?\n\nA visitor",
        },
        person(ids, ADMIN),
        key,
    )


def reply_payload(
    folder: Path,
    ids: Json,
    email_id: str,
    parts: list[Json],
    association: str,
    home: str | None = None,
) -> Json:
    """The payload of a reply whose parts cite sections by their
    document's key, with the digest of the letter written out here: for
    no home, or for the home of a key. A letter that cites no figure does
    not name the home."""
    return {
        "email_id": email_id,
        "association_id": ids["associations"][association],
        "unit_id": None if home is None else ids["units"][home],
        "parts": parts_as_stored(folder, parts),
        "letter_sha256": sha256(letter_by_hand(folder, parts)),
    }


def visitors_part(document_key: str, number: str) -> Json:
    """A part a visitor writes, which cites one section."""
    return {
        "point": "What the visitor was asked",
        "answer": "A made-up answer of a visitor, in their own words.",
        "sources": [{"document": document_key, "section": number}],
    }


def a_reply(
    folder: Path,
    ids: Json,
    email_id: str,
    parts: list[Json],
    staff: str = ADMIN,
    home: str | None = None,
) -> Json:
    """A staff member finalizes a reply to an email, with the documents
    of the replied association."""
    return executed(
        FINALIZE,
        reply_payload(folder, ids, email_id, parts, REPLIED_ASSOCIATION, home),
        person(ids, staff),
    )


def set_aside(ids: Json, email_id: str, staff: str = ADMIN) -> Json:
    """A staff member sets an email aside, as answered another way."""
    return executed(
        SET_ASIDE,
        {"email_id": email_id, "reason": "answered_another_way", "note": None},
        person(ids, staff),
    )


def amend(folder: Path, ids: Json, document_key: str, number: str) -> Json:
    """The world's admin records an amendment that replaces one section
    of a document of the replied association."""
    return executed(
        "record_document",
        {
            "association_id": ids["associations"][REPLIED_ASSOCIATION],
            "kind": "amendment",
            "title": f"A Visitor's Amendment of Section {number}",
            "effective_date": "2025-03-01",
            "amends_document_id": document_ids(folder)[document_key],
            "sections": [
                {
                    "number": number,
                    "heading": "A Made-Up Heading",
                    "body": "A made-up text that stands in the section's place.",
                }
            ],
        },
        person(ids, ADMIN),
    )
