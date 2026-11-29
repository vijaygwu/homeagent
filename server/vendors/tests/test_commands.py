"""The three commands of the vendors' records, in process and over HTTP
(V2-6 to V2-8): what each stores, what a payload must hold, who may call
one and what an agent may do with it.

The tables themselves are in test_tables.py.
"""

import datetime
import json
from typing import Any
from uuid import UUID

import pytest

from actions.execute import autonomy_level
from actions.models import Proposal
from actions.registry import registered_commands
from actions.tests.world import ROLES, World, audit_entry_of, post_command
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from ledger.tests.actors import system_actor
from tenancy.context import set_company
from vendors.models import VendorInsuranceCertificate, VendorLicense, VendorTaxForm
from vendors.tests.support import (
    CARRIER,
    COMMANDS,
    INSURANCE,
    ISSUER,
    LICENSE,
    PAYLOADS,
    RESULT_KEYS,
    TABLES,
    TAX_FORM,
    insurance_payload,
    license_payload,
    new_vendor,
    record_rows,
    run_sql,
    state,
    tax_form_payload,
)

MISSING = "01960000-0000-7000-8000-00000000dead"
MODELS = {
    TAX_FORM: VendorTaxForm,
    INSURANCE: VendorInsuranceCertificate,
    LICENSE: VendorLicense,
}


def _stored(command: str, row_id: str | UUID) -> dict[str, Any]:
    """One row as it is stored, by the names of its columns, but for its
    id and the time it was written."""
    ((row,),) = run_sql(
        f"SELECT to_jsonb(r) - 'id' - 'created_at' FROM {TABLES[command]} r "
        "WHERE id = %s",
        [row_id],
    )
    stored: dict[str, Any] = json.loads(row) if isinstance(row, str) else row
    return stored


# --- V2-6: what is stored ---------------------------------------------------------


