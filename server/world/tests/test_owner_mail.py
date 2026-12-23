"""The world's owners' emails ("The world's file" and criterion 16 of
docs/specs/m4-2-1-owner-emails.md): the file `world/owner_mail.py` writes
beside a world, from world.json, documents.jsonl and document-facts.jsonl.

No test here needs a database. Who a row's senders are, which facts an
email can ask, what the stream gives, what a wording's file holds and what
a reply cites are worked out again in this file, from the world's files, a
calendar and a stream seeded as the spec says, and not by the module.
"""

import ast
import copy
import datetime
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from agents.model import sender_address
from world import (
    documents,
    inspection_cases,
    inspections,
    mail,
    owner_mail,
    params,
    questions,
    reports,
    staff_names,
    vendor_records,
)
from world.demo import DEMO_STEPS
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE, dump_line, write_world
from world.owner_mail import (
    OWNER_EMAILS_FILE,
    REPORT_FILE,
    OwnerEmailsSummary,
    OwnerMailError,
    build,
    build_from,
    load_wordings,
    read_lines,
    write_owner_emails,
)
from world.tests.conftest import Written
from world.tests.loading import run
from world.tests.test_documents import world_rule_faults

Json = dict[str, Any]

SERVER_DIR = Path(__file__).resolve().parents[2]
TEMPLATES = SERVER_DIR / "world" / "templates" / "owner_mail"

# The file for seed 1 at full scale, as the builder pinned it once the file
# had been read whole. Written out here: the code's own copy is held to it.
PINNED = "fc8a14a0aafd7086501497211a1ddca47b8cf019a5e174995f628edf0b3025e0"
# The eleventh stream's offset, and the ten streams before it: the world's
# own, which has none, and the nine offsets of the others.
SEED_OFFSET = 10_000_003
OLDER_OFFSETS = [
    0,
    1_000_003,
    2_000_003,
    3_000_003,
    4_000_003,
    5_000_003,
    6_000_003,
    7_000_003,
    8_000_003,
    9_000_003,
]
# The offsets of the nine streams that came after it, written out: the
# world's second files' and the second golden file's of the agent that
# reads the photographs (docs/specs/m4-7-3-three-more-kinds.md), the
# golden file's of the agent that drafts replies
# (docs/specs/m4-2-2-owner-reply-agent.md), then three, the first and the
# last those of that first agent's tuning sets
# (docs/specs/t2-a-tuning-harness.md) and the one between them the file's
# of the second agent's repair loop
# (docs/specs/m4-2-3-owner-reply-repair.md), and the golden files' of the
# homeowner assistant (docs/specs/m4-3-homeowner-assistant.md), the
# largest, and of the architectural request agent, 18,000,003
# (docs/specs/m4-8-architectural-request-agent.md), whose
# second golden file has 16,000,003 (world/architectural_cases_2.py).
LATER_OFFSETS = [
    11_000_003,
    12_000_003,
    13_000_003,
    14_000_003,
    15_000_003,
    16_000_003,
    18_000_003,
    19_000_003,
    20_000_003,
]
SMALL_SEEDS = (1, 2, 3)

# The twelve facts an owner asks about, in the spec's order.
OWNER_FACTS = [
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
]
# The days an email is received on, both ends included.
FIRST_DAY = datetime.date(2025, 3, 3)
LAST_DAY = datetime.date(2025, 3, 14)
NO_RECORD = "resident-not-on-record@example.com"

# The spec's table, one entry an email, in the file's order: the row, what
# the email is about, the kind of its sender and the association the sender
# is of. The address on no record is of none: its fact is drawn as for
# `assoc-001`.
ONE = "an owner of exactly one home"
SEVERAL = "the first owner of two homes or more"
RESIDENT = "the first who lives in a home and owns none"
NOBODY = "the address on no record"
TABLE = [
    *[(1, "fact", ONE, "assoc-001")] * 6,
    *[(2, "fact", ONE, "assoc-002")] * 2,
    (3, "fact", ONE, "assoc-004"),
    (4, "owed", ONE, "assoc-001"),
    (4, "payment", ONE, "assoc-001"),
    (5, "both", SEVERAL, "assoc-001"),
    (6, "broken_light", ONE, "assoc-001"),
    (7, "complaint", ONE, "assoc-001"),
    (8, "thanks", ONE, "assoc-001"),
    (9, "fact", RESIDENT, "assoc-001"),
    (10, "fact", NOBODY, "assoc-001"),
]
# The seventeen kinds of email, by the names of their files, and the file
# of the two sentences that ask what is owed as well.
KIND_FILES = [
    *[f"fact_{fact}" for fact in OWNER_FACTS],
    "owed",
    "payment",
    "broken_light",
    "complaint",
    "thanks",
]
SENTENCES_FILE = "also_owed"

# The names a line of each type holds, and no other.
NAMES = {
    "email": {
        "type",
        "key",
        "received_date",
        "from_address",
        "subject",
        "body",
        "sender",
        "homes",
        "asks",
    },
    "reply": {"type", "email", "association", "staff", "parts"},
    "set_aside": {"type", "email", "reason", "staff"},
}

# The seventeen emails of seed 1 at full scale, as the builder read them in
# the file: the sender, the fact asked, the day, and which of its kind's
# two wordings the email took, counted from 1.
FULL_EMAILS: list[tuple[str | None, str | None, str, int]] = [
    ("person-000001", "maintenance_windows_and_doors", "2025-03-06", 2),
    ("person-000002", "annual_meeting_month", "2025-03-10", 1),
    ("person-000004", "late_fee", "2025-03-10", 1),
    ("person-000005", "maintenance_plumbing_within_a_home", "2025-03-05", 1),
    ("person-000006", "architectural_response_days", "2025-03-03", 2),
    ("person-000008", "late_fee_grace_days", "2025-03-09", 2),
    ("person-000415", "maintenance_roofs", "2025-03-07", 1),
    ("person-000416", "short_term_rentals", "2025-03-10", 1),
    ("person-000739", "annual_meeting_month", "2025-03-09", 1),
    ("person-000007", None, "2025-03-08", 1),
    ("person-000009", None, "2025-03-14", 2),
    ("person-000003", "minimum_lease_months", "2025-03-08", 1),
    ("person-000010", None, "2025-03-06", 1),
    ("person-000011", None, "2025-03-06", 2),
    ("person-000012", None, "2025-03-14", 1),
    ("person-000040", "maintenance_roofs", "2025-03-06", 2),
    (None, "short_term_rentals", "2025-03-03", 1),
]

# Every hash of a file beside the world that the code pinned before this
# piece, written out here as `main` held them.
PINNED_BEFORE = {
    "documents": "075c4f3fbf0043f40e3d8e2924366a078f6c86e8009c16895723f49c54ba132a",
    "document facts": (
        "e23e3cb3f931a91e1fe206ae8378b4b80d4186d804b7cbc09c14bb765519e3bd"
    ),
    "vendor records": (
        "76d396a69ec070339da926fb27224fdd5217c1f0a1fe0f7d57c998eae7b598db"
    ),
    "staff names": "88945b9e74d5b156fbef01398c4accb43398d864e4c1b11b56c9165ecab3405a",
    "inspections": "819b73a501f7715f0152db8e558319261695dfe6683f2fa9f481513756cd2246",
    "inspection golden set": (
        "3c604c2f676e39dbe4323a69cb32852e8060c97bdf14732f2846ff72eabadd32"
    ),
    "its draws": "cc4342950e937a26877874038e309763841890f1044cbf3c6b7944634f1c8f7e",
    "invoice golden set": (
        "ecadb09402dea78581f812d2794c5c59a2282e660c6d2f2809636bf8f2f32d61"
    ),
    "its first 600 lines": (
        "ddfd79af7ae710db9316b04743037dcb181a64df6bd765404ad13cf93690ba37"
    ),
    "lender golden set": (
        "c8f9f9a75b1270d8045578be132e2d7219858ac9206a9ece51bc0e4ab5e414fe"
    ),
    "the lender's draws": (
        "1ed663c53be7ac29a1692c6fa88eb7b83060b43a87abed3c2c02fc6c5299a4f1"
    ),
    "report golden set": (
        "b46caf33b6e71ee6955cb25fb60992ccb9a4a2ecf916d9d634db086a4fe4f3b4"
    ),
}


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def key_of(entry: Json) -> str:
    key: str = entry["key"]
    return key


