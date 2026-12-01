"""Writes the owners' emails of the synthetic world: seventeen emails that
owners and residents of the made-up company are said to have written, four
replies of the company and the one email it set aside.

It is part of the synthetic world's code and keeps its rules: integer
arithmetic only, no set, no clock, and a stream of its own,
random.Random(seed + OWNER_MAIL_SEED_OFFSET), so that no draw of the ten
older streams moves. One rule it keeps in its spec's words and not in the
world's: a day is drawn with randrange, and a fact, a wording and a
sentence with choice, over a list whose order is written down. It reads
world.json, documents.jsonl and document-facts.jsonl and changes nothing
but its own one file.

The rules are those of "The world's file" in
docs/specs/m4-2-1-owner-emails.md. The emails stand in the order of
`ROWS`, the spec's table. Nothing of a sender is drawn: the senders of a
row are the first people, by key, who fit the row and are not yet a sender
in the file. For each email, in the file's order, the stream gives, each
by one call:

1. its day, `randrange(DAYS)` days after `FIRST_DAY`;
2. its fact, where it asks one: `choice` over the names of `OWNER_FACTS`,
   in that order, that the answer key gives a source for the email's
   association and no earlier email of that association asked;
3. which of its kind's two wordings it takes: `choice` over the two, in
   the order of their file;
4. for the email that asks both, which of the two sentences on what is
   owed it adds: `choice` over the two, in the order of their file.

An email that finds no sender or no fact is left out, takes no draw, and
is named in what `build` gives back. In the pinned world every row is
filled.

"Owns exactly one home" is read of the whole world, as the product reads
a sender: one home, and that home in the row's association. world.json's
ownerships have no end, so each of them stands. "Owns none" is read the
same way: no home of any association.

The emails are made up, written for this project. A wording asks and
holds no figure and no fact, and a reply of the world quotes the answer
key's own text and cites one section and no figure of an account.
"""

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from world import params
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.generator import WORLD_FILE, day_offset, day_string, dump_line

Json = dict[str, Any]

OWNER_EMAILS_FILE = "owner-emails.jsonl"
# Written by load_owner_emails. A new file makes it stale.
REPORT_FILE = "owner-emails-report.json"
OWNER_MAIL_TEMPLATE_DIR = Path(__file__).parent / "templates" / "owner_mail"

# The file for seed 1 at full scale, as the builder reported it.
OWNER_EMAILS_SHA256 = "fc8a14a0aafd7086501497211a1ddca47b8cf019a5e174995f628edf0b3025e0"
PINNED_SEED = 1
PINNED_SCALE = "full"

# The three types of line, in the order the file holds them.
EMAIL = "email"
REPLY = "reply"
SET_ASIDE = "set_aside"
LINE_TYPES = (EMAIL, REPLY, SET_ASIDE)

# The facts of the answer key an owner asks about, in the order the
# candidates of a draw stand in.
OWNER_FACTS = (
    "pet_limit",
    "pet_weight_limit_lbs",
    "late_fee",
    "late_fee_grace_days",
    "minimum_lease_months",
    "short_term_rentals",
    "architectural_response_days",
    "annual_meeting_month",
    "maintenance_roofs",
    "maintenance_windows_and_doors",
    "maintenance_plumbing_within_a_home",
    "fine_first_cents",
)

# The days an email is received on: from the first, this many days, so
# 2025-03-03 to 2025-03-14.
FIRST_DAY = "2025-03-03"
DAYS = 12

# What an email is about.
FACT = "fact"
OWED = "owed"
PAYMENT = "payment"
BOTH = "both"
LIGHT = "broken_light"
COMPLAINT = "complaint"
THANKS = "thanks"
# The figures of a home's account an email can ask, by the names the
# home's sheet gives them.
FIGURE_OWED = "owed"
FIGURE_LATEST_PAYMENT = "latest_payment"

