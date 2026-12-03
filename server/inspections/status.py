"""A violation's status and a photograph's state: one rule each, written
here once (docs/specs/m4-7-1-inspections.md, and for a photograph's state
docs/specs/m4-7-2-photograph-reading.md). Both are worked out when they
are read and stored nowhere, and neither reads a clock.

A violation is `to_notice` while it is not closed and has no notice,
`noticed` while it is not closed and has one, and `cured` or `withdrawn`
by its closing.

A finding whose violation was closed as withdrawn was taken back: it
stays, and counts for nothing but to keep its photograph from being
withdrawn and, below, to send it back to a person.

A photograph's state is one of five, the first that holds:

1. `finding_proposed`: a proposal of a finding on it waits.
2. `finding_recorded`: it holds a finding that was not taken back.
3. `needs_person`: no person has marked it as looked at, and either its
   reading handed it to a person or a finding of it was taken back.
4. `nothing_found`: it has a reading or a person's look, and none of the
   above.
5. `not_read`: none of the above.

A withdrawn photograph has no state: no list holds it.

A proposal waits where its row is pending and its stored payload names
the photograph or the violation, whoever made it. `waiting_proposals` is
the one place that asks, in a statement for the state and the lists and
for the handlers alike, and `proposals_ever` beside it the one that asks
whether a photograph ever had a proposal of a finding of a kind. The
runner's own two tables say which proposals the runner made, for its
record and its runs, and are not what is asked here.

Whether a reading still stands against the rule lines in force is
`reading_stands`: the pages and the closing rule ask it.

Past its day is no status: it is a mark a page gives by its own day.
"""

import datetime
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import connection

from inspections.models import (
    CURED,
    NEEDS_PERSON,
    WITHDRAWN,
    InspectionRule,
)

TO_NOTICE = "to_notice"
NOTICED = "noticed"
# In the order a page lists them.
VIOLATION_STATUSES = (TO_NOTICE, NOTICED, CURED, WITHDRAWN)

FINDING_PROPOSED = "finding_proposed"
FINDING_RECORDED = "finding_recorded"
# `needs_person` is the reading's outcome of the same name, and a
# photograph's state.
NOTHING_FOUND = "nothing_found"
NOT_READ = "not_read"
# In the order the rule tries them.
PHOTOGRAPH_STATES = (
    FINDING_PROPOSED,
    FINDING_RECORDED,
    NEEDS_PERSON,
    NOTHING_FOUND,
    NOT_READ,
)
# The three states of a photograph that is not finished: what a round's
# list opens on.
UNFINISHED_STATES = (NEEDS_PERSON, FINDING_PROPOSED, NOT_READ)

# The two commands whose proposals wait on a photograph or a violation.
FINDING_COMMAND = "record_inspection_finding"
CLOSING_COMMAND = "close_violation"
# And the command whose proposal waits on a violation alone, since a
# violation is followed from its notice (docs/specs/s3-a-violation-followed.md).
NOTICE_COMMAND = "make_violation_notice"


def violation_status(closed_as: str | None, notices: int) -> str:
    """A violation's status, from the reason of its closing, or None where
    it is not closed, and from how many notices it has."""
    if closed_as is not None:
        return closed_as
    return NOTICED if notices else TO_NOTICE


# The same rule as a condition of a statement, for where violations are
# counted or a page of them is filtered. It is added to a statement that
# reads `violation v` with the two joins below, so `closing` is the
# violation's closing and `latest` its notice of the greatest number, each
# null when there is none. `inspections/tests/test_status.py` holds it to
# `violation_status` for violations of every status.
VIOLATION_STATUS_JOINS = """
LEFT JOIN violation_closing closing ON closing.violation_id = v.id
LEFT JOIN LATERAL (
    SELECT notice.id, notice.number, notice.notice_date, notice.cure_by
    FROM violation_notice notice
    WHERE notice.violation_id = v.id
    ORDER BY notice.number DESC
    LIMIT 1
) latest ON TRUE
"""
VIOLATION_STATUS_SQL = {
    TO_NOTICE: " AND closing.id IS NULL AND latest.id IS NULL",
    NOTICED: " AND closing.id IS NULL AND latest.id IS NOT NULL",
    CURED: f" AND closing.reason = '{CURED}'",
    WITHDRAWN: f" AND closing.reason = '{WITHDRAWN}'",
}
# A violation that waits for a person: one that needs a notice. It is the
# fragment above and has no condition of its own, so that whoever changes
# what needs a notice changes what waits with it.
VIOLATION_WAITING_SQL = VIOLATION_STATUS_SQL[TO_NOTICE]


