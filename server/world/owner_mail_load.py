"""Loads the world's owners' emails into the database, through the action
layer, and checks what the database then holds against the file they came
from (docs/specs/m4-2-1-owner-emails.md, "The world's file").

It is a step of its own after `load_world` and `load_documents`, as
loading the world's inspections is: the loader and its counts do not
change. An email's line is taken in with `receive_owner_email` as the
system actor, under the line's key as its `source_key`. A reply's line is
finalized with `finalize_owner_reply`, and the setting aside's line is
recorded with `set_owner_email_aside`, each as the staff member the line
names: only a person does either, and the system actor is refused.

A release runs this load on a copy that people have used, and a row of
these tables is never changed or deleted. So for a reply's line and the
setting aside's line the load looks at the email first:

- the email is finished by the line's own row: nothing is sent, and the
  line is held;
- the email is finished otherwise, by a visitor's reply or setting aside:
  nothing is sent, and the report names the line as passed over;
- the email is not finished and a section the reply cites is replaced on
  the copy: nothing is sent, the email stays not finished, and the report
  names the line as passed over;
- otherwise the line is sent.

A call that all the same ends `duplicate`, `already_finished` or
`key_reuse_mismatch` is no failure of the load: its line is passed over,
and so is every later line that names its email. Nor is a reply's call
that ends `replaced_source`, where a person recorded an amendment between
the look and the call: the line is passed over and its email stays not
finished, as where the load saw the section replaced when it looked. A
release must still end well where a person recorded an amendment. Any
other ending stops the load. A second load executes nothing: an email's
call is a replay, and a reply and a setting aside are held.

A reply of the world cites sections alone. Its letter is written by
`reply_letter` from the cited sections as the documents are recorded, and
names no home, no figure and no day.

`verify_owner_emails` is a check for a copy no person has used. The file
is held to what the world's files give by the load, before anything is
sent; the check holds the database to the file as it stands.
"""

import datetime
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import transaction

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import execute
from agents import papers
from correspondence.letter import Cited, letter_sha256, reply_letter, section_key
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReply
from tenancy.context import set_company
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.generator import WORLD_FILE
from world.loader import ID_MAP_FILE, LoadError, read_id_map, write_json
from world.owner_mail import (
    EMAIL,
    LINE_TYPES,
    OWNER_EMAILS_FILE,
    REPLY,
    REPORT_FILE,
    SET_ASIDE,
    OwnerMailError,
    build_from,
    lines_text,
    read_lines,
)
from world.replay import system_actor

Json = dict[str, Any]

# The command that records a line of each type, and the name its result
# gives the row's id.
COMMANDS: dict[str, tuple[str, str]] = {
    EMAIL: ("receive_owner_email", "email_id"),
    REPLY: ("finalize_owner_reply", "reply_id"),
    SET_ASIDE: ("set_owner_email_aside", "handling_id"),
}
# Where the report keeps the ids of the rows of each type: an email's by
# its key, and a reply's and a setting aside's by the key of their email.
REPORTED: dict[str, str] = {EMAIL: "emails", REPLY: "replies", SET_ASIDE: "set_aside"}
# What load_owner_emails reads, and what verify_owner_emails reads: the
# first of them that is missing is named.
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
# The most problems verify_owner_emails names before it stops listing them.
MAX_PROBLEMS = 20

# Why a line was passed over without a call: its email is finished by
# another row than the line's own; a section its reply cites is replaced
# on the copy; or the call of an earlier line that names its email ended
# in one of `NO_FAILURE`.
FINISHED_OTHERWISE = "finished_otherwise"
REPLACED_SOURCE = "replaced_source"
EMAIL_PASSED_OVER = "email_passed_over"
# How a call may end that is no failure of the load: its line is passed
# over, with every later line that names its email. The first three are of
# an email that was taken in or finished meanwhile. The fourth is the
# command's own code for a section an amendment has replaced, which a
# reply's call ends with where the amendment was recorded after the load
# looked: the line reads in the report as where the load saw it replaced,
# and its email stays not finished.
NO_FAILURE = ("duplicate", "already_finished", "key_reuse_mismatch", REPLACED_SOURCE)