# Who sends an email.
ONE_HOME = "an owner of exactly one home"
SEVERAL_HOMES = "an owner of two homes or more"
RESIDENT = "a person who lives in a home and owns none"
NO_RECORD = "the address on no record"

# The three associations of the table. The third is the first, by key, that
# no step of the demo gives books; a test holds it to the demo's steps.
FIRST_ASSOCIATION = "assoc-001"
SECOND_ASSOCIATION = "assoc-002"
NO_BOOKS_ASSOCIATION = "assoc-004"

# The address that is on no person's record, and what its email is signed.
NO_RECORD_ADDRESS = f"resident-not-on-record@{params.EMAIL_DOMAIN}"
NO_RECORD_SIGNATURE = "A resident"


@dataclass(frozen=True)
class Row:
    """A row of the spec's table: what its emails are about, one entry an
    email, who sends them, and the association the senders are of."""

    number: int
    about: tuple[str, ...]
    sender: str
    # For the address on no record, the association its fact is drawn as
    # for: the email itself has none.
    association: str
    # Whether each sender of the row is of another home than the senders
    # of the row before them.
    each_of_another_home: bool = False


ROWS = (
    Row(1, (FACT,) * 6, ONE_HOME, FIRST_ASSOCIATION, each_of_another_home=True),
    Row(2, (FACT,) * 2, ONE_HOME, SECOND_ASSOCIATION),
    Row(3, (FACT,), ONE_HOME, NO_BOOKS_ASSOCIATION),
    Row(4, (OWED, PAYMENT), ONE_HOME, FIRST_ASSOCIATION),
    Row(5, (BOTH,), SEVERAL_HOMES, FIRST_ASSOCIATION),
    Row(6, (LIGHT,), ONE_HOME, FIRST_ASSOCIATION),
    Row(7, (COMPLAINT,), ONE_HOME, FIRST_ASSOCIATION),
    Row(8, (THANKS,), ONE_HOME, FIRST_ASSOCIATION),
    Row(9, (FACT,), RESIDENT, FIRST_ASSOCIATION),
    Row(10, (FACT,), NO_RECORD, FIRST_ASSOCIATION),
)

# The made-up company replied to the first emails of this row, this many of
# them, and set the thanks aside.
REPLIED_ROW = 1
REPLIES = 4
SET_ASIDE_REASON = "no_reply_needed"


class OwnerMailError(Exception):
    """The owners' emails cannot be worked out, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- The wordings ---------------------------------------------------------------

# A file of wordings holds this many, one a line.
WORDINGS = 2
# A wording's fields stand in one line with this between them: the subject
# first, and then each paragraph of the body.
FIELD_SEPARATOR = " | "
# The file of the sentences that ask what is owed as well: one sentence a
# line, with no subject.
ALSO_OWED = "also_owed"


def wording_file(about: str, fact: str | None) -> str:
    """The name, without ".txt", of the file that holds the wordings of an
    email: the question on its fact, or what it is about."""
    return about if fact is None else f"fact_{fact}"


# The seventeen kinds of email, by the names of their files.
WORDING_FILES = (
    *(wording_file(FACT, fact) for fact in OWNER_FACTS),
    OWED,
    PAYMENT,
    LIGHT,
    COMPLAINT,
    THANKS,
)


@dataclass(frozen=True)
class Wording:
    """One wording of an email: its subject, and its body with a blank
    line between two paragraphs."""

    subject: str
    body: str


@dataclass(frozen=True)
class Wordings:
    """The wordings of every kind of email, by the name of their file, in
    the file's order, and the sentences that ask what is owed as well."""

    of: dict[str, list[Wording]]
    also_owed: list[str]


