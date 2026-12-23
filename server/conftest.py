"""Shared test setup.

Tests run as the app role against homeagent_test, which scripts/test_db.sh
rebuilds as the owner role before every run. Each test runs in a transaction
that is rolled back, except those that take `django_db_blocker` and commit.

Side by side (docs/specs/g1-server-tests-side-by-side.md), each worker of
pytest-xdist runs on a copy of that database, which the same script makes:
the worker `gw0` on homeagent_test_gw0, and so on. A worker finds its copy
in `pytest_configure` below: xdist names the worker in PYTEST_XDIST_WORKER,
and the hook points every alias of `settings.DATABASES`, and HA_DB_NAME in
the environment, at the copy, before any test and any connection. It is a
hook and not the fixture `django_db_setup` because the tests that commit do
not ask for that fixture. In a process that is no worker the hook does
nothing, and the tests run on homeagent_test.

A second hook keeps the tests as they were collected, before `-m` or `-k`
takes any out, for the test of homeagent/tests/test_gate.py that holds
every test file to one kind: tests that are rolled back, or tests that
commit.

From child 2 on, fixtures create data through commands. Companies and staff
users still come from the two bootstrap functions, which are the only code
that creates them.
"""

import datetime
import os
import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.conf import settings
from django.test import Client

from accounts.bootstrap import create_company, create_staff
from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Agent
from agents.models import QuestionnaireAnswerSheet
from ledger.models import Account, BankLine, BankMatch, Period
from ledger.tests.actors import system_actor
from packets.models import BoardPacket
from portal import logins
from tenancy.context import set_company

# Synthetic. Long enough and unusual enough to pass the password validators.
PASSWORD = "synthetic-staff-pass-2026"

# The database scripts/test_db.sh builds from the migrations, and the
# template of every worker's copy.
TEST_DATABASE = "homeagent_test"

# Every test this process collected, before any was deselected.
EVERY_TEST = pytest.StashKey[list[pytest.Item]]()


def required_database() -> str:
    """The database this process must use: homeagent_test, or in a worker of
    pytest-xdist the worker's own copy, homeagent_test_gw0 and so on."""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker is None:
        return TEST_DATABASE
    if re.fullmatch(r"gw[0-9]+", worker) is None:
        raise RuntimeError(
            f"PYTEST_XDIST_WORKER is {worker!r}, which is not `gw` and digits"
        )
    return f"{TEST_DATABASE}_{worker}"