# A reply of the world cites sections alone, so its letter writes no day:
# `reply_letter` reads the day it is handed for a figure's line and for
# nothing else. This one is handed in, and no clock is read.
NO_DAY = datetime.date.min


class OwnerEmailsLoadError(Exception):
    """The owners' emails cannot be loaded or checked, for a reason the
    caller prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Files -------------------------------------------------------------------------


def _require(folder: Path, names: tuple[str, ...]) -> None:
    """Raise, naming the first of `names` that is not in `folder`."""
    for name in names:
        if not (folder / name).exists():
            raise OwnerEmailsLoadError(f"{folder / name} is missing")


def _read_json(path: Path, holds: tuple[str, ...]) -> Json:
    """A file that is one JSON object, which holds an object under each of
    the names `holds`."""
    try:
        value = json.loads(path.read_bytes())
    except ValueError as exc:
        raise OwnerEmailsLoadError(f"{path} does not parse: {exc}") from exc
    if not isinstance(value, dict):
        raise OwnerEmailsLoadError(f"{path} does not parse: it is not a JSON object")
    for name in holds:
        if not isinstance(value.get(name), dict):
            raise OwnerEmailsLoadError(f"{path} does not parse: it names no {name}")
    return value


@dataclass(frozen=True)
class _Ids:
    """What the world's earlier loads gave: the company's id, and the ids
    of its associations, its staff and its documents, by their keys."""

    folder: Path
    company: UUID
    associations: Json
    staff: Json
    documents: Json

    def of(self, table: str, key: str) -> str:
        """The id of a key, or an error that names the load to run."""
        held: Json = getattr(self, table)
        found = held.get(key)
        if not isinstance(found, str):
            source, command = (
                (DOCUMENTS_REPORT_FILE, "load_documents")
                if table == "documents"
                else (ID_MAP_FILE, "load_world")
            )
            raise OwnerEmailsLoadError(
                f"{self.folder / source} has no id for {key}; run {command}"
            )
        return found


def _read_ids(folder: Path) -> _Ids:
    """id-map.json, which `load_world` wrote, and documents-report.json,
    which `load_documents` wrote."""
    try:
        id_map = read_id_map(folder)
    except LoadError as exc:
        raise OwnerEmailsLoadError(exc.reason) from exc
    if id_map is None:
        raise OwnerEmailsLoadError(f"{folder / ID_MAP_FILE} is missing")
    for name in ("associations", "staff"):
        if not isinstance(id_map.get(name), dict):
            raise OwnerEmailsLoadError(
                f"{folder / ID_MAP_FILE} holds no {name}; run load_world again"
            )
    report = _read_json(folder / DOCUMENTS_REPORT_FILE, ("documents",))
    return _Ids(
        folder=folder,
        company=UUID(id_map["company"]),
        associations=id_map["associations"],
        staff=id_map["staff"],
        documents=report["documents"],
    )


def _read_lines(folder: Path) -> list[Json]:
    """The lines of owner-emails.jsonl, each of one of the three types."""
    try:
        lines = read_lines(folder / OWNER_EMAILS_FILE, "build_owner_emails")
    except OwnerMailError as exc:
        raise OwnerEmailsLoadError(exc.reason) from exc
    for number, line in enumerate(lines, start=1):
        if line.get("type") not in LINE_TYPES:
            raise OwnerEmailsLoadError(
                f"{folder / OWNER_EMAILS_FILE}: line {number} is of none of the "
                f"types {', '.join(LINE_TYPES)}"
            )
    return lines


def _read_file(folder: Path) -> tuple[Json, list[Json]]:
    """world.json and the lines of owner-emails.jsonl, once the file is
    held to what the world's files give.

    The generator leaves this file in place when it writes a new world, so
    a file of an older world, or of another, or one a hand has changed,
    could otherwise be loaded and then verified against itself."""
    try:
        world, built = build_from(folder)
    except OwnerMailError as exc:
        raise OwnerEmailsLoadError(exc.reason) from exc
    lines = _read_lines(folder)
    if lines_text(lines) != lines_text(built.lines):
        raise OwnerEmailsLoadError(
            f"{folder / OWNER_EMAILS_FILE} is not what the world's files in "
            f"{folder} give; run build_owner_emails"
        )
    return world, lines


def idempotency_key(world: Json, command: str, email_key: str) -> str:
    """`world:<seed>:<scale>:<command>:<the email's key>`, as the loader
    builds its own. An email has one line of its own and at most one reply
    or setting aside, so the command and the email's key name one line.
    The same world gives the same key on every run, which is what makes a
    second taking in of an email a replay."""
    return f"world:{world['seed']}:{world['scale']}:{command}:{email_key}"


def email_of(line: Json) -> str:
    """The key of the email a line is about: its own, for an email's
    line, and the one it names, for a reply's and a setting aside's."""
    key: str = line["key"] if line["type"] == EMAIL else line["email"]
    return key


def said(line: Json) -> str:
    """A line as a reader is told of it: an email's by its key, and a
    reply's and a setting aside's by the key of their email."""
    key = email_of(line)
    if line["type"] == EMAIL:
        return key
    if line["type"] == REPLY:
        return f"the reply to {key}"
    return f"the setting aside of {key}"


# --- What a line names of the world ------------------------------------------------


@dataclass(frozen=True)
class _Named:
    """The rows of the world a reply's line or a setting aside's line
    names, by their ids: the staff member, and for a reply the association
    and each cited section, by its document's id and its number, in the
    order of the parts and of their sources."""

    staff: str
    association: str | None = None
    cited: tuple[tuple[str, str], ...] = ()


def _from_the_world(line: Json, ids: _Ids) -> _Named | None:
    """What a line names of the rows the earlier loads made. An email's
    line names none: no association and no home."""
    kind = line["type"]
    if kind == EMAIL:
        return None
    staff = ids.of("staff", line["staff"])
    if kind == SET_ASIDE:
        return _Named(staff=staff)
    return _Named(
        staff=staff,
        association=ids.of("associations", line["association"]),
        cited=tuple(
            (ids.of("documents", source["document"]), source["section"])
            for part in line["parts"]
            for source in part["sources"]
        ),
    )


def reply_parts(line: Json, named: _Named) -> list[Json]:
    """The parts of a reply's line as its payload holds them and as its
    row stores them: each source a section, by its document's id as text
    and its number, and the point as the file has it, which is none. No
    part names a home or a figure."""
    cited = iter(named.cited)
    return [
        {
            "point": part["point"],
            "answer": part["answer"],
            "sources": [
                {"kind": "section", "document_id": document_id, "section": number}
                for document_id, number in (next(cited) for _ in part["sources"])
            ],
        }
        for part in line["parts"]
    ]


def _staff_actor(staff_key: str, staff_id: str, folder: Path) -> Actor:
    """The actor of the staff member a line names, found by the id
    id-map.json gives the world's key. The company must be set."""
    user = StaffUser.objects.filter(pk=staff_id).first()
    if user is None:
        raise OwnerEmailsLoadError(
            f"{folder / ID_MAP_FILE} gives {staff_key} an id that is no staff "
            "member's; run load_world"
        )
    return Actor.for_staff(user)