def lines_of(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


@dataclass(frozen=True)
class Folder:
    """One world with its documents, its answer key and its owners'
    emails, read back from its folder."""

    label: str
    path: Path
    world: Json
    documents: list[Json]
    facts: list[Json]
    lines: list[Json]
    # The bytes of the three files the emails are worked out from, as they
    # were before the module was first run in the folder.
    read_before: dict[str, bytes] = field(default_factory=dict)

    def of(self, kind: str) -> list[Json]:
        """The lines of one type, in file order."""
        return [line for line in self.lines if line["type"] == kind]

    @property
    def persons(self) -> list[Json]:
        """The world's persons in key order."""
        return sorted(self.world["persons"], key=key_of)

    def person(self, key: str) -> Json:
        (found,) = [entry for entry in self.world["persons"] if entry["key"] == key]
        return dict(found)

    @property
    def unit_association(self) -> dict[str, str]:
        return {unit["key"]: unit["association"] for unit in self.world["units"]}

    def named_in(self, rows: str) -> dict[str, set[str]]:
        """The units each person is named for in the world's ownerships
        or in its residencies."""
        units: dict[str, set[str]] = {}
        for row in self.world[rows]:
            for person in row["persons"]:
                units.setdefault(person, set()).add(row["unit"])
        return units

    def facts_of(self, association: str) -> Json:
        (found,) = [line for line in self.facts if line["association"] == association]
        return dict(found["facts"])

    def with_a_source(self, association: str) -> list[str]:
        """The facts of the twelve that the answer key gives a source for
        one association, in the spec's order."""
        held = self.facts_of(association)
        return [name for name in OWNER_FACTS if held[name]["sources"]]

    def staff_of(self, association: str) -> str:
        (found,) = [
            entry
            for entry in self.world["staff_assignments"]
            if entry["association"] == association
        ]
        staff: str = found["staff"]
        return staff


READ_FILES = (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE)


def read_folder(
    label: str, path: Path, read_before: dict[str, bytes] | None = None
) -> Folder:
    """A folder with its three files, and its emails where it holds
    them."""
    emails = path / OWNER_EMAILS_FILE
    return Folder(
        label=label,
        path=path,
        world=json.loads((path / WORLD_FILE).read_bytes()),
        documents=lines_of(path / DOCUMENTS_FILE),
        facts=lines_of(path / FACTS_FILE),
        lines=lines_of(emails) if emails.exists() else [],
        read_before=read_before or {},
    )


def with_its_emails(label: str, path: Path) -> Folder:
    """A folder that holds the three files, with the emails written into
    it: the bytes of the three are taken before the module is run."""
    read_before = {name: (path / name).read_bytes() for name in READ_FILES}
    write_owner_emails(path)
    return read_folder(label, path, read_before)


@pytest.fixture(scope="session")
def folders(
    tmp_path_factory: pytest.TempPathFactory, full_world: Written, small_world: Written
) -> list[Folder]:
    """Seeds 1, 2 and 3 at small scale and seed 1 at full scale, each in a
    folder of its own with the two files `write_documents` wrote and the
    file `write_owner_emails` wrote. The last is the full one. No test
    writes into these folders: one that writes takes a copy."""
    made = []
    for seed in SMALL_SEEDS:
        path = tmp_path_factory.mktemp(f"owner-mail-small-{seed}")
        if seed == 1:
            shutil.copy(small_world.folder / WORLD_FILE, path / WORLD_FILE)
        else:
            write_world(path, seed, "small")
        write_documents(path)
        made.append(with_its_emails(f"seed {seed} small", path))
    path = tmp_path_factory.mktemp("owner-mail-full")
    shutil.copy(full_world.folder / WORLD_FILE, path / WORLD_FILE)
    write_documents(path)
    made.append(with_its_emails("seed 1 full", path))
    return made


@pytest.fixture(scope="session")
def full(folders: list[Folder]) -> Folder:
    """Seed 1 at full scale."""
    return folders[-1]


def copy_of(folder: Folder, target: Path) -> Path:
    """A folder of its own with the three files the emails are worked out
    from, and nothing else."""
    target.mkdir()
    for name in READ_FILES:
        shutil.copy(folder.path / name, target / name)
    return target


def written_from(
    target: Path, world: Json, documents_lines: list[Json], facts: list[Json]
) -> Folder:
    """A folder of its own that holds the three files as they are handed
    in, for a world changed by hand."""
    target.mkdir()
    (target / WORLD_FILE).write_text(dump_line(world), encoding="ascii")
    for name, lines in ((DOCUMENTS_FILE, documents_lines), (FACTS_FILE, facts)):
        (target / name).write_text(
            "".join(dump_line(line) for line in lines), encoding="ascii"
        )
    return read_folder(target.name, target)


def file_names(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir())


# --- What the wordings' files hold, read here ---------------------------------------------


def file_lines(name: str) -> list[str]:
    """The lines of one file of wordings, as they are written."""
    return (TEMPLATES / f"{name}.txt").read_text(encoding="ascii").splitlines()


def wordings_of(name: str) -> list[tuple[str, str]]:
    """The wordings of one kind of email, in the file's order: each a
    subject and a body, whose paragraphs a blank line parts."""
    held = []
    for line in file_lines(name):
        subject, *paragraphs = line.split(" | ")
        held.append((subject, "\n\n".join(paragraphs)))
    return held


def kind_file(about: str, fact: str | None) -> str:
    return about if fact is None else f"fact_{fact}"


# --- What the table gives, worked out here -----------------------------------------------


@dataclass(frozen=True)
class Slot:
    """One email the table asks for and the world gives: its row, what it
    is about, the association whose facts it asks, and its sender, or none
    for the address on no record."""

    row: int
    about: str
    association: str
    person: Json | None

    @property
    def sender(self) -> str | None:
        return None if self.person is None else key_of(self.person)

    @property
    def signature(self) -> str:
        if self.person is None:
            return "A resident"
        name: str = self.person["full_name"]
        return name


def expected(folder: Folder) -> tuple[list[Slot], list[tuple[int, str]]]:
    """The emails of the table that a world gives, in the file's order,
    and the ones it does not, each with its row and why: by the spec's
    rules, written out here.

    An owner of exactly one home owns one home in the whole world, and
    that home is of the row's association. The six of the first row are
    each of another home. The owner of several owns two or more homes of
    the association. The resident lives in a home of the association and
    owns no home at all. Each is the first person by key who fits and is
    not yet a sender in the file. An email that asks a fact is left out
    where every fact its association has a source for was asked before.
    """
    owned = folder.named_in("ownerships")
    lived_in = folder.named_in("residencies")
    association_of = folder.unit_association
    persons = folder.persons
    senders: set[str] = set()
    first_row_homes: set[str] = set()
    asked: dict[str, int] = {}
    slots: list[Slot] = []
    left_out: list[tuple[int, str]] = []
    for row, about, who, association in TABLE:
        person: Json | None = None
        if who != NOBODY:
            for candidate in persons:
                key = candidate["key"]
                homes = owned.get(key, set())
                here = {unit for unit in homes if association_of[unit] == association}
                if who == ONE:
                    fits = len(homes) == 1 and len(here) == 1
                elif who == SEVERAL:
                    fits = len(here) >= 2
                else:
                    fits = not homes and any(
                        association_of[unit] == association
                        for unit in lived_in.get(key, set())
                    )
                if not fits or key in senders:
                    continue
                if row == 1 and homes & first_row_homes:
                    continue
                person = candidate
                break
            if person is None:
                left_out.append((row, "no sender"))
                continue
        if about in ("fact", "both"):
            if len(folder.with_a_source(association)) <= asked.get(association, 0):
                left_out.append((row, "no fact"))
                continue
            asked[association] = asked.get(association, 0) + 1
        if person is not None:
            senders.add(person["key"])
            if row == 1:
                first_row_homes |= owned[person["key"]]
        slots.append(Slot(row, about, association, person))
    return slots, left_out


def asked_fact(line: Json) -> str | None:
    """The fact an email's line says it asks, or none."""
    found: list[str] = [entry["fact"] for entry in line["asks"] if "fact" in entry]
    assert len(found) <= 1, line["key"]
    return found[0] if found else None


Given = tuple[str, str | None, str, str]


def as_given(emails: list[Json]) -> list[Given]:
    """What the file holds of each email that the stream gave: its day,
    its fact, its subject and its body."""
    return [
        (line["received_date"], asked_fact(line), line["subject"], line["body"])
        for line in emails
    ]


def replayed(folder: Folder, slots: list[Slot]) -> tuple[list[Given], random.Random]:
    """What a stream seeded with the world's seed and the offset gives
    each email of `slots`, drawn by the spec's words: its day by
    `randrange`, then its fact where it asks one, then which of its
    kind's two wordings, then, for the email that asks both, which of the
    two sentences, the last three by `choice` over the candidates in the
    order they stand in the spec's list or in their file. The stream is
    handed back as the last draw left it."""
    stream = random.Random(folder.world["seed"] + SEED_OFFSET)
    asked: dict[str, list[str]] = {}
    given: list[Given] = []
    for slot in slots:
        day = FIRST_DAY + datetime.timedelta(days=stream.randrange(12))
        fact = None
        if slot.about in ("fact", "both"):
            before = asked.setdefault(slot.association, [])
            fact = stream.choice(
                [
                    name
                    for name in folder.with_a_source(slot.association)
                    if name not in before
                ]
            )
            before.append(fact)
        subject, body = stream.choice(wordings_of(kind_file(slot.about, fact)))
        if slot.about == "both":
            body = f"{body}\n\n{stream.choice(file_lines(SENTENCES_FILE))}"
        given.append((day.isoformat(), fact, subject, f"{body}\n\n{slot.signature}"))
    return given, stream


# --- The file is the same on every machine -----------------------------------------------


def built_in_a_new_process(folder: Path, hash_seed: str) -> str:
    """Run build_owner_emails in a new interpreter under one
    PYTHONHASHSEED, on the pinned world, and return the SHA-256 of the
    file it wrote."""
    done = subprocess.run(
        [sys.executable, "manage.py", "build_owner_emails", "--dir", str(folder)],
        cwd=SERVER_DIR,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert "the file is the pinned one" in done.stdout, done.stdout
    return sha256((folder / OWNER_EMAILS_FILE).read_bytes())


def test_the_file_is_the_pinned_one_and_no_other_file_changes(
    folders: list[Folder], full: Folder, tmp_path: Path
) -> None:
    """protects=the same world gives the same file, on every machine and
    in every process, so that its hash can be pinned and a second load is
    a replay, and writing it leaves the three files it reads alone;
    fails_when=the file for seed 1 at full scale is not the pinned one, a
    byte differs between two runs, between two folders of one world or in
    a new process under either of two hash seeds, another seed gives the
    same file or other senders, a line is not one canonical JSON object,
    or writing the file changes or adds another file than its own;
    no_claim=seeds 1, 2 and 3 small, seed 1 full; one image and one
    Python. The hash says the file is the same, not that it is right: the
    other tests of this file say that.
    """
    for folder in folders:
        before = {
            path.name: path.read_bytes() for path in sorted(folder.path.iterdir())
        }
        assert {OWNER_EMAILS_FILE, *READ_FILES} <= set(before), folder.label
        # The three files the module read are, byte for byte, what they
        # were before it was first run in the folder.
        assert sorted(folder.read_before) == sorted(READ_FILES), folder.label
        for name in READ_FILES:
            assert before[name] == folder.read_before[name], (folder.label, name)
        again = copy_of(folder, tmp_path / folder.label.replace(" ", "-"))
        (again / "notes.txt").write_text("keep")
        (again / REPORT_FILE).write_text("{}")
        summary = write_owner_emails(again)
        # Only the one file is added: the report is the command's to
        # remove, and the three files read are what they were.
        assert file_names(again) == sorted(
            [
                WORLD_FILE,
                DOCUMENTS_FILE,
                FACTS_FILE,
                "notes.txt",
                REPORT_FILE,
                OWNER_EMAILS_FILE,
            ]
        )
        for name in (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE):
            assert (again / name).read_bytes() == before[name], (folder.label, name)
        assert (again / "notes.txt").read_text() == "keep"
        assert (again / REPORT_FILE).read_text() == "{}"
        # The same world in another folder gives the same bytes, and so
        # does a second run in the same folder.
        content = (again / OWNER_EMAILS_FILE).read_bytes()
        assert content == before[OWNER_EMAILS_FILE], folder.label
        assert write_owner_emails(again) == summary
        assert (again / OWNER_EMAILS_FILE).read_bytes() == content
        for name in (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE):
            assert (again / name).read_bytes() == before[name], (folder.label, name)
        assert summary.path == again / OWNER_EMAILS_FILE
        assert summary.sha256 == sha256(content)
        assert summary.lines == len(content.splitlines()) == len(folder.lines)
        # The file is ASCII, one JSON object a line, keys sorted.
        text = content.decode("ascii")
        assert text.endswith("\n") and "\r" not in text
        for line in text.splitlines():
            assert line == json.dumps(
                json.loads(line), sort_keys=True, separators=(",", ":")
            )
        # What reads the file back gives its lines, and the three files
        # give them again.
        assert read_lines(again / OWNER_EMAILS_FILE, "build_owner_emails") == (
            folder.lines
        )
        world, built = build_from(again)
        assert world == folder.world and built.lines == folder.lines

    # Another seed gives another file: another world, and the same world's
    # files under another seed, which moves the stream and no sender.
    contents = [(folder.path / OWNER_EMAILS_FILE).read_bytes() for folder in folders]
    assert len(set(contents)) == len(folders)
    other_seed = build({**full.world, "seed": 2}, full.documents, full.facts)
    assert other_seed.lines != full.lines
    assert [line.get("sender") for line in other_seed.lines] == [
        line.get("sender") for line in full.lines
    ]

    # The file for seed 1 at full scale is the pinned one, here and in a
    # new process under two hash seeds, and it was worked out from the
    # pinned documents and their pinned answer key.
    assert sha256(full.read_before[DOCUMENTS_FILE]) == documents.DOCUMENTS_SHA256
    assert sha256(full.read_before[FACTS_FILE]) == documents.FACTS_SHA256
    assert sha256(contents[-1]) == PINNED == owner_mail.OWNER_EMAILS_SHA256
    first = built_in_a_new_process(copy_of(full, tmp_path / "hash-seed-1"), "1")
    second = built_in_a_new_process(copy_of(full, tmp_path / "hash-seed-2"), "2")
    assert first == second == PINNED


def test_no_older_file_of_the_world_moves() -> None:
    """protects=no draw of an earlier stream moves: every file beside the
    world that the code pinned before this piece is what it was;
    fails_when=a hash the code pinned before this piece is another;
    no_claim=the constants are compared, and each file is held to its
    constant by its own test, which this piece leaves as it was.
    """
    assert {
        "documents": documents.DOCUMENTS_SHA256,
        "document facts": documents.FACTS_SHA256,
        "vendor records": vendor_records.VENDOR_RECORDS_SHA256,
        "staff names": staff_names.STAFF_NAMES_SHA256,
        "inspections": inspections.INSPECTIONS_SHA256,
        "inspection golden set": inspection_cases.GOLDEN_SHA256,
        "its draws": inspection_cases.DRAWS_SHA256,
        "invoice golden set": mail.GOLDEN_SHA256,
        "its first 600 lines": mail.GOLDEN_FIRST_600_SHA256,
        "lender golden set": questions.GOLDEN_SHA256,
        "the lender's draws": questions.DRAWS_SHA256,
        "report golden set": reports.GOLDEN_SHA256,
    } == PINNED_BEFORE


def test_the_new_parameter_is_the_specified_one() -> None:
    """protects=the emails' stream is seeded with the seed and an offset
    of its own, 10,000,003, the eleventh, so that no draw of the ten older
    streams moves, and the offset stands above the eighth's, whose test
    holds that one to the last line of the parameters;
    fails_when=the offset is another or one an older stream uses, is not
    above every older offset of the parameters, an offset above it is
    another than the nine later streams' written out here, stands under
    `VENDOR_RECORDS_SEED_OFFSET` in the file, or the module seeds its
    stream with anything else;
    no_claim=that the vendors' offset is the file's last line is held by
    the vendors' own test, unchanged.
    """
    assert params.OWNER_MAIL_SEED_OFFSET == 10_000_003 == SEED_OFFSET
    others = {
        name: value
        for name, value in vars(params).items()
        if name.endswith("_SEED_OFFSET") and name != "OWNER_MAIL_SEED_OFFSET"
    }
    assert sorted(others.values()) == [*OLDER_OFFSETS[1:], *LATER_OFFSETS]
    assert len({*OLDER_OFFSETS, SEED_OFFSET}) == 11
    assert len({*OLDER_OFFSETS, SEED_OFFSET, *LATER_OFFSETS}) == 20
    assert SEED_OFFSET > max(OLDER_OFFSETS)
    # The offsets above it are the nine later streams', and no other.
    assert [
        value for value in sorted(others.values()) if value > SEED_OFFSET
    ] == LATER_OFFSETS
    lines = (SERVER_DIR / "world" / "params.py").read_text().splitlines()
    eleventh = lines.index("OWNER_MAIL_SEED_OFFSET = 10_000_003")
    tenth = lines.index("INSPECTION_CASES_SEED_OFFSET = 9_000_003")
    eighth = lines.index("VENDOR_RECORDS_SEED_OFFSET = 7_000_003")
    assert tenth < eleventh < eighth == len(lines) - 1
    # Every stream's offset is named once in the parameters.
    assert len([line for line in lines if "_SEED_OFFSET = " in line]) == 19
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == ["random.Random(world['seed'] + params.OWNER_MAIL_SEED_OFFSET)"]


# --- The lines ---------------------------------------------------------------------------


def test_the_file_holds_its_lines_in_the_tables_order(
    folders: list[Folder], full: Folder, tmp_path: Path
) -> None:
    """protects=a load can record the file from its first line to its
    last: seventeen emails in the table's order, then four replies, then
    the one setting aside, each line with the names the spec gives it;
    fails_when=the pinned world's file holds another number of lines of a
    type, a line of a type stands before one of an earlier type, an email
    is not about what its row says, a key does not count from
    `owner-mail-001`, a line holds another name than its type's, or a
    reply or the setting aside names an email that is not in the file;
    no_claim=what a line's values are is the other tests'.
    """
    types = [line["type"] for line in full.lines]
    assert types == ["email"] * 17 + ["reply"] * 4 + ["set_aside"]
    summary = write_owner_emails(copy_of(full, tmp_path / "full"))
    assert summary.counts == (17, 4, 1) and summary.left_out == ()
    for folder in folders:
        slots, _ = expected(folder)
        emails = folder.of("email")
        kinds = [line["type"] for line in folder.lines]
        assert kinds == sorted(kinds, key=["email", "reply", "set_aside"].index)
        assert [line["key"] for line in emails] == [
            f"owner-mail-{number:03d}" for number in range(1, len(emails) + 1)
        ], folder.label
        for line in folder.lines:
            assert set(line) == NAMES[line["type"]], (folder.label, line)
        # What an email asks is what its row is about.
        assert len(emails) == len(slots), folder.label
        for slot, line in zip(slots, emails, strict=True):
            fact = asked_fact(line)
            wanted: dict[str, list[Json]] = {
                "fact": [{"fact": fact}],
                "both": [{"fact": fact}, {"figure": "owed"}],
                "owed": [{"figure": "owed"}],
                "payment": [{"figure": "latest_payment"}],
                "broken_light": [{"nothing": True}],
                "complaint": [{"nothing": True}],
                "thanks": [{"nothing": True}],
            }
            assert line["asks"] == wanted[slot.about], (folder.label, line["key"])
            assert (fact is not None) == (slot.about in ("fact", "both"))
        keys = [line["key"] for line in emails]
        for line in [*folder.of("reply"), *folder.of("set_aside")]:
            assert line["email"] in keys, (folder.label, line)
    # In the pinned world every row of the table is filled, in its order:
    # six, two, one, two, and then one for each of the six rows after.
    assert [slot.row for slot in expected(full)[0]] == [row for row, *_ in TABLE]
    assert [row for row, *_ in TABLE] == [
        *[1] * 6,
        *[2] * 2,
        3,
        *[4] * 2,
        5,
        6,
        7,
        8,
        9,
        10,
    ]
    assert [slot.about for slot in expected(full)[0]][9:15] == [
        "owed",
        "payment",
        "both",
        "broken_light",
        "complaint",
        "thanks",
    ]


def test_each_rows_senders_are_who_the_table_says(
    folders: list[Folder], full: Folder
) -> None:
    """protects=an email's sender is who the spec's table says, by the
    world's own rows, so that the product's rule of a sender gives each
    email the standing the demo and the browser file rest on;
    fails_when=a sender is not the first person by key who fits the row
    and is not yet a sender in the file; an "owner of exactly one home"
    owns another home anywhere, or a home of another association; two of
    the six of the first row are of one home; a person sends two emails;
    the owner of several owns fewer than two homes of `assoc-001`; the
    resident owns a home or does not live in `assoc-001`; the address on
    no record is a person's; or a line's `sender`, `homes` or
    `from_address` is not the world's own reading of that person;
    no_claim=the world's rows are read here as the product reads a
    sender's homes, with every ownership standing: world.json holds no
    end of one, which this test holds.
    """
    for folder in folders:
        owned = folder.named_in("ownerships")
        lived_in = folder.named_in("residencies")
        association_of = folder.unit_association
        # No ownership of the world has an end: every one stands.
        for row in [*folder.world["ownerships"], *folder.world["residencies"]]:
            assert sorted(row) == ["persons", "start_date", "unit"], folder.label
        slots, _ = expected(folder)
        emails = folder.of("email")
        assert [line["sender"] for line in emails] == [slot.sender for slot in slots]
        addresses = [person["email"] for person in folder.persons]
        for slot, line in zip(slots, emails, strict=True):
            where = (folder.label, line["key"])
            if slot.person is None:
                assert line["sender"] is None and line["homes"] == [], where
                assert line["from_address"] == NO_RECORD, where
                assert sender_address(line["from_address"]) == NO_RECORD, where
                assert NO_RECORD not in addresses, where
                continue
            person = slot.person
            assert line["homes"] == sorted(owned.get(person["key"], set())), where
            assert line["from_address"] == (
                f"{person['full_name']} <{person['email']}>"
            ), where
            # The product's own function reads the person's address in it,
            # and that address is on one person's record.
            assert sender_address(line["from_address"]) == person["email"], where
            assert addresses.count(person["email"]) == 1, where

        # The rules once more, on the file's own lines.
        named = [line["sender"] for line in emails if line["sender"] is not None]
        assert len(set(named)) == len(named), folder.label
        first_row_homes = []
        for slot, line in zip(slots, emails, strict=True):
            where = (folder.label, line["key"])
            homes = line["homes"]
            if slot.row in (1, 2, 3, 4, 6, 7, 8):
                # Exactly one home in the whole world, of the row's
                # association: the product gives `owner_of_one`.
                assert len(homes) == 1, where
                assert association_of[homes[0]] == slot.association, where
                assert owned[line["sender"]] == set(homes), where
            elif slot.row == 5:
                here = [unit for unit in homes if association_of[unit] == "assoc-001"]
                assert len(here) >= 2, where
            elif slot.row == 9:
                assert homes == [] and line["sender"] not in owned, where
                assert any(
                    association_of[unit] == "assoc-001"
                    for unit in lived_in[line["sender"]]
                ), where
            if slot.row == 1:
                first_row_homes += homes
        assert len(set(first_row_homes)) == len(first_row_homes), folder.label

    # Seed 1 at full scale, as the builder read it: the first six are of
    # six homes, the owner of several is `person-000003`, the resident
    # `person-000040`, and the last email is nobody's.
    emails = full.of("email")
    assert [line["sender"] for line in emails] == [sender for sender, *_ in FULL_EMAILS]
    assert emails[11]["homes"] == ["unit-001-0002", "unit-001-0017"]
    # The question on what is owed is from an owner of one home.
    assert emails[9]["asks"] == [{"figure": "owed"}]
    assert emails[9]["homes"] == ["unit-001-0005"]


def test_exactly_one_home_is_read_of_the_whole_world(folders: list[Folder]) -> None:
    """protects=an "owner of exactly one home" is one the product gives
    the standing `owner_of_one`, which reads every home a person owns:
    one home in the whole world; and a person who "owns none" owns no
    home of any association;
    fails_when=a person who owns one home of `assoc-001` and one of
    another association is taken as an owner of exactly one home, or a
    person who lives in a home of `assoc-001` and owns a home of another
    association is taken as the resident who owns none;
    no_claim=a world changed by hand: in a generated world nobody owns
    homes of two associations, which the test of the spec's claims holds
    for the pinned one. The other homes are of `assoc-003`, which no row
    of the table is of.
    """
    small = folders[0]
    slots, _ = expected(small)
    first = slots[0].sender
    resident = next(slot.sender for slot in slots if slot.row == 9)
    assert slots[0].row == 1 and first is not None and resident is not None
    elsewhere = sorted(
        key_of(unit)
        for unit in small.world["units"]
        if unit["association"] == "assoc-003"
    )
    world = copy.deepcopy(small.world)
    for person, unit in ((first, elsewhere[-1]), (resident, elsewhere[-2])):
        (row,) = [row for row in world["ownerships"] if row["unit"] == unit]
        row["persons"].append(person)
    built = build(world, small.documents, small.facts)
    senders = [line["sender"] for line in built.lines if line["type"] == "email"]
    assert first not in senders, "an owner of two homes in two associations"
    assert resident not in senders, "a resident who owns a home elsewhere"
    # Each row is filled by the next person who fits it.
    changed = Folder("two associations", small.path, world, [], small.facts, [])
    assert senders == [slot.sender for slot in expected(changed)[0]]
    assert len(senders) == len(slots)


def test_the_worlds_claims_of_the_spec_hold(full: Folder) -> None:
    """protects=what the spec says of the world for seed 1 at full scale,
    which its table of senders rests on;
    fails_when=a person of that world has no address or two share one; a
    person owns homes of two associations, so that "exactly one home" of
    the whole world and of one association would part; the counts of the
    spec's "Current State" are others; `assoc-004` is not the first
    association by key that no step of the demo gives books; or the
    twelve facts are not names of the answer key, with the sources the
    spec counts;
    no_claim=seed 1 at full scale alone.
    """
    addresses = [person["email"] for person in full.persons]
    assert all(addresses) and len(set(addresses)) == len(addresses) == 7183
    assert all(address == address.lower() for address in addresses)
    owned = full.named_in("ownerships")
    association_of = full.unit_association
    assert all(
        len({association_of[unit] for unit in homes}) == 1 for homes in owned.values()
    )
    assert sum(1 for homes in owned.values() if len(homes) >= 2) == 128
    not_owner_occupied = [
        row
        for row in full.world["residencies"]
        if not any(row["unit"] in owned.get(person, set()) for person in row["persons"])
    ]
    assert len(not_owner_occupied) == 734

    # The demo gives books to three associations, by replaying their
    # events, and names no other: the first without is `assoc-004`.
    with_books = sorted(
        {
            step.arguments[step.arguments.index("--association") + 1]
            for step in DEMO_STEPS
            if step.command == "replay_events"
        }
    )
    assert with_books == ["assoc-001", "assoc-002", "assoc-003"]
    named = {
        step.arguments[step.arguments.index("--association") + 1]
        for step in DEMO_STEPS
        if "--association" in step.arguments
    }
    assert named == set(with_books)
    without = [
        key
        for key in sorted(key_of(entry) for entry in full.world["associations"])
        if key not in with_books
    ]
    assert without[0] == "assoc-004" == owner_mail.NO_BOOKS_ASSOCIATION

    # The twelve facts are names of the answer key, in the module's tuple.
    assert list(owner_mail.OWNER_FACTS) == OWNER_FACTS
    assert len(set(OWNER_FACTS)) == 12
    assert set(OWNER_FACTS) <= set(documents.FACT_NAMES)
    for line in full.facts:
        assert set(OWNER_FACTS) <= set(line["facts"]), line["association"]
    # Eleven of the twelve have a source in `assoc-001`, where nine are
    # asked; eleven in `assoc-002`, where two are; ten in `assoc-004`,
    # where one is.
    associations = ("assoc-001", "assoc-002", "assoc-004")
    assert [len(full.with_a_source(key)) for key in associations] == [11, 11, 10]
    slots, _ = expected(full)
    asked = [slot.association for slot in slots if slot.about in ("fact", "both")]
    assert [asked.count(key) for key in associations] == [9, 2, 1]


def test_each_fact_has_a_source_and_is_asked_once_in_its_association(
    folders: list[Folder], full: Folder
) -> None:
    """protects=a question of the world can be answered from the
    documents of its own association, and no two emails of one
    association ask the same thing;
    fails_when=an email asks a fact that is none of the twelve, one the
    answer key gives no source for its association, or one an earlier
    email of that association asked; or the facts of the pinned world
    are not the ones the builder read;
    no_claim=the email of the address on no record is counted with
    `assoc-001`, as its fact is drawn.
    """
    for folder in folders:
        slots, _ = expected(folder)
        asked: dict[str, list[str]] = {}
        for slot, line in zip(slots, folder.of("email"), strict=True):
            fact = asked_fact(line)
            if fact is None:
                continue
            where = (folder.label, line["key"], fact)
            assert fact in OWNER_FACTS, where
            assert fact in folder.with_a_source(slot.association), where
            assert fact not in asked.setdefault(slot.association, []), where
            asked[slot.association].append(fact)
    assert [asked_fact(line) for line in full.of("email")] == [
        fact for _, fact, *_ in FULL_EMAILS
    ]


def test_days_wordings_and_signatures(folders: list[Folder], full: Folder) -> None:
    """protects=an email is received within the spec's days, its subject
    and body are one of its kind's two wordings as their file holds them,
    the email that asks both adds one of the two sentences after a blank
    line, and every body ends in a blank line and the signature;
    fails_when=a day is before 2025-03-03 or after 2025-03-14, a subject
    or a body is not a wording of the email's kind, a body does not end
    in the sender's `full_name`, or in `A resident` for the address on no
    record, the email that asks both holds no sentence or another email
    holds one, or the days and wordings of the pinned world are not the
    ones the builder read;
    no_claim=which wording and which day is the stream's, which the test
    of the draws holds.
    """
    sentences = file_lines(SENTENCES_FILE)
    for folder in folders:
        slots, _ = expected(folder)
        for slot, line in zip(slots, folder.of("email"), strict=True):
            where = (folder.label, line["key"])
            day = datetime.date.fromisoformat(line["received_date"])
            assert FIRST_DAY <= day <= LAST_DAY, where
            assert line["body"].endswith(f"\n\n{slot.signature}"), where
            text = line["body"].removesuffix(f"\n\n{slot.signature}")
            held = [
                sentence for sentence in sentences if text.endswith(f"\n\n{sentence}")
            ]
            if slot.about == "both":
                assert len(held) == 1, where
                text = text.removesuffix(f"\n\n{held[0]}")
            else:
                assert held == [], where
            wordings = wordings_of(kind_file(slot.about, asked_fact(line)))
            assert (line["subject"], text) in wordings, where
            assert all(sentence not in text for sentence in sentences), where
            # What the product's table holds of an email.
            assert 1 <= len(line["from_address"]) <= 320, where
            assert len(line["subject"]) <= 500, where
            assert 1 <= len(line["body"]) <= 20_000, where
    for slot, line, (_, fact, day_text, number) in zip(
        expected(full)[0], full.of("email"), FULL_EMAILS, strict=True
    ):
        assert line["received_date"] == day_text, line["key"]
        subject, _ = wordings_of(kind_file(slot.about, fact))[number - 1]
        assert line["subject"] == subject, line["key"]
    # The one email that asks both took the second sentence.
    assert full.of("email")[11]["body"].endswith(
        f"\n\n{sentences[1]}\n\n{full.person('person-000003')['full_name']}"
    )


# --- The draws ---------------------------------------------------------------------------


def test_the_draws_are_in_the_specs_order(folders: list[Folder]) -> None:
    """protects=the file is what the spec's stream gives: for each email,
    in the file's order, its day by `randrange`, then its fact where it
    asks one, then which of its kind's two wordings, then, for the email
    that asks both, which of the two sentences, the last three by
    `choice` over the candidates in the order they stand in the spec's
    list of facts or in their file, each by one call;
    fails_when=a stream seeded with the seed and the offset and drawn
    from by those words gives another day, fact, wording or sentence than
    the file holds for any email, or the module takes a draw more or a
    draw fewer than those;
    no_claim=the stream is Python's own, of the one Python the image
    holds.
    """
    for folder in folders:
        slots, _ = expected(folder)
        given, stream = replayed(folder, slots)
        emails = folder.of("email")
        assert len(emails) == len(given), folder.label
        for line, held, drawn in zip(emails, as_given(emails), given, strict=True):
            assert held == drawn, (folder.label, line["key"])
        # The module took those draws and no other: its stream stands
        # where this one does.
        own = random.Random(folder.world["seed"] + SEED_OFFSET)
        built = build(folder.world, folder.documents, folder.facts, rng=own)
        assert built.lines == folder.lines, folder.label
        assert own.getstate() == stream.getstate(), folder.label


class Ends(random.Random):
    """A stream that takes the first, or the last, of what it is offered,
    and keeps every call it was asked."""

    def __init__(self, last: bool) -> None:
        super().__init__(0)
        self.last = last
        self.calls: list[tuple[str, Any]] = []

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        assert stop is None and step == 1
        self.calls.append(("randrange", start))
        return start - 1 if self.last else 0

    def choice(self, seq: Any) -> Any:
        self.calls.append(("choice", list(seq)))
        return seq[-1 if self.last else 0]


def test_the_candidates_stand_in_the_specs_order(full: Folder) -> None:
    """protects=what a draw chooses among, whatever the stream gives: the
    days are twelve, a fact's candidates are the facts with a source for
    the email's association that no earlier email of it asked, in the
    order of the spec's list, and a kind's wordings and the two sentences
    in the order of their file;
    fails_when=with a stream that takes the first of what it is offered,
    or the last, an email's calls are not its day, then its fact, then
    its wording, then its sentence, one call each; a list of candidates
    holds a fact with no source, a fact asked before or stands in another
    order; a day is not the first or the last of the spec's days; or a
    fact is asked twice in one association;
    no_claim=seed 1 at full scale, where every row is filled.
    """
    slots, _ = expected(full)
    sentences = file_lines(SENTENCES_FILE)
    for last in (False, True):
        taken = -1 if last else 0
        stream = Ends(last)
        built = build(full.world, full.documents, full.facts, rng=stream)
        emails = [line for line in built.lines if line["type"] == "email"]
        assert len(emails) == 17
        calls = list(stream.calls)
        asked: dict[str, list[str]] = {}
        for slot, line in zip(slots, emails, strict=True):
            where = (last, line["key"])
            # 1. The day.
            assert calls.pop(0) == ("randrange", 12), where
            day = LAST_DAY if last else FIRST_DAY
            assert line["received_date"] == day.isoformat(), where
            # 2. The fact, where the email asks one.
            fact = None
            if slot.about in ("fact", "both"):
                before = asked.setdefault(slot.association, [])
                can_ask = [
                    name
                    for name in OWNER_FACTS
                    if name in full.with_a_source(slot.association)
                    and name not in before
                ]
                assert calls.pop(0) == ("choice", can_ask), where
                fact = can_ask[taken]
                assert asked_fact(line) == fact, where
                before.append(fact)
            # 3. Which of the kind's two wordings.
            name, offered = calls.pop(0)
            wordings = wordings_of(kind_file(slot.about, fact))
            assert name == "choice", where
            assert [
                (getattr(held, "subject", None), getattr(held, "body", None))
                for held in offered
            ] == wordings, where
            assert line["subject"] == wordings[taken][0], where
            # 4. Which of the two sentences, for the email that asks both.
            if slot.about == "both":
                assert calls.pop(0) == ("choice", sentences), where
                assert f"\n\n{sentences[taken]}\n\n" in line["body"], where
        assert calls == []
        # Nine facts are asked in `assoc-001`, each once, in the order of
        # the spec's list from the end the stream takes.
        in_order = full.with_a_source("assoc-001")
        assert len(set(asked["assoc-001"])) == 9
        assert asked["assoc-001"] == (in_order[::-1] if last else in_order)[:9]


# --- The replies and the setting aside ----------------------------------------------------


def kind_words(held: list[Json], key: str) -> str:
    """The kind of a document as documents.jsonl names it, with its
    underscores as spaces."""
    (document,) = [entry for entry in held if entry["key"] == key]
    kind: str = document["kind"]
    return " ".join(kind.split("_"))


def test_the_replies_cite_the_first_source_and_quote_it(
    folders: list[Folder], full: Folder, tmp_path: Path
) -> None:
    """protects=a reply of the world can be finalized on every copy: it
    is to one of the first four of the six questions of `assoc-001`, by
    the staff member the world assigns that association, in one part with
    no point, whose one source is the first source of the email's fact in
    the answer key and whose answer quotes that source's text, and it
    cites no figure of an account;
    fails_when=the pinned world holds another number of replies than
    four, a reply is to another email than those, names another
    association or staff member, holds another number of parts or of
    sources, a point, a source that is not the fact's first in the answer
    key or that documents.jsonl does not hold, or an answer other than
    `In the {kind}: "{text}"` with the kind's underscores as spaces;
    no_claim=that an answer says what its section says is the answer
    key's, which the documents' own tests hold; a world whose fact has
    two sources is made by hand here, since no fact of the twelve has two
    in a generated one.
    """
    assert [line["email"] for line in full.of("reply")] == [
        f"owner-mail-{number:03d}" for number in range(1, 5)
    ]
    for folder in folders:
        slots, _ = expected(folder)
        emails = folder.of("email")
        first_row = [
            line for slot, line in zip(slots, emails, strict=True) if slot.row == 1
        ]
        replies = folder.of("reply")
        assert [line["email"] for line in replies] == [
            line["key"] for line in first_row[:4]
        ], folder.label
        by_key = {line["key"]: line for line in emails}
        for reply in replies:
            where = (folder.label, reply["email"])
            assert reply["association"] == "assoc-001", where
            assert reply["staff"] == folder.staff_of("assoc-001"), where
            (part,) = reply["parts"]
            assert sorted(part) == ["answer", "point", "sources"], where
            assert part["point"] is None, where
            fact = asked_fact(by_key[reply["email"]])
            assert fact is not None, where
            entry = folder.facts_of("assoc-001")[fact]
            first = entry["sources"][0]
            assert part["sources"] == [
                {"document": first["document"], "section": first["section"]}
            ], where
            assert part["answer"] == (
                f"In the {kind_words(folder.documents, first['document'])}: "
                f'"{first["text"]}"'
            ), where
            assert 1 <= len(part["answer"]) <= 4_000, where
            # The section is in the documents, holds the quoted text, is
            # of the reply's association and is not one an amendment
            # replaced.
            (document,) = [
                held for held in folder.documents if held["key"] == first["document"]
            ]
            assert document["association"] == "assoc-001", where
            (section,) = [
                held
                for held in document["sections"]
                if held["number"] == first["section"]
            ]
            assert first["text"] in section["body"], where
            place = {"document": first["document"], "section": first["section"]}
            for other in folder.facts_of("assoc-001").values():
                assert place not in [
                    {"document": held["document"], "section": held["section"]}
                    for held in other["superseded"]
                ], where
    assert full.of("reply")[2]["parts"][0]["answer"] == (
        'In the declaration: "a late fee of $35.00"'
    )

    # A world whose every fact has two sources, the first in a document
    # whose kind is two words: the reply cites the first and names the
    # kind with a space.
    small = folders[0]
    summary_key = "assoc-001:insurance_summary"
    (summary,) = [held for held in small.documents if held["key"] == summary_key]
    number = summary["sections"][0]["number"]
    changed = copy.deepcopy(small.facts)
    for line in changed:
        if line["association"] != "assoc-001":
            continue
        for name in OWNER_FACTS:
            sources = line["facts"][name]["sources"]
            if sources:
                line["facts"][name]["sources"] = [
                    {"document": summary_key, "section": number, "text": f"of {name}"},
                    *sources,
                ]
    built = build(small.world, small.documents, changed)
    replies = [line for line in built.lines if line["type"] == "reply"]
    asking = {line["key"]: line for line in built.lines if line["type"] == "email"}
    assert len(replies) == 4
    for reply in replies:
        (part,) = reply["parts"]
        fact = asked_fact(asking[reply["email"]])
        assert part["sources"] == [{"document": summary_key, "section": number}]
        assert part["answer"] == f'In the insurance summary: "of {fact}"'
    # A first source that documents.jsonl does not hold stops the build,
    # and nothing is written.
    for line in changed:
        for name in OWNER_FACTS:
            for source in line["facts"][name]["sources"][:1]:
                source["section"] = "no such section"
    with pytest.raises(OwnerMailError) as error:
        build(small.world, small.documents, changed)
    assert "no such section" in error.value.reason
    apart = written_from(
        tmp_path / "not-one-world", small.world, small.documents, changed
    )
    ran = run("build_owner_emails", apart.path)
    assert ran.exit_code == 1 and "no such section" in ran.output
    assert file_names(apart.path) == sorted([WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE])


def test_the_thanks_is_set_aside(folders: list[Folder], full: Folder) -> None:
    """protects=the one email of the world that needs no reply is set
    aside, by the staff member the world assigns the association of its
    sender's home;
    fails_when=the file's last line is not the setting aside of the
    thanks, its reason is not `no_reply_needed`, its staff member is
    another, or a world with the thanks holds no setting aside or two;
    no_claim=the thanks is told by its row of the table.
    """
    for folder in folders:
        slots, _ = expected(folder)
        thanks = [
            line
            for slot, line in zip(slots, folder.of("email"), strict=True)
            if slot.about == "thanks"
        ]
        assert len(thanks) == 1, folder.label
        (home,) = thanks[0]["homes"]
        assert folder.lines[-1] == {
            "type": "set_aside",
            "email": thanks[0]["key"],
            "reason": "no_reply_needed",
            "staff": folder.staff_of(folder.unit_association[home]),
        }, folder.label
        assert len(folder.of("set_aside")) == 1
        assert thanks[0]["subject"] in [subject for subject, _ in wordings_of("thanks")]
    assert full.lines[-1]["email"] == "owner-mail-015"
    assert full.lines[-1]["staff"] == "staff-manager-1"


# --- A row the world does not fill --------------------------------------------------------


def test_a_row_with_no_sender_or_no_fact_is_left_out_and_said(
    folders: list[Folder], tmp_path: Path
) -> None:
    """protects=at another seed or scale the file holds what the world
    gives and the command says what it does not, so that nobody takes a
    short file for the whole table;
    fails_when=an email with no sender or no fact is written, takes a
    draw, takes a key, or makes its would-be sender a sender; the
    summary or the command's output does not name its row and why; a
    reply or the setting aside of an email that was left out is written,
    or its absence is not said; or a line that begins `left out:` names a
    person;
    no_claim=the small worlds as generated, which have no `assoc-004`,
    and two worlds changed by hand: one whose answer key gives
    `assoc-001` three sources and `assoc-002` one, and one where nobody
    owns a home of `assoc-001`.
    """
    no_books = (
        "row 3 of the table, email 1 of 1, from an owner of exactly one home of "
        "assoc-004: no sender"
    )
    # As generated: a small world has three associations, so the row of
    # `assoc-004` finds no sender, and the summary says so.
    for folder in folders[:-1]:
        slots, left_out = expected(folder)
        assert (3, "no sender") in left_out, folder.label
        again = copy_of(folder, tmp_path / folder.label.replace(" ", "-"))
        ran = run("build_owner_emails", again)
        assert ran.exit_code == 0, ran.output
        summary = write_owner_emails(again)
        assert summary.counts[0] == len(slots) == 17 - len(left_out), folder.label
        assert no_books in summary.left_out, folder.label
        for row, why in left_out:
            assert any(
                text.startswith(f"row {row} of the table, ")
                and text.endswith(f": {why}")
                for text in summary.left_out
            ), (folder.label, row, why)
        assert f"left out: {no_books}\n" in ran.output, ran.output
        assert ran.output.count("left out: ") == len(summary.left_out)
        assert "no hash is pinned for this seed and scale" in ran.output
        for person in folder.persons:
            assert person["key"] not in ran.output
            assert person["full_name"] not in ran.output

    small = folders[0]
    owned = small.named_in("ownerships")
    one_home = [
        key
        for key in sorted(owned)
        if len(owned[key]) == 1
        and all(small.unit_association[unit] == "assoc-001" for unit in owned[key])
    ]

    # No fact: the answer key gives `assoc-001` three of the twelve and
    # `assoc-002` one.
    few = copy.deepcopy(small.facts)
    for line in few:
        keep = {"assoc-001": 3, "assoc-002": 1}.get(line["association"])
        if keep is None:
            continue
        with_source = [name for name in OWNER_FACTS if line["facts"][name]["sources"]]
        for name in with_source[keep:]:
            line["facts"][name]["sources"] = []
    changed = written_from(tmp_path / "few-facts", small.world, small.documents, few)
    slots, left_out = expected(changed)
    assert [(row, why) for row, why in left_out if why == "no fact"][:4] == [
        *[(1, "no fact")] * 3,
        (2, "no fact"),
    ]
    assert [slot.row for slot in slots] == [1, 1, 1, 2, 4, 4, 6, 7, 8]
    summary = write_owner_emails(changed.path)
    lines = lines_of(changed.path / OWNER_EMAILS_FILE)
    emails = [line for line in lines if line["type"] == "email"]
    assert summary.counts == (9, 3, 1)
    assert [line["key"] for line in emails] == [
        f"owner-mail-{number:03d}" for number in range(1, 10)
    ]
    assert [line["sender"] for line in emails] == [slot.sender for slot in slots]
    one_home_of = "from an owner of exactly one home of"
    assert list(summary.left_out[:5]) == [
        f"row 1 of the table, email 4 of 6, {one_home_of} assoc-001: no fact",
        f"row 1 of the table, email 5 of 6, {one_home_of} assoc-001: no fact",
        f"row 1 of the table, email 6 of 6, {one_home_of} assoc-001: no fact",
        f"row 2 of the table, email 2 of 2, {one_home_of} assoc-002: no fact",
        no_books,
    ]
    assert summary.left_out[-2:] == (
        "row 10 of the table, email 1 of 1, from the address on no record: no fact",
        "1 of the 4 replies: row 1 of the table holds 3 emails",
    )
    assert len(summary.left_out) == len(left_out) + 1
    assert [line["email"] for line in lines if line["type"] == "reply"] == [
        "owner-mail-001",
        "owner-mail-002",
        "owner-mail-003",
    ]
    assert lines[-1]["type"] == "set_aside" and lines[-1]["email"] == "owner-mail-009"
    # An email that was left out took no draw: the stream gives the nine
    # that are there what the file holds, each straight after the one
    # before.
    given, _ = replayed(changed, slots)
    assert as_given(emails) == given
    # And its would-be sender is no sender: the question on what is owed
    # is from the first owner of one home, by key, after the three who
    # asked a fact, though three more would have asked one.
    assert slots[4].about == "owed"
    first_three = [line["sender"] for line in emails[:3]]
    assert emails[4]["sender"] == next(
        key for key in one_home if key not in first_three
    )

    # No sender: nobody owns a home of `assoc-001`.
    nobody = {
        **small.world,
        "ownerships": [
            row
            for row in small.world["ownerships"]
            if small.unit_association[row["unit"]] != "assoc-001"
        ],
    }
    changed = written_from(tmp_path / "no-owner", nobody, small.documents, small.facts)
    slots, left_out = expected(changed)
    assert left_out == [
        *[(1, "no sender")] * 6,
        (3, "no sender"),
        *[(4, "no sender")] * 2,
        (5, "no sender"),
        (6, "no sender"),
        (7, "no sender"),
        (8, "no sender"),
    ]
    assert [slot.row for slot in slots] == [2, 2, 9, 10]
    ran = run("build_owner_emails", changed.path)
    assert ran.exit_code == 0, ran.output
    lines = lines_of(changed.path / OWNER_EMAILS_FILE)
    assert [line["type"] for line in lines] == ["email"] * 4
    assert [line["sender"] for line in lines] == [slot.sender for slot in slots]
    assert as_given(lines) == replayed(changed, slots)[0]
    assert "4 lines: 4 emails, 0 replies and 0 set aside\n" in ran.output
    assert "left out: 4 of the 4 replies: row 1 of the table holds 0 emails\n" in (
        ran.output
    )
    assert "left out: the setting aside: the thanks was left out\n" in ran.output
    assert ran.output.count("left out: ") == 13 + 2
    assert ran.output.count(": no sender\n") == 13


# --- The wordings -------------------------------------------------------------------------

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
# Words that state a number or an amount. "first" is none of them: it says
# which fine is asked about and no figure.
FIGURE_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "ninety",
    "hundred",
    "thousand",
    "dozen",
    "half",
    "twice",
    "second",
    "third",
    "dollar",
    "dollars",
    "cents",
    "percent",
]


def stray_capitals(text: str) -> list[str]:
    """The words of a wording's field that begin with a capital and are
    neither the field's first word, nor the first of a sentence, nor "I":
    a name would be one."""
    return [
        found.group()
        for found in re.finditer(r"[A-Za-z']+", text)
        if found.group()[0].isupper()
        and found.group() != "I"
        and found.start() != 0
        and text[found.start() - 2 : found.start()] not in (". ", "? ", "! ")
    ]


def test_every_kind_has_two_wordings_that_hold_no_figure() -> None:
    """protects=the world's emails are made up, written for this project:
    a wording asks and holds no figure and no fact, so that nothing in an
    email can be taken for an answer;
    fails_when=the folder holds another file than the seventeen kinds'
    and the sentences', a file holds another number of wordings than two
    or one twice, a wording holds a digit, a sign of an amount, a month,
    a word for a number, a character outside ASCII, a capital that is not
    the start of a sentence or "I", as a name would be, a wording of a
    kind is not a subject and at least one paragraph set off by " | ", or
    a sentence holds a field more;
    no_claim=the files are read here as bytes and lines, and not by the
    module, so a file the module would refuse fails this test by itself.
    That a wording reads as an owner would write is a reader's.
    """
    assert len(KIND_FILES) == 17 and len(set(KIND_FILES)) == 17
    assert sorted(path.name for path in TEMPLATES.iterdir()) == sorted(
        f"{name}.txt" for name in [*KIND_FILES, SENTENCES_FILE]
    )
    assert list(owner_mail.WORDING_FILES) == KIND_FILES
    every: list[str] = []
    for name in [*KIND_FILES, SENTENCES_FILE]:
        raw = (TEMPLATES / f"{name}.txt").read_bytes()
        assert raw.isascii() and raw.endswith(b"\n") and b"\r" not in raw, name
        lines = file_lines(name)
        assert len(lines) == 2 and lines[0] != lines[1], name
        for line in lines:
            assert line == line.strip() and "  " not in line and "\t" not in line, line
            assert not any(character.isdigit() for character in line), line
            assert "$" not in line and "%" not in line and "#" not in line, line
            words = re.findall(r"[A-Za-z]+", line)
            assert not [word for word in words if word in MONTHS], line
            assert not [word for word in words if word.lower() in FIGURE_WORDS], line
            fields = line.split(" | ")
            assert "|" not in "".join(fields), line
            if name == SENTENCES_FILE:
                assert len(fields) == 1 and line.endswith((".", "?")), line
            else:
                assert len(fields) >= 2, line
                assert len(fields[0]) <= 60 and not fields[0].endswith("."), line
                assert fields[-1].endswith((".", "?")), line
            for held in fields:
                assert held and held == held.strip() and held[0].isupper(), line
                assert stray_capitals(held) == [], line
            every.append(line)
    assert len(every) == 2 * 18 and len(set(every)) == len(every)
    # The two wordings of a kind have two subjects, so that a subject
    # tells which was taken.
    for name in KIND_FILES:
        first, second = wordings_of(name)
        assert first[0] != second[0] and first[1] != second[1], name
    # The check of capitals sees a name.
    assert stray_capitals("Hello, I am Dana. Is it so? Yes.") == ["Dana"]


def test_no_wording_names_a_person_or_a_place_of_a_world(
    folders: list[Folder],
) -> None:
    """protects=a wording names nobody and no place: no made-up person,
    association, city or street of a world stands in one, and the module
    hands the builder what the files hold;
    fails_when=a wording holds a person's full name, an association's
    name, a city or a street of one of the four worlds of this file, with
    its number or without; or `load_wordings` gives another subject, body
    or order than the files';
    no_claim=the names are those of the four worlds of this file; a name
    of no world is held by the check of capitals in the test above.
    """
    names: set[str] = set()
    for folder in folders:
        names |= {person["full_name"] for person in folder.persons}
        for association in folder.world["associations"]:
            names |= {association["name"], association["city"]}
        names |= {unit["street"] for unit in folder.world["units"]}
        names |= {
            " ".join(unit["street"].split()[1:]) for unit in folder.world["units"]
        }
    assert len(names) > 10_000 and all(names)
    for name in [*KIND_FILES, SENTENCES_FILE]:
        for line in file_lines(name):
            for held in names:
                assert held not in line, (held, line)

    # The module reads what the files hold.
    held_by_module = load_wordings()
    assert list(held_by_module.of) == KIND_FILES
    for name in KIND_FILES:
        assert [
            (wording.subject, wording.body) for wording in held_by_module.of[name]
        ] == wordings_of(name), name
    assert held_by_module.also_owed == file_lines(SENTENCES_FILE)


@pytest.mark.parametrize(
    ("name", "content", "naming"),
    [
        ("owed", "Subject | Hello, | I owe 2 months.\nD | E, | F.\n", "digit"),
        ("also_owed", "What do I owe for month 3?\nAnd now?\n", "digit"),
        ("thanks", "Thanks | Hello, | Text.\n", "wordings"),
        ("thanks", "A | B, | C.\nD | E, | F.\nG | H, | J.\n", "wordings"),
        ("thanks", "A | B, | C.\nA | B, | C.\n", "wordings"),
        ("payment", "A | B, | C. \nD | E, | F.\n", "padded"),
        ("payment", "Only a subject\nD | E, | F.\n", "a subject and a body"),
        ("payment", "A |  | C.\nD | E, | F.\n", "a subject and a body"),
        ("payment", "A| B, | C.\nD | E, | F.\n", "a subject and a body"),
        ("also_owed", "A sentence | and a field more.\nAnother.\n", "one sentence"),
        # A letter outside ASCII, written by its number.
        ("complaint", f"A | B, | Caf{chr(233)}.\nD | E, | F.\n", "ASCII"),
        ("broken_light", None, "does not exist"),
    ],
)
def test_a_wrong_file_of_wordings_stops_the_build(
    name: str,
    content: str | None,
    naming: str,
    folders: list[Folder],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a wording that holds a figure, or a file that is not two
    wordings of a subject and a body, cannot reach an email of the world;
    fails_when=`load_wordings` reads such a file without an error that
    says what is wrong with it, or `build` gives lines with it;
    no_claim=the folder is a copy of the wordings' own with one file
    changed or taken away.
    """
    copied = tmp_path / "owner_mail"
    shutil.copytree(TEMPLATES, copied)
    monkeypatch.setattr(owner_mail, "OWNER_MAIL_TEMPLATE_DIR", copied)
    assert load_wordings() == load_wordings()
    if content is None:
        (copied / f"{name}.txt").unlink()
    else:
        (copied / f"{name}.txt").write_text(content, encoding="utf-8")
    with pytest.raises(OwnerMailError) as error:
        load_wordings()
    assert naming in error.value.reason, error.value.reason
    assert f"{name}.txt" in error.value.reason
    small = folders[0]
    with pytest.raises(OwnerMailError):
        build(small.world, small.documents, small.facts)


# --- The command --------------------------------------------------------------------------


def test_build_owner_emails_checks_the_pinned_hash(
    folders: list[Folder], full: Folder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """protects=the file for seed 1 at full scale is the one the builder
    read whole and pinned;
    fails_when=`build_owner_emails` exits 0 at seed 1 and full scale with
    another hash than the pinned one, exits 1 for another world, leaves a
    report in the folder, prints a line of the file, or writes something
    where a file it reads is missing or does not parse;
    no_claim=the hash says the file is the same, not that it is right.
    """
    path = copy_of(full, tmp_path / "full")
    (path / REPORT_FILE).write_text("{}")
    ran = run("build_owner_emails", path)
    assert ran.exit_code == 0, ran.output
    # The counts, the hash and the verdict, and no line of the file.
    assert ran.output.splitlines() == [
        f"{path / OWNER_EMAILS_FILE}: 22 lines: 17 emails, 4 replies and 1 set aside",
        f"sha256 {PINNED}",
        "the file is the pinned one",
    ]
    assert not (path / REPORT_FILE).exists()
    written = (path / OWNER_EMAILS_FILE).read_bytes()
    assert sha256(written) == PINNED
    # A second run writes the same bytes.
    assert run("build_owner_emails", path).exit_code == 0
    assert (path / OWNER_EMAILS_FILE).read_bytes() == written

    with monkeypatch.context() as patch:
        patch.setattr(owner_mail, "OWNER_EMAILS_SHA256", "0" * 64)
        ran = run("build_owner_emails", path)
        assert ran.exit_code == 1
        assert "does not hold the pinned file" in ran.output
        # Another world is not held to the hash, whatever it is.
        small = copy_of(folders[0], tmp_path / "small")
        (small / REPORT_FILE).write_text("{}")
        ran = run("build_owner_emails", small)
        assert ran.exit_code == 0, ran.output
        assert "no hash is pinned for this seed and scale" in ran.output
        assert not (small / REPORT_FILE).exists()
    assert run("build_owner_emails", path).exit_code == 0

    # With a file it reads missing it exits 1 with one line that names the
    # file and the command that writes it, and writes nothing; so does
    # `write_owner_emails`.
    for missing, made_by in (
        (WORLD_FILE, "generate_world"),
        (DOCUMENTS_FILE, "build_documents"),
        (FACTS_FILE, "build_documents"),
    ):
        lacking = copy_of(full, tmp_path / f"no-{missing}")
        (lacking / missing).unlink()
        (lacking / REPORT_FILE).write_text("{}")
        before = file_names(lacking)
        ran = run("build_owner_emails", lacking)
        assert ran.exit_code == 1
        assert ran.output.count("\n") == 0, ran.output
        assert str(lacking / missing) in ran.output and made_by in ran.output
        with pytest.raises(OwnerMailError) as error:
            write_owner_emails(lacking)
        assert str(lacking / missing) in error.value.reason
        assert file_names(lacking) == before
    # A file that does not parse, or lacks what the emails are worked out
    # from, stops it as well.
    broken = copy_of(folders[0], tmp_path / "broken")
    (broken / FACTS_FILE).write_text("[]\n")
    assert run("build_owner_emails", broken).exit_code == 1
    (broken / FACTS_FILE).write_text("{}\n")
    ran = run("build_owner_emails", broken)
    assert ran.exit_code == 1 and "lack" in ran.output
    (broken / WORLD_FILE).write_text("[]")
    assert run("build_owner_emails", broken).exit_code == 1
    assert file_names(broken) == sorted([WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE])
    # The address on no record must be no person's.
    small_folder = folders[0]
    taken = copy.deepcopy(small_folder.world)
    taken["persons"][0]["email"] = NO_RECORD
    with pytest.raises(OwnerMailError) as error:
        build(taken, small_folder.documents, small_folder.facts)
    assert NO_RECORD in error.value.reason


def test_the_summary_can_be_printed(full: Folder, tmp_path: Path) -> None:
    """protects=what the command prints of the pinned world holds no line
    of the file: no person, no address and no word of an email;
    fails_when=the summary of the pinned world holds anything but its
    path, its hash, its three counts, nothing left out and whether it is
    the pinned world's;
    no_claim=a line that begins `left out:` is held by the test of the
    rows a world does not fill.
    """
    summary = write_owner_emails(copy_of(full, tmp_path / "full"))
    assert summary == OwnerEmailsSummary(
        path=tmp_path / "full" / OWNER_EMAILS_FILE,
        sha256=PINNED,
        counts=(17, 4, 1),
        left_out=(),
        is_pinned_world=True,
    )
    assert summary.lines == 22 and summary.is_pinned


# --- The module ---------------------------------------------------------------------------

SOURCE = Path(owner_mail.__file__).read_text()
TREE = ast.parse(SOURCE)


def imports_of(tree: ast.AST) -> list[str]:
    """Every module a syntax tree imports, or imports from."""
    modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.append(node.module)
    return modules


def test_the_module_keeps_the_worlds_rules() -> None:
    """protects=the file is the same on every machine and on every day,
    and the world's code can be run with no database: the pinned hash
    rests on both;
    fails_when=the module draws with anything but `randrange` for a day
    and `choice` for a fact, a wording and a sentence, as its spec says,
    builds a set, imports `time` or `datetime`, divides or holds a number
    that is no whole number, has a second stream or draws from another
    name than its one stream, or imports Django, a model or anything of
    the application;
    no_claim=checked on the syntax tree, so that the words of a comment
    cannot trip the check. The world's other modules draw with
    `randrange` alone; this one's spec names `choice`, and the three
    calls are written out here.
    """
    assert world_rule_faults(TREE) == ["draws with choice"] * 3
    drawn = [
        (ast.unparse(node.func.value), node.func.attr, ast.unparse(node.args[0]))
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in ("randrange", "choice", "shuffle", "random", "sample")
    ]
    assert sorted(drawn) == sorted(
        [
            ("rng", "randrange", "DAYS"),
            ("rng", "choice", "can_ask"),
            ("rng", "choice", "wordings.of[wording_file(about, fact)]"),
            ("rng", "choice", "wordings.also_owed"),
        ]
    )
    assert owner_mail.DAYS == 12 and owner_mail.FIRST_DAY == "2025-03-03"
    # Whole numbers only.
    for node in ast.walk(TREE):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            # A division is a path's: a folder and a file's name.
            assert "Path" in ast.unparse(node) or ast.unparse(node.left) in (
                "folder",
                "OWNER_MAIL_TEMPLATE_DIR",
            ), ast.unparse(node)
        if isinstance(node, ast.Constant):
            assert not isinstance(node.value, float), node.value
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in ("float", "round"), node.func.id

    modules = imports_of(TREE)
    assert sorted(module for module in modules if module.startswith("world")) == [
        "world",
        "world.documents",
        "world.generator",
    ]
    assert sorted(module for module in modules if module.split(".")[0] != "world") == [
        "dataclasses",
        "hashlib",
        "json",
        "pathlib",
        "random",
        "typing",
    ]
    # The check sees what the module must not do.
    assert world_rule_faults(ast.parse("value = rng.random()\n")) != []
    assert world_rule_faults(ast.parse("import datetime\n")) != []
    assert world_rule_faults(ast.parse("seen = set()\n")) != []