def pytest_configure(config: pytest.Config) -> None:
    """In a worker of pytest-xdist, point every alias, and HA_DB_NAME for a
    child process, at the worker's own copy of the test database. Nothing is
    connected yet, and every later connection of every thread reads the name
    from the dictionaries changed here. Outside a worker nothing is done."""
    if os.environ.get("PYTEST_XDIST_WORKER") is None:
        return
    name = required_database()
    for alias, database in settings.DATABASES.items():
        if database["NAME"] != TEST_DATABASE:
            raise RuntimeError(
                f"a worker must start from {TEST_DATABASE}, not "
                f"{database['NAME']!r} (the alias {alias!r}); use `make test`"
            )
    for database in settings.DATABASES.values():
        database["NAME"] = name
    os.environ["HA_DB_NAME"] = name


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Keep every test that was collected. It runs before the hook that
    deselects by `-m` and `-k`, so the tests marked `serial` are among them in
    the side-by-side phase too, which runs none of them."""
    config.stash[EVERY_TEST] = list(items)


@pytest.fixture(scope="session")
def django_db_setup() -> None:
    """Create nothing: the database already exists, built by the owner role.
    Refuse unless every alias names the database this process must use."""
    required = required_database()
    for alias, database in settings.DATABASES.items():
        if database["NAME"] != required:
            raise RuntimeError(
                f"tests must run against {required}, not {database['NAME']!r} "
                f"(the alias {alias!r}); use `make test`"
            )


class ApiClient:
    """The Django test client with CSRF checks enforced, as a browser sees them."""

    def __init__(self) -> None:
        self.client = Client(enforce_csrf_checks=True)

    def csrf_token(self) -> str:
        """The current csrftoken cookie, fetched from the API if absent."""
        if "csrftoken" not in self.client.cookies:
            response = self.client.get("/api/auth/csrf")
            assert response.status_code == 204
        return self.client.cookies["csrftoken"].value

    def get(self, path: str, query: dict[str, Any] | None = None) -> Any:
        return self.client.get(path, query or {})

    def post(self, path: str, body: Any = None, csrf: bool = True) -> Any:
        headers = {"X-CSRFToken": self.csrf_token()} if csrf else {}
        return self.client.post(
            path,
            data="" if body is None else body,
            content_type="application/json",
            headers=headers,
        )

    def login(self, email: str, password: str = PASSWORD) -> Any:
        return self.post("/api/auth/login", {"email": email, "password": password})


@pytest.fixture
def api_client() -> ApiClient:
    """A fresh client with no cookies."""
    return ApiClient()


def run_command(
    name: str, payload: Any, actor: Actor, key: str | None = None
) -> CommandOutcome:
    """Call a command through the action layer, with a fresh idempotency key
    unless the test names one."""
    return execute(name, payload, key or uuid4().hex, actor)


def executed(name: str, payload: Any, actor: Actor) -> dict[str, Any]:
    """Run a command that the test needs to succeed, and return its result."""
    outcome = run_command(name, payload, actor)
    assert outcome.outcome == "executed", (name, outcome)
    assert outcome.result is not None
    return outcome.result


def staff_actor(user_id: UUID) -> Actor:
    """The actor for a staff user. The company must be set."""
    return Actor.for_staff(StaffUser.objects.get(pk=user_id))


def agent_actor(agent_id: UUID) -> Actor:
    """The actor for an agent. The company must be set."""
    return Actor.for_agent(Agent.objects.get(pk=agent_id))


def add_staff(company_id: UUID, role: str) -> tuple[UUID, str]:
    """Add a staff user with `role` to a company. Returns (id, email)."""
    email = f"{role}-{uuid4().hex[:12]}@example.com"
    return create_staff(company_id, email, role, PASSWORD), email


@dataclass(frozen=True)
class CompanyData:
    """What the two_companies fixture made for one company."""

    id: UUID
    name: str
    admin_id: UUID
    admin_email: str
    association_ids: tuple[UUID, UUID]
    unit_ids: tuple[UUID, UUID]
    person_ids: tuple[UUID, UUID]
    vendor_id: UUID
    agent_id: UUID
    proposal_id: UUID
    # The first association's one vendor bill, which is approved and paid.
    bill_id: UUID
    # The second association's bank account, that account's one statement,
    # the statement's one line, and the journal line the bank line is
    # matched to.
    bank_account_id: UUID
    bank_statement_id: UUID
    bank_line_id: UUID
    bank_journal_line_id: UUID
    # The one email of the invoice inbox, whose coding needs a person.
    email_id: UUID
    # The email of the first person, who owns the first unit and has a login
    # to the owner portal with the password PASSWORD.
    owner_email: str
    # The board packet of the second association's closed January, version
    # 1, made by the admin with the note "For the board."
    board_packet_id: UUID
    # The first association's declaration, of two sections, and the amendment
    # to it, whose one section replaces the second of them.
    document_id: UUID
    amendment_id: UUID
    # The one lender questionnaire, for the unit of the second association:
    # its draft, which needs a person, and the answer sheet the admin
    # finalized for it.
    questionnaire_id: UUID
    questionnaire_draft_id: UUID
    answer_sheet_id: UUID
    # What the board report agent made of the second association's closed
    # January 2025, as the system logged it: it needs a person.
    board_report_draft_id: UUID
    # What is on file for the company's one vendor: a tax form, a general
    # liability certificate and a license, the last two of which end on
    # 2025-12-31. So the vendor is not in good standing on any day from
    # 2025-12-01 on.
    tax_form_id: UUID
    certificate_id: UUID
    license_id: UUID
    # The second email of the invoice inbox, from the first one's sender
    # with the first one's body: the admin called the two different
    # invoices and set this one aside as sent to the wrong company.
    set_aside_email_id: UUID
    # The due day the admin gave the first association's one bill:
    # 2025-02-04, fifteen days after its invoice day.
    bill_due_day_id: UUID
    # Who checked and what was sent. The reconciliation of the second
    # association's one statement, which the system actor made, and the
    # admin's review of it; the record that the fixture's packet was given
    # to the board, by email, to "The board", and the record that its
    # review was ratified, each on the UTC day the packet was made; and the
    # record that the fixture's answer sheet was sent, by email, to
    # "Larkmoor Home Loans", on the UTC day it was finalized. The admin
    # recorded all four.
    reconciliation_id: UUID
    review_id: UUID
    packet_delivery_id: UUID
    packet_ratification_id: UUID
    sheet_delivery_id: UUID


@dataclass(frozen=True)
class TwoCompanies:
    a: CompanyData
    b: CompanyData


def build_company(name: str, admin_email: str, prefix: str) -> CompanyData:
    """A company with rows in every fenced table, named after `prefix`.

    Everything after the company and its admin is created through commands,
    with the admin as actor. Must be called inside a transaction; the company
    is left set.
    """
    company_id, admin_id = create_company(name, admin_email, PASSWORD)
    admin = staff_actor(admin_id)
    association_ids: list[UUID] = []
    unit_ids: list[UUID] = []
    person_ids: list[UUID] = []
    start = "2024-01-01"
    # The first person's email: `owner` at the domain the admin has.
    owner_email = f"owner@{prefix.lower()}.example.com"
    for number, (kind, state) in enumerate([("hoa", "TX"), ("condo", "FL")], start=1):
        association: dict[str, Any] = {
            "name": f"{prefix} Association {number}",
            "kind": kind,
            "state": state,
        }
        if number == 2:
            # The second association's fiscal year starts in February, so
            # that the January its ledger starts with, which is closed
            # below, is the last month of a fiscal year, 2024-02, and that
            # year can be closed without twelve more months being closed in
            # every test.
            association["fiscal_year_start_month"] = 2
        association_id = executed("create_association", association, admin)[
            "association_id"
        ]
        unit_id = executed(
            "create_unit",
            {
                "association_id": association_id,
                "label": f"{number}01",
                "street": f"{number}01 {prefix} Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
            admin,
        )["unit_id"]
        person = {"full_name": f"{prefix} Resident {number}"}
        if number == 1:
            # The first of the two persons has an email, so that they can
            # be invited to the owner portal.
            person["email"] = owner_email
        person_id = executed("create_person", person, admin)["person_id"]
        occupants = {"unit_id": unit_id, "person_ids": [person_id], "start_date": start}
        executed("set_ownership", occupants, admin)
        executed("set_residency", occupants, admin)
        executed(
            "set_board_seat",
            {
                "association_id": association_id,
                "person_id": person_id,
                "title": "president",
                "start_date": start,
            },
            admin,
        )
        executed(
            "assign_staff",
            {
                "association_id": association_id,
                "staff_user_id": str(admin_id),
                "assigned": True,
            },
            admin,
        )
        association_ids.append(UUID(association_id))
        unit_ids.append(UUID(unit_id))
        person_ids.append(UUID(person_id))
    vendor_id = executed(
        "create_vendor",
        {"name": f"{prefix} Landscaping", "trade": "landscaping"},
        admin,
    )["vendor_id"]

    # One row in each action-layer table: an agent, a company-level autonomy
    # setting, a spend cap, and a proposal waiting for a decision.
    agent_id = UUID(
        executed("create_agent", {"name": f"{prefix} Agent"}, admin)["agent_id"]
    )
    executed(
        "set_autonomy_level", {"command_name": "test_spend", "level": "auto"}, admin
    )
    executed(
        "set_spend_cap", {"command_name": "test_spend", "cap_cents": 10_000}, admin
    )
    # create_vendor has no autonomy setting, so the agent's call is proposed.
    proposed = run_command(
        "create_vendor",
        {"name": f"{prefix} Roofing", "trade": "roofing"},
        agent_actor(agent_id),
    )
    assert proposed.outcome == "proposed" and proposed.result is not None

    # The ledger, on the first association: its funds, chart and periods with
    # an opening entry, one general entry, and that entry's reversal.
    ledger_association_id = str(association_ids[0])
    executed(
        "set_up_ledger",
        {
            "association_id": ledger_association_id,
            "first_period": "2025-01",
            "opening_operating_cash_cents": 100_000,
            "opening_reserve_cash_cents": 200_000,
        },
        admin,
    )
    account_ids = dict(
        Account.objects.filter(association_id=association_ids[0]).values_list(
            "role", "id"
        )
    )
    entry_id = executed(
        "post_journal_entry",
        {
            "association_id": ledger_association_id,
            "entry_date": "2025-01-15",
            "memo": f"{prefix} landscaping, paid from operating cash",
            "lines": [
                {
                    "account_id": str(account_ids["expense_landscaping"]),
                    "side": "debit",
                    "amount_cents": 5_000,
                },
                {
                    "account_id": str(account_ids["operating_cash"]),
                    "side": "credit",
                    "amount_cents": 5_000,
                },
            ],
        },
        admin,
    )["entry_id"]
    executed(
        "reverse_journal_entry",
        {"entry_id": entry_id, "entry_date": "2025-01-16", "memo": "Posted in error"},
        admin,
    )

    # The owner and vendor ledgers, on the same association: its first unit
    # is billed one assessment and pays more than it owes, so there are an
    # application and a prepaid balance; and its vendor sends one invoice.
    # The assessment has no reserve share and the invoice is coded to tree
    # service, so the interfund accounts and the accounts the other ledger
    # tests post to stay at zero.
    ledger_unit_id = str(unit_ids[0])
    executed(
        "bill_assessment",
        {
            "unit_id": ledger_unit_id,
            "period_label": "2025-01",
            "due_date": "2025-01-01",
            "amount_cents": 30_000,
            "reserve_cents": 0,
        },
        admin,
    )
    executed(
        "record_owner_payment",
        {
            "unit_id": ledger_unit_id,
            "received_date": "2025-01-10",
            "amount_cents": 45_000,
            "method": "check",
            "reference": f"{prefix} check 1001",
        },
        admin,
    )
    bill_id = executed(
        "record_vendor_invoice",
        {
            "association_id": ledger_association_id,
            "vendor_id": vendor_id,
            "invoice_number": f"{prefix}-0001",
            "invoice_date": "2025-01-20",
            "amount_cents": 12_500,
            "expense_account_id": str(account_ids["expense_tree_service"]),
            "description": f"{prefix} tree trimming, January",
        },
        admin,
    )["bill_id"]

    # The bill is approved and paid, by two different actors: the system
    # approves it and the admin pays it by check. Both are dated in
    # February, so that no January balance changes.
    executed(
        "approve_vendor_bill",
        {"bill_id": bill_id, "approved_on": "2025-02-01"},
        system_actor(company_id),
    )
    executed(
        "pay_vendor_bill",
        {
            "bill_id": bill_id,
            "paid_date": "2025-02-05",
            "amount_cents": 12_500,
            "method": "check",
            "check_number": 1001,
        },
        admin,
    )

    # A closed month, on the second association: a ledger with no opening
    # cash whose January is closed, so that it holds one stored balance per
    # account. Before the close its reserve cash account gets a bank
    # account, whose January statement shows 300 cents of interest; the
    # interest is recorded, which is the ledger's one entry, and the
    # statement is reconciled. The first association gets no bank account
    # and its months stay open for the other tests.
    closed_association_id = str(association_ids[1])
    executed(
        "set_up_ledger",
        {
            "association_id": closed_association_id,
            "first_period": "2025-01",
            "opening_operating_cash_cents": 0,
            "opening_reserve_cash_cents": 0,
        },
        admin,
    )
    bank_account_id = executed(
        "open_bank_account",
        {
            "association_id": closed_association_id,
            "account_role": "reserve_cash",
            "name": f"{prefix} reserve account",
            "opened_on": "2025-01-01",
            "opening_balance_cents": 0,
        },
        admin,
    )["bank_account_id"]
    statement_id = executed(
        "import_bank_statement",
        {
            "bank_account_id": bank_account_id,
            "period": "2025-01",
            "opening_balance_cents": 0,
            "closing_balance_cents": 300,
            "lines": [
                {
                    "posted_date": "2025-01-31",
                    "kind": "interest",
                    "direction": "in",
                    "amount_cents": 300,
                    "reference": "INT-2025-01",
                    "description": "Interest",
                }
            ],
        },
        admin,
    )["statement_id"]
    interest_line_id = BankLine.objects.values_list("id", flat=True).get(
        statement_id=statement_id
    )
    executed("record_bank_item", {"bank_line_id": str(interest_line_id)}, admin)
    # The system actor reconciles, as the replayed world does, so that the
    # fixture's one staff member can review the reconciliation at the
    # fixture's end: a person does not review a reconciliation they made.
    reconciliation_id = executed(
        "reconcile_bank_account",
        {"statement_id": statement_id},
        system_actor(company_id),
    )["reconciliation_id"]
    matched_line_id = BankMatch.objects.values_list("journal_line_id", flat=True).get(
        bank_line_id=interest_line_id
    )
    executed(
        "close_period",
        {"association_id": closed_association_id, "period": "2025-01"},
        admin,
    )
    # A closed fiscal year, on the same association: the year from February
    # 2024, whose one month in the books is that January. Its closing entry
    # carries the 300 cents of interest into the reserve fund's balance: two
    # lines, dated 2025-02-01.
    executed(
        "close_fiscal_year",
        {"association_id": closed_association_id, "fiscal_year": "2024-02"},
        admin,
    )

    # The invoice inbox: the admin takes in one email, which names no
    # association, and the system actor logs the coding of it by the
    # fixture's agent: it needs a person. No proposal comes of it.
    email_id = executed(
        "receive_invoice_email",
        {
            "source_key": f"{prefix}:fixture:1",
            "received_date": "2025-03-01",
            "from_address": f"{prefix} Landscaping <billing@example.com>",
            "subject": f"Invoice {prefix}-0002",
            "body": (
                "Bill to: Property Manager\n"
                f"Invoice number: {prefix}-0002\n"
                "Invoice date: 2025-03-01\n"
                "\n"
                f"{prefix} mowing, February\n"
                "\n"
                "Amount due: $300.00"
            ),
        },
        admin,
    )["email_id"]
    executed(
        "log_invoice_coding",
        {
            "email_id": email_id,
            "agent_id": str(agent_id),
            "outcome": "needs_person",
            "disposition": "declined",
            "reason": "no association is named",
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system_actor(company_id),
    )
    # The owner portal: the first person, who owns the first association's
    # unit, is invited by the admin and is given a password, the one the
    # staff have, so that both of the portal's tables hold a row. The
    # password is set through portal/logins.py, as the use of a link sets
    # one, and not by a command. No link is taken.
    invited = executed("invite_owner", {"person_id": str(person_ids[0])}, admin)
    logins.set_password(company_id, UUID(invited["invite_id"]), PASSWORD)
    # A budget, on the first association: for the
    # fiscal year that starts in January 2025, adopted on its first day,
    # with 100,000 cents of assessments and 50,000 of landscaping in each
    # of the twelve months. It posts nothing.
    executed(
        "adopt_budget",
        {
            "association_id": ledger_association_id,
            "first_month": "2025-01",
            "adopted_on": "2025-01-01",
            "lines": [
                {
                    "account_id": str(account_ids["operating_assessment_revenue"]),
                    "monthly_cents": [100_000] * 12,
                },
                {
                    "account_id": str(account_ids["expense_landscaping"]),
                    "monthly_cents": [50_000] * 12,
                },
            ],
        },
        admin,
    )
    # M3 piece 2. A board packet: the admin makes one for the second
    # association's January 2025, which the fixture has closed, with a
    # note. It posts nothing.
    board_packet_id = executed(
        "make_board_packet",
        {
            "association_id": closed_association_id,
            "period": "2025-01",
            "note": "For the board.",
        },
        admin,
    )["board_packet_id"]
    # M2 piece 1. The governing documents, on the first association, as
    # the fixture's last commands: a declaration of two sections, and an
    # amendment to it whose one section has the number of the second. So
    # the declaration has one section in force and one replaced.
    declaration_title = f"Declaration of {prefix} Association 1"
    document_id = executed(
        "record_document",
        {
            "association_id": ledger_association_id,
            "kind": "declaration",
            "title": declaration_title,
            "effective_date": "2020-01-01",
            "sections": [
                {
                    "number": "1",
                    "heading": "Name",
                    "body": f"The community is known as {prefix} Association 1.",
                },
                {
                    "number": "2",
                    "heading": "Pets",
                    "body": "A home may keep a cat or a dog, on a leash outdoors.",
                },
            ],
        },
        admin,
    )["document_id"]
    amendment_id = executed(
        "record_document",
        {
            "association_id": ledger_association_id,
            "kind": "amendment",
            "title": f"First Amendment to {declaration_title}",
            "effective_date": "2023-01-01",
            "amends_document_id": document_id,
            "sections": [
                {
                    "number": "2",
                    "heading": "Pets",
                    "body": "A home may keep a cat, a dog or a caged bird.",
                },
            ],
        },
        admin,
    )["document_id"]
    # M4 agent 6. A lender questionnaire, as the fixture's last three
    # commands, all for the unit of the second association, whose January
    # 2025 is closed: the admin takes in two questions; the system actor
    # logs the draft of them by the fixture's agent, which needs a person,
    # so that no proposal comes of it, as none comes of the invoice email;
    # and the admin finalizes two answers that found nothing.
    questionnaire_id = executed(
        "receive_lender_questionnaire",
        {
            "association_id": closed_association_id,
            "unit_id": str(unit_ids[1]),
            "lender_name": "Larkmoor Home Loans",
            "received_date": "2025-02-10",
            "questions": [
                "How many units are in the project?",
                "Is the association a party to any pending litigation?",
            ],
        },
        admin,
    )["questionnaire_id"]
    closed_period_id = Period.objects.values_list("id", flat=True).get(
        association_id=association_ids[1], first_day="2025-01-01"
    )
    questionnaire_draft_id = executed(
        "log_questionnaire_draft",
        {
            "questionnaire_id": questionnaire_id,
            "agent_id": str(agent_id),
            "as_of_period_id": str(closed_period_id),
            "outcome": "needs_person",
            "disposition": "refused",
            "reason": "the model declined to answer",
            "unusable": [],
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system_actor(company_id),
    )["draft_id"]
    answer_sheet_id = executed(
        "finalize_lender_questionnaire",
        {
            "questionnaire_id": questionnaire_id,
            "as_of": "2025-01",
            "answers": [
                {
                    "question": number,
                    "label": "not_found",
                    "answer": "Nothing on file answers this question.",
                    "value": None,
                    "sources": [],
                }
                for number in (1, 2)
            ],
        },
        admin,
    )["answer_sheet_id"]
    # M4 agent 4. The board report agent's draft of the second
    # association's closed January 2025, as the fixture's last command: the
    # system actor logs that the month needs a person. It makes no
    # proposal and no packet.
    board_report_draft_id = executed(
        "log_board_report_draft",
        {
            "association_id": closed_association_id,
            "period": "2025-01",
            "outcome": "needs_person",
            "disposition": "refused",
            "reason": "The model refused to write this month's report.",
            "statements": [],
            "figures_sha256": "0" * 64,
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system_actor(company_id),
    )["draft_id"]
    # M4 agent 5, first piece. The close agent's preparation of the second
    # association's open February 2025, as the fixture's last command: the
    # system actor logs that the month needs a person, with the reason
    # `not_tied`, as number 1. It makes no proposal.
    executed(
        "log_close_preparation",
        {
            "association_id": closed_association_id,
            "period": "2025-02",
            "number": 1,
            "outcome": "needs_person",
            "reason": "not_tied",
            "steps": [],
        },
        system_actor(company_id),
    )
    # The vendors' records. Three more commands, the fixture's last, as the
    # admin, for the company's one vendor: a tax form, a general liability
    # certificate and a license. Every number begins DEMO- and the carrier
    # is one of the world's made-up insurers.
    tax_form_id = executed(
        "record_vendor_tax_form",
        {
            "vendor_id": vendor_id,
            "received_on": "2024-03-01",
            "tax_classification": "limited_liability_company",
        },
        admin,
    )["tax_form_id"]
    certificate_id = executed(
        "record_vendor_insurance",
        {
            "vendor_id": vendor_id,
            "kind": "general_liability",
            "carrier": "Alderwick Casualty Mutual",
            "policy_number": "DEMO-GL-000001",
            "expires_on": "2025-12-31",
        },
        admin,
    )["certificate_id"]
    license_id = executed(
        "record_vendor_license",
        {
            "vendor_id": vendor_id,
            "license_number": "DEMO-LIC-000001",
            "issued_by": "Demo licensing board",
            "expires_on": "2025-12-31",
        },
        admin,
    )["license_id"]
    # The inbox's next step. Three more commands, the fixture's last, as
    # the admin, so that both of its tables hold a row: a second email,
    # from the first one's sender with the first one's body, which the
    # rule of a possible duplicate gives as a pair of the first; the admin
    # calls the two different invoices; and sets the second aside. So the
    # first email reads as it read, needs a person and has no mark, and
    # the second is finished.
    set_aside_email_id = executed(
        "receive_invoice_email",
        {
            "source_key": f"{prefix}:fixture:2",
            "received_date": "2025-03-02",
            "from_address": f"{prefix} Landscaping <billing@example.com>",
            "subject": f"Second notice: Invoice {prefix}-0002",
            "body": (
                "Bill to: Property Manager\n"
                f"Invoice number: {prefix}-0002\n"
                "Invoice date: 2025-03-01\n"
                "\n"
                f"{prefix} mowing, February\n"
                "\n"
                "Amount due: $300.00"
            ),
        },
        admin,
    )["email_id"]
    executed(
        "mark_emails_different",
        {"email_id": email_id, "other_email_id": set_aside_email_id},
        admin,
    )
    executed(
        "mark_email_set_aside",
        {"email_id": set_aside_email_id, "reason": "wrong_company", "note": None},
        admin,
    )
    # When it is due. One more command, the fixture's last, as the admin,
    # so that the table of the due days holds a row: the first
    # association's one bill, dated 2025-01-20, is given the due day
    # 2025-02-04, fifteen days after its invoice day.
    bill_due_day_id = executed(
        "record_vendor_bill_due_day",
        {"bill_id": bill_id, "due_date": "2025-02-04"},
        admin,
    )["due_day_id"]
    # Who checked and what was sent. Four more commands, the fixture's
    # last, as the admin, so that each of the four tables holds a row: a
    # review of the reconciliation the system made; the fixture's packet
    # given to the board and its review ratified, each on the UTC day the
    # packet was made, read from its row; and the fixture's answer sheet
    # sent, on the UTC day it was finalized, read from its row.
    review_id = executed(
        "review_bank_reconciliation", {"reconciliation_id": reconciliation_id}, admin
    )["review_id"]
    packet_made_on = (
        BoardPacket.objects.values_list("created_at", flat=True)
        .get(pk=board_packet_id)
        .astimezone(datetime.UTC)
        .date()
        .isoformat()
    )
    packet_delivery_id = executed(
        "record_packet_given",
        {
            "board_packet_id": board_packet_id,
            "given_on": packet_made_on,
            "method": "email",
            "given_to": "The board",
        },
        admin,
    )["delivery_id"]
    packet_ratification_id = executed(
        "record_packet_ratified",
        {"board_packet_id": board_packet_id, "ratified_on": packet_made_on},
        admin,
    )["ratification_id"]
    sheet_finalized_on = (
        QuestionnaireAnswerSheet.objects.values_list("created_at", flat=True)
        .get(pk=answer_sheet_id)
        .astimezone(datetime.UTC)
        .date()
        .isoformat()
    )
    sheet_delivery_id = executed(
        "record_answer_sheet_sent",
        {
            "answer_sheet_id": answer_sheet_id,
            "sent_on": sheet_finalized_on,
            "method": "email",
            "sent_to": "Larkmoor Home Loans",
        },
        admin,
    )["delivery_id"]
    return CompanyData(
        id=company_id,
        name=name,
        admin_id=admin_id,
        admin_email=admin_email,
        association_ids=(association_ids[0], association_ids[1]),
        unit_ids=(unit_ids[0], unit_ids[1]),
        person_ids=(person_ids[0], person_ids[1]),
        vendor_id=UUID(vendor_id),
        agent_id=agent_id,
        proposal_id=UUID(proposed.result["proposal_id"]),
        bill_id=UUID(bill_id),
        bank_account_id=UUID(bank_account_id),
        bank_statement_id=UUID(statement_id),
        bank_line_id=interest_line_id,
        bank_journal_line_id=matched_line_id,
        email_id=UUID(email_id),
        owner_email=owner_email,
        board_packet_id=UUID(board_packet_id),
        document_id=UUID(document_id),
        amendment_id=UUID(amendment_id),
        questionnaire_id=UUID(questionnaire_id),
        questionnaire_draft_id=UUID(questionnaire_draft_id),
        answer_sheet_id=UUID(answer_sheet_id),
        board_report_draft_id=UUID(board_report_draft_id),
        tax_form_id=UUID(tax_form_id),
        certificate_id=UUID(certificate_id),
        license_id=UUID(license_id),
        set_aside_email_id=UUID(set_aside_email_id),
        bill_due_day_id=UUID(bill_due_day_id),
        reconciliation_id=UUID(reconciliation_id),
        review_id=UUID(review_id),
        packet_delivery_id=UUID(packet_delivery_id),
        packet_ratification_id=UUID(packet_ratification_id),
        sheet_delivery_id=UUID(sheet_delivery_id),
    )


@pytest.fixture
def two_companies(db: None) -> TwoCompanies:
    """Two companies, each with rows in every fenced table.

    Per company: 2 associations, 2 units, 2 persons, 1 vendor, and one
    ownership, residency, board seat and staff assignment per association;
    and 1 agent, 1 company-level autonomy setting (test_spend at auto), 1
    spend cap (test_spend at 10,000 cents) and 1 pending proposal; and, on
    the first association, a ledger: 2 funds, 26 accounts, the 12 periods of
    2025, an opening entry of 100,000 cents of operating cash and 200,000 of
    reserve cash, one general entry dated 2025-01-15 and its reversal dated
    2025-01-16; an assessment of 30,000 cents with no reserve share, billed
    to the first unit and due 2025-01-01; a payment of 45,000
    cents from that unit received 2025-01-10, of which 30,000 is applied to
    the assessment and 15,000 stays prepaid; and a vendor invoice of 12,500
    cents dated 2025-01-20, coded to tree service, approved by the system
    actor with the date 2025-02-01 and paid by the admin on 2025-02-05 with
    check 1001; and, on the second
    association, a ledger with no opening cash (2 funds, 26
    accounts, the 12 periods of 2025) whose January is closed, with its 26
    stored balances; its reserve cash account has a bank account, whose
    January statement has one line, 300 cents of interest posted 2025-01-31,
    which is recorded by the ledger's one entry, matched to it and
    reconciled, so two of the stored balances are 300 and the rest zero;
    one email of the invoice inbox, taken in by the admin, with the
    coding of it by the company's agent, logged by the system actor: it
    names no association and needs a person; and, on the first
    association again, a budget for the fiscal year from 2025-01, adopted
    on 2025-01-01: 100,000 cents of assessments and 50,000 of landscaping
    in each of its twelve months, which is 24 lines.
    Since M1 child 9 the second association's fiscal year starts in
    February, and its fiscal year 2024-02, whose one month in the books is
    the closed January 2025, is closed by the admin: a `year_end` entry of
    two lines dated 2025-02-01 carries the 300 cents of interest into the
    reserve fund's balance, and `ledger_fiscal_year_close` holds one row.
    Everything after the company and its admin is
    created through commands, with the admin as actor. The company setting is left empty, as it is at the start of a
    request.

    Since M3 piece 1 the first person of each company has an email,
    `owner@alder.example.com` and `owner@birch.example.com`, and a login to
    the owner portal: the admin invited them with `invite_owner`, and their
    password was set through portal/logins.py to PASSWORD. So each company
    holds one invite and one login, and that owner sees the first unit,
    which has 15,000 cents in credit.

    Since M3 piece 2 the second association's closed January has a board
    packet, version 1, made by the admin after the budget with the note
    "For the board.": it holds that month's four statements, the
    reconciliation of the one bank account, no payment and a summary.

    Since M2 piece 1 the first association of each company has two
    documents, recorded by the admin as the fixture's last commands: a
    declaration titled "Declaration of" the association's name, dated
    2020-01-01, with two sections numbered 1 and 2, and an amendment to it,
    titled "First Amendment to Declaration of" the name, dated 2023-01-01,
    with one section numbered 2. So the declaration has one section in force
    and one replaced, and each company holds two documents and three
    sections.

    Since M4 agent 6 the unit of the second association of each company has
    one lender questionnaire, from "Larkmoor Home Loans", received
    2025-02-10, with two questions, taken in by the admin as the first of
    the fixture's last three commands. The system actor logged the draft of
    it by the company's agent, as of that association's closed January
    2025: it needs a person, with the disposition `refused`, so no proposal
    came of it. And the admin finalized it as of that month with two
    answers that found nothing. So each company holds one questionnaire,
    one draft and one answer sheet, and the questionnaire is finalized.

    Since M4 agent 4 the second association's closed January 2025 has one
    draft of the board report agent, logged by the system actor as the
    fixture's last command: it needs a person, with the disposition
    `refused` and a `figures_sha256` of sixty-four zeros. No proposal and
    no packet came of it.

    Since the vendors' records the one vendor of each company has a tax
    form, received 2024-03-01 and classified `limited_liability_company`, a
    general liability certificate of "Alderwick Casualty Mutual",
    `DEMO-GL-000001`, and a license `DEMO-LIC-000001`, issued by "Demo
    licensing board", both of which end on 2025-12-31: recorded by the
    admin as the fixture's last three commands. So each company holds one
    row of each of the three tables, and its vendor is not in good standing
    on any day from 2025-12-01 on.

    Since the inbox's next step each company's inbox holds a second email,
    taken in by the admin under the source key `<prefix>:fixture:2`,
    received 2025-03-02, from the first one's sender, with the subject
    "Second notice: Invoice <prefix>-0002" and the first one's body, so
    that the rule of a possible duplicate gives the two as a pair. The
    admin called the two different invoices and set the second aside as
    sent to the wrong company: the fixture's last three commands, 52 in
    all, which leave 54 audit entries. So each company holds two emails,
    one row of `email_handling` and one of `different_invoices`; the first
    email still needs a person and has no mark, and the second is
    finished, has no coding and is newer, so it stands before the first in
    the list.

    Since the due days the first association's one bill of each company,
    dated 2025-01-20, has a due day, 2025-02-04, fifteen days after its
    invoice day: recorded by the admin with `record_vendor_bill_due_day`
    as the fixture's last command, 53 in all, which leave 55 audit
    entries. So each company holds one row of `vendor_bill_due_day`, and
    that bill, which is paid, reads the stored day and not the default.
    The one lender questionnaire is as it was, with no return-by day and
    no contact.

    Since who checked and what was sent the second association's one
    statement is reconciled by the system actor, where the admin
    reconciled it before, so that the fixture's one staff member can review
    it: the reconciliation's row holds the type `system` and no id, and the
    fixture's packet, made after it, holds a reconciliation by the system.
    The fixture gains no staff member. The admin then recorded four
    things, the fixture's last four commands, 57 in all, which leave 59
    audit entries: a review of that reconciliation; that the fixture's
    packet was given to the board, by email, to "The board", and that the
    board's review of it was ratified, each on the UTC day the packet was
    made; and that the fixture's answer sheet was sent, by email, to
    "Larkmoor Home Loans", on the UTC day it was finalized. So each company
    holds one row of `reconciliation_review`, of `packet_delivery`, of
    `packet_ratification` and of `answer_sheet_delivery`.
    """
    a = build_company("Alder Management", "admin@alder.example.com", "Alder")
    b = build_company("Birch Management", "admin@birch.example.com", "Birch")
    set_company(None)
    return TwoCompanies(a=a, b=b)


@pytest.fixture(autouse=True, scope="session")
def _a_lock_of_ones_own(tmp_path_factory: pytest.TempPathFactory) -> None:
    """One PDF is read at a time on a machine. The tests run in several
    processes there, and each process has a machine to itself in that."""
    from pdfreading import run

    run.LOCK = tmp_path_factory.mktemp("lock") / "lock"
    run.LOCK.touch()