@dataclass(frozen=True)
class _Sections:
    """The sections a reply cites, as the documents are recorded: what a
    letter writes of each, and whether an amendment has replaced one."""

    cited: dict[tuple[str, str], Cited]
    replaced: bool


def _recorded(line: Json, named: _Named, folder: Path) -> _Sections:
    """Read each section a reply's line cites in the documents as they
    are recorded. The company must be set.

    Raises OwnerEmailsLoadError where the database holds no such document
    of the reply's association, or the document no such section: the
    association's documents are not recorded there."""
    keys = [
        (source["document"], source["section"])
        for part in line["parts"]
        for source in part["sources"]
    ]
    cited: dict[tuple[str, str], Cited] = {}
    replaced = False
    for (document_key, _), (document_id, number) in zip(keys, named.cited, strict=True):
        document = papers.read(UUID(document_id))
        section = None if document is None else document.section(number)
        if (
            document is None
            or section is None
            or str(document.association_id) != named.association
        ):
            raise OwnerEmailsLoadError(
                f"{said(line)}: the database holds no section {number} of "
                f"{document_key} for {line['association']}, under the id "
                f"{folder / DOCUMENTS_REPORT_FILE} gives it: the association's "
                "documents are not recorded; run load_documents"
            )
        cited[section_key(document_id, number)] = Cited(
            title=document.title, heading=section.heading
        )
        replaced = replaced or section.is_replaced
    return _Sections(cited=cited, replaced=replaced)


