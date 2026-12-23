"""The ledger's commands in the registry, and the company fence as they
see it."""

import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from typing import Any
from uuid import UUID

import pytest

from actions.registry import CONTROL_COMMANDS, registered_commands
from actions.tests.world import World, post_command, table_counts, table_rows
from agents.tests.check_rows import one_of_each as one_of_each_of_checks
from architectural.tests.raw_rows import (
    one_of_each as one_of_each_of_architectural_requests,
)
from assistant.tests.raw_rows import one_of_each as one_of_each_of_questions
from audit.models import AuditEntry
from conftest import CompanyData, TwoCompanies, executed, staff_actor
from correspondence.tests.raw_rows import one_of_each as one_of_each_of_owner_mail
from inspections.tests.raw_rows import one_of_each
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import Fund, JournalEntry
from ledger.tests.books import (
    OPERATING_PAIR,
    Books,
    books_of,
    new_association,
    set_up_payload,
)
from ledger.tests.documents import bill_payload, invoice_payload, payment_payload
from onboarding.tests.raw_rows import one_of_each as one_of_each_of_rule_sheet
from reserves.tests.raw_rows import one_of_each as one_of_each_of_reserve_plans
from tenancy.context import set_company
from vendorportal.tests.raw_rows import one_of_each as one_of_each_of_vendor_portal
from vendors.tests.raw_rows import one_of_each as one_of_each_of_insurance

# The staff roles allowed to call each ledger command, copied by hand from
# docs/specs/m1-2-ledger-core.md, docs/specs/m1-3-owner-vendor-ledgers.md,
# docs/specs/m1-4-replay-close.md, docs/specs/m1-6-vendor-payments.md,
# docs/specs/m1-7-bank-reconciliation.md,
# docs/specs/m1-8-budgets-statements.md and docs/specs/m1-9-year-end.md so
# that a change to a command's permission_roles has to be made in two
# places.
LEDGER_ROLE_TABLE: dict[str, frozenset[str]] = {
    "set_up_ledger": frozenset({"admin", "accountant"}),
    "post_journal_entry": frozenset({"admin", "accountant"}),
    "reverse_journal_entry": frozenset({"admin", "accountant"}),
    "bill_assessment": frozenset({"admin", "accountant"}),
    "record_owner_payment": frozenset({"admin", "accountant"}),
    "record_vendor_invoice": frozenset({"admin", "manager", "accountant"}),
    "close_period": frozenset({"admin", "accountant"}),
    "approve_vendor_bill": frozenset({"admin", "manager", "accountant"}),
    "pay_vendor_bill": frozenset({"admin", "accountant"}),
    "open_bank_account": frozenset({"admin", "accountant"}),
    "import_bank_statement": frozenset({"admin", "accountant"}),
    "match_bank_statement": frozenset({"admin", "accountant"}),
    "match_bank_line": frozenset({"admin", "accountant"}),
    "record_bank_item": frozenset({"admin", "accountant"}),
    "transfer_between_funds": frozenset({"admin", "accountant"}),
    "reconcile_bank_account": frozenset({"admin", "accountant"}),
    "adopt_budget": frozenset({"admin", "accountant"}),
    "open_next_year": frozenset({"admin", "accountant"}),
    "close_fiscal_year": frozenset({"admin", "accountant"}),
    # docs/specs/w1-when-it-is-due.md: the roles that record an invoice.
    "record_vendor_bill_due_day": frozenset({"admin", "manager", "accountant"}),
}

# Which ledger commands move money, and so are held to the spend cap, copied
# by hand from the same specs: `pay_vendor_bill` and `transfer_between_funds`.
# Neither command of docs/specs/m1-9-year-end.md moves money.
LEDGER_MOVES_MONEY: dict[str, bool] = {
    "set_up_ledger": False,
    "post_journal_entry": False,
    "reverse_journal_entry": False,
    "bill_assessment": False,
    "record_owner_payment": False,
    "record_vendor_invoice": False,
    "close_period": False,
    "approve_vendor_bill": False,
    "pay_vendor_bill": True,
    "open_bank_account": False,
    "import_bank_statement": False,
    "match_bank_statement": False,
    "match_bank_line": False,
    "record_bank_item": False,
    "transfer_between_funds": True,
    "reconcile_bank_account": False,
    "adopt_budget": False,
    "open_next_year": False,
    "close_fiscal_year": False,
    # A due day posts nothing and moves no money.
    "record_vendor_bill_due_day": False,
}

