"""Test support for the loader tests: running the two commands the way
`manage.py` does, a hand-written world of 13 commands, and what a loaded
world must look like in the database.

Not a test module.
"""

import json
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import models

from accounts.models import Company, StaffUser
from tenancy.models import (
    Association,
    BoardSeat,
    Ownership,
    Person,
    Residency,
    StaffAssignment,
    Unit,
    Vendor,
)
from world.generator import WORLD_FILE, dump_line
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE

Json = dict[str, Any]

# The arrays of world.json that are loaded with one command per entry, in
# the order the spec lists them. Written out here, not imported from the
# loader, so the tests do not take the loader's word for it.
COMMAND_ARRAYS = (
    "associations",
    "units",
    "persons",
    "ownerships",
    "residencies",
    "board_seats",
    "vendors",
    "staff_assignments",
)
ID_MAP_SECTIONS = {
    "company",
    "staff",
    "associations",
    "units",
    "persons",
    "ownerships",
    "residencies",
    "board_seats",
    "vendors",
}


@dataclass(frozen=True)
class Ran:
    """How a management command ended: the status `manage.py` would exit
    with, and everything it printed, the error's reason included."""

    exit_code: int
    output: str


def run(command: str, folder: Path, *flags: str) -> Ran:
    """Run `load_world` or `verify_world` on `folder`."""
    out = StringIO()
    try:
        call_command(command, "--dir", str(folder), *flags, stdout=out)
    except CommandError as exc:
        return Ran(exc.returncode, out.getvalue() + str(exc))
    return Ran(0, out.getvalue())


def load(folder: Path, *flags: str) -> Ran:
    return run("load_world", folder, *flags)


def verify(folder: Path, *flags: str) -> Ran:
    return run("verify_world", folder, *flags)


def read_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def read_world(folder: Path) -> Json:
    world: Json = read_json(folder / WORLD_FILE)
    return world


def write_world_file(folder: Path, world: Json) -> None:
    (folder / WORLD_FILE).write_text(dump_line(world), encoding="ascii")


def read_id_map(folder: Path) -> Json:
    id_map: Json = read_json(folder / ID_MAP_FILE)
    return id_map


def read_report(folder: Path) -> list[Json]:
    report: list[Json] = read_json(folder / LOAD_REPORT_FILE)
    return report


def command_count(world: Json) -> int:
    """How many entity commands loading `world` takes."""
    return sum(len(world[array]) for array in COMMAND_ARRAYS)


