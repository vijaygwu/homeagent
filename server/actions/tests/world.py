"""Test support: one company with every staff role and an agent, a valid
payload for every command, and row counts for every fenced table.

Not a test module. Everything here is built through the two bootstrap
functions and through commands, as the fixtures are.
"""

import datetime
import hashlib
import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from django.db import connection

from actions.actor import Actor
from actions.execute import CommandOutcome
from audit.models import AuditEntry
from conftest import (
    ApiClient,
    CompanyData,
    add_staff,
    agent_actor,
    executed,
    run_command,
    staff_actor,
)
from inspections.bytes_beside import beside
from ledger.tests.actors import system_actor
from tenancy.context import set_company

ROLES = ("admin", "manager", "accountant", "read_only")

# The staff roles allowed to call each command: the roles column of the
# command table in docs/specs/m0-2-actions-audit.md, copied by hand so that a
# change to a command's permission_roles has to be made in two places.
ROLE_TABLE: dict[str, frozenset[str]] = {
    "create_association": frozenset({"admin"}),
    "create_unit": frozenset({"admin", "manager"}),
    "create_person": frozenset({"admin", "manager"}),
    "set_ownership": frozenset({"admin", "manager"}),
    "set_residency": frozenset({"admin", "manager"}),
    "set_board_seat": frozenset({"admin", "manager"}),
    "create_vendor": frozenset({"admin", "manager", "accountant"}),
    "update_vendor": frozenset({"admin", "manager", "accountant"}),
    "assign_staff": frozenset({"admin"}),
    "create_agent": frozenset({"admin"}),
    "set_autonomy_level": frozenset({"admin"}),
    "set_spend_cap": frozenset({"admin"}),
    "approve_proposal": frozenset({"admin", "manager", "accountant"}),
    "reject_proposal": frozenset({"admin", "manager", "accountant"}),
}
COMMAND_NAMES = tuple(ROLE_TABLE)


def fenced_tables() -> list[str]:
    """Every table with a company_id column, plus company itself."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND column_name = 'company_id' "
            "ORDER BY table_name"
        )
        return ["company", *(str(name) for (name,) in cursor.fetchall())]


def table_counts() -> dict[str, int]:
    """Rows of each fenced table visible to the company that is set."""
    counts = {}
    with connection.cursor() as cursor:
        for table in fenced_tables():
            cursor.execute(f"SELECT count(*) FROM {table}")
            counts[table] = int(cursor.fetchone()[0])
    return counts


def table_rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each fenced table visible to the company that is set."""
    rows = {}
    with connection.cursor() as cursor:
        for table in fenced_tables():
            cursor.execute(f"SELECT * FROM {table} ORDER BY id")
            rows[table] = list(cursor.fetchall())
    return rows


def audit_entry_of(outcome: CommandOutcome) -> AuditEntry:
    """The audit entry a fresh call wrote."""
    assert outcome.audit_id is not None
    return AuditEntry.objects.get(pk=outcome.audit_id)


def post_command(
    client: ApiClient, name: str, payload: Any, key: str | None = None
) -> Any:
    """POST /api/commands/<name> with a fresh idempotency key unless one is
    given."""
    body = {"idempotency_key": key or uuid4().hex, "payload": payload}
    return client.post(f"/api/commands/{name}", body)