# Which ledger commands an agent may propose and never carry out, whatever
# level is set, copied by hand from docs/specs/m1-6-vendor-payments.md and
# docs/specs/m1-7-bank-reconciliation.md: the three that can take cash out
# with no cash check and no spend cap. An agent may carry out every other
# ledger command at the level `auto`.
# Since docs/specs/m1-8-budgets-statements.md a command sets the flag for a
# second reason as well: only a person may decide it. `adopt_budget` takes
# no cash out; a budget is the board's to adopt.
# `close_fiscal_year` of docs/specs/m1-9-year-end.md sets it for that second
# reason: closing a year cannot be undone, and it is the accountant's
# sign-off on the year. An agent may carry out `open_next_year` at `auto`,
# as it may close a month.
LEDGER_AGENT_MAY_NOT_EXECUTE = frozenset(
    {
        "post_journal_entry",
        "reverse_journal_entry",
        "record_bank_item",
        "adopt_budget",
        "close_fiscal_year",
    }
)


def _ledger_commands() -> dict[str, Any]:
    return {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("ledger.commands.")
    }


def test_registry_holds_exactly_the_ledger_commands() -> None:
    """The ledger registers its twenty commands and no other, each under
    its own name, for the roles its spec gives it; exactly those its specs
    name move money, and exactly those its specs name are closed to
    agents."""
    commands = _ledger_commands()
    assert set(commands) == set(LEDGER_ROLE_TABLE)
    assert set(LEDGER_MOVES_MONEY) == set(LEDGER_ROLE_TABLE)
    assert LEDGER_AGENT_MAY_NOT_EXECUTE <= set(LEDGER_ROLE_TABLE)
    for name, command in commands.items():
        assert command.name == name
        assert command.moves_money is LEDGER_MOVES_MONEY[name]
        assert command.agent_may_execute is (name not in LEDGER_AGENT_MAY_NOT_EXECUTE)
        assert name not in CONTROL_COMMANDS
    assert {n: c.permission_roles for n, c in commands.items()} == LEDGER_ROLE_TABLE
    assert ADMIN_ACCOUNTANT == {"admin", "accountant"}
    # Nothing outside the sixteen command packages is registered.
    assert all(
        command.__module__.startswith(
            (
                "actions.commands.",
                "ledger.commands.",
                "agents.commands.",
                "portal.commands.",
                "packets.commands.",
                "documents.commands.",
                "vendors.commands.",
                "accounts.commands.",
                "signoffs.commands.",
                "inspections.commands.",
                "correspondence.commands.",
                "assistant.commands.",
                "vendorportal.commands.",
                "architectural.commands.",
                "onboarding.commands.",
                "reserves.commands.",
            )
        )
        for command in registered_commands().values()
    )


