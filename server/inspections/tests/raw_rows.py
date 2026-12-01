"""Rows of the fifteen tables of the inspections written by raw SQL, around
the commands, for the tests of what the database itself holds
(docs/specs/m4-7-1-inspections.md, "Tables", for the ten of inspections by
hand, and docs/specs/m4-7-2-photograph-reading.md, "Tables", for the five
that came with the agent that reads the photographs).

Each table has a function that gives a row the database accepts, as a
dictionary of its columns, and one that inserts it. `Ground` gives one more
acceptable row of any of the fifteen on parents of its own, so that a test
changes the one thing it is about. `one_of_each` writes one row of each of
the fifteen.

Three of the five name a row outside the fifteen: an agent, a proposal or
a staff member. `an_agent`, `a_proposal` and `a_staff_member` give the
company's own where it has one, and write one by raw SQL where it has
none.

Not a test module. Every name here is made up, and every picture is bytes
written out by `png` of `inspections/tests/support.py`.
"""

import datetime
import itertools
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from inspections.tests.support import INSPECTION_TABLES, png, run_sql, sha256

# The bytes a photograph's row names unless a test says otherwise.
PICTURE = png(tail=b"a made-up front")
# The digest of a rule's words a reading's row holds unless a test says
# otherwise: 64 hexadecimal characters in lower case.
WORDS_SHA256 = sha256(b"1\nA made-up heading\nA made-up rule.")
# The day a round was walked on unless a test says otherwise.
WALKED_ON = "2025-02-12"
# The first day `Ground` gives a round of its own; each later one is the
# day after the one before.
FIRST_DAY = datetime.date(2030, 1, 1)


def insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    """Insert one row by raw SQL and return its id."""
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


# --- A row the database accepts, table by table -------------------------------