def _wording_lines(name: str) -> list[str]:
    """The lines of one file of wordings."""
    path = OWNER_MAIL_TEMPLATE_DIR / f"{name}.txt"
    if not path.exists():
        raise OwnerMailError(f"{path} does not exist")
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except ValueError as exc:
        raise OwnerMailError(f"{path} is not ASCII: {exc}") from exc
    if len(lines) != WORDINGS or lines[0] == lines[1]:
        raise OwnerMailError(
            f"{path} holds {len(lines)} wordings, or one of them twice, and not "
            f"{WORDINGS} that differ"
        )
    for line in lines:
        if not line or line != line.strip():
            raise OwnerMailError(f"{path} holds a wording that is empty or padded")
        if any(character.isdigit() for character in line):
            raise OwnerMailError(
                f"{path} holds a wording with a digit: a wording holds no figure"
            )
    return lines


def load_wordings() -> Wordings:
    """The wordings of every kind of email, read as the documents' are:
    one wording a line, from files named from `WORDING_FILES` and never
    listed from the folder, so the order the file system returns them in
    cannot matter.

    A line of a kind's file is its fields with `FIELD_SEPARATOR` between
    them: the subject, and then one field for each paragraph of the body.
    A line of the file `ALSO_OWED` is one sentence and has one field.
    Raises OwnerMailError for a file that is missing or is not ASCII,
    holds another number of wordings than two or one wording twice, or
    holds a wording that is empty or padded, holds a digit, has an empty
    or padded field, or has another number of fields than its file asks.
    """
    held: dict[str, list[Wording]] = {}
    for name in WORDING_FILES:
        wordings = []
        for line in _wording_lines(name):
            fields = [field.strip() for field in line.split(FIELD_SEPARATOR.strip())]
            subject, paragraphs = fields[0], fields[1:]
            if (
                not paragraphs
                or not all([subject, *paragraphs])
                or FIELD_SEPARATOR.join([subject, *paragraphs]) != line
            ):
                raise OwnerMailError(
                    f"{OWNER_MAIL_TEMPLATE_DIR / name}.txt holds a wording that "
                    "is not a subject and a body, each field set off by "
                    f"{FIELD_SEPARATOR!r}"
                )
            wordings.append(Wording(subject=subject, body="\n\n".join(paragraphs)))
        held[name] = wordings
    sentences = _wording_lines(ALSO_OWED)
    if any(FIELD_SEPARATOR.strip() in sentence for sentence in sentences):
        raise OwnerMailError(
            f"{OWNER_MAIL_TEMPLATE_DIR / ALSO_OWED}.txt holds a line of more "
            "than one field: it holds one sentence a line"
        )
    return Wordings(of=held, also_owed=sentences)


# --- The world's files ----------------------------------------------------------


def _key(entity: Json) -> str:
    key: str = entity["key"]
    return key


@dataclass(frozen=True)
class People:
    """world.json as a sender is found in it: the persons by key, the
    homes each owns and the homes each lives in, by unit key, and the
    association of every home."""

    persons: list[Json]
    owned: dict[str, list[str]]
    lived_in: dict[str, list[str]]
    association_of: dict[str, str]

    def homes(self, person: str) -> list[str]:
        """The keys of the units a person owns, in key order."""
        return self.owned.get(person, [])


def _by_person(rows: list[Json]) -> dict[str, list[str]]:
    """The units each person is named for in the rows of world.json's
    ownerships or residencies, each unit once, in key order."""
    units: dict[str, list[str]] = {}
    for row in rows:
        for person in row["persons"]:
            held = units.setdefault(person, [])
            if row["unit"] not in held:
                held.append(row["unit"])
    return {person: sorted(held) for person, held in units.items()}


def people_of(world: Json) -> People:
    """What a sender is found by, read from world.json."""
    return People(
        persons=sorted(world["persons"], key=_key),
        owned=_by_person(world["ownerships"]),
        lived_in=_by_person(world["residencies"]),
        association_of={unit["key"]: unit["association"] for unit in world["units"]},
    )


