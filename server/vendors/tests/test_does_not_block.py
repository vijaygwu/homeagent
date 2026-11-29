"""A standing warns and never blocks (V2-18): a bill of a vendor that is
not in good standing is approved and paid as any other, and no command of
the ledger reads a vendor's record.
"""

import ast
import datetime
from pathlib import Path

import pytest

import ledger.commands
from actions.tests.world import World
from conftest import run_command
from ledger.tests.books import new_books
from ledger.tests.payments import approve_payload, new_bill, pay_payload
from vendors.standing import STANDINGS, standing_facts, vendor_standing
from vendors.tests.support import (
    ON,
    new_vendor,
    record_insurance,
    record_license,
    record_tax_form,
    state_of,
    vendors_in_every_state,
)

# The day the bills of the test are paid, and what a vendor has on file to
# stand in each state that is not good on that very day: the kind of
# record, and the day it ends.
PAID_ON = datetime.date(2025, 3, 12)
ON_THE_DAY_OF_PAYMENT: dict[str, tuple[tuple[str, str], ...]] = {
    "no_tax_form": (("insurance", "2031-06-01"),),
    "insurance_expired": (("tax_form", ""), ("insurance", "2025-03-11")),
    "license_expired": (("tax_form", ""), ("license", "2025-03-11")),
    "insurance_expiring": (("tax_form", ""), ("insurance", "2025-04-11")),
    "license_expiring": (("tax_form", ""), ("license", "2025-03-12")),
}


@pytest.mark.django_db
def test_a_standing_does_not_block_a_bill(world: World) -> None:
    """protects=a bill of a vendor that is not in good standing is approved
    and paid as a bill of one that is;
    fails_when=`approve_vendor_bill` or `pay_vendor_bill` refuses, holds or
    proposes a bill for its vendor's standing, told against a fixed day,
    2026-12-15, or against the day of the payment itself;
    no_claim=books built by commands, one bill for each vendor, each of
    March 2025.
    """
    admin = world.admin
    books = new_books(admin, operating=1_000_000)
    vendors = vendors_in_every_state(admin)
    facts = standing_facts(vendors.values())
    states = {label: vendor_standing(facts[vendors[label]], ON) for label in vendors}
    assert states == {label: state_of(label) for label in vendors}
    assert set(states.values()) == set(STANDINGS)

    # The same five states on the day the bills are paid, so that a
    # command that told a standing against its own day would refuse.
    for state, records in ON_THE_DAY_OF_PAYMENT.items():
        vendor_id = new_vendor(admin)
        for record, ends in records:
            if record == "tax_form":
                record_tax_form(admin, vendor_id)
            elif record == "insurance":
                record_insurance(admin, vendor_id, expires_on=ends)
            else:
                record_license(admin, vendor_id, expires_on=ends)
        label = f"{state}: on the day of payment"
        vendors[label] = vendor_id
        (own,) = standing_facts([vendor_id]).values()
        assert vendor_standing(own, PAID_ON) == state, label

    endings = {}
    for label, vendor_id in vendors.items():
        bill_id = new_bill(admin, books, vendor_id, 4_200, "2025-03-10")
        approved = run_command(
            "approve_vendor_bill",
            approve_payload(bill_id, "2025-03-11"),
            world.actors["manager"],
        )
        paid = run_command(
            "pay_vendor_bill",
            pay_payload(bill_id, PAID_ON.isoformat(), 4_200),
            world.actors["accountant"],
        )
        endings[label] = (
            approved.outcome,
            approved.error_code,
            paid.outcome,
            paid.error_code,
        )
    # Each of the fourteen ends as the vendor in good standing does.
    assert len(vendors) == 14
    assert endings == dict.fromkeys(vendors, ("executed", None, "executed", None))
    assert len([label for label in vendors if state_of(label) != "good"]) == 12


def test_no_command_of_the_ledger_reads_a_vendors_record() -> None:
    """protects=no command of the ledger reads a vendor's record, so that
    none can come to refuse a bill for it;
    fails_when=a module under server/ledger/commands/ imports `vendors`,
    names one of the three tables, or names the rule or its facts;
    no_claim=the modules are read on their syntax trees and as text; a
    record read through another module would not be seen.
    """
    folder = Path(ledger.commands.__file__).parent
    paths = sorted(folder.glob("*.py"))
    assert len(paths) > 15
    for path in paths:
        source = path.read_text()
        for node in ast.walk(ast.parse(source)):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            for module in modules:
                assert module.split(".")[0] != "vendors", (path.name, module)
        for table in (
            "vendor_tax_form",
            "vendor_insurance_certificate",
            "vendor_license",
        ):
            assert table not in source, (path.name, table)
        for name in ("vendor_standing", "standing_facts", "StandingFacts"):
            assert name not in source, (path.name, name)
