"""The founder's permission to measure the invoice agent once more
(docs/specs/a1-agent-track-record.md, "The measurement of the corrected
wording").

A measurement that passed ends the measuring: `refusal_to_open` of
`agents/record.py` opens no further set after it, for this agent and for two
others, and it is not changed. The founder said yes on 2026-12-22 to one run
more, of one corrected sentence. `PERMISSIONS` is that yes, and it holds no
more than was said: one set, one version, the hash of its text and one model.

Where the measurement on the first set is closed as passed, this module
alone decides the two sets held back, and it can refuse. Everywhere else
`refusal_to_open` decides, as it did before.

A set with any line in the record is spent, whatever the line says and
however the run ended. So the set named here is opened once, and nothing
opens after it, passed or failed, until the founder adds a line here. A
changed line is a new permission, and tests/test_invoice_permission.py holds
it word for word.
"""

from dataclasses import dataclass
from typing import Any

from agents.record import (
    MEASUREMENT_ORDER,
    closing_of,
    measurement_of,
    refusal_to_open,
)

Json = dict[str, Any]


@dataclass(frozen=True)
class Permission:
    """One run the founder allowed: on this set, with this version of the
    instructions, whose text has this SHA-256, and with this model."""

    set_name: str
    prompt_version: str
    instructions_sha256: str
    model: str


PERMISSIONS: tuple[Permission, ...] = (
    Permission(
        set_name="holdout-a",
        prompt_version="v3",
        instructions_sha256=(
            "e098bf4f9d9b80800ed776082203e0e8cc452786babba6b3d68a257f8cce1c80"
        ),
        model="claude-opus-5-5",
    ),
)


def _first_set_passed(lines: list[Json]) -> bool:
    """Whether the measurement on the first set is closed as passed."""
    measurement = measurement_of(lines, MEASUREMENT_ORDER[0])
    if measurement is None:
        return False
    closing = closing_of(lines, measurement["run"])
    return closing is not None and closing.get("passed") is True


def refusal_to_measure(lines: list[Json], asked: Permission) -> str | None:
    """Why the invoice agent may not be run on a set of 500 now, or None
    when it may. `asked` is the run as it would be made: its set, its
    version, the hash of the text that would be sent, and its model. Where
    `refusal_to_open` would refuse as well, the sentence is its own."""
    refusal = refusal_to_open(lines, asked.set_name)
    if asked.set_name == MEASUREMENT_ORDER[0] or not _first_set_passed(lines):
        return refusal
    # Any line of the set, of whatever kind: an opening with no closing, a
    # run stopped at its cap, a finished run, an inspection.
    is_spent = any(line.get("set") == asked.set_name for line in lines)
    if asked in PERMISSIONS and not is_spent:
        return None
    return refusal or (
        f"the measurement on {MEASUREMENT_ORDER[0]} passed, and no permission in "
        f"agents/invoice_permission.py opens {asked.set_name} for this run"
    )