def fits(people: People, row: Row, person: str) -> bool:
    """Whether a person is of the kind of sender a row asks for."""
    owned = people.homes(person)
    if row.sender == ONE_HOME:
        return len(owned) == 1 and people.association_of[owned[0]] == row.association
    in_association = [
        unit for unit in owned if people.association_of[unit] == row.association
    ]
    if row.sender == SEVERAL_HOMES:
        return len(in_association) >= 2
    if row.sender == RESIDENT:
        return not owned and any(
            people.association_of[unit] == row.association
            for unit in people.lived_in.get(person, [])
        )
    return False


def _first_sender(
    people: People, row: Row, senders: list[str], homes_of_the_row: list[str]
) -> Json | None:
    """The first person, by key, who fits the row and is not yet a sender
    in the file; and, where the row asks it, whose home is none of the
    homes of the row's senders before them."""
    for person in people.persons:
        key = _key(person)
        if key in senders or not fits(people, row, key):
            continue
        if row.each_of_another_home and any(
            unit in homes_of_the_row for unit in people.homes(key)
        ):
            continue
        return person
    return None


def candidates(facts: Json, asked: list[str]) -> list[str]:
    """The facts an email of an association can ask, in the order of
    `OWNER_FACTS`: those its line of the answer key gives a source and no
    earlier email of the association asked."""
    return [
        name
        for name in OWNER_FACTS
        if facts["facts"][name]["sources"] and name not in asked
    ]


def asks(about: str, fact: str | None) -> list[Json]:
    """The world's own reading of what an email asks."""
    if about == FACT:
        return [{"fact": fact}]
    if about == BOTH:
        return [{"fact": fact}, {"figure": FIGURE_OWED}]
    if about == OWED:
        return [{"figure": FIGURE_OWED}]
    if about == PAYMENT:
        return [{"figure": FIGURE_LATEST_PAYMENT}]
    return [{"nothing": True}]


def email_key(number: int) -> str:
    """The key of the email at a place of the file, counted from 1."""
    return f"owner-mail-{number:03d}"


def _reply_part(fact: Json, documents: dict[str, Json]) -> Json:
    """The one part of a reply of the world: an answer that quotes the
    first source of the fact in the answer key, and that source, named by
    its document's key and its section's number."""
    source = fact["sources"][0]
    document = documents.get(source["document"])
    if document is None or not any(
        section["number"] == source["section"] for section in document["sections"]
    ):
        raise OwnerMailError(
            f"documents.jsonl holds no section {source['section']} of "
            f"{source['document']}, which document-facts.jsonl names: the two "
            "files are not of one world"
        )
    kind: str = document["kind"]
    return {
        "point": None,
        "answer": f'In the {kind.replace("_", " ")}: "{source["text"]}"',
        "sources": [{"document": source["document"], "section": source["section"]}],
    }


# --- The whole file -------------------------------------------------------------


@dataclass(frozen=True)
class Built:
    """What is worked out for one world: the lines of the file, in file
    order, and what was left out, one text each, which names a row of the
    table and no person."""

    lines: list[Json]
    left_out: list[str]


