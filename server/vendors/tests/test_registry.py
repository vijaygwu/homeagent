"""The registry holds the vendors' five commands (V2-8, and
docs/specs/v3-insurance-required.md)."""

import os
import subprocess
import sys
from typing import get_args

import pytest

from actions.registry import CONTROL_COMMANDS, registered_commands
from ledger.vendors_api import VendorInsuranceOut
from vendors import settings
from vendors.commands.record_vendor_insurance import InsuranceKind
from vendors.commands.record_vendor_tax_form import TaxClassification
from vendors.models import INSURANCE_KINDS, LIABILITY

COMMANDS = (
    "record_insurance_certificate",
    "record_vendor_insurance",
    "record_vendor_license",
    "record_vendor_tax_form",
    "set_liability_requirement",
)


def test_registry_holds_the_five_commands() -> None:
    """protects=the registry holds exactly the five commands of the
    vendors' records, each for a person only, and what is required is an
    admin's alone to set;
    fails_when=a command is missing or one more comes from the package,
    one is open to agents, moves money, is a control command, or allows a
    role outside the three, or outside the admin for the requirement;
    no_claim=what the registry says; what a call does is in
    test_commands.py.
    """
    from_the_package = {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("vendors.commands.")
    }
    assert tuple(from_the_package) == COMMANDS
    for name, command in from_the_package.items():
        assert command.name == name
        assert command.__module__ == f"vendors.commands.{name}"
        assert command.permission_roles == (
            frozenset({"admin"})
            if name == "set_liability_requirement"
            else frozenset({"admin", "manager", "accountant"})
        )
        assert command.agent_may_execute is False
        assert command.moves_money is False
        assert name not in CONTROL_COMMANDS
    fields = {
        name: (
            command.Payload.__name__,
            set(command.Payload.model_fields),
            command.Result.__name__,
            set(command.Result.model_fields),
        )
        for name, command in from_the_package.items()
    }
    assert fields == {
        "record_vendor_tax_form": (
            "RecordVendorTaxFormPayload",
            # No field of text: nothing in it can hold a number.
            {"vendor_id", "received_on", "tax_classification"},
            "RecordVendorTaxFormResult",
            {"tax_form_id"},
        ),
        "record_vendor_insurance": (
            "RecordVendorInsurancePayload",
            {"vendor_id", "kind", "carrier", "policy_number", "expires_on"},
            "RecordVendorInsuranceResult",
            {"certificate_id"},
        ),
        "record_vendor_license": (
            "RecordVendorLicensePayload",
            {"vendor_id", "license_number", "issued_by", "expires_on"},
            "RecordVendorLicenseResult",
            {"license_id"},
        ),
        "record_insurance_certificate": (
            "RecordInsuranceCertificatePayload",
            {"vendor_id", "insured_name", "also_insured", "covers"},
            "RecordInsuranceCertificateResult",
            {"certificate_ids"},
        ),
        "set_liability_requirement": (
            "SetLiabilityRequirementPayload",
            {"certificate_required", "least_each_cents", "least_total_cents"},
            "SetLiabilityRequirementResult",
            {"requirement_id"},
        ),
    }


@pytest.mark.parametrize("testing", [False, True])
def test_the_five_commands_register_at_start_up(testing: bool) -> None:
    """protects=the five commands are there when the server starts, with
    and without TESTING;
    fails_when=a new Python process that sets Django up does not hold the
    five, or holds another from the package;
    no_claim=checked in fresh processes, because this one has already
    imported the modules.
    """
    env = {key: value for key, value in os.environ.items() if key != "HA_TESTING"}
    env["DJANGO_SETTINGS_MODULE"] = "homeagent.settings"
    if testing:
        env["HA_TESTING"] = "1"
    script = (
        "import django; django.setup(); "
        "from actions.registry import registered_commands; "
        "print(' '.join(name for name, command in registered_commands().items() "
        "if command.__module__.startswith('vendors.commands.')))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.split() == list(COMMANDS)


def test_the_classifications_and_the_kinds_are_written_once_in_each_place() -> None:
    """protects=the seven classifications are the same seven, in the same
    order, in the settings and in the command's payload, and the two kinds
    of cover the same two in the model, in the payload and in a vendor's
    answer;
    fails_when=one of those places holds another list or another order;
    no_claim=the database's two checks are held to them in
    test_tables.py.
    """
    assert get_args(TaxClassification) == settings.TAX_CLASSIFICATIONS
    assert len(settings.TAX_CLASSIFICATIONS) == 7
    assert get_args(InsuranceKind) == INSURANCE_KINDS
    assert get_args(VendorInsuranceOut.model_fields["kind"].annotation) == (
        INSURANCE_KINDS
    )
    assert INSURANCE_KINDS == ("general_liability", "workers_compensation")
    assert LIABILITY == INSURANCE_KINDS[0]