@pytest.mark.parametrize("testing", [False, True])
def test_ledger_commands_register_at_start_up(testing: bool) -> None:
    """A new Python process registers the twenty ledger commands when
    Django starts, with and without TESTING. Checked in fresh processes,
    because this one has already imported the modules."""
    env = {key: value for key, value in os.environ.items() if key != "HA_TESTING"}
    env["DJANGO_SETTINGS_MODULE"] = "homeagent.settings"
    if testing:
        env["HA_TESTING"] = "1"
    script = (
        "import django; django.setup(); "
        "from actions.registry import registered_commands; "
        "print(' '.join(name for name, command in registered_commands().items() "
        "if command.__module__.startswith('ledger.commands.')))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.split() == sorted(LEDGER_ROLE_TABLE)


# For every ledger command that takes an id: each way of putting one of
# company B's ids into an otherwise valid payload. `a` is the caller's books,
# `b` is company B and `theirs` its books.
Build = Callable[[Books, CompanyData, Books, str], dict[str, Any]]
CROSS_COMPANY: dict[str, list[Build]] = {
    "set_up_ledger": [
        # B's association that has a ledger, and the one that has none.
        lambda a, b, theirs, b_entry: set_up_payload(b.association_ids[0]),
        lambda a, b, theirs, b_entry: set_up_payload(
            b.association_ids[1], operating=100
        ),
    ],
    "post_journal_entry": [
        # B's association with A's accounts.
        lambda a, b, theirs, b_entry: {
            **a.entry(*OPERATING_PAIR),
            "association_id": str(b.association_ids[0]),
        },
        # A's association with one of B's accounts, and with both.
        lambda a, b, theirs, b_entry: {
            **a.entry(*OPERATING_PAIR),
            "lines": [
                a.lines(OPERATING_PAIR[0])[0],
                theirs.lines(OPERATING_PAIR[1])[0],
            ],
        },
        lambda a, b, theirs, b_entry: {
            **a.entry(*OPERATING_PAIR),
            "lines": theirs.lines(*OPERATING_PAIR),
        },
        # Everything B's: a valid call, had B made it.
        lambda a, b, theirs, b_entry: theirs.entry(*OPERATING_PAIR),
    ],
    "reverse_journal_entry": [
        lambda a, b, theirs, b_entry: {
            "entry_id": b_entry,
            "entry_date": "2025-03-10",
            "memo": "Not mine to reverse",
        },
    ],
    "close_period": [
        # B's association that has a ledger with January open, and the one
        # that has none.
        lambda a, b, theirs, b_entry: {
            "association_id": str(b.association_ids[0]),
            "period": "2025-01",
        },
        lambda a, b, theirs, b_entry: {
            "association_id": str(b.association_ids[1]),
            "period": "2025-01",
        },
    ],
    # B's one bill, which is already approved and paid. A's call must not
    # get far enough to find that out.
    "approve_vendor_bill": [
        lambda a, b, theirs, b_entry: {"bill_id": str(b.bill_id)},
        lambda a, b, theirs, b_entry: {
            "bill_id": str(b.bill_id),
            "approved_on": "2025-03-01",
        },
    ],
    "pay_vendor_bill": [
        lambda a, b, theirs, b_entry: {
            "bill_id": str(b.bill_id),
            "paid_date": "2025-03-10",
            "amount_cents": 12_500,
            "method": "check",
            "check_number": 2001,
        },
        lambda a, b, theirs, b_entry: {
            "bill_id": str(b.bill_id),
            "paid_date": "2025-03-10",
            "amount_cents": 12_500,
            "method": "ach",
            "reference": "ACH-CROSS-COMPANY",
        },
    ],
    # B's one bill with a due day after its invoice day
    # (docs/specs/w1-when-it-is-due.md). A's call must not get far enough
    # to compare the two days.
    "record_vendor_bill_due_day": [
        lambda a, b, theirs, b_entry: {
            "bill_id": str(b.bill_id),
            "due_date": "2025-03-01",
        },
    ],
    # The budget of child 8, for the fiscal year from 2026-01, which neither
    # company has adopted.
    "adopt_budget": [
        # B's association that has a ledger, and the one that has none,
        # with A's accounts.
        lambda a, b, theirs, b_entry: _budget_payload(
            b.association_ids[0], a.account_id("operating_assessment_revenue")
        ),
        lambda a, b, theirs, b_entry: _budget_payload(
            b.association_ids[1], a.account_id("operating_assessment_revenue")
        ),
        # A's association with one of B's accounts among its own, and with
        # B's accounts alone.
        lambda a, b, theirs, b_entry: _budget_payload(
            a.association_id,
            a.account_id("operating_assessment_revenue"),
            theirs.account_id("expense_landscaping"),
        ),
        lambda a, b, theirs, b_entry: _budget_payload(
            a.association_id, theirs.account_id("expense_landscaping")
        ),
        # Everything B's: a valid call, had B made it.
        lambda a, b, theirs, b_entry: _budget_payload(
            theirs.association_id,
            theirs.account_id("operating_assessment_revenue"),
            theirs.account_id("expense_landscaping"),
        ),
    ],
    # The two commands of child 9: the twelve months after B's last, and
    # B's fiscal year 2025-01, for B's association that has a ledger and
    # for the one that has none.
    "open_next_year": [
        lambda a, b, theirs, b_entry: {
            "association_id": str(b.association_ids[0]),
            "first_period": "2026-01",
        },
        lambda a, b, theirs, b_entry: {
            "association_id": str(b.association_ids[1]),
            "first_period": "2026-01",
        },
    ],
    "close_fiscal_year": [
        lambda a, b, theirs, b_entry: {
            "association_id": str(b.association_ids[0]),
            "fiscal_year": "2025-01",
        },
        lambda a, b, theirs, b_entry: {
            "association_id": str(b.association_ids[1]),
            "fiscal_year": "2025-01",
        },
    ],
}


def _budget_payload(association_id: UUID, *account_ids: str) -> dict[str, Any]:
    """An adopt_budget payload for the fiscal year from 2026-01: 1,000 cents
    in each of the twelve months for each account."""
    return {
        "association_id": str(association_id),
        "first_month": "2026-01",
        "adopted_on": "2026-01-01",
        "lines": [
            {"account_id": account_id, "monthly_cents": [1_000] * 12}
            for account_id in account_ids
        ],
    }


# The same for the commands of child 3, which also name a unit or a vendor.
# `mine` is the caller's company.
DocumentBuild = Callable[[CompanyData, Books, CompanyData, Books], dict[str, Any]]
CROSS_COMPANY_DOCUMENTS: dict[str, list[DocumentBuild]] = {
    "bill_assessment": [
        # B's unit whose association has a ledger, and the one whose has none.
        lambda mine, a, b, theirs: bill_payload(b.unit_ids[0], "2025-03"),
        lambda mine, a, b, theirs: bill_payload(b.unit_ids[1], "2025-03"),
    ],
    "record_owner_payment": [
        lambda mine, a, b, theirs: payment_payload(b.unit_ids[0]),
        lambda mine, a, b, theirs: payment_payload(b.unit_ids[1]),
    ],
    "record_vendor_invoice": [
        # Each of the three ids on its own is B's, among A's own.
        lambda mine, a, b, theirs: invoice_payload(
            a, mine.vendor_id, association_id=b.association_ids[0]
        ),
        lambda mine, a, b, theirs: invoice_payload(a, b.vendor_id),
        lambda mine, a, b, theirs: invoice_payload(
            a,
            mine.vendor_id,
            expense_account_id=theirs.account_id("expense_landscaping"),
        ),
        # Everything B's: a valid call, had B made it.
        lambda mine, a, b, theirs: invoice_payload(theirs, b.vendor_id),
    ],
    # The seven bank commands of child 7. B's second association has a bank
    # account behind its reserve cash, with one statement of one line that
    # is matched and reconciled; so has the caller's.
    "open_bank_account": [
        # B's association that has a ledger and no bank account, and the
        # one that has no ledger.
        lambda mine, a, b, theirs: {
            "association_id": str(b.association_ids[0]),
            "account_role": "operating_cash",
            "name": "Not mine to open",
            "opened_on": "2025-01-01",
            "opening_balance_cents": 100_000,
        },
        lambda mine, a, b, theirs: {
            "association_id": str(b.association_ids[1]),
            "account_role": "reserve_cash",
            "name": "Not mine to open",
            "opened_on": "2025-01-01",
            "opening_balance_cents": 0,
        },
    ],
    "import_bank_statement": [
        # February of B's bank account: a valid call, had B made it.
        lambda mine, a, b, theirs: {
            "bank_account_id": str(b.bank_account_id),
            "period": "2025-02",
            "opening_balance_cents": 300,
            "closing_balance_cents": 300,
            "lines": [],
        },
    ],
    "match_bank_statement": [
        lambda mine, a, b, theirs: {"statement_id": str(b.bank_statement_id)},
    ],
    "match_bank_line": [
        # Each of the two ids on its own is B's, and both are.
        lambda mine, a, b, theirs: {
            "bank_line_id": str(b.bank_line_id),
            "journal_line_ids": [str(mine.bank_journal_line_id)],
        },
        lambda mine, a, b, theirs: {
            "bank_line_id": str(mine.bank_line_id),
            "journal_line_ids": [str(b.bank_journal_line_id)],
        },
        lambda mine, a, b, theirs: {
            "bank_line_id": str(b.bank_line_id),
            "journal_line_ids": [str(b.bank_journal_line_id)],
        },
    ],
    "record_bank_item": [
        lambda mine, a, b, theirs: {"bank_line_id": str(b.bank_line_id)},
    ],
    "transfer_between_funds": [
        # B's association that has a ledger, and the one that has none.
        lambda mine, a, b, theirs: {
            "association_id": str(b.association_ids[0]),
            "transfer_date": "2025-03-10",
            "amount_cents": 100,
        },
        lambda mine, a, b, theirs: {
            "association_id": str(b.association_ids[1]),
            "transfer_date": "2025-03-10",
            "amount_cents": 100,
        },
    ],
    "reconcile_bank_account": [
        lambda mine, a, b, theirs: {"statement_id": str(b.bank_statement_id)},
    ],
}


def _as_build(build: DocumentBuild, mine: CompanyData) -> Build:
    """A builder of child 3 in the shape of the others."""

    def built(a: Books, b: CompanyData, theirs: Books, b_entry: str) -> dict[str, Any]:
        return build(mine, a, b, theirs)

    return built


def _ledger_commands_that_take_an_id() -> set[str]:
    """Ledger commands whose payload has a field naming another row."""
    return {
        name
        for name, command in _ledger_commands().items()
        if any(
            field.endswith(("_id", "_ids")) for field in command.Payload.model_fields
        )
    }


@pytest.mark.django_db
def test_cross_company_ledger_commands(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """protects=no ledger command changes or reveals another company's rows;
    fails_when=a command with company B's ids returns anything but
    `not_found`, or a row of B changes;
    no_claim=covers the ledger commands that take an id.
    """
    # The builders of child 3, given the caller's company, in the shape of
    # the others.
    document_builders: dict[str, list[Build]] = {
        name: [_as_build(build, world.company) for build in builders]
        for name, builders in CROSS_COMPANY_DOCUMENTS.items()
    }
    assert not set(CROSS_COMPANY) & set(document_builders)
    every_builder = {**CROSS_COMPANY, **document_builders}
    assert set(every_builder) == _ledger_commands_that_take_an_id()
    assert set(every_builder) == set(LEDGER_ROLE_TABLE)
    b = two_companies.b
    set_company(b.id)
    theirs = books_of(b.association_ids[0])
    # The builders take B's second association and its unit as the ones
    # with no ledger. The fixture's second association has had a ledger
    # since M1 child 4, so B is given an association without one here, with
    # one unit, and the builders are handed those.
    b_admin = staff_actor(b.admin_id)
    b_no_ledger = new_association(b_admin)
    b_no_ledger_unit = UUID(
        executed(
            "create_unit",
            {
                "association_id": str(b_no_ledger),
                "label": "N01",
                "street": "1 No Ledger Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
            b_admin,
        )["unit_id"]
    )
    assert not Fund.objects.filter(association_id=b_no_ledger).exists()
    b = replace(
        b,
        association_ids=(b.association_ids[0], b_no_ledger),
        unit_ids=(b.unit_ids[0], b_no_ledger_unit),
    )
    # B's general entry is already reversed. A's call must not get far
    # enough to find that out; an opening entry is tried as well below.
    b_general = str(JournalEntry.objects.get(kind="general").id)
    b_opening = str(JournalEntry.objects.get(kind="opening").id)
    # The fixture holds no row of the inspections' ten tables
    # (docs/specs/m4-7-1-inspections.md, "Fixture"): B is given one of each.
    one_of_each(b.id, b.association_ids[0], b.unit_ids[0], b.document_id)
    # Nor of the three tables of owners' emails
    # (docs/specs/m4-2-1-owner-emails.md, "Fixture"): B is given one of each.
    one_of_each_of_owner_mail(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of owners' questions
    # (docs/specs/m4-3-homeowner-assistant.md): B is given one of each.
    one_of_each_of_questions(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of the vendor's portal
    # (docs/specs/m3-5-a-vendors-own-view.md, "Fixture"): B is given one of
    # each, for its own vendor.
    one_of_each_of_vendor_portal(b.id)
    # Nor of the four tables of architectural requests
    # (docs/specs/m2-3-architectural-requests.md): B is given one of
    # each.
    one_of_each_of_architectural_requests(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of what insurance a vendor must carry
    # (docs/specs/v3-insurance-required.md): B is given one of each.
    one_of_each_of_insurance(b.id)
    # Nor of the three tables of an association's rule sheet
    # (docs/specs/m5-1-association-onboarding.md): B is given one of each.
    one_of_each_of_rule_sheet(b.id, b.association_ids[0], b.document_id)
    # Nor of the table of reserve plans
    # (docs/specs/f1-reserve-fund-planner.md): B is given one, from the
    # month it has closed.
    one_of_each_of_reserve_plans(b.id)
    # Nor of the three tables of the invoice agent's track record
    # (docs/specs/a1-agent-track-record.md): B is given one of each.
    one_of_each_of_checks(b.id)
    b_before = table_rows()
    assert all(b_before.values())

    client = world.client("admin")
    calls = 0
    for name, builders in every_builder.items():
        for build in builders:
            for b_entry in (b_general, b_opening)[: 2 if "reverse" in name else 1]:
                payload = build(books, b, theirs, b_entry)
                set_company(world.company.id)
                a_before = table_counts()
                response = post_command(client, name, payload)
                calls += 1
                assert response.status_code == 404, (name, payload, response.content)
                body = response.json()
                # The same body whatever B's row is: nothing about it leaks.
                assert set(body) == {"outcome", "error_code", "detail", "audit_id"}
                assert (body["outcome"], body["error_code"], body["detail"]) == (
                    "rejected_invalid",
                    "not_found",
                    "not found",
                ), (name, payload)
                set_company(world.company.id)
                # Nothing of A's changed either, beyond the audit entry.
                assert table_counts() == {
                    **a_before,
                    "audit_entry": a_before["audit_entry"] + 1,
                }, name
                entry = AuditEntry.objects.get(pk=body["audit_id"])
                # The refused reference is not recorded as the association.
                assert (entry.outcome, entry.association_id) == (
                    "rejected_invalid",
                    None,
                )
    assert calls == 43

    set_company(b.id)
    assert table_rows() == b_before