def world_letter(parts: list[Json], cited: dict[tuple[str, str], Cited]) -> str:
    """The letter of a reply of the world: `reply_letter` of its parts,
    for no home."""
    return reply_letter(parts, cited, None, NO_DAY)


def _reply_payload(
    line: Json, named: _Named, email_id: str, sections: _Sections
) -> Json:
    """What is sent for a reply's line: the email, the association, no
    home, the line's parts, and the digest of the letter `reply_letter`
    writes from them and from the cited sections as they are recorded."""
    parts = reply_parts(line, named)
    return {
        "email_id": email_id,
        "association_id": named.association,
        # A reply of the world names no home.
        "unit_id": None,
        "parts": parts,
        "letter_sha256": letter_sha256(world_letter(parts, sections.cited)),
    }


# --- The look at the email ---------------------------------------------------------


@dataclass(frozen=True)
class _Finished:
    """What finished an email, as a line's load reads it: the id of the
    line's own row, or None where another row finished it, a visitor's
    reply or setting aside."""

    own_row: str | None


def _finished_by(line: Json, named: _Named, email_id: str) -> _Finished | None:
    """What finished a line's email, or None where nothing has. The
    company must be set.

    A reply's own row is a reply by the line's staff member, for no home,
    with the line's parts as a row stores them. The parts name each cited
    document by its id, and so the association: the command takes a
    section of the reply's own association alone. The setting aside's own
    row is one by the line's staff member with the line's reason, which
    no reply holds and which the world writes with no note. Whoever sent
    such a row, it is the row the line would make."""
    handling = OwnerEmailHandling.objects.filter(email_id=UUID(email_id)).first()
    if handling is None:
        return None
    if str(handling.staff_user_id) != named.staff:
        return _Finished(None)
    if line["type"] == SET_ASIDE:
        own = handling.reason == line["reason"]
        return _Finished(str(handling.id) if own else None)
    # A setting aside names no reply: the email is then finished otherwise.
    if handling.reply_id is None:
        return _Finished(None)
    reply = OwnerReply.objects.get(pk=handling.reply_id)
    own = reply.unit_id is None and reply.parts == reply_parts(line, named)
    return _Finished(str(reply.id) if own else None)


# --- Loading -----------------------------------------------------------------------


def _passed(number: int, line: Json, reason: str) -> Json:
    """A line the load passed over, as the report names it: its place in
    the file, counted from 1, its type, the key of its email and why."""
    return {
        "line": number,
        "type": line["type"],
        "email": email_of(line),
        "reason": reason,
    }