def rule_row(
    company_id: UUID, association_id: UUID, document_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A rule line for the lawn that cites section 1, in force, recorded by
    the system."""
    return {
        "company_id": company_id,
        "association_id": association_id,
        "kind": "lawn",
        "document_id": document_id,
        "section_number": "1",
        "pickup_weekday": None,
        "in_force": True,
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }


def round_row(
    company_id: UUID, association_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A round walked on `WALKED_ON`, started by the system."""
    return {
        "company_id": company_id,
        "association_id": association_id,
        "walked_on": WALKED_ON,
        "started_by_type": "system",
        "started_by_id": None,
        **columns,
    }


def photograph_row(
    company_id: UUID, round_id: UUID, unit_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A photograph whose row names `PICTURE`, 8 pixels by 6, added by the
    system."""
    return {
        "company_id": company_id,
        "round_id": round_id,
        "unit_id": unit_id,
        "sha256": sha256(PICTURE),
        "byte_count": len(PICTURE),
        "content_type": "image/png",
        "width": 8,
        "height": 6,
        "added_by_type": "system",
        "added_by_id": None,
        **columns,
    }


def image_row(
    company_id: UUID, photograph_id: UUID, content: bytes = PICTURE, /, **columns: Any
) -> dict[str, Any]:
    """The bytes of a photograph, under their own SHA-256."""
    return {
        "company_id": company_id,
        "photograph_id": photograph_id,
        "sha256": sha256(content),
        "content": content,
        **columns,
    }


def withdrawal_row(
    company_id: UUID, photograph_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A withdrawal by the system."""
    return {
        "company_id": company_id,
        "photograph_id": photograph_id,
        "why": "Added by mistake.",
        "withdrawn_by_type": "system",
        "withdrawn_by_id": None,
        **columns,
    }


def violation_row(
    company_id: UUID, association_id: UUID, unit_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A home's first violation for the lawn: it names no closing."""
    return {
        "company_id": company_id,
        "association_id": association_id,
        "unit_id": unit_id,
        "kind": "lawn",
        "previous_closing_id": None,
        **columns,
    }


def closing_row(
    company_id: UUID, violation_id: UUID, unit_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """The closing of a violation for the lawn as withdrawn, by the system."""
    return {
        "company_id": company_id,
        "violation_id": violation_id,
        "unit_id": unit_id,
        "kind": "lawn",
        "reason": "withdrawn",
        "photograph_id": None,
        "note": "Recorded by mistake.",
        "closed_by_type": "system",
        "closed_by_id": None,
        **columns,
    }


def finding_row(
    company_id: UUID,
    photograph_id: UUID,
    rule_id: UUID,
    violation_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """A finding for the lawn, recorded by the system."""
    return {
        "company_id": company_id,
        "photograph_id": photograph_id,
        "kind": "lawn",
        "rule_id": rule_id,
        "observation": "The front lawn has not been mowed.",
        "violation_id": violation_id,
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }


def notice_row(
    company_id: UUID,
    violation_id: UUID,
    rule_id: UUID,
    photograph_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """A first notice, dated two days after `WALKED_ON` with fourteen days
    to put it right, made by the system."""
    return {
        "company_id": company_id,
        "violation_id": violation_id,
        "number": 1,
        "notice_date": "2025-02-14",
        "cure_by": "2025-02-28",
        "rule_id": rule_id,
        "letter": "A made-up letter.",
        "photograph_id": photograph_id,
        "made_by_type": "system",
        "made_by_id": None,
        **columns,
    }


def sighting_row(
    company_id: UUID, notice_id: UUID, finding_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """One finding a notice reports."""
    return {
        "company_id": company_id,
        "notice_id": notice_id,
        "finding_id": finding_id,
        **columns,
    }


def reading_row(
    company_id: UUID, photograph_id: UUID, agent_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A reading that found nothing, held against one rule line, by a
    model that calls nothing: the digits it read, no reason and no
    token."""
    return {
        "company_id": company_id,
        "photograph_id": photograph_id,
        "agent_id": agent_id,
        "outcome": "nothing_found",
        "disposition": "read_nothing",
        "rules_sent": 1,
        "number_seen": "616",
        "reason": None,
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def reading_rule_row(
    company_id: UUID, reading_id: UUID, rule_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """The rule line for the lawn a reading was held against, with the
    digest of the words that were sent."""
    return {
        "company_id": company_id,
        "reading_id": reading_id,
        "kind": "lawn",
        "rule_id": rule_id,
        "text_sha256": WORDS_SHA256,
        **columns,
    }


def reading_proposal_row(
    company_id: UUID, reading_id: UUID, proposal_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """The finding for the lawn a reading led to."""
    return {
        "company_id": company_id,
        "reading_id": reading_id,
        "kind": "lawn",
        "proposal_id": proposal_id,
        **columns,
    }


def closing_proposal_row(
    company_id: UUID,
    violation_id: UUID,
    photograph_id: UUID,
    agent_id: UUID,
    proposal_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """One closing the runner proposed, from one photograph."""
    return {
        "company_id": company_id,
        "violation_id": violation_id,
        "photograph_id": photograph_id,
        "agent_id": agent_id,
        "proposal_id": proposal_id,
        **columns,
    }


def look_row(
    company_id: UUID, photograph_id: UUID, staff_user_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A person's word that they looked, with no note."""
    return {
        "company_id": company_id,
        "photograph_id": photograph_id,
        "staff_user_id": staff_user_id,
        "note": "",
        **columns,
    }


# --- What three of the five stand on, outside the fifteen ---------------------


def insert_agent(company_id: UUID, name: str, using: str = "default") -> UUID:
    """One more agent of a company, by raw SQL."""
    return insert("agent", {"company_id": company_id, "name": name}, using)


def insert_staff_member(company_id: UUID, email: str, using: str = "default") -> UUID:
    """One more staff member of a company, by raw SQL: a manager with no
    name and a password nobody can sign in with."""
    return insert(
        "staff_user",
        {
            "company_id": company_id,
            "email": email,
            "password": "!",
            "role": "manager",
        },
        using,
    )


def insert_proposal(
    company_id: UUID,
    agent_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """One more proposal of a company, by raw SQL: a pending one of
    `record_inspection_finding` that names nothing, made by the agent."""
    row = {
        "company_id": company_id,
        "association_id": None,
        "command_name": "record_inspection_finding",
        "payload": {},
        "proposed_by_agent_id": agent_id,
        "reason": "suggest",
        **columns,
    }
    row["payload"] = json.dumps(row["payload"])
    return insert("proposal", row, using)


def _first(table: str, company_id: UUID, using: str) -> UUID | None:
    """The row of a company with the lowest id in a table outside the
    fifteen, or None where the company has none."""
    found = run_sql(
        f"SELECT id FROM {table} WHERE company_id = %s ORDER BY id LIMIT 1",
        [company_id],
        using,
    )
    if not found:
        return None
    row_id = found[0][0]
    assert isinstance(row_id, UUID)
    return row_id


def an_agent(company_id: UUID, using: str = "default") -> UUID:
    """The company's agent of the lowest id, or, where it has none, one
    written here."""
    return _first("agent", company_id, using) or insert_agent(
        company_id, "Raw Row Agent", using
    )


def a_staff_member(company_id: UUID, using: str = "default") -> UUID:
    """The company's staff member of the lowest id, or, where it has none,
    one written here, at an address of the company's own."""
    return _first("staff_user", company_id, using) or insert_staff_member(
        company_id, f"raw-row-{company_id.hex}@example.com", using
    )


def a_proposal(company_id: UUID, using: str = "default") -> UUID:
    """The company's proposal of the lowest id, or, where it has none, one
    written here, by `an_agent`."""
    return _first("proposal", company_id, using) or insert_proposal(
        company_id, an_agent(company_id, using), using=using
    )


# --- The same, inserted ---------------------------------------------------------


def insert_rule(
    company_id: UUID,
    association_id: UUID,
    document_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "inspection_rule",
        rule_row(company_id, association_id, document_id, **columns),
        using,
    )


def insert_round(
    company_id: UUID, association_id: UUID, /, using: str = "default", **columns: Any
) -> UUID:
    return insert(
        "inspection_round", round_row(company_id, association_id, **columns), using
    )


def insert_photograph(
    company_id: UUID,
    round_id: UUID,
    unit_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "inspection_photograph",
        photograph_row(company_id, round_id, unit_id, **columns),
        using,
    )


def insert_image(
    company_id: UUID,
    photograph_id: UUID,
    content: bytes = PICTURE,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "inspection_photograph_image",
        image_row(company_id, photograph_id, content, **columns),
        using,
    )


def insert_withdrawal(
    company_id: UUID, photograph_id: UUID, /, using: str = "default", **columns: Any
) -> UUID:
    return insert(
        "inspection_photograph_withdrawal",
        withdrawal_row(company_id, photograph_id, **columns),
        using,
    )


def insert_violation(
    company_id: UUID,
    association_id: UUID,
    unit_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "violation",
        violation_row(company_id, association_id, unit_id, **columns),
        using,
    )


def insert_closing(
    company_id: UUID,
    violation_id: UUID,
    unit_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "violation_closing",
        closing_row(company_id, violation_id, unit_id, **columns),
        using,
    )


def insert_finding(
    company_id: UUID,
    photograph_id: UUID,
    rule_id: UUID,
    violation_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "inspection_finding",
        finding_row(company_id, photograph_id, rule_id, violation_id, **columns),
        using,
    )


def insert_notice(
    company_id: UUID,
    violation_id: UUID,
    rule_id: UUID,
    photograph_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "violation_notice",
        notice_row(company_id, violation_id, rule_id, photograph_id, **columns),
        using,
    )


def insert_sighting(
    company_id: UUID,
    notice_id: UUID,
    finding_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "violation_notice_sighting",
        sighting_row(company_id, notice_id, finding_id, **columns),
        using,
    )


def insert_reading(
    company_id: UUID,
    photograph_id: UUID,
    agent_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "photograph_reading",
        reading_row(company_id, photograph_id, agent_id, **columns),
        using,
    )


def insert_reading_rule(
    company_id: UUID,
    reading_id: UUID,
    rule_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "photograph_reading_rule",
        reading_rule_row(company_id, reading_id, rule_id, **columns),
        using,
    )


def insert_reading_proposal(
    company_id: UUID,
    reading_id: UUID,
    proposal_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "photograph_reading_proposal",
        reading_proposal_row(company_id, reading_id, proposal_id, **columns),
        using,
    )


def insert_closing_proposal(
    company_id: UUID,
    violation_id: UUID,
    photograph_id: UUID,
    agent_id: UUID,
    proposal_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "violation_closing_proposal",
        closing_proposal_row(
            company_id, violation_id, photograph_id, agent_id, proposal_id, **columns
        ),
        using,
    )


def insert_look(
    company_id: UUID,
    photograph_id: UUID,
    staff_user_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "photograph_look",
        look_row(company_id, photograph_id, staff_user_id, **columns),
        using,
    )


def insert_unit(
    company_id: UUID, association_id: UUID, label: str, using: str = "default"
) -> UUID:
    """One more home of an association, by raw SQL."""
    return insert(
        "unit",
        {
            "company_id": company_id,
            "association_id": association_id,
            "label": label,
            "street": f"{label} Raw Row Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        using,
    )


# --- One row of each ------------------------------------------------------------


def one_of_each(
    company_id: UUID,
    association_id: UUID,
    unit_id: UUID,
    document_id: UUID,
    using: str = "default",
    content: bytes = PICTURE,
) -> dict[str, UUID]:
    """One row of each of the fifteen tables for a company, by raw SQL: the
    id of each, by its table, in the order of `INSPECTION_TABLES`.

    A rule line for the lawn, a round, one photograph of the home with its
    bytes, that photograph's withdrawal, the home's first violation for the
    lawn and its closing as withdrawn, a finding on the photograph for that
    violation, a first notice and its one sighting. The commands would not
    leave a withdrawn photograph with a finding: the database holds no rule
    on it, and one photograph keeps each table to one row.

    Then the five of the agent that reads the photographs, on those same
    rows: a reading of the photograph that found nothing, the rule line it
    was held against, one finding it led to, one closing the runner
    proposed for the violation from the photograph, and a person's look at
    the photograph. The database holds no rule between a reading's outcome
    and its proposals, nor on which command a proposal is of: the commands
    do. The three rows they name outside the fifteen are the company's
    own, its agent, its proposal and its staff member of the lowest id
    each, and are written here, by raw SQL, only where the company has
    none: for a company of the tests' fixture, which has all three, no row
    is written outside the fifteen tables.
    """
    rule = insert_rule(company_id, association_id, document_id, using=using)
    walk = insert_round(company_id, association_id, using=using)
    photograph = insert_photograph(
        company_id,
        walk,
        unit_id,
        using=using,
        sha256=sha256(content),
        byte_count=len(content),
    )
    image = insert_image(company_id, photograph, content, using=using)
    withdrawal = insert_withdrawal(company_id, photograph, using=using)
    violation = insert_violation(company_id, association_id, unit_id, using=using)
    closing = insert_closing(company_id, violation, unit_id, using=using)
    finding = insert_finding(company_id, photograph, rule, violation, using=using)
    notice = insert_notice(company_id, violation, rule, photograph, using=using)
    sighting = insert_sighting(company_id, notice, finding, using=using)
    agent = an_agent(company_id, using)
    proposal = a_proposal(company_id, using)
    staff_member = a_staff_member(company_id, using)
    reading = insert_reading(company_id, photograph, agent, using=using)
    reading_rule = insert_reading_rule(company_id, reading, rule, using=using)
    reading_proposal = insert_reading_proposal(
        company_id, reading, proposal, using=using
    )
    closing_proposal = insert_closing_proposal(
        company_id, violation, photograph, agent, proposal, using=using
    )
    look = insert_look(company_id, photograph, staff_member, using=using)
    made = {
        "inspection_rule": rule,
        "inspection_round": walk,
        "inspection_photograph": photograph,
        "inspection_photograph_image": image,
        "inspection_photograph_withdrawal": withdrawal,
        "violation": violation,
        "violation_closing": closing,
        "inspection_finding": finding,
        "violation_notice": notice,
        "violation_notice_sighting": sighting,
        "photograph_reading": reading,
        "photograph_reading_rule": reading_rule,
        "photograph_reading_proposal": reading_proposal,
        "violation_closing_proposal": closing_proposal,
        "photograph_look": look,
    }
    assert tuple(made) == INSPECTION_TABLES
    return made


# --- One more acceptable row, on parents of its own ------------------------------


@dataclass
class Ground:
    """What rows of the fifteen tables stand on, for one company: an
    association, one of its homes and one of its documents, and, written
    when the ground is made, one rule line for the lawn and one round; and
    the company's agent and its staff member of the lowest id, each
    written when the ground is made where the company has none. `row`
    gives one more acceptable row of a table; where a key allows one row
    for a parent, the row stands on a parent of its own, written here."""

    company_id: UUID
    association_id: UUID
    unit_id: UUID
    document_id: UUID
    using: str = "default"
    # The one rule line and the one round every row of this ground names
    # that needs one. Written at once, and not when first asked for: a row
    # written inside a statement that is refused is taken back with it.
    rule_id: UUID = field(init=False)
    round_id: UUID = field(init=False)
    # The agent and the staff member a row of the five names. Found, or
    # written, at once, for the same reason.
    agent_id: UUID = field(init=False)
    staff_user_id: UUID = field(init=False)
    _numbers: Iterator[int] = field(default_factory=lambda: itertools.count(1))

    def __post_init__(self) -> None:
        self.rule_id = self.row("inspection_rule")
        self.round_id = self.row("inspection_round")
        self.agent_id = an_agent(self.company_id, self.using)
        self.staff_user_id = a_staff_member(self.company_id, self.using)

    def proposal(self) -> UUID:
        """One more proposal of the company, which no row names yet."""
        return insert_proposal(self.company_id, self.agent_id, using=self.using)

    def day(self) -> str:
        """A day no earlier call returned: no round of this ground has it."""
        return (FIRST_DAY + datetime.timedelta(days=next(self._numbers))).isoformat()

    def home(self) -> UUID:
        """One more home of the association, with no row of the ten."""
        return insert_unit(
            self.company_id,
            self.association_id,
            f"R{next(self._numbers)}",
            self.using,
        )

    def acceptable(self, table: str) -> dict[str, Any]:
        """The columns of one more row of `table` that the database
        accepts."""
        company_id = self.company_id
        if table == "inspection_rule":
            return rule_row(company_id, self.association_id, self.document_id)
        if table == "inspection_round":
            return round_row(company_id, self.association_id, walked_on=self.day())
        if table == "inspection_photograph":
            return photograph_row(company_id, self.round_id, self.unit_id)
        if table == "inspection_photograph_image":
            return image_row(company_id, self.row("inspection_photograph"))
        if table == "inspection_photograph_withdrawal":
            return withdrawal_row(company_id, self.row("inspection_photograph"))
        if table == "violation":
            # A home of its own: the home's first violation for the lawn.
            return violation_row(company_id, self.association_id, self.home())
        if table == "violation_closing":
            home = self.home()
            violation = insert_violation(
                company_id, self.association_id, home, using=self.using
            )
            return closing_row(company_id, violation, home)
        if table == "inspection_finding":
            return finding_row(
                company_id,
                self.row("inspection_photograph"),
                self.rule_id,
                self.row("violation"),
            )
        if table == "violation_notice":
            return notice_row(
                company_id,
                self.row("violation"),
                self.rule_id,
                self.row("inspection_photograph"),
            )
        if table == "violation_notice_sighting":
            return sighting_row(
                company_id,
                self.row("violation_notice"),
                self.row("inspection_finding"),
            )
        if table == "photograph_reading":
            # A photograph of its own: a photograph is read once.
            return reading_row(
                company_id, self.row("inspection_photograph"), self.agent_id
            )
        if table == "photograph_reading_rule":
            # A reading of its own: a reading holds one line for a kind.
            return reading_rule_row(
                company_id, self.row("photograph_reading"), self.rule_id
            )
        if table == "photograph_reading_proposal":
            # A reading and a proposal of its own.
            return reading_proposal_row(
                company_id, self.row("photograph_reading"), self.proposal()
            )
        if table == "violation_closing_proposal":
            # A violation, a photograph and a proposal of its own.
            return closing_proposal_row(
                company_id,
                self.row("violation"),
                self.row("inspection_photograph"),
                self.agent_id,
                self.proposal(),
            )
        if table == "photograph_look":
            # A photograph of its own: a photograph is marked once.
            return look_row(
                company_id, self.row("inspection_photograph"), self.staff_user_id
            )
        raise AssertionError(f"{table} is not one of the fifteen tables")

    def row(self, table: str, **columns: Any) -> UUID:
        """Insert one more row of `table`, acceptable but for what `columns`
        say, and return its id."""
        return insert(table, {**self.acceptable(table), **columns}, self.using)
