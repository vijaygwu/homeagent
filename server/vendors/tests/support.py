"""Test support for the vendors' records: payloads of the three commands
and of the two of docs/specs/v3-insurance-required.md, what the three tables
hold, rows written by raw SQL, around the commands, and vendors made by
commands, one in each standing.

Not a test module. Every number here begins DEMO-, every carrier is one of
the world's made-up insurers, and nothing is shaped like a taxpayer number.
"""

import datetime
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from django.db import connections

from actions.actor import Actor
from actions.tests.world import table_counts
from conftest import executed, run_command

VENDOR_RECORD_TABLES = (
    "vendor_tax_form",
    "vendor_insurance_certificate",
    "vendor_license",
)
TAX_FORM = "record_vendor_tax_form"
INSURANCE = "record_vendor_insurance"
LICENSE = "record_vendor_license"
COMMANDS = (TAX_FORM, INSURANCE, LICENSE)
# The key of each command's result.
RESULT_KEYS = {
    TAX_FORM: "tax_form_id",
    INSURANCE: "certificate_id",
    LICENSE: "license_id",
}
# The table each command writes its one row to.
TABLES = dict(zip(COMMANDS, VENDOR_RECORD_TABLES, strict=True))
REQUIRE = "set_liability_requirement"
CERTIFICATE = "record_insurance_certificate"
# What the tests' companies require for each occurrence and in total: a
# million dollars and two, in cents.
LEAST_EACH = 100_000_000
LEAST_TOTAL = 200_000_000
CARRIER = "Brambleton Indemnity Mutual"
ISSUER = "Demo licensing board"

# The fixed day the tests of the rule ask about, and the days around it.
ON = datetime.date(2026, 12, 15)
# Thirty days from it, the last day that still expires soon, and the first
# day that does not.
SOON = datetime.date(2027, 1, 14)
NOT_SOON = datetime.date(2027, 1, 15)
ENDED = datetime.date(2026, 12, 14)