def load_owner_emails(folder: Path) -> Json:
    """Record every line of owner-emails.jsonl in `folder`, in file order,
    find it recorded already, or pass it over. Returns the report it
    wrote.

    Raises OwnerEmailsLoadError, before any command, when a file is
    missing, when owner-emails.jsonl is not what the world's files give,
    when an association, a staff member or a document of the file has no
    id, or when the database does not hold a section a reply cites. Raises
    it as well at the first command that ends in anything but `executed`
    or one of `NO_FAILURE`. Each command commits on its own, so the rows
    before that one stay, and so does the audit entry of the call that was
    refused; no report is written.
    """
    _require(folder, LOAD_FILES)
    world, lines = _read_file(folder)
    ids = _read_ids(folder)
    # Every id of the world is looked up before the first command, so that
    # a world that was not loaded whole stops here.
    try:
        named = [_from_the_world(line, ids) for line in lines]
        staff_keys = {
            of_the_world.staff: line["staff"]
            for line, of_the_world in zip(lines, named, strict=True)
            if of_the_world is not None
        }
    except KeyError as exc:
        raise OwnerEmailsLoadError(
            f"{folder / OWNER_EMAILS_FILE}: a line lacks {exc.args[0]!r}"
        ) from exc
    with transaction.atomic():
        set_company(ids.company)
        actors = {
            staff_id: _staff_actor(staff_key, staff_id, folder)
            for staff_id, staff_key in staff_keys.items()
        }
        # Every section a reply cites is recorded, or nothing is sent.
        for line, of_the_world in zip(lines, named, strict=True):
            if of_the_world is not None and line["type"] == REPLY:
                _recorded(line, of_the_world, folder)

    system = system_actor(ids.company)
    rows: dict[str, dict[str, str]] = {name: {} for name in REPORTED.values()}
    passed_over: list[Json] = []
    # The emails a call for which ended in one of `NO_FAILURE`.
    refused_emails: list[str] = []
    issued = executed = replayed = refused = held = 0
    for number, (line, of_the_world) in enumerate(
        zip(lines, named, strict=True), start=1
    ):
        kind = line["type"]
        email_key = email_of(line)
        command, result_key = COMMANDS[kind]
        if email_key in refused_emails:
            passed_over.append(_passed(number, line, EMAIL_PASSED_OVER))
            continue
        with transaction.atomic():
            set_company(ids.company)
            if of_the_world is None:
                # An email, as the system: it names no association and no
                # home.
                actor = system
                payload: Json = {
                    "source_key": line["key"],
                    "received_date": line["received_date"],
                    "from_address": line["from_address"],
                    "subject": line["subject"],
                    "body": line["body"],
                }
            else:
                if email_key not in rows[REPORTED[EMAIL]]:
                    raise OwnerEmailsLoadError(
                        f"{folder / OWNER_EMAILS_FILE}: line {number} names "
                        f"{email_key}, which no line before it takes in"
                    )
                email_id = rows[REPORTED[EMAIL]][email_key]
                # The look at the email, before anything is sent for it.
                finished = _finished_by(line, of_the_world, email_id)
                if finished is not None:
                    if finished.own_row is not None:
                        held += 1
                        rows[REPORTED[kind]][email_key] = finished.own_row
                    else:
                        passed_over.append(_passed(number, line, FINISHED_OTHERWISE))
                    continue
                # A reply and a setting aside, as the staff member the
                # line names.
                actor = actors[of_the_world.staff]
                if kind == SET_ASIDE:
                    payload = {
                        "email_id": email_id,
                        "reason": line["reason"],
                        "note": None,
                    }
                else:
                    # The cited sections as the documents are recorded
                    # now: an amendment a person recorded stands in a
                    # section's place from the moment it is recorded.
                    sections = _recorded(line, of_the_world, folder)
                    if sections.replaced:
                        passed_over.append(_passed(number, line, REPLACED_SOURCE))
                        continue
                    payload = _reply_payload(line, of_the_world, email_id, sections)
            outcome = execute(
                command, payload, idempotency_key(world, command, email_key), actor
            )
        # The command's transaction is committed by now, a refusal's audit
        # entry with it.
        issued += 1
        if outcome.outcome == "rejected_invalid" and outcome.error_code in NO_FAILURE:
            refused += 1
            refused_emails.append(email_key)
            passed_over.append(_passed(number, line, outcome.error_code))
            continue
        if outcome.outcome != "executed" or outcome.result is None:
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            raise OwnerEmailsLoadError(
                f"{said(line)}: {command} ended {outcome.outcome}{code}, at line "
                f"{number} of {len(lines)}; {executed} commands were executed, "
                f"{replayed} replayed and {refused} refused before it"
            )
        if outcome.replayed:
            replayed += 1
        else:
            executed += 1
        rows[REPORTED[kind]][email_key] = outcome.result[result_key]

    report = {
        "lines": len(lines),
        "commands_issued": issued,
        "commands_executed": executed,
        "commands_replayed": replayed,
        "commands_refused": refused,
        "lines_held": held,
        "passed_over": passed_over,
        **rows,
    }
    write_json(folder / REPORT_FILE, report)
    return report