def build(
    world: Json,
    documents: list[Json],
    facts: list[Json],
    rng: random.Random | None = None,
) -> Built:
    """The owners' emails of `world`, whose documents and answer key are
    the lines of documents.jsonl and of document-facts.jsonl. `rng` stands
    in for the stream in a test; left out, the stream is the world's own.

    Raises OwnerMailError where a wording's file is missing or wrong,
    where the address on no record is a person's, where a sender has no
    address, and where the world's files lack something the emails are
    worked out from.
    """
    wordings = load_wordings()
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.OWNER_MAIL_SEED_OFFSET)
        people = people_of(world)
        by_key = {document["key"]: document for document in documents}
        facts_of = {line["association"]: line for line in facts}
        staff_of = {
            assignment["association"]: assignment["staff"]
            for assignment in world["staff_assignments"]
        }
        if any(person["email"] == NO_RECORD_ADDRESS for person in people.persons):
            raise OwnerMailError(
                f"{NO_RECORD_ADDRESS} is on a person's record in world.json"
            )

        emails: list[Json] = []
        left_out: list[str] = []
        senders: list[str] = []
        # The facts the emails of each association have asked so far.
        asked: dict[str, list[str]] = {}
        # The emails the company replied to, each with its fact, and the
        # email it set aside.
        replied: list[tuple[Json, str]] = []
        thanks: Json | None = None
        for row in ROWS:
            homes_of_the_row: list[str] = []
            for place, about in enumerate(row.about, start=1):
                where = (
                    f"row {row.number} of the table, email {place} of "
                    f"{len(row.about)}, from {row.sender}"
                )
                person: Json | None = None
                if row.sender != NO_RECORD:
                    where = f"{where} of {row.association}"
                    person = _first_sender(people, row, senders, homes_of_the_row)
                    if person is None:
                        left_out.append(f"{where}: no sender")
                        continue
                asks_a_fact = about in (FACT, BOTH)
                can_ask: list[str] = []
                if asks_a_fact:
                    if row.association not in facts_of:
                        raise OwnerMailError(
                            f"document-facts.jsonl holds no line of {row.association}"
                        )
                    can_ask = candidates(
                        facts_of[row.association], asked.get(row.association, [])
                    )
                    if not can_ask:
                        left_out.append(f"{where}: no fact")
                        continue

                # The draws of one email, in the spec's order.
                day = rng.randrange(DAYS)
                fact = rng.choice(can_ask) if asks_a_fact else None
                wording = rng.choice(wordings.of[wording_file(about, fact)])
                sentence = rng.choice(wordings.also_owed) if about == BOTH else None

                if person is None:
                    sender, homes = None, []
                    from_address, signature = NO_RECORD_ADDRESS, NO_RECORD_SIGNATURE
                else:
                    if not person["email"]:
                        raise OwnerMailError(
                            f"{_key(person)} has no address in world.json and "
                            "cannot be a sender"
                        )
                    sender, homes = _key(person), people.homes(_key(person))
                    from_address = f"{person['full_name']} <{person['email']}>"
                    signature = person["full_name"]
                    senders.append(sender)
                    homes_of_the_row += homes
                body = wording.body
                if sentence is not None:
                    body = f"{body}\n\n{sentence}"
                line = {
                    "type": EMAIL,
                    "key": email_key(len(emails) + 1),
                    "received_date": day_string(day_offset(FIRST_DAY) + day),
                    "from_address": from_address,
                    "subject": wording.subject,
                    "body": f"{body}\n\n{signature}",
                    "sender": sender,
                    "homes": homes,
                    "asks": asks(about, fact),
                }
                emails.append(line)
                if fact is not None:
                    asked.setdefault(row.association, []).append(fact)
                    if row.number == REPLIED_ROW and len(replied) < REPLIES:
                        replied.append((line, fact))
                if about == THANKS:
                    thanks = line

        replies = [
            {
                "type": REPLY,
                "email": line["key"],
                "association": ROWS[REPLIED_ROW - 1].association,
                "staff": staff_of[ROWS[REPLIED_ROW - 1].association],
                "parts": [
                    _reply_part(
                        facts_of[ROWS[REPLIED_ROW - 1].association]["facts"][fact],
                        by_key,
                    )
                ],
            }
            for line, fact in replied
        ]
        if len(replies) < REPLIES:
            left_out.append(
                f"{REPLIES - len(replies)} of the {REPLIES} replies: row "
                f"{REPLIED_ROW} of the table holds {len(replies)} emails"
            )
        set_aside: list[Json] = []
        if thanks is None:
            left_out.append("the setting aside: the thanks was left out")
        else:
            # The thanks is from an owner of exactly one home.
            (home,) = thanks["homes"]
            set_aside.append(
                {
                    "type": SET_ASIDE,
                    "email": thanks["key"],
                    "reason": SET_ASIDE_REASON,
                    "staff": staff_of[people.association_of[home]],
                }
            )
    except KeyError as exc:
        raise OwnerMailError(
            f"the world's files lack {exc.args[0]!r}, which the owners' emails "
            "are worked out from"
        ) from exc
    return Built(lines=[*emails, *replies, *set_aside], left_out=left_out)