def run_sql(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    """Run one statement; return its rows, or [] if it returns none."""
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def new_vendor(actor: Actor, name: str | None = None, trade: str = "plumbing") -> UUID:
    """A new vendor with nothing on file."""
    result = executed(
        "create_vendor",
        {"name": name or f"Vendor {uuid4().hex[:10]}", "trade": trade},
        actor,
    )
    return UUID(result["vendor_id"])


def _day(day: Any) -> Any:
    return day.isoformat() if isinstance(day, datetime.date) else day


def tax_form_payload(vendor_id: UUID | str, **fields: Any) -> dict[str, Any]:
    """A payload `record_vendor_tax_form` accepts."""
    return {
        "vendor_id": str(vendor_id),
        "received_on": "2024-05-06",
        "tax_classification": "partnership",
        **{name: _day(value) for name, value in fields.items()},
    }


def insurance_payload(vendor_id: UUID | str, **fields: Any) -> dict[str, Any]:
    """A payload `record_vendor_insurance` accepts."""
    return {
        "vendor_id": str(vendor_id),
        "kind": "general_liability",
        "carrier": CARRIER,
        "policy_number": "DEMO-GL-000042",
        "expires_on": "2031-06-01",
        **{name: _day(value) for name, value in fields.items()},
    }


def license_payload(vendor_id: UUID | str, **fields: Any) -> dict[str, Any]:
    """A payload `record_vendor_license` accepts."""
    return {
        "vendor_id": str(vendor_id),
        "license_number": "DEMO-LIC-000042",
        "issued_by": ISSUER,
        "expires_on": "2031-06-01",
        **{name: _day(value) for name, value in fields.items()},
    }


PAYLOADS: dict[str, Callable[..., dict[str, Any]]] = {
    TAX_FORM: tax_form_payload,
    INSURANCE: insurance_payload,
    LICENSE: license_payload,
}


def record_tax_form(actor: Actor, vendor_id: UUID, **fields: Any) -> UUID:
    """Record a tax form the test needs, and return its id."""
    result = executed(TAX_FORM, tax_form_payload(vendor_id, **fields), actor)
    return UUID(result["tax_form_id"])


def record_insurance(actor: Actor, vendor_id: UUID, **fields: Any) -> UUID:
    """Record a certificate the test needs, and return its id."""
    result = executed(INSURANCE, insurance_payload(vendor_id, **fields), actor)
    return UUID(result["certificate_id"])


def record_license(actor: Actor, vendor_id: UUID, **fields: Any) -> UUID:
    """Record a license the test needs, and return its id."""
    result = executed(LICENSE, license_payload(vendor_id, **fields), actor)
    return UUID(result["license_id"])


def requirement_payload(**fields: Any) -> dict[str, Any]:
    """A payload `set_liability_requirement` accepts: a certificate from
    every vendor, of at least the two amounts."""
    return {
        "certificate_required": True,
        "least_each_cents": LEAST_EACH,
        "least_total_cents": LEAST_TOTAL,
        **fields,
    }


def cover_payload(**fields: Any) -> dict[str, Any]:
    """One cover of a certificate, of exactly the two amounts."""
    return {
        "kind": "general_liability",
        "carrier": CARRIER,
        "policy_number": "DEMO-GL-000042",
        "begins_on": "2024-06-01",
        "expires_on": "2031-06-01",
        "each_occurrence_cents": LEAST_EACH,
        "total_cents": LEAST_TOTAL,
        **{name: _day(value) for name, value in fields.items()},
    }


def compensation_payload(**fields: Any) -> dict[str, Any]:
    """A cover of workers' compensation, which has no amounts."""
    return cover_payload(
        **{
            "kind": "workers_compensation",
            "policy_number": "DEMO-WC-000042",
            "each_occurrence_cents": None,
            "total_cents": None,
            **fields,
        }
    )


def certificate_payload(
    vendor_id: UUID | str, *covers: dict[str, Any], **fields: Any
) -> dict[str, Any]:
    """A payload `record_insurance_certificate` accepts, with these covers,
    or with one of general liability of exactly the two amounts."""
    return {
        "vendor_id": str(vendor_id),
        "insured_name": "Made-up Roofing LLC",
        "also_insured": [],
        "covers": list(covers) or [cover_payload()],
        **fields,
    }


def hold_to(actor: Actor, **fields: Any) -> None:
    """The company requires this from now on: `unchanged` where it did."""
    outcome = run_command(REQUIRE, requirement_payload(**fields), actor)
    assert outcome.outcome == "executed" or outcome.error_code == "unchanged", outcome


def record_certificate(
    actor: Actor, vendor_id: UUID, *covers: dict[str, Any], **fields: Any
) -> list[UUID]:
    """Record a certificate with what stands on it, and return the ids of
    its rows, one for each cover."""
    result = executed(
        CERTIFICATE, certificate_payload(vendor_id, *covers, **fields), actor
    )
    return [UUID(row_id) for row_id in result["certificate_ids"]]


def record_rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the three tables that the company that is set can
    see."""
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in VENDOR_RECORD_TABLES
    }


def state() -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: every row of the
    three tables, and the row counts of every table but the audit log."""
    counts = table_counts()
    del counts["audit_entry"]
    return (record_rows(), counts)


# --- Rows by raw SQL, around the commands ----------------------------------------


def _insert(table: str, row: dict[str, Any], using: str) -> UUID:
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def insert_tax_form(
    company_id: UUID, vendor_id: UUID, using: str = "default", **columns: Any
) -> UUID:
    """Insert a tax form by raw SQL, recorded by the system, unless
    `columns` say otherwise."""
    row = {
        "company_id": company_id,
        "vendor_id": vendor_id,
        "received_on": "2024-05-06",
        "tax_classification": "partnership",
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }
    return _insert("vendor_tax_form", row, using)


def insert_certificate(
    company_id: UUID, vendor_id: UUID, using: str = "default", **columns: Any
) -> UUID:
    """Insert a certificate by raw SQL, recorded by the system, unless
    `columns` say otherwise."""
    row = {
        "company_id": company_id,
        "vendor_id": vendor_id,
        "kind": "general_liability",
        "carrier": CARRIER,
        "policy_number": "DEMO-GL-000042",
        "expires_on": "2031-06-01",
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }
    return _insert("vendor_insurance_certificate", row, using)


def insert_license(
    company_id: UUID, vendor_id: UUID, using: str = "default", **columns: Any
) -> UUID:
    """Insert a license by raw SQL, recorded by the system, unless
    `columns` say otherwise."""
    row = {
        "company_id": company_id,
        "vendor_id": vendor_id,
        "license_number": "DEMO-LIC-000042",
        "issued_by": ISSUER,
        "expires_on": "2031-06-01",
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }
    return _insert("vendor_license", row, using)


INSERTS: dict[str, Callable[..., UUID]] = {
    "vendor_tax_form": insert_tax_form,
    "vendor_insurance_certificate": insert_certificate,
    "vendor_license": insert_license,
}


# --- Vendors in every standing ---------------------------------------------------


def vendors_in_every_state(actor: Actor, label: str = "") -> dict[str, UUID]:
    """Vendors made by commands, by the state each stands in on `ON`: one
    in each of the eight states, and three whose state turns on which row
    stands. Each has a name that begins with its state, and `label` after
    it. The company requires a certificate of at least `LEAST_EACH` for
    each occurrence from here on, for every vendor it has."""
    hold_to(actor, least_total_cents=None)

    def vendor(state: str) -> UUID:
        return new_vendor(actor, f"{state} {label}{uuid4().hex[:6]}")

    vendors = {}
    # No tax form, whatever else is on file: cover and a license in force.
    no_form = vendors["no_tax_form"] = vendor("no_tax_form")
    record_insurance(actor, no_form)
    record_license(actor, no_form)
    # A form, and no certificate where one is required.
    missing = vendors["insurance_missing"] = vendor("insurance_missing")
    record_tax_form(actor, missing)
    # A form, and cover that ended the day before.
    expired = vendors["insurance_expired"] = vendor("insurance_expired")
    record_tax_form(actor, expired)
    record_insurance(actor, expired, expires_on=ENDED)
    record_license(actor, expired)
    # A form, cover in force, and a license that ended the day before.
    lapsed = vendors["license_expired"] = vendor("license_expired")
    record_tax_form(actor, lapsed)
    record_insurance(actor, lapsed)
    record_license(actor, lapsed, expires_on=ENDED)
    # Cover in force for half of what is required.
    below = vendors["insurance_below"] = vendor("insurance_below")
    record_tax_form(actor, below)
    record_certificate(
        actor, below, cover_payload(each_occurrence_cents=LEAST_EACH // 2)
    )
    # Cover that ends thirty days on, and a license in force.
    soon = vendors["insurance_expiring"] = vendor("insurance_expiring")
    record_tax_form(actor, soon)
    record_insurance(actor, soon, expires_on=SOON)
    record_license(actor, soon)
    # A license that ends on the day itself, and cover in force.
    license_soon = vendors["license_expiring"] = vendor("license_expiring")
    record_tax_form(actor, license_soon)
    record_insurance(actor, license_soon)
    record_license(actor, license_soon, expires_on=ON)
    # A form, and cover in force with no amount recorded, which marks
    # nobody: in good standing.
    good = vendors["good"] = vendor("good")
    record_tax_form(actor, good)
    record_insurance(actor, good)
    # Two kinds of cover, of which one has ended: insured through the day
    # the first of them ends.
    two_kinds = vendors["insurance_expired: two kinds"] = vendor("two_kinds")
    record_tax_form(actor, two_kinds)
    record_insurance(actor, two_kinds)
    record_insurance(
        actor,
        two_kinds,
        kind="workers_compensation",
        policy_number="DEMO-WC-000042",
        expires_on=ENDED,
    )
    # A newer certificate after an expired one: the newer one stands.
    renewed = vendors["good: renewed"] = vendor("renewed")
    record_tax_form(actor, renewed)
    record_insurance(actor, renewed, expires_on=ENDED)
    record_insurance(actor, renewed, expires_on=NOT_SOON)
    # A newer certificate that ends earlier than the older one, and has run
    # out: the row recorded last decides, and not the row with the latest
    # day.
    older_day = vendors["insurance_expired: the newer row"] = vendor("newer_row")
    record_tax_form(actor, older_day)
    record_insurance(actor, older_day, expires_on=NOT_SOON)
    record_insurance(actor, older_day, expires_on=ENDED)
    return vendors


def vendor_record_commands(folder: Path) -> int:
    """How many commands the demo's two steps of the vendors' records
    execute on a database that does not hold them: one for each line of
    the file the first of the two writes beside the world, counted here
    from the file itself."""
    lines = (folder / "vendor-records.jsonl").read_bytes().splitlines()
    assert lines, "the file holds the world's records"
    return len(lines)


def state_of(label: str) -> str:
    """The state a vendor of `vendors_in_every_state` stands in on `ON`,
    from its label."""
    return label.split(":")[0]
