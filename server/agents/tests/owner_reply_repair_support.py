"""Test support for the Owner reply agent's repair loop
(docs/specs/m4-2-3-owner-reply-repair.md): parts that break each of the
ten rules and parts that pass, written out for the made-up association of
`owner_reply_support.py`; replies of a repair; and a scripted model for a
first reply and its repairs.

Nothing here reads a database. Not a test module.
"""

import dataclasses
from typing import Any

from agents.owner_reply_model import DraftPart, OwnerReplyDraft
from agents.owner_reply_repair import REPAIRS, RepairReply
from agents.tests.owner_reply_runner_support import (
    REPAIR_TOKENS,
    ScriptedOwnerReplyModel,
)
from agents.tests.owner_reply_support import (
    GRACE_FIRST,
    PETS_FIRST,
    ROOFS_FIRST,
    ROOFS_SECOND,
    figure,
    part,
    quoted,
    section,
)

R1 = REPAIRS["r1"]

# Ten parts, each of which breaks one of the ten rules first, for the
# made-up association's documents and sheet. The graph's tests hold each
# to its rule before they rest on it.
BROKEN: dict[str, DraftPart] = {
    "unusable_text": part(f"A line\nand another: {quoted(ROOFS_FIRST)}", section()),
    "no_source": part(quoted(ROOFS_FIRST)),
    "malformed_source": part(quoted(ROOFS_FIRST), section("D1", None)),
    "unknown_source": part(quoted(ROOFS_FIRST), section("D9", "5.1")),
    "unpaired_quotation": part(f'"{ROOFS_FIRST}', section()),
    "false_quotation": part(
        quoted("Under this Declaration, the roofs are maintained"), section()
    ),
    "unquoted_section": part(ROOFS_FIRST, section()),
    "figure_not_stated": part("$245.00.", figure("owed")),
    "uncited_figure": part(f"{quoted(ROOFS_FIRST)} Amount owed: $245.00.", section()),
    "stray_digit": part(f"1. {quoted(ROOFS_FIRST)}", section()),
}

# Parts that pass every check, each with a point of its own.
ROOFS_PART = part(quoted(ROOFS_FIRST), section(), point="The roof")
SECOND_ROOFS_PART = part(quoted(ROOFS_SECOND), section(), point="What the duty covers")
GRACE_PART = part(quoted(GRACE_FIRST), section("D1", "4.2"), point="The grace period")
PETS_PART = part(quoted(PETS_FIRST), section("D2", "2"), point="Pets")
OWED_PART = part("Amount owed: $245.00.", figure("owed"), point="What is owed")


def left_out(rule: str = "unpaired_quotation", point: str = "Left out") -> DraftPart:
    """A part that breaks a rule, with a point of its own."""
    return part(BROKEN[rule].answer, *BROKEN[rule].sources, point=point)


def draft(*parts: DraftPart, left_open: Any = ()) -> OwnerReplyDraft:
    """A draft as a model returns it, built with no validation."""
    return OwnerReplyDraft.model_construct(parts=list(parts), left_open=list(left_open))


def came(*parts: DraftPart) -> RepairReply:
    """A repair's reply that holds these parts, none among them."""
    return RepairReply(
        parts=tuple(parts),
        no_parts=None,
        model="scripted",
        input_tokens=REPAIR_TOKENS[0],
        output_tokens=REPAIR_TOKENS[1],
        cache_read_tokens=REPAIR_TOKENS[2],
        cache_write_tokens=REPAIR_TOKENS[3],
    )


def no_parts(kind: Any) -> RepairReply:
    """A repair's reply that holds none: refused, truncated, unparsed or
    too large. One that was too large made no call and states no token."""
    if kind == "too_large":
        return RepairReply(parts=None, no_parts=kind, model="scripted")
    return dataclasses.replace(came(), parts=None, no_parts=kind)


def scripted(answer: Any, *repairs: Any) -> ScriptedOwnerReplyModel:
    """A model that gives one answer to the draft's call, again for every
    further call, and one reply to each repair, in order. A repair that
    was not scripted fails the test."""
    return ScriptedOwnerReplyModel(answer, repairs=repairs)