@pytest.mark.django_db
def test_each_command_stores_its_row(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=each of the three commands stores one row, with its fields
    and the caller, and a newer record is a new row;
    fails_when=a field is changed or lost, a text is stored with the space
    it was given with, the caller is not recorded, or a second certificate
    of a kind or a second license of a number is refused;
    no_claim=one vendor of one company.
    """
    admin = world.admin
    vendor_id = new_vendor(admin)
    company_id = str(world.company.id)
    recorded_by = {
        "recorded_by_type": "staff",
        "recorded_by_id": str(world.staff_ids["admin"]),
    }
    before = record_rows()

    outcome = run_command(
        TAX_FORM,
        {
            "vendor_id": str(vendor_id),
            "received_on": " 2024-10-11\n",
            "tax_classification": "individual",
        },
        admin,
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None and set(outcome.result) == {"tax_form_id"}
    assert _stored(TAX_FORM, outcome.result["tax_form_id"]) == {
        "company_id": company_id,
        "vendor_id": str(vendor_id),
        "received_on": "2024-10-11",
        "tax_classification": "individual",
        **recorded_by,
    }
    # The table has no other column: nothing in it can hold a number.
    columns = run_sql(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name = 'vendor_tax_form' ORDER BY 1"
    )
    assert columns == [
        ("company_id", "uuid"),
        ("created_at", "timestamp with time zone"),
        ("id", "uuid"),
        ("received_on", "date"),
        ("recorded_by_id", "uuid"),
        ("recorded_by_type", "text"),
        ("tax_classification", "text"),
        ("vendor_id", "uuid"),
    ]

    # A text given with a space before and a line break after is stored
    # without them, and what is inside it is kept.
    outcome = run_command(
        INSURANCE,
        {
            "vendor_id": str(vendor_id),
            "kind": "workers_compensation",
            "carrier": "  Fenwright  Surety Mutual\n",
            "policy_number": " DEMO-WC-000007 ",
            "expires_on": "2031-02-01",
        },
        admin,
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None and set(outcome.result) == {"certificate_id"}
    first_certificate = outcome.result["certificate_id"]
    assert _stored(INSURANCE, first_certificate) == {
        "company_id": company_id,
        "vendor_id": str(vendor_id),
        "kind": "workers_compensation",
        "carrier": "Fenwright  Surety Mutual",
        "policy_number": "DEMO-WC-000007",
        "expires_on": "2031-02-01",
        **recorded_by,
    }

    outcome = run_command(
        LICENSE,
        {
            "vendor_id": str(vendor_id),
            "license_number": "\tDEMO-LIC-000007 ",
            "issued_by": f" {ISSUER} ",
            "expires_on": datetime.date(2030, 9, 30),
        },
        admin,
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None and set(outcome.result) == {"license_id"}
    first_license = outcome.result["license_id"]
    assert _stored(LICENSE, first_license) == {
        "company_id": company_id,
        "vendor_id": str(vendor_id),
        "license_number": "DEMO-LIC-000007",
        "issued_by": ISSUER,
        "expires_on": "2030-09-30",
        **recorded_by,
    }

    # A second certificate of the same kind, a second license of the same
    # number and a second tax form are each carried out and add a row: a
    # newer record is a new row.
    again = executed(
        INSURANCE,
        insurance_payload(
            vendor_id,
            kind="workers_compensation",
            policy_number="DEMO-WC-000007",
            expires_on="2032-02-01",
        ),
        world.actors["manager"],
    )
    assert again["certificate_id"] != first_certificate
    again = executed(
        LICENSE,
        license_payload(vendor_id, license_number="DEMO-LIC-000007"),
        world.actors["accountant"],
    )
    assert again["license_id"] != first_license
    executed(TAX_FORM, tax_form_payload(vendor_id), admin)
    after = record_rows()
    assert {table: len(after[table]) - len(before[table]) for table in after} == {
        "vendor_tax_form": 2,
        "vendor_insurance_certificate": 2,
        "vendor_license": 2,
    }
    assert set(
        VendorInsuranceCertificate.objects.filter(vendor_id=vendor_id).values_list(
            "recorded_by_type", "recorded_by_id"
        )
    ) == {("staff", world.staff_ids["admin"]), ("staff", world.staff_ids["manager"])}

    # Over HTTP: the same, and a second press under the same key replays.
    key = "a-key-of-the-test"
    payload = insurance_payload(vendor_id, expires_on="2029-01-31")
    response = post_command(clients["admin"], INSURANCE, payload, key)
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["outcome"] == "executed"
    replay = post_command(clients["admin"], INSURANCE, payload, key).json()
    assert replay == body
    set_company(world.company.id)
    assert len(record_rows()["vendor_insurance_certificate"]) == (
        len(after["vendor_insurance_certificate"]) + 1
    )
    # The longest carrier, issuer and numbers a payload may hold.
    executed(
        INSURANCE,
        insurance_payload(vendor_id, carrier="c" * 200, policy_number="P" + "1" * 39),
        admin,
    )
    executed(
        LICENSE,
        license_payload(
            vendor_id, issued_by="i" * 200, license_number="A 1./-" + "z" * 34
        ),
        admin,
    )


# --- V2-7: payload rules ---------------------------------------------------------

# A number that a policy and a license may not be written as.
BAD_NUMBERS = (
    "",
    "   ",
    "D" * 41,
    "-DEMO-GL-000001",
    " ",
    ".DEMO",
    "DEMO_GL_000001",
    "DEMO-GL-00000é",
    "DEMO－GL",
    "DEMO-GL#1",
    "DEMO\nGL",
)
BAD_DAYS = (
    "2026-02-31",
    "2026-13-01",
    "today",
    "",
    "20260101",
    "2026-1-1",
    20260101,
    None,
)


@pytest.mark.django_db
def test_payload_rules(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=a payload outside the rules stores nothing, and a vendor of
    another company is not found;
    fails_when=a value outside the rules, a field that is not the
    command's, or another company's vendor is accepted, or a refused call
    leaves anything but its audit entry;
    no_claim=the cases listed here; the database's own checks are in
    test_tables.py.
    """
    vendor_id = new_vendor(world.admin)
    refused: list[tuple[str, dict[str, Any]]] = []

    def changed(command: str, **fields: Any) -> None:
        refused.append((command, PAYLOADS[command](vendor_id, **fields)))

    def without(command: str, field: str) -> None:
        payload = PAYLOADS[command](vendor_id)
        del payload[field]
        refused.append((command, payload))

    # A classification outside the seven, and a kind outside the two.
    for value in ("llc", "Individual", "sole_proprietor", "", None, 1, "c corporation"):
        changed(TAX_FORM, tax_classification=value)
    for value in ("liability", "General_liability", "umbrella", "", None):
        changed(INSURANCE, kind=value)
    # An empty carrier and issuer, and one of 201 characters.
    for value in ("", "   ", "c" * 201, None, 7):
        changed(INSURANCE, carrier=value)
        changed(LICENSE, issued_by=value)
    # A policy number and a license number outside the pattern.
    for value in (*BAD_NUMBERS, None, 123456):
        changed(INSURANCE, policy_number=value)
        changed(LICENSE, license_number=value)
    # A day that is no day.
    for value in BAD_DAYS:
        changed(TAX_FORM, received_on=value)
        changed(INSURANCE, expires_on=value)
        changed(LICENSE, expires_on=value)
    # A field that is not the command's: the tax form has no field for a
    # number or for any text.
    for command in COMMANDS:
        for field in ("taxpayer_number", "tin", "note", "id", "company_id"):
            changed(command, **{field: "DEMO"})
        refused.append((command, PAYLOADS[command]("not-an-id")))
        for field in PAYLOADS[command](vendor_id):
            without(command, field)
    changed(TAX_FORM, carrier=CARRIER)
    changed(TAX_FORM, expires_on="2031-01-01")
    changed(LICENSE, kind="general_liability")
    changed(INSURANCE, issued_by=ISSUER)

    assert len(refused) > 100
    before = state()
    audits = AuditEntry.objects.count()
    for command, payload in refused:
        outcome = run_command(command, payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), (command, payload, outcome)
        assert audit_entry_of(outcome).error_code == "validation_error"
        # Nothing a caller sent is echoed back or stored.
        assert "DEMO" not in (outcome.detail or "")
    assert state() == before
    assert AuditEntry.objects.count() == audits + len(refused)
    # Over HTTP a payload outside the rules answers 422.
    for command in COMMANDS:
        payload = {**PAYLOADS[command](vendor_id), "taxpayer_number": "DEMO"}
        response = post_command(clients["admin"], command, payload)
        assert response.status_code == 422, response.content
        assert response.json()["error_code"] == "validation_error"
    set_company(world.company.id)
    assert state() == before

    # A vendor of another company and one that does not exist end
    # `not_found`, in process and with 404 over HTTP.
    audits = AuditEntry.objects.count()
    for command in COMMANDS:
        for other in (two_companies.b.vendor_id, MISSING):
            payload = PAYLOADS[command](other)
            outcome = run_command(command, payload, world.admin)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "not_found",
            ), (command, outcome)
            response = post_command(clients["admin"], command, payload)
            assert response.status_code == 404, response.content
            set_company(world.company.id)
    assert state() == before
    assert AuditEntry.objects.count() == audits + 12


