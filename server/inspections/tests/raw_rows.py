"""Rows of the ten tables of the inspections written by raw SQL, around the
commands, for the tests of what the database itself holds
(docs/specs/m4-7-1-inspections.md, "Tables").

Each table has a function that gives a row the database accepts, as a
dictionary of its columns, and one that inserts it. `Ground` gives one more
acceptable row of any of the ten on parents of its own, so that a test
changes the one thing it is about. `one_of_each` writes one row of each of
the ten.

Not a test module. Every name here is made up, and every picture is bytes
written out by `png` of `inspections/tests/support.py`.
"""

import datetime
import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from inspections.tests.support import INSPECTION_TABLES, png, run_sql, sha256

# The bytes a photograph's row names unless a test says otherwise.
PICTURE = png(tail=b"a made-up front")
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
    """One row of each of the ten tables for a company, by raw SQL: the id
    of each, by its table, in the order of `INSPECTION_TABLES`.

    A rule line for the lawn, a round, one photograph of the home with its
    bytes, that photograph's withdrawal, the home's first violation for the
    lawn and its closing as withdrawn, a finding on the photograph for that
    violation, a first notice and its one sighting. The commands would not
    leave a withdrawn photograph with a finding: the database holds no rule
    on it, and one photograph keeps each table to one row.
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
    }
    assert tuple(made) == INSPECTION_TABLES
    return made


# --- One more acceptable row, on parents of its own ------------------------------


@dataclass
class Ground:
    """What rows of the ten tables stand on, for one company: an
    association, one of its homes and one of its documents, and, written
    when the ground is made, one rule line for the lawn and one round.
    `row` gives one more acceptable row of a table; where a key allows one
    row for a parent, the row stands on a parent of its own, written
    here."""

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
    _numbers: Iterator[int] = field(default_factory=lambda: itertools.count(1))

    def __post_init__(self) -> None:
        self.rule_id = self.row("inspection_rule")
        self.round_id = self.row("inspection_round")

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
        raise AssertionError(f"{table} is not one of the ten tables")

    def row(self, table: str, **columns: Any) -> UUID:
        """Insert one more row of `table`, acceptable but for what `columns`
        say, and return its id."""
        return insert(table, {**self.acceptable(table), **columns}, self.using)