@dataclass
class World:
    """One of the two_companies companies, with a staff user in every role."""

    company: CompanyData
    # By role: the actor, the staff user's id, and the email they sign in with.
    actors: dict[str, Actor]
    staff_ids: dict[str, UUID]
    emails: dict[str, str]
    agent: Actor
    _numbers: Iterator[int] = field(default_factory=lambda: itertools.count(1))

    @property
    def admin(self) -> Actor:
        return self.actors["admin"]

    @property
    def association_id(self) -> UUID:
        return self.company.association_ids[0]

    def client(self, role: str = "admin") -> ApiClient:
        """A client signed in as the staff user with `role`."""
        client = ApiClient()
        assert client.login(self.emails[role]).status_code == 200
        return client

    def number(self) -> int:
        """A number no earlier call returned, for names that must be unique."""
        return next(self._numbers)

    def fresh_unit(self, association_id: UUID | None = None) -> UUID:
        """A new unit with no owner and no resident."""
        number = self.number()
        result = executed(
            "create_unit",
            {
                "association_id": str(association_id or self.association_id),
                "label": f"W{number}",
                "street": f"{number} World Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
            self.admin,
        )
        return UUID(result["unit_id"])

    def fresh_person(self) -> UUID:
        result = executed(
            "create_person", {"full_name": f"World Person {self.number()}"}, self.admin
        )
        return UUID(result["person_id"])

    def propose(self, name: str, payload: dict[str, Any]) -> UUID:
        """A pending proposal: the agent's call of a command left at suggest."""
        outcome = run_command(name, payload, self.agent)
        assert outcome.outcome == "proposed", outcome
        assert outcome.result is not None
        return UUID(outcome.result["proposal_id"])

    def pending_proposal(self) -> UUID:
        """A pending proposal that stores create_vendor, which every
        approving role may run."""
        return self.propose("create_vendor", self.valid_payload("create_vendor"))

    def valid_payload(self, name: str) -> dict[str, Any]:
        """A payload the command accepts and can execute right now. Every
        call returns a new one, so two calls never collide on a name."""
        number = self.number()
        company = self.company
        if name == "create_association":
            return {"name": f"World Association {number}", "kind": "hoa", "state": "TX"}
        if name == "create_unit":
            return {
                "association_id": str(self.association_id),
                "label": f"V{number}",
                "street": f"{number} Valid Way",
                "city": "Springfield",
                "postal_code": "00000",
            }
        if name == "create_person":
            return {"full_name": f"Valid Person {number}"}
        if name in ("set_ownership", "set_residency"):
            return {
                "unit_id": str(self.fresh_unit()),
                "person_ids": [str(company.person_ids[0])],
                "start_date": "2025-01-01",
            }
        if name == "set_board_seat":
            return {
                "association_id": str(self.association_id),
                "person_id": str(self.fresh_person()),
                "title": "director",
                "start_date": "2025-01-01",
            }
        if name == "create_vendor":
            return {"name": f"Valid Vendor {number}", "trade": "plumbing"}
        if name == "update_vendor":
            return {"vendor_id": str(company.vendor_id), "phone": f"555-01{number:02d}"}
        if name == "assign_staff":
            # The manager, whom the fixture has not assigned to anything.
            return {
                "association_id": str(self.association_id),
                "staff_user_id": str(self.staff_ids["manager"]),
                "assigned": True,
            }
        if name == "create_agent":
            return {"name": f"Valid Agent {number}"}
        if name == "set_autonomy_level":
            return {
                "association_id": str(self.association_id),
                "command_name": "create_person",
                "level": "suggest",
            }
        if name == "set_spend_cap":
            return {"command_name": "test_spend", "cap_cents": 10_000 + number}
        if name in ("approve_proposal", "reject_proposal"):
            return {"proposal_id": str(self.pending_proposal())}
        if name == "test_spend":
            return {"association_id": str(self.association_id), "amount_cents": number}
        if name == "log_invoice_coding":
            # A control command of the agents app: the coding of an email
            # taken in just now, which has none yet, by the company's agent.
            email = executed(
                "receive_invoice_email",
                {
                    "source_key": f"valid:{number}",
                    "received_date": "2025-03-01",
                    "from_address": "billing@example.com",
                    "subject": f"Invoice {number}",
                    "body": f"Invoice {number} for work done.",
                },
                self.admin,
            )
            return {
                "email_id": email["email_id"],
                "agent_id": str(company.agent_id),
                "outcome": "needs_person",
                "disposition": "declined",
                "reason": "no association is named",
                "model": "stand-in",
                "prompt_version": "stand-in",
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
            }
        if name == "submit_vendor_invoice":
            # A control command of the vendor portal: an invoice of a
            # vendor made just now, sent for the login it was given just
            # now. The import stands here: that module's own support
            # imports this one.
            from vendorportal.tests.raw_rows import insert_login

            vendor = executed(
                "create_vendor",
                {"name": f"Valid Sender {number}", "trade": "plumbing"},
                self.admin,
            )
            return {
                "login_id": str(insert_login(company.id, UUID(vendor["vendor_id"]))),
                "other_association": "A Made-up Association",
                "invoice_number": f"VALID-{number}",
                "invoice_date": "2025-03-10",
                "amount_cents": 12_500,
                "description": "Made-up work",
            }
        if name == "log_questionnaire_draft":
            # A control command of the agents app: the draft of a lender
            # questionnaire taken in just now, which has none yet, for the
            # unit of the fixture's second association and that
            # association's closed January 2025. It needs a person.
            association_id = company.association_ids[1]
            questionnaire = executed(
                "receive_lender_questionnaire",
                {
                    "association_id": str(association_id),
                    "unit_id": str(company.unit_ids[1]),
                    "lender_name": f"Valid Lender {number}",
                    "received_date": "2025-02-10",
                    "questions": ["How many units are in the project?"],
                },
                self.admin,
            )
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM ledger_period WHERE association_id = %s "
                    "AND first_day = DATE '2025-01-01'",
                    [association_id],
                )
                period_id = cursor.fetchone()[0]
            return {
                "questionnaire_id": questionnaire["questionnaire_id"],
                "agent_id": str(company.agent_id),
                "as_of_period_id": str(period_id),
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
            }
        if name == "log_board_report_draft":
            # A control command of the agents app: the board report
            # agent's draft of a closed month that has none yet, which
            # needs a person. The month is the January 2025 of an
            # association made just now, with a ledger and nothing in it.
            association = executed(
                "create_association",
                {"name": f"Valid Report {number}", "kind": "hoa", "state": "TX"},
                self.admin,
            )
            executed(
                "set_up_ledger",
                {
                    "association_id": association["association_id"],
                    "first_period": "2025-01",
                    "opening_operating_cash_cents": 0,
                    "opening_reserve_cash_cents": 0,
                },
                self.admin,
            )
            executed(
                "close_period",
                {"association_id": association["association_id"], "period": "2025-01"},
                self.admin,
            )
            return {
                "association_id": association["association_id"],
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
            }
        if name == "log_close_preparation":
            # A control command of the agents app: the close agent's
            # preparation of an open month that has none yet, which needs
            # a person. The month is the January 2025 of an association
            # made just now, with a ledger and nothing in it.
            association = executed(
                "create_association",
                {"name": f"Valid Close {number}", "kind": "hoa", "state": "TX"},
                self.admin,
            )
            executed(
                "set_up_ledger",
                {
                    "association_id": association["association_id"],
                    "first_period": "2025-01",
                    "opening_operating_cash_cents": 0,
                    "opening_reserve_cash_cents": 0,
                },
                self.admin,
            )
            return {
                "association_id": association["association_id"],
                "period": "2025-01",
                "number": 1,
                "outcome": "needs_person",
                "reason": "not_tied",
                "steps": [],
            }
        if name == "add_inspection_photograph":
            # A control command of the inspections app: a photograph for a
            # round started just now, on a day no earlier call took, of the
            # home of the fixture's first association. The payload names
            # the bytes, one byte here, and never holds them: they come
            # beside a call.
            walked_on = datetime.date(2025, 1, 1) + datetime.timedelta(days=number)
            started = executed(
                "start_inspection_round",
                {
                    "association_id": str(self.association_id),
                    "walked_on": walked_on.isoformat(),
                },
                self.admin,
            )
            return {
                "round_id": started["round_id"],
                "unit_id": str(company.unit_ids[0]),
                "sha256": hashlib.sha256(b"x").hexdigest(),
                "byte_count": 1,
            }
        if name == "log_photograph_reading":
            # A control command of the inspections app: the reading of a
            # photograph added just now, which has none yet, by the
            # company's agent. It was held against no rule line and needs
            # a person.
            return {
                "photograph_id": self._photograph(company.unit_ids[0], number),
                "agent_id": str(company.agent_id),
                "outcome": "needs_person",
                "disposition": "declined",
                "rules_sent": 0,
                "reason": "The yard and the driveway cannot be seen.",
                "model": "stand-in",
                "prompt_version": "stand-in",
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "rules": [],
                "proposals": [],
            }
        if name == "log_closing_proposal":
            # A control command of the inspections app: the record of a
            # closing the company's agent proposed just now, for a
            # violation of a home made just now. A rule line for the lawn,
            # a finding on a photograph of the home, a later photograph of
            # it, and the agent's proposal to close the violation from
            # that one, which nothing records yet.
            home = self.fresh_unit()
            executed(
                "record_inspection_rule",
                {
                    "association_id": str(self.association_id),
                    "kind": "lawn",
                    "document_id": str(company.document_id),
                    "section_number": "1",
                    "pickup_weekday": None,
                    "in_force": True,
                },
                self.admin,
            )
            found = executed(
                "record_inspection_finding",
                {
                    "photograph_id": self._photograph(home, number),
                    "kind": "lawn",
                    "observation": "The front lawn has not been mowed.",
                },
                self.admin,
            )
            later = self._photograph(home, self.number())
            proposal_id = self.propose(
                "close_violation",
                {
                    "violation_id": found["violation_id"],
                    "reason": "cured",
                    "photograph_id": later,
                    "note": "",
                    "from_readings": True,
                },
            )
            return {
                "violation_id": found["violation_id"],
                "photograph_id": later,
                "agent_id": str(company.agent_id),
                "proposal_id": str(proposal_id),
            }
        if name == "log_owner_reply_draft":
            # A control command of the owners' emails: the record of what
            # the company's agent made of an email taken in just now, which
            # has no draft yet. The reply held no answer, so the email
            # needs a person and no proposal comes of it.
            email = executed(
                "receive_owner_email",
                {
                    "source_key": f"valid-owner-mail-{number}",
                    "received_date": "2025-03-10",
                    "from_address": "A Made-up Owner <made-up-owner@example.com>",
                    "subject": f"A made-up question {number}",
                    "body": "Hello,\n\nMay I keep a second cat?\n\nA made-up owner",
                },
                self.admin,
            )
            return {
                "email_id": email["email_id"],
                "agent_id": str(company.agent_id),
                "association_id": str(self.association_id),
                "unit_id": None,
                "sections_sent": 0,
                "outcome": "needs_person",
                "disposition": "nothing_to_cite",
                "proposal_id": None,
                "reason": "the reply held no answer",
                "unusable": [],
                "left_open": [],
                "model": "stand-in",
                "prompt_version": "stand-in",
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
            }
        raise KeyError(name)

    def _photograph(self, unit_id: UUID, number: int) -> str:
        """A photograph of a home of the fixture's first association, in a
        round started just now, on a day no earlier call took: its id. It
        is added as the system actor, as the world's loader adds one, with
        its bytes beside the call: a file of its own that begins as a PNG
        does."""
        # Not at the top of the file: that module imports this one.
        from inspections.tests.support import png

        walked_on = datetime.date(2025, 1, 1) + datetime.timedelta(days=number)
        started = executed(
            "start_inspection_round",
            {
                "association_id": str(self.association_id),
                "walked_on": walked_on.isoformat(),
            },
            self.admin,
        )
        content = png(tail=str(number).encode())
        with beside(content):
            added = executed(
                "add_inspection_photograph",
                {
                    "round_id": started["round_id"],
                    "unit_id": str(unit_id),
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "byte_count": len(content),
                },
                system_actor(self.company.id),
            )
        photograph_id: str = added["photograph_id"]
        return photograph_id


def build_world(company: CompanyData) -> World:
    """Add a manager, an accountant and a read-only user to `company`, and
    leave the company set."""
    staff_ids = {"admin": company.admin_id}
    emails = {"admin": company.admin_email}
    for role in ROLES[1:]:
        staff_ids[role], emails[role] = add_staff(company.id, role)
    set_company(company.id)
    return World(
        company=company,
        actors={role: staff_actor(user_id) for role, user_id in staff_ids.items()},
        staff_ids=staff_ids,
        emails=emails,
        agent=agent_actor(company.agent_id),
    )