# --- V2-8: only a person records --------------------------------------------------


@pytest.mark.django_db
def test_only_a_person_records(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=a person records what is on file for a vendor, and an agent
    can propose a record and never make one;
    fails_when=a read-only member's call is carried out, a role of the
    three is refused, or an agent's call is carried out at any level;
    no_claim=one agent; the stored `auto` row is written by raw SQL.
    """
    admin, agent = world.admin, world.agent
    vendor_id = new_vendor(admin)
    for command in COMMANDS:
        registered = registered_commands()[command]
        assert registered.agent_may_execute is False
        assert registered.moves_money is False
        table = TABLES[command]
        model = MODELS[command]
        payload = PAYLOADS[command](vendor_id)

        # The three roles are carried out, each stored with its caller, in
        # process and over HTTP; a read-only member is denied both ways.
        for role in ROLES:
            allowed = role != "read_only"
            stored = state()
            outcome = run_command(command, payload, world.actors[role])
            response = post_command(clients[role], command, payload)
            set_company(world.company.id)
            if allowed:
                assert outcome.outcome == "executed", (command, role, outcome)
                assert response.status_code == 200, (command, role)
                assert outcome.result is not None
                ids = {
                    UUID(outcome.result[RESULT_KEYS[command]]),
                    UUID(response.json()["result"][RESULT_KEYS[command]]),
                }
                assert len(ids) == 2
                assert set(
                    model._default_manager.filter(pk__in=ids).values_list(
                        "recorded_by_type", "recorded_by_id"
                    )
                ) == {("staff", world.staff_ids[role])}
            else:
                assert (outcome.outcome, outcome.error_code) == (
                    "denied_permission",
                    "forbidden",
                ), (command, outcome)
                assert response.status_code == 403
                assert response.json()["outcome"] == "denied_permission"
                assert state() == stored

        # At the default level the agent's call is proposed, and nothing is
        # stored but the proposal. A vendor is the company's: the command
        # names no association.
        assert autonomy_level(None, command) == "suggest"
        stored = state()
        proposed = run_command(command, payload, agent)
        assert proposed.outcome == "proposed", proposed
        after = state()
        assert after[0] == stored[0]
        assert after[1] == {
            **stored[1],
            "proposal": stored[1]["proposal"] + 1,
            "command_result": stored[1]["command_result"] + 1,
        }
        assert proposed.result is not None
        proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
        assert (
            proposal.command_name,
            proposal.reason,
            proposal.status,
            proposal.association_id,
        ) == (command, "suggest", "pending", None)

        # `auto` is refused for the command; `suggest` and `off` are
        # accepted.
        refused = run_command(
            "set_autonomy_level", {"command_name": command, "level": "auto"}, admin
        )
        assert (refused.outcome, refused.error_code, refused.detail) == (
            "rejected_invalid",
            "validation_error",
            "payload: level_not_allowed",
        )
        for level in ("suggest", "off"):
            executed(
                "set_autonomy_level", {"command_name": command, "level": level}, admin
            )
            assert autonomy_level(None, command) == level

        # A row written around the command: at `auto` and at `suggest` the
        # agent's call is still only proposed, and at `off` it is blocked.
        # Nothing is ever recorded.
        endings = {"auto": "proposed", "suggest": "proposed", "off": "blocked_off"}
        for level, ending in endings.items():
            run_sql("DELETE FROM autonomy_setting WHERE command_name = %s", [command])
            run_sql(
                "INSERT INTO autonomy_setting (company_id, association_id, "
                "command_name, level) VALUES (%s, NULL, %s, %s)",
                [world.company.id, command, level],
            )
            assert autonomy_level(None, command) == level
            stored = state()
            outcome = run_command(command, payload, agent)
            assert outcome.outcome == ending, (command, level, outcome)
            assert state()[0] == stored[0], (command, level)
        run_sql("DELETE FROM autonomy_setting WHERE command_name = %s", [command])

        # A read-only member may not approve what they may not do. When an
        # accountant approves the proposal, the row is stored with that
        # accountant as the one who recorded it.
        denied = run_command(
            "approve_proposal",
            {"proposal_id": str(proposal.id)},
            world.actors["read_only"],
        )
        assert denied.outcome == "denied_permission", denied
        rows = len(record_rows()[table])
        approved = executed(
            "approve_proposal",
            {"proposal_id": str(proposal.id)},
            world.actors["accountant"],
        )
        assert list(
            model._default_manager.filter(
                pk=approved["result"][RESULT_KEYS[command]]
            ).values_list("vendor_id", "recorded_by_type", "recorded_by_id")
        ) == [(vendor_id, "staff", world.staff_ids["accountant"])]
        assert len(record_rows()[table]) == rows + 1

        # The system actor's call is carried out, with no id.
        result = executed(command, payload, system_actor(world.company.id))
        assert list(
            model._default_manager.filter(pk=result[RESULT_KEYS[command]]).values_list(
                "recorded_by_type", "recorded_by_id"
            )
        ) == [("system", None)]