def lines_text(lines: list[Json]) -> str:
    """Lines as the file holds them: one canonical line each."""
    return "".join(dump_line(line) for line in lines)


# --- Files ----------------------------------------------------------------------


def read_world_file(folder: Path) -> Json:
    """world.json in `folder`."""
    path = folder / WORLD_FILE
    if not path.exists():
        raise OwnerMailError(f"{path} does not exist; run generate_world first")
    try:
        world = json.loads(path.read_bytes())
    except ValueError as exc:
        raise OwnerMailError(f"{path} does not parse: {exc}") from exc
    if not isinstance(world, dict):
        raise OwnerMailError(f"{path} does not parse: it is not a JSON object")
    return world


def read_lines(path: Path, made_by: str) -> list[Json]:
    """The lines of a file of one JSON object a line. `made_by` is the
    command that writes the file, named where it is missing."""
    if not path.exists():
        raise OwnerMailError(f"{path} does not exist; run {made_by} first")
    lines = []
    for number, line in enumerate(path.read_bytes().splitlines(), start=1):
        try:
            value = json.loads(line)
        except ValueError as exc:
            raise OwnerMailError(
                f"{path} does not parse at line {number}: {exc}"
            ) from exc
        if not isinstance(value, dict):
            raise OwnerMailError(f"{path} does not parse at line {number}")
        lines.append(value)
    return lines


def build_from(folder: Path) -> tuple[Json, Built]:
    """The world in `folder` and its owners' emails, worked out from the
    three files there."""
    world = read_world_file(folder)
    documents = read_lines(folder / DOCUMENTS_FILE, "build_documents")
    facts = read_lines(folder / FACTS_FILE, "build_documents")
    return world, build(world, documents, facts)


# --- The file -------------------------------------------------------------------


@dataclass(frozen=True)
class OwnerEmailsSummary:
    """What was written: the file, its hash, its counts and what was left
    out. It holds no line of the file, so it can be printed."""

    path: Path
    sha256: str
    # How many lines of each type, in the order of `LINE_TYPES`.
    counts: tuple[int, ...]
    # What the table asks for and this world does not give: a row's email
    # with no sender or no fact, and a reply or the setting aside of an
    # email that was left out.
    left_out: tuple[str, ...]
    # Whether the folder holds the world the hash is pinned for.
    is_pinned_world: bool

    @property
    def lines(self) -> int:
        return sum(self.counts)

    @property
    def is_pinned(self) -> bool:
        """Whether the file is the one the builder reported."""
        return self.sha256 == OWNER_EMAILS_SHA256


def write_owner_emails(folder: Path) -> OwnerEmailsSummary:
    """Write owner-emails.jsonl into `folder` from the world.json,
    documents.jsonl and document-facts.jsonl there, which are read and not
    changed. No other file is touched, and nothing is written where the
    emails cannot be worked out."""
    world, built = build_from(folder)
    text = lines_text(built.lines)
    path = folder / OWNER_EMAILS_FILE
    path.write_text(text, encoding="ascii", newline="\n")
    return OwnerEmailsSummary(
        path=path,
        sha256=hashlib.sha256(text.encode("ascii")).hexdigest(),
        counts=tuple(
            sum(1 for line in built.lines if line["type"] == kind)
            for kind in LINE_TYPES
        ),
        left_out=tuple(built.left_out),
        is_pinned_world=(
            world.get("seed") == PINNED_SEED and world.get("scale") == PINNED_SCALE
        ),
    )