def expected_counts(world: Json) -> dict[str, int]:
    """Rows of every fenced table after `world` is loaded into a company of
    its own: what `actions.tests.world.table_counts()` must return."""
    commands = command_count(world)
    return {
        "company": 1,
        "staff_user": len(world["staff"]),
        "association": len(world["associations"]),
        "unit": len(world["units"]),
        "person": len(world["persons"]),
        "ownership": sum(len(entry["persons"]) for entry in world["ownerships"]),
        "residency": sum(len(entry["persons"]) for entry in world["residencies"]),
        "board_seat": len(world["board_seats"]),
        "vendor": len(world["vendors"]),
        "staff_assignment": len(world["staff_assignments"]),
        # The loader makes no agent and no proposal.
        "agent": 0,
        "autonomy_setting": 0,
        "spend_cap": 0,
        "proposal": 0,
        # One stored result per entity command; one audit entry per command
        # and one per staff user, from the bootstrap functions.
        "command_result": commands,
        "audit_entry": commands + len(world["staff"]),
        # The loader writes nothing to the ledger.
        "ledger_fund": 0,
        "ledger_account": 0,
        "ledger_period": 0,
        "journal_entry": 0,
        "journal_line": 0,
        "owner_charge": 0,
        "owner_payment": 0,
        "owner_application": 0,
        "vendor_bill": 0,
        "period_balance": 0,
        "vendor_bill_approval": 0,
        "vendor_payment": 0,
        "bank_account": 0,
        "bank_statement": 0,
        "bank_line": 0,
        "bank_match": 0,
        "bank_reconciliation": 0,
        # The loader takes in no email.
        "inbound_email": 0,
        "invoice_coding": 0,
        # The loader makes no login to the owner portal and invites nobody.
        "portal_user": 0,
        "portal_invite": 0,
        "ledger_budget": 0,
        "ledger_budget_line": 0,
        # The loader makes no board packet.
        "board_packet": 0,
        # The loader records no document: loading the world's documents is
        # a step of its own.
        "document": 0,
        "document_section": 0,
        # The loader closes no fiscal year.
        "ledger_fiscal_year_close": 0,
        # The loader takes in no lender questionnaire.
        "lender_questionnaire": 0,
        "questionnaire_draft": 0,
        "questionnaire_answer_sheet": 0,
        # The loader drafts no board report.
        "board_report_draft": 0,
        # The loader prepares no close.
        "close_preparation": 0,
        # The loader records nothing of what is on file for a vendor:
        # loading the vendors' records is a step of its own.
        "vendor_tax_form": 0,
        "vendor_insurance_certificate": 0,
        "vendor_license": 0,
        # The loader finishes no email and calls no two emails different:
        # both are a person's to do.
        "email_handling": 0,
        "different_invoices": 0,
        # The loader gives no bill a due day: every bill of the world is
        # due by the default terms.
        "vendor_bill_due_day": 0,
        # The loader records no review, no packet given or ratified and no
        # answer sheet sent: each is a person's word.
        "reconciliation_review": 0,
        "packet_delivery": 0,
        "packet_ratification": 0,
        "answer_sheet_delivery": 0,
        # The loader records no rule line, starts no round, adds no
        # photograph and records no finding, notice or closing: loading the
        # world's inspections is a step of its own.
        "inspection_rule": 0,
        "inspection_round": 0,
        "inspection_photograph": 0,
        "inspection_photograph_image": 0,
        "inspection_photograph_withdrawal": 0,
        "violation": 0,
        "violation_closing": 0,
        "inspection_finding": 0,
        "violation_notice": 0,
        "violation_notice_sighting": 0,
        # The loader reads no photograph, proposes no finding and no
        # closing, and marks no photograph as looked at: the agent that
        # reads the photographs is a step of its own, and a look is a
        # person's word.
        "photograph_reading": 0,
        "photograph_reading_rule": 0,
        "photograph_reading_proposal": 0,
        "violation_closing_proposal": 0,
        "photograph_look": 0,
        # The loader takes no owner's email in, finalizes no reply and sets
        # none aside: loading the world's owners' emails is a step of its
        # own.
        "owner_email": 0,
        "owner_reply": 0,
        "owner_email_handling": 0,
        # The loader drafts no reply: what the Owner reply agent makes of
        # the world's emails is a step of its own
        # (docs/specs/m4-2-2-owner-reply-agent.md).
        "owner_reply_draft": 0,
        # The loader makes no login to the vendor's portal and invites no
        # vendor: both are a person's to do.
        "vendor_portal_invite": 0,
        "vendor_portal_user": 0,
        # The loader asks no question in an owner's name.
        "owner_question": 0,
        "owner_question_handling": 0,
        "assistant_answer": 0,
        "assistant_reading": 0,
        "person_asked": 0,
        # Nor sends an invoice in a vendor's.
        "vendor_submission": 0,
        "vendor_submission_return": 0,
        # Nor sends or decides an architectural request.
        "architectural_request": 0,
        "architectural_decide_by": 0,
        "architectural_decision": 0,
        "architectural_reading": 0,
        # Nor says what insurance a vendor must carry, nor records what
        # stands on a certificate: the world's certificates hold no amount.
        "liability_requirement": 0,
        "vendor_insurance_detail": 0,
        # Nor has the documents of one read, or records a rule of them.
        "sheet_request": 0,
        "sheet_reading": 0,
        "association_rule": 0,
        # Nor saves a reserve plan: the demo's one is a step of its own
        # (docs/specs/f1-reserve-fund-planner.md).
        "reserve_plan": 0,
        # Nor checks a bill the invoice agent read.
        "invoice_check": 0,
        "invoice_check_ruling": 0,
        "invoice_mistake": 0,
    }


def assert_loaded(world: Json, ids: Json) -> None:
    """Every row of the company that is set is the one `world` describes,
    under the id that id-map.json records for it, and there is no other row."""
    assert set(ids) == ID_MAP_SECTIONS

    company = Company.objects.get()
    assert (str(company.id), company.name) == (ids["company"], world["company"]["name"])

    staff = {
        str(user.id): (user.email, user.role, user.is_active)
        for user in StaffUser.objects.all()
    }
    assert staff == {
        ids["staff"][entry["key"]]: (entry["email"], entry["role"], True)
        for entry in world["staff"]
    }

    associations = {
        str(row.id): (row.name, row.kind, row.state, row.fiscal_year_start_month)
        for row in Association.objects.all()
    }
    assert associations == {
        ids["associations"][entry["key"]]: (
            entry["name"],
            entry["kind"],
            entry["state"],
            entry["fiscal_year_start_month"],
        )
        for entry in world["associations"]
    }

    # A unit takes its city and postal code from its association.
    place = {
        entry["key"]: (entry["city"], entry["postal_code"])
        for entry in world["associations"]
    }
    units = {
        str(row.id): (
            str(row.association_id),
            row.label,
            row.street,
            row.city,
            row.postal_code,
        )
        for row in Unit.objects.all()
    }
    assert units == {
        ids["units"][entry["key"]]: (
            ids["associations"][entry["association"]],
            entry["label"],
            entry["street"],
            *place[entry["association"]],
        )
        for entry in world["units"]
    }

    persons = {
        str(row.id): (row.full_name, row.email, row.phone)
        for row in Person.objects.all()
    }
    assert persons == {
        ids["persons"][entry["key"]]: (
            entry["full_name"],
            entry["email"],
            entry["phone"],
        )
        for entry in world["persons"]
    }

    _assert_occupants(Ownership, world["ownerships"], ids, "ownerships", "own")
    _assert_occupants(Residency, world["residencies"], ids, "residencies", "res")

    seats = {
        str(row.id): (
            str(row.association_id),
            str(row.person_id),
            row.title,
            row.start_date.isoformat(),
            row.end_date,
        )
        for row in BoardSeat.objects.all()
    }
    assert seats == {
        ids["board_seats"][f"seat:{entry['association']}:{entry['person']}"]: (
            ids["associations"][entry["association"]],
            ids["persons"][entry["person"]],
            entry["title"],
            entry["start_date"],
            None,
        )
        for entry in world["board_seats"]
    }

    vendors = {
        str(row.id): (row.name, row.trade, row.email, row.phone, row.is_active)
        for row in Vendor.objects.all()
    }
    assert vendors == {
        ids["vendors"][entry["key"]]: (
            entry["name"],
            entry["trade"],
            entry["email"],
            entry["phone"],
            True,
        )
        for entry in world["vendors"]
    }

    # Staff assignments are not in the id map; the pairs must match.
    assignments = sorted(
        (str(association_id), str(staff_user_id))
        for association_id, staff_user_id in StaffAssignment.objects.values_list(
            "association_id", "staff_user_id"
        )
    )
    assert assignments == sorted(
        (ids["associations"][entry["association"]], ids["staff"][entry["staff"]])
        for entry in world["staff_assignments"]
    )