# --- Checking ----------------------------------------------------------------------

# What a row of each of the three tables is held to, by name: the names a
# line of problems says differ.
EMAIL_FIELDS = (
    "source_key",
    "received_date",
    "from_address",
    "subject",
    "body",
    "received_by_type",
    "received_by_id",
)
# A reply's digest is not among them: the database holds it to the letter.
REPLY_FIELDS = ("email", "association", "home", "staff member", "parts", "letter")
HANDLING_FIELDS = ("email", "kind", "reply", "reason", "note", "staff member")


def _text(value: UUID | None) -> str | None:
    return None if value is None else str(value)


@dataclass
class _Stored:
    """Every row of the company in the three tables, by its id: what a
    line would hold, with ids in the place of keys. `finishing` gives the
    id of the row that says a reply finished its email, by the reply's
    id."""

    emails: dict[str, tuple[Any, ...]]
    replies: dict[str, tuple[Any, ...]]
    handlings: dict[str, tuple[Any, ...]]
    finishing: dict[str, str]

    def of(self, kind: str) -> dict[str, tuple[Any, ...]]:
        """The rows a line of a type is stored as: an email's, a reply's,
        or for the setting aside the row that finished its email."""
        return {EMAIL: self.emails, REPLY: self.replies}.get(kind, self.handlings)


def _stored() -> _Stored:
    """The rows of the company that is set. An email's text is read to be
    compared with the file's, and for nothing else."""
    handlings = list(OwnerEmailHandling.objects.all())
    return _Stored(
        emails={
            str(email.id): (
                email.source_key,
                email.received_date.isoformat(),
                email.from_address,
                email.subject,
                email.body,
                email.received_by_type,
                _text(email.received_by_id),
            )
            for email in OwnerEmail.objects.all()
        },
        replies={
            str(reply.id): (
                str(reply.email_id),
                str(reply.association_id),
                _text(reply.unit_id),
                str(reply.staff_user_id),
                reply.parts,
                reply.letter,
            )
            for reply in OwnerReply.objects.all()
        },
        handlings={
            str(handling.id): (
                str(handling.email_id),
                handling.kind,
                _text(handling.reply_id),
                handling.reason,
                handling.note,
                str(handling.staff_user_id),
            )
            for handling in handlings
        },
        finishing={
            str(handling.reply_id): str(handling.id)
            for handling in handlings
            if handling.reply_id is not None
        },
    )


def _differing(
    names: tuple[str, ...], held: tuple[Any, ...], found: tuple[Any, ...]
) -> str:
    """The names of what a row holds otherwise than its line. No value is
    said: an email's text is not printed."""
    return ", ".join(
        name
        for name, expected, stored in zip(names, held, found, strict=True)
        if expected != stored
    )


def _documents(folder: Path) -> dict[str, Json]:
    """The documents of documents.jsonl, by their keys."""
    try:
        lines = read_lines(folder / DOCUMENTS_FILE, "build_documents")
    except OwnerMailError as exc:
        raise OwnerEmailsLoadError(exc.reason) from exc
    return {line["key"]: line for line in lines if "key" in line}


def _letter_of_the_file(
    line: Json, named: _Named, documents: dict[str, Json]
) -> str | None:
    """The letter the world's files give for a reply's line:
    `reply_letter` of the line's parts, with the title and the heading of
    each cited section as documents.jsonl holds them. None where that file
    does not hold a section the line cites."""
    keys = [
        (source["document"], source["section"])
        for part in line["parts"]
        for source in part["sources"]
    ]
    cited: dict[tuple[str, str], Cited] = {}
    for (document_key, number), (document_id, _) in zip(keys, named.cited, strict=True):
        document = documents.get(document_key)
        headings = (
            []
            if document is None
            else [
                section["heading"]
                for section in document["sections"]
                if section["number"] == number
            ]
        )
        if document is None or not headings:
            return None
        cited[section_key(document_id, number)] = Cited(
            title=document["title"], heading=headings[0]
        )
    return world_letter(reply_parts(line, named), cited)


