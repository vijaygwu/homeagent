"""What each agent was measured at before it was used: every closed
measurement of the tracked runs files, `docs/evals/*-runs.jsonl`
(docs/specs/a1-agent-track-record.md).

It is a constant, since those files are not in the image, and
`agents/tests/test_measured.py` holds it to them: a closing line added to
one of them with no change here fails that test. Whoever closes a
measurement adds it here, passed or not. A tuning run is none, and neither
is the repair of an owner's reply, which is measured apart and is no
version of its agent. A comparison, as the architectural request agent's
`compare-2`, is none either: it is held to no mark, so it was neither passed
nor missed.

The Close agent calls no model, and the Onboarding agent, the closings and
the notices of a violation were never measured: they are not here.
"""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Closed:
    """One closed measurement: the UTC day it closed, the version, how many
    of its cases were right, and whether it met its bar."""

    on: datetime.date
    model: str
    prompt_version: str
    right: int
    of: int
    passed: bool


_OPUS = "claude-opus-5-5"

# By the command an agent proposes, oldest first.
MEASUREMENTS: dict[str, tuple[Closed, ...]] = {
    "record_vendor_invoice": (
        Closed(datetime.date(2026, 11, 26), _OPUS, "v2", 500, 500, True),
        Closed(datetime.date(2026, 12, 23), _OPUS, "v3", 500, 500, True),
    ),
    "finalize_lender_questionnaire": (
        Closed(datetime.date(2026, 11, 28), _OPUS, "v6", 453, 500, False),
        Closed(datetime.date(2026, 11, 29), _OPUS, "v6", 499, 500, True),
    ),
    "make_board_packet": (
        Closed(datetime.date(2026, 11, 28), _OPUS, "v1", 50, 50, True),
    ),
    "record_inspection_finding": (
        Closed(datetime.date(2026, 12, 1), _OPUS, "v2", 200, 200, True),
        Closed(datetime.date(2026, 12, 2), _OPUS, "v3", 200, 200, True),
    ),
    "finalize_owner_reply": (
        Closed(datetime.date(2026, 12, 3), _OPUS, "v2", 120, 120, True),
    ),
    "post_assistant_answer": (
        Closed(datetime.date(2026, 12, 22), _OPUS, "v1", 199, 200, True),
    ),
    "record_architectural_decide_by_day": (
        Closed(datetime.date(2026, 12, 23), _OPUS, "v2", 119, 120, True),
        Closed(datetime.date(2026, 12, 23), _OPUS, "v2", 117, 120, True),
        Closed(datetime.date(2026, 12, 23), _OPUS, "v4", 116, 120, True),
    ),
}


@dataclass(frozen=True)
class Measured:
    """The measurement a version stands on, and a later miss of another."""

    passed: Closed
    missed_since: Closed | None


def measured(
    closings: Sequence[Closed], model: str, prompt_version: str
) -> Measured | None:
    """The last of these measurements, oldest first, that this version
    passed, with the last one after it that another version did not pass;
    None where this version passed none. Another version's measurement and
    one that was not passed are never given as its own."""
    version = (model, prompt_version)
    found: Measured | None = None
    for closing in closings:
        own = (closing.model, closing.prompt_version) == version
        if own and closing.passed:
            found = Measured(closing, None)
        elif not own and not closing.passed and found is not None:
            found = Measured(found.passed, closing)
    return found
