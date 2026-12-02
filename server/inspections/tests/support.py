"""Test support for the inspections: the ten tables and the seven
commands of inspections by hand, the five tables and the three commands
that came with the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md), files written out byte by
byte, and the shortest way to a rule line, a round, a photograph, a
finding, a notice and a closing.

Not a test module. Every name here is made up, every address is at
example.com, and every picture is bytes written out here or one
`world/pictures.py` draws.
"""

import hashlib
import zlib
from typing import Any
from uuid import UUID

from django.db import connections

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World
from conftest import executed, run_command
from inspections.bytes_beside import beside
from ledger.tests.actors import system_actor

INSPECTION_TABLES = (
    "inspection_rule",
    "inspection_round",
    "inspection_photograph",
    "inspection_photograph_image",
    "inspection_photograph_withdrawal",
    "violation",
    "violation_closing",
    "inspection_finding",
    "violation_notice",
    "violation_notice_sighting",
    # The five of the second migration, in the order it makes them.
    "photograph_reading",
    "photograph_reading_rule",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "photograph_look",
)
# The five alone.
READING_TABLES = INSPECTION_TABLES[10:]

RULE = "record_inspection_rule"
ROUND = "start_inspection_round"
ADD = "add_inspection_photograph"
WITHDRAW = "withdraw_inspection_photograph"
FINDING = "record_inspection_finding"
NOTICE = "make_violation_notice"
CLOSE = "close_violation"
# In the order a walk of a community takes them.
COMMANDS = (RULE, ROUND, ADD, WITHDRAW, FINDING, NOTICE, CLOSE)
# The six an agent may propose and no more.
PROPOSED_ONLY = (RULE, ROUND, WITHDRAW, FINDING, NOTICE, CLOSE)
# The three that came with the agent that reads the photographs: the two
# records only the system actor writes, and a person's look. They are not
# among `COMMANDS`, which a walk by hand takes.
LOG_READING = "log_photograph_reading"
LOG_CLOSING = "log_closing_proposal"
LOOKED_AT = "record_photograph_looked_at"
READING_COMMANDS = (LOG_READING, LOG_CLOSING, LOOKED_AT)

LAWN = "lawn"
TRASH = "trash_containers"
VEHICLES = "vehicles"
WEEDS = "weeds"
MILDEW = "mildew"
MAILBOX = "mailbox"
KINDS = (LAWN, TRASH, VEHICLES, WEEDS, MILDEW, MAILBOX)
# The three that came with docs/specs/m4-7-3-three-more-kinds.md.
NEW_KINDS = (WEEDS, MILDEW, MAILBOX)

SIGNATURE = b"\x89PNG\r\n\x1a\n"


def chunk(kind: bytes, data: bytes) -> bytes:
    """One chunk of a PNG: its length, its name, its bytes and its
    checksum."""
    return (
        len(data).to_bytes(4, "big")
        + kind
        + data
        + zlib.crc32(kind + data).to_bytes(4, "big")
    )


def png(width: int = 8, height: int = 6, tail: bytes = b"") -> bytes:
    """A file that begins as a PNG does, written out: the signature, the
    header chunk with this width and height, the end chunk, and whatever
    `tail` holds after it. It has no pixels: nothing in the server decodes
    one. Another `tail` is another file."""
    header = (
        width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes([8, 3, 0, 0, 0])
    )
    return SIGNATURE + chunk(b"IHDR", header) + chunk(b"IEND", b"") + tail


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def run_sql(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    """Run one statement; return its rows, or [] if it returns none."""
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def inspection_rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each of the fifteen tables visible to the company that
    is set, by id."""
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in INSPECTION_TABLES
    }


def system(world: World) -> Actor:
    """The system actor of the world's company."""
    return system_actor(world.company.id)


def add_payload(
    round_id: UUID | str, unit_id: UUID | str, content: bytes
) -> dict[str, Any]:
    """The payload that names `content` for a round and a home."""
    return {
        "round_id": str(round_id),
        "unit_id": str(unit_id),
        "sha256": sha256(content),
        "byte_count": len(content),
    }


def add_photograph(
    actor: Actor,
    round_id: UUID | str,
    unit_id: UUID | str,
    content: bytes,
    key: str | None = None,
) -> CommandOutcome:
    """Call `add_inspection_photograph` with the bytes beside the call."""
    with beside(content):
        return run_command(ADD, add_payload(round_id, unit_id, content), actor, key)


def added(
    actor: Actor, round_id: UUID | str, unit_id: UUID | str, content: bytes
) -> UUID:
    """A photograph the test needs to be there: its id."""
    outcome = add_photograph(actor, round_id, unit_id, content)
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    return UUID(outcome.result["photograph_id"])


def record_rule(
    world: World,
    kind: str,
    *,
    section_number: str = "1",
    document_id: UUID | None = None,
    association_id: UUID | None = None,
    pickup_weekday: int | None = None,
    in_force: bool = True,
    actor: Actor | None = None,
) -> UUID:
    """A rule line for a kind: by default the first section of the
    fixture's declaration, for the fixture's first association, with
    Thursday as the pickup day of trash containers."""
    if kind == TRASH and pickup_weekday is None:
        pickup_weekday = 3
    result = executed(
        RULE,
        {
            "association_id": str(association_id or world.association_id),
            "kind": kind,
            "document_id": str(document_id or world.company.document_id),
            "section_number": section_number,
            "pickup_weekday": pickup_weekday,
            "in_force": in_force,
        },
        actor or world.admin,
    )
    return UUID(result["rule_id"])


def start_round(
    world: World, walked_on: str, association_id: UUID | None = None
) -> UUID:
    """A round of the fixture's first association, or of another."""
    result = executed(
        ROUND,
        {
            "association_id": str(association_id or world.association_id),
            "walked_on": walked_on,
        },
        world.admin,
    )
    return UUID(result["round_id"])


def record_finding(
    world: World,
    photograph_id: UUID,
    kind: str = LAWN,
    observation: str = "The front lawn has not been mowed.",
    actor: Actor | None = None,
) -> dict[str, Any]:
    """A finding the test needs to be there: the command's result."""
    return executed(
        FINDING,
        {
            "photograph_id": str(photograph_id),
            "kind": kind,
            "observation": observation,
        },
        actor or world.admin,
    )


def make_notice(
    world: World, violation_id: UUID | str, notice_date: str, cure_by: str
) -> dict[str, Any]:
    """A notice the test needs to be there, made as the system actor, which
    is held to no draft: the command's result."""
    return executed(
        NOTICE,
        {
            "violation_id": str(violation_id),
            "notice_date": notice_date,
            "cure_by": cure_by,
        },
        system(world),
    )


def close_as_cured(
    world: World, violation_id: UUID | str, photograph_id: UUID | str
) -> UUID:
    result = executed(
        CLOSE,
        {
            "violation_id": str(violation_id),
            "reason": "cured",
            "photograph_id": str(photograph_id),
            "note": "",
        },
        world.admin,
    )
    return UUID(result["closing_id"])


def close_as_withdrawn(
    world: World, violation_id: UUID | str, note: str = "Recorded by mistake."
) -> UUID:
    result = executed(
        CLOSE,
        {"violation_id": str(violation_id), "reason": "withdrawn", "note": note},
        world.admin,
    )
    return UUID(result["closing_id"])