def _held(
    line: Json, of_the_world: _Named | None, email_id: Any, letter: str | None
) -> tuple[tuple[str, ...], tuple[Any, ...]]:
    """What the row of a line is to hold, with the names of its values:
    an email as the system took it in; the setting aside by its staff
    member, with no note; and a reply of its association, for no home, by
    its staff member, with the line's parts and `letter`, the one the
    world's files give. `email_id` is the id the report gives the line's
    email."""
    if of_the_world is None:
        return EMAIL_FIELDS, (
            line["key"],
            line["received_date"],
            line["from_address"],
            line["subject"],
            line["body"],
            "system",
            None,
        )
    if line["type"] == SET_ASIDE:
        return HANDLING_FIELDS, (
            email_id,
            "set_aside",
            None,
            line["reason"],
            None,
            of_the_world.staff,
        )
    return REPLY_FIELDS, (
        email_id,
        of_the_world.association,
        None,
        of_the_world.staff,
        reply_parts(line, of_the_world),
        letter,
    )


def _differs(
    line: Json,
    of_the_world: _Named | None,
    letter: str | None,
    email_id: Any,
    row_id: Any,
    stored: _Stored,
) -> str | None:
    """What differs between a line and the row the report names for it,
    or None where the row is the line's. `email_id` and `row_id` are the
    ids the report gives the line's email and its row. The row is taken
    out of `stored`, and with a reply the row that says it finished its
    email, so that what is left there is what no line names."""
    kind = line["type"]
    row = stored.of(kind).pop(row_id, None)
    finishing = (
        stored.handlings.pop(stored.finishing.get(row_id, ""), None)
        if kind == REPLY and row is not None
        else None
    )
    if kind == REPLY and letter is None:
        return f"{DOCUMENTS_FILE} does not hold a section the line cites"
    fields, held = _held(line, of_the_world, email_id, letter)
    if row is None:
        return "the database holds no row of the line with its id"
    if row != held:
        return (
            f"the database holds another {_differing(fields, held, row)} than the line"
        )
    if of_the_world is None or kind != REPLY:
        return None
    # What says the reply finished its email, by the same person.
    if finishing is None:
        return "the database holds no row that says the reply finished its email"
    expected = (email_id, "replied", row_id, None, None, of_the_world.staff)
    if finishing != expected:
        return (
            "the row that says the reply finished its email holds another "
            f"{_differing(HANDLING_FIELDS, expected, finishing)} than the line"
        )
    return None


def _adds_up(report: Json, lines: int) -> bool:
    """Whether the report's counts are those of a load of `lines` lines:
    every command it issued was executed, replayed or refused, and every
    line was executed, replayed, held or passed over."""
    told = [
        report.get(name)
        for name in (
            "lines",
            "commands_issued",
            "commands_executed",
            "commands_replayed",
            "commands_refused",
            "lines_held",
        )
    ]
    counts = [count for count in told if isinstance(count, int)]
    if len(counts) != len(told):
        return False
    said_lines, issued, executed, replayed, refused, held = counts
    return (
        said_lines == lines
        and issued == executed + replayed + refused
        and lines == executed + replayed + held + len(report["passed_over"])
    )


def _passed_lines(report: Json, lines: list[Json], problems: list[str]) -> list[int]:
    """The places of the lines the report names as passed over, each of
    which must be a line of the file, of the type and the email it is
    named with."""
    named = report.get("passed_over")
    if not isinstance(named, list):
        raise OwnerEmailsLoadError(
            f"{REPORT_FILE} does not parse: it names no lines passed over"
        )
    places: list[int] = []
    for entry in named:
        place = entry.get("line") if isinstance(entry, dict) else None
        if (
            not isinstance(place, int)
            or not 1 <= place <= len(lines)
            or place in places
            or entry.get("type") != lines[place - 1]["type"]
            or entry.get("email") != email_of(lines[place - 1])
            or not isinstance(entry.get("reason"), str)
        ):
            problems.append(
                f"{REPORT_FILE} names a line as passed over that is no line of "
                f"{OWNER_EMAILS_FILE}, or names one twice"
            )
            continue
        places.append(place)
    return places