def taken_back(closed_as: str | None) -> bool:
    """Whether a finding was taken back, from the reason its violation was
    closed with, or None where it is not closed."""
    return closed_as == WITHDRAWN


def photograph_state(
    *,
    proposals_waiting: int,
    findings_that_stand: int,
    findings_taken_back: int,
    reading_outcome: str | None,
    looked_at: bool,
) -> str:
    """A photograph's state, the first of the five that holds: from how
    many proposals of a finding on it wait, how many findings it holds
    that were not taken back and how many that were, the outcome of its
    reading, or None where it has none, and whether a person has marked it
    as looked at."""
    if proposals_waiting:
        return FINDING_PROPOSED
    if findings_that_stand:
        return FINDING_RECORDED
    if not looked_at and (reading_outcome == NEEDS_PERSON or findings_taken_back):
        return NEEDS_PERSON
    if reading_outcome is not None or looked_at:
        return NOTHING_FOUND
    return NOT_READ


def finding_stands_sql(finding: str) -> str:
    """For a statement: the condition that the row `finding` of
    `inspection_finding` was not taken back."""
    return (
        "NOT EXISTS (SELECT 1 FROM violation_closing taken "
        f"WHERE taken.violation_id = {finding}.violation_id "
        f"AND taken.reason = '{WITHDRAWN}')"
    )


def not_withdrawn_sql(photograph: str) -> str:
    """For a statement: the condition that the row `photograph` of
    `inspection_photograph` was not withdrawn."""
    return (
        "NOT EXISTS (SELECT 1 FROM inspection_photograph_withdrawal gone "
        f"WHERE gone.photograph_id = {photograph}.id)"
    )


# --- A proposal that waits --------------------------------------------------------


def _named_sql(command: str, named: Mapping[str, str], pending: bool) -> str:
    """The conditions of a statement that reads `proposal waits`: that the
    row is of `command`, that its stored payload holds, under each name,
    the text the SQL expression beside it gives, and, with `pending`, that
    it waits. A payload stores an id as its text, as an id is written."""
    conditions = [f"waits.command_name = '{command}'"]
    if pending:
        conditions.append("waits.status = 'pending'")
    conditions += [
        f"waits.payload->>'{name}' = {expression}" for name, expression in named.items()
    ]
    return " AND ".join(conditions)


def waiting_sql(command: str, **named: str) -> str:
    """For a statement: the condition that a proposal of `command` waits
    whose stored payload holds, under each name given, the text of the SQL
    expression given: `waiting_sql(FINDING_COMMAND, photograph_id="p.id::text")`
    for a proposal of a finding on the row `p`."""
    return (
        f"EXISTS (SELECT 1 FROM proposal waits "
        f"WHERE {_named_sql(command, named, pending=True)})"
    )


def waiting_count_sql(command: str, **named: str) -> str:
    """For a statement: how many proposals of `command` wait whose stored
    payload holds, under each name given, the text of the SQL expression
    given. The conditions are those of `waiting_sql`."""
    return (
        f"(SELECT count(*) FROM proposal waits "
        f"WHERE {_named_sql(command, named, pending=True)})"
    )


@dataclass(frozen=True)
class WaitingProposal:
    """A proposal, as far as this piece reads one: its id, its stored
    payload, the agent that made it and when, and what became of it: its
    status and, once a person decided it, who and when."""

    id: UUID
    payload: dict[str, Any]
    agent_id: UUID
    created_at: datetime.datetime
    status: str
    decided_by_staff_id: UUID | None
    decided_at: datetime.datetime | None