def _assert_occupants(
    model: type[models.Model],
    entries: list[Json],
    ids: Json,
    section: str,
    prefix: str,
) -> None:
    """Ownership or residency rows: one open row per person of each entry,
    under the ids recorded for the entry, in the entry's person order."""
    rows = {
        str(row_id): (str(unit_id), str(person_id), start_date.isoformat(), end_date)
        for row_id, unit_id, person_id, start_date, end_date in (
            model._default_manager.values_list(
                "id", "unit_id", "person_id", "start_date", "end_date"
            )
        )
    }
    expected = {}
    for entry in entries:
        row_ids = ids[section][f"{prefix}:{entry['unit']}"]
        for row_id, person in zip(row_ids, entry["persons"], strict=True):
            expected[row_id] = (
                ids["units"][entry["unit"]],
                ids["persons"][person],
                entry["start_date"],
                None,
            )
    assert rows == expected
    assert set(ids[section]) == {f"{prefix}:{entry['unit']}" for entry in entries}


def tiny_world() -> Json:
    """A hand-written world of one association, loaded with 13 commands, for
    the tests that need a loaded company and not the small world's size.

    Person 1 has no phone and the vendor has no email, as the generator
    never writes them, so the loader's handling of a missing value is used.
    """
    start = "2025-01-01"
    return {
        "seed": 7,
        "scale": "small",
        "company": {
            "key": "company",
            "name": "Synthetic Management Co. (seed 7, small)",
        },
        "staff": [
            {"key": "staff-admin", "email": "admin@example.com", "role": "admin"},
            {
                "key": "staff-manager-1",
                "email": "manager1@example.com",
                "role": "manager",
            },
        ],
        "associations": [
            {
                "key": "assoc-001",
                "name": "Tiny Townhomes",
                "kind": "townhome",
                "state": "TX",
                "city": "Port Tiny",
                "postal_code": "75001",
                "fiscal_year_start_month": 1,
                "assessment_frequency": "monthly",
                "assessment_cents_2025": 32500,
                "assessment_cents_2026": 33800,
            }
        ],
        "units": [
            {
                "key": "unit-001-0001",
                "association": "assoc-001",
                "label": "0001",
                "street": "1 Tiny Way",
            },
            {
                "key": "unit-001-0002",
                "association": "assoc-001",
                "label": "0002",
                "street": "2 Tiny Way",
            },
        ],
        "persons": [
            {
                "key": "person-000001",
                "full_name": "Tiny Person One",
                "email": "person-000001@example.com",
                "phone": None,
            },
            {
                "key": "person-000002",
                "full_name": "Tiny Person Two",
                "email": "person-000002@example.com",
                "phone": "555-0102",
            },
            {
                "key": "person-000003",
                "full_name": "Tiny Person Three",
                "email": "person-000003@example.com",
                "phone": "555-0103",
            },
        ],
        "ownerships": [
            {
                "unit": "unit-001-0001",
                "persons": ["person-000001", "person-000002"],
                "start_date": start,
            },
            {
                "unit": "unit-001-0002",
                "persons": ["person-000001"],
                "start_date": start,
            },
        ],
        "residencies": [
            {
                "unit": "unit-001-0001",
                "persons": ["person-000001", "person-000002"],
                "start_date": start,
            },
            {
                "unit": "unit-001-0002",
                "persons": ["person-000003"],
                "start_date": start,
            },
        ],
        "board_seats": [
            {
                "association": "assoc-001",
                "person": "person-000001",
                "title": "president",
                "start_date": start,
            }
        ],
        "vendors": [
            {
                "key": "vendor-001",
                "name": "Tiny Plumbing",
                "trade": "plumbing",
                "email": None,
                "phone": "555-0111",
            }
        ],
        "staff_assignments": [{"association": "assoc-001", "staff": "staff-manager-1"}],
    }


def tiny_dir(folder: Path) -> Path:
    """Write the tiny world's world.json into `folder` and return it."""
    write_world_file(folder, tiny_world())
    return folder