def verify_owner_emails(folder: Path, expect_replay: bool = False) -> dict[str, int]:
    """Check that the database holds, for the company of the world in
    `folder`, exactly the rows of owner-emails.jsonl: every email as the
    system took it in, every reply with its parts, for no home, with the
    letter `reply_letter` gives for the file's parts and the sections of
    documents.jsonl, and with the row that says it finished its email,
    and the setting aside, each by the staff member its line names; and no
    row more. And that owner-emails-report.json names exactly those rows
    by their ids. A line the report names as passed over is taken as the
    check finds it: the database is to hold no row for it. Returns how
    many lines of each type were found as written, and how many were
    passed over.

    It is a check for a copy no person has used: a row a visitor made,
    which no line names, fails it. It reads an email's text to compare it
    with the file's, and for nothing else, and prints none.

    Raises OwnerEmailsLoadError naming the first file that is missing, or
    listing what differs. With `expect_replay` it also requires that the
    last `load_owner_emails` executed no command, as the report says.
    """
    _require(folder, VERIFY_FILES)
    lines = _read_lines(folder)
    documents = _documents(folder)
    ids = _read_ids(folder)
    report = _read_json(folder / REPORT_FILE, tuple(REPORTED.values()))

    problems: list[str] = []
    try:
        passed = _passed_lines(report, lines, problems)
        named = [_from_the_world(line, ids) for line in lines]
        letters = [
            None
            if of_the_world is None or line["type"] != REPLY
            else _letter_of_the_file(line, of_the_world, documents)
            for line, of_the_world in zip(lines, named, strict=True)
        ]
        with transaction.atomic():
            set_company(ids.company)
            stored = _stored()
        counts = {**dict.fromkeys(LINE_TYPES, 0), "passed_over": len(passed)}
        for number, (line, of_the_world, letter) in enumerate(
            zip(lines, named, letters, strict=True), start=1
        ):
            if number in passed:
                continue
            kind = line["type"]
            problem = _differs(
                line,
                of_the_world,
                letter,
                report[REPORTED[EMAIL]].get(email_of(line)),
                report[REPORTED[kind]].get(email_of(line)),
                stored,
            )
            if problem is None:
                counts[kind] += 1
            else:
                problems.append(f"{said(line)}: {problem}")
    except KeyError as exc:
        raise OwnerEmailsLoadError(
            f"{folder / OWNER_EMAILS_FILE}: a line lacks {exc.args[0]!r}"
        ) from exc

    # The report names the rows of the lines that were not passed over,
    # and no other.
    for kind, name in REPORTED.items():
        keys = [
            email_of(line)
            for number, line in enumerate(lines, start=1)
            if line["type"] == kind and number not in passed
        ]
        if sorted(report[name]) != sorted(keys):
            problems.append(
                f"{REPORT_FILE} names {len(report[name])} rows under {name} and "
                f"{OWNER_EMAILS_FILE} holds {len(keys)} such lines that were not "
                "passed over, or their keys differ"
            )
    # What is left is in the database and not in the file: a row a person
    # made, or the row of a line the report calls passed over.
    for what, left in (
        ("an email", stored.emails),
        ("a reply", stored.replies),
        ("a row that finished an email", stored.handlings),
    ):
        problems += [
            f"{row_id}: {what} of the company that no line of {OWNER_EMAILS_FILE} names"
            for row_id in left
        ]

    if not _adds_up(report, len(lines)):
        problems.append(
            f"{REPORT_FILE} does not add up: {OWNER_EMAILS_FILE} holds "
            f"{len(lines)} lines, and each is one of those the report counts as "
            "executed, replayed, held or passed over"
        )
    executed = report.get("commands_executed")
    if expect_replay and executed != 0:
        problems.append(
            f"the last load_owner_emails executed {executed} commands: it was "
            "to execute none"
        )

    if problems:
        listed = "; ".join(problems[:MAX_PROBLEMS])
        more = len(problems) - MAX_PROBLEMS
        raise OwnerEmailsLoadError(
            f"{folder}: {len(problems)} problems: {listed}"
            + (f"; and {more} more" if more > 0 else "")
        )
    return counts