def _asked(
    command: str, named: Mapping[str, Any], pending: bool
) -> list[WaitingProposal]:
    """The proposals of `command` whose stored payload holds each value
    given under its name, the earliest first: those that wait, or, without
    `pending`, whatever became of them. One statement, by the conditions
    the state's own fragment is made of. A value that is None is not
    asked, and a list of values asks for any of them."""
    asked = {name: value for name, value in named.items() if value is not None}
    marks = {
        name: "ANY(%s)" if isinstance(value, list) else "%s"
        for name, value in asked.items()
    }
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT waits.id, waits.payload, waits.proposed_by_agent_id, "
            "waits.created_at, waits.status, waits.decided_by_staff_id, "
            "waits.decided_at FROM proposal waits WHERE "
            + _named_sql(command, marks, pending)
            + " ORDER BY waits.id",
            [
                [str(one) for one in value] if isinstance(value, list) else str(value)
                for value in asked.values()
            ],
        )
        return [
            WaitingProposal(
                id=row[0],
                payload=_as_object(row[1]),
                agent_id=row[2],
                created_at=row[3],
                status=row[4],
                decided_by_staff_id=row[5],
                decided_at=row[6],
            )
            for row in cursor.fetchall()
        ]


def _as_object(stored: Any) -> dict[str, Any]:
    """A stored payload as the object it is. The driver hands a JSON column
    over as it stands."""
    held = json.loads(stored) if isinstance(stored, str) else stored
    return held if isinstance(held, dict) else {}


def waiting_proposals(
    command: str,
    *,
    photograph_id: UUID | None = None,
    violation_id: UUID | None = None,
    kind: str | None = None,
) -> list[WaitingProposal]:
    """The proposals that wait, whoever made them, the earliest first: of
    `record_inspection_finding` whose stored payload names the photograph,
    of a kind where one is named; of `close_violation` whose stored
    payload names the violation, or the photograph; and of
    `make_violation_notice` whose stored payload names the violation. The
    one place that asks whether a proposal waits."""
    return _asked(
        command,
        {"photograph_id": photograph_id, "violation_id": violation_id, "kind": kind},
        pending=True,
    )


def proposals_ever(photograph_id: UUID, kind: str) -> bool:
    """Whether a photograph has ever had a proposal of a finding of a
    kind, by any row of `proposal` of `record_inspection_finding` whose
    stored payload names the photograph and the kind, whatever became of
    it: pending, approved or rejected."""
    return bool(
        _asked(
            FINDING_COMMAND,
            {"photograph_id": photograph_id, "kind": kind},
            pending=False,
        )
    )


def findings_proposed(photograph_id: UUID) -> list[WaitingProposal]:
    """Every proposal of a finding a photograph has had, whoever made it
    and whatever became of it, the earliest first: a photograph's reading
    shows the ones that wait and says who rejected the ones that were
    rejected. One statement."""
    return _asked(FINDING_COMMAND, {"photograph_id": photograph_id}, pending=False)


def waiting_on(photograph_ids: list[UUID], kind: str) -> list[UUID]:
    """Of some photographs, those on which a proposed finding of a kind
    waits, in the order given. One statement for any number of
    photographs, and none for none."""
    if not photograph_ids:
        return []
    waits = [
        proposal.payload.get("photograph_id")
        for proposal in _asked(
            FINDING_COMMAND,
            {"photograph_id": photograph_ids, "kind": kind},
            pending=True,
        )
    ]
    return [one for one in photograph_ids if str(one) in waits]


def finding_waits_sql(photograph: str) -> str:
    """For a statement: the condition that a proposal of a finding on the
    row `photograph` of `inspection_photograph` waits."""
    return waiting_sql(FINDING_COMMAND, photograph_id=f"{photograph}.id::text")


def names_waiting_sql(photograph: str) -> str:
    """For a statement: the condition that a proposal that names the row
    `photograph` of `inspection_photograph` waits, of a finding on it or
    of a closing from it."""
    return (
        f"({finding_waits_sql(photograph)} OR "
        f"{waiting_sql(CLOSING_COMMAND, photograph_id=f'{photograph}.id::text')})"
    )


# --- A photograph's state, as a condition of a statement --------------------------


def _holds_a_finding_sql(photograph: str) -> str:
    return (
        "EXISTS (SELECT 1 FROM inspection_finding held "
        f"WHERE held.photograph_id = {photograph}.id AND "
        f"{finding_stands_sql('held')})"
    )


def _finding_taken_back_sql(photograph: str) -> str:
    return (
        "EXISTS (SELECT 1 FROM inspection_finding held "
        f"WHERE held.photograph_id = {photograph}.id AND NOT "
        f"{finding_stands_sql('held')})"
    )


def _read_sql(photograph: str) -> str:
    return (
        "EXISTS (SELECT 1 FROM photograph_reading read "
        f"WHERE read.photograph_id = {photograph}.id)"
    )


def _handed_over_sql(photograph: str) -> str:
    return (
        "EXISTS (SELECT 1 FROM photograph_reading read "
        f"WHERE read.photograph_id = {photograph}.id "
        f"AND read.outcome = '{NEEDS_PERSON}')"
    )


def _looked_at_sql(photograph: str) -> str:
    return (
        "EXISTS (SELECT 1 FROM photograph_look looked "
        f"WHERE looked.photograph_id = {photograph}.id)"
    )


# The five conditions the rule is made of, for a statement that reads
# `inspection_photograph p`.
_PROPOSED = finding_waits_sql("p")
_HOLDS = _holds_a_finding_sql("p")
_NEEDS = (
    f"(NOT {_looked_at_sql('p')} AND "
    f"({_handed_over_sql('p')} OR {_finding_taken_back_sql('p')}))"
)
_SEEN = f"({_read_sql('p')} OR {_looked_at_sql('p')})"

# The photograph's rule as a condition of a statement that reads
# `inspection_photograph p`: each state is the first that holds, so each
# says that none before it does. `inspections/tests/test_status.py` holds
# it to `photograph_state` for photographs of every state.
PHOTOGRAPH_STATE_SQL = {
    FINDING_PROPOSED: f" AND {_PROPOSED}",
    FINDING_RECORDED: f" AND NOT {_PROPOSED} AND {_HOLDS}",
    NEEDS_PERSON: f" AND NOT {_PROPOSED} AND NOT {_HOLDS} AND {_NEEDS}",
    NOTHING_FOUND: (
        f" AND NOT {_PROPOSED} AND NOT {_HOLDS} AND NOT {_NEEDS} AND {_SEEN}"
    ),
    NOT_READ: (
        f" AND NOT {_PROPOSED} AND NOT {_HOLDS} AND NOT {_NEEDS} AND NOT {_SEEN}"
    ),
}
# The photographs that are not finished: the three states together, made
# of the rule's own fragments and of no condition of its own.
PHOTOGRAPH_UNFINISHED_SQL = (
    " AND ("
    + " OR ".join(f"(TRUE{PHOTOGRAPH_STATE_SQL[state]})" for state in UNFINISHED_STATES)
    + ")"
)
# The photographs that hold a finding that was not taken back, whatever
# their state: a fragment of its own, for the count the rounds' reading
# has had since the first piece. A photograph that holds a finding of one
# kind and a waiting proposal of another is among them, though its state
# is `finding_proposed`.
PHOTOGRAPH_HOLDS_A_FINDING_SQL = f" AND {_HOLDS}"
# The photographs that wait for a person as a line of work: those of the
# state `needs_person`. It is the fragment above and has no condition of
# its own.
PHOTOGRAPH_WAITING_SQL = PHOTOGRAPH_STATE_SQL[NEEDS_PERSON]


# --- Whether a reading stands ------------------------------------------------------


@dataclass(frozen=True)
class HeldAgainst:
    """One rule line a reading was held against: its kind, the line's id
    and the digest of the words that were sent."""

    kind: str
    rule_id: UUID
    text_sha256: str


@dataclass(frozen=True)
class LineInForce:
    """A rule line in force now, with the digest of its words as they
    stand."""

    rule: InspectionRule
    text_sha256: str


def reading_stands(
    held: Mapping[str, HeldAgainst], in_force: Mapping[str, LineInForce], kind: str
) -> bool:
    """Whether a reading was held against the rule line of `kind` that is
    in force now, and against its words as they stand. `held` is the
    reading's rows of `photograph_reading_rule` by kind, and `in_force`
    the lines in force with what `rule_words_sha256` gives for each now,
    by kind: worked out once for a reading of a round, three at most,
    whatever the photographs.

    False where the kind is not in force, where the reading has no row for
    it, and where the line or its words differ. A line recorded again
    counts as changed though its words are the same: the reading was held
    against another row."""
    stands = in_force.get(kind)
    then = held.get(kind)
    return (
        stands is not None
        and then is not None
        and then.rule_id == stands.rule.id
        and then.text_sha256 == stands.text_sha256
    )


def kinds_not_held(
    held: Mapping[str, HeldAgainst], in_force: Mapping[str, LineInForce]
) -> tuple[str, ...]:
    """The kinds in force now that a reading was not held against as they
    stand, in the order of `in_force`."""
    return tuple(kind for kind in in_force if not reading_stands(held, in_force, kind))
