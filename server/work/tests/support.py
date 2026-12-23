"""Test support for the work items: the two endpoints as a test asks them,
an item and a target as a test writes one, and books with bank accounts.

Not a test module.
"""

from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import execute
from actions.models import Proposal
from actions.tests.world import World
from agents.handling import bill_key
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import InvoiceCoding
from agents.tests.support import Inbox
from conftest import ApiClient, executed
from ledger.tests.banking import import_statement, open_account, reconcile
from ledger.tests.books import Books, new_books

BOARD = "/api/work/board"
QUEUE = "/api/work/queue"

# The fourteen kinds, in the order of the spec's table, written out here and
# not imported.
KINDS = [
    "proposal",
    "invoice_email",
    "bill_to_approve",
    "bill_to_pay",
    "bank_to_reconcile",
    "month_to_close",
    "packet_to_make",
    "violation_to_notice",
    "photograph_to_look_at",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "bill_to_check",
]

# The cash the opening entry gives each of the two cash accounts of
# `banked_books`.
OPENING = {"operating_cash": 100_000, "reserve_cash": 50_000}

MISSING = UUID("01960000-0000-7000-8000-00000000dead")


def board(client: ApiClient, **query: Any) -> dict[str, Any]:
    """The board, which must answer 200 with its four keys."""
    response = client.get(BOARD, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"scope", "items", "unplaced", "totals"}
    return body


def queue(client: ApiClient, **query: Any) -> dict[str, Any]:
    """The queue, which must answer 200 with the fourteen kinds in order."""
    response = client.get(QUEUE, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"scope", "association", "kinds"}
    assert [kind["kind"] for kind in body["kinds"]] == KINDS
    for kind in body["kinds"]:
        assert set(kind) == {"kind", "count", "items"}
    return body


def items_of(body: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    """The items the queue gives for one kind."""
    (found,) = [entry for entry in body["kinds"] if entry["kind"] == kind]
    items: list[dict[str, Any]] = found["items"]
    return items


def counts_of(body: dict[str, Any]) -> dict[str, int]:
    """The count of each kind that has any item."""
    return {entry["kind"]: entry["count"] for entry in body["kinds"] if entry["count"]}


def square(body: dict[str, Any], association_id: UUID) -> dict[str, Any]:
    """The board's one item for an association."""
    (found,) = [
        item for item in body["items"] if item["association_id"] == str(association_id)
    ]
    square_: dict[str, Any] = found
    return square_


def target(page: str, **fields: Any) -> dict[str, Any]:
    """A target as the queue writes one: null for what it has not."""
    return {
        "page": page,
        "association_id": None,
        "period": None,
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": None,
        "email_id": None,
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
        **{name: _text(value) for name, value in fields.items()},
    }


def item(
    association: tuple[UUID, str] | None, date: str | None, **fields: Any
) -> dict[str, Any]:
    """An item as the queue writes one: null for what it has not, and a
    count of 1. A line of bills has no date, and its own count and total
    and its first due day, the day the first of its bills is due; a
    proposal has its thing, and the proposal of a questionnaire's draft
    that questionnaire's return-by day as its `due`."""
    return {
        "association": None
        if association is None
        else {"id": str(association[0]), "name": association[1]},
        "date": date,
        "title": None,
        "agent": None,
        "reason": None,
        "period": None,
        "reconciliation": None,
        "count": 1,
        "thing": None,
        "total_cents": None,
        "due": None,
        **fields,
    }


def thing_target(page: str, **fields: Any) -> dict[str, Any]:
    """A thing's target as it is sent: null for what it has not."""
    return {
        "page": page,
        "association_id": None,
        "period": None,
        "bank_account_id": None,
        "packet_id": None,
        "questionnaire_id": None,
        "email_id": None,
        "vendor_id": None,
        "document_id": None,
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
        "reserve_plan_id": None,
        **{name: _text(value) for name, value in fields.items()},
    }


def thing(kind: str, **fields: Any) -> dict[str, Any]:
    """A thing as it is sent: a kind, null for every value it has not, and
    no target but the one given."""
    return {
        "kind": kind,
        "command_name": None,
        "name": None,
        "name_set": None,
        "home": None,
        "invoice_number": None,
        "amount_cents": None,
        "day": None,
        "period": None,
        "version": None,
        "rule_kind": None,
        "target": None,
        **fields,
    }


def _text(value: Any) -> Any:
    return str(value) if isinstance(value, UUID) else value


def proposed_on(proposal_id: UUID) -> str:
    """The day a proposal was proposed, in UTC, as the queue writes it."""
    created_at = Proposal.objects.values_list("created_at", flat=True).get(
        pk=proposal_id
    )
    return str(created_at.date())


def emails_in_every_state(inbox: Inbox) -> dict[str, UUID]:
    """An email in each of the five states, as the inbox's own tests make
    them: new, proposed, needing a person, approved and rejected. The
    stand-in model codes them, and two staff members decide two."""
    emails = {
        "new": inbox.take_in(number="GW-N"),
        "proposed": inbox.take_in(number="GW-P"),
        "needs_person": inbox.take_in(number="GW-H", bill_to="Property Manager"),
        "approved": inbox.take_in(number="GW-A"),
        "rejected": inbox.take_in(number="GW-R"),
    }
    code_emails(
        inbox.company_id,
        [emails[state] for state in emails if state != "new"],
        StandInInvoiceModel(),
    )
    proposals = dict(InvoiceCoding.objects.values_list("email_id", "proposal_id"))
    executed(
        "approve_proposal",
        {"proposal_id": str(proposals[emails["approved"]])},
        inbox.world.actors["accountant"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(proposals[emails["rejected"]])},
        inbox.world.actors["manager"],
    )
    return emails


def emails_a_person_finished(inbox: Inbox) -> dict[str, UUID]:
    """An email in each of the two states of what a person did with it
    (docs/specs/i2-a-next-step-in-the-inbox.md), neither of them coded:
    one whose bill the manager recorded by hand, as the page does, with
    the ledger's own command under the email's key and then
    `mark_email_recorded`; and one the manager set aside as no invoice.
    The bill is 430.00 of landscaping for the inbox's association and its
    vendor, dated 2025-03-10, under the number `GW-B`."""
    manager = inbox.world.actors["manager"]
    by_hand = inbox.take_in(number="GW-B")
    recorded = execute(
        "record_vendor_invoice",
        {
            "association_id": str(inbox.association_id),
            "vendor_id": str(inbox.vendor_id),
            "invoice_number": "GW-B",
            "invoice_date": "2025-03-10",
            "amount_cents": 43_000,
            "expense_account_id": str(inbox.account_id("expense_landscaping")),
            "description": "Mowing, recorded by hand",
        },
        bill_key(by_hand),
        manager,
    )
    assert recorded.outcome == "executed", recorded
    executed("mark_email_recorded", {"email_id": str(by_hand)}, manager)
    set_aside = inbox.take_in(number="GW-S")
    executed(
        "mark_email_set_aside",
        {"email_id": str(set_aside), "reason": "not_invoice", "note": None},
        manager,
    )
    return {"recorded_by_hand": by_hand, "set_aside": set_aside}


def banked_books(world: World, *roles: str) -> tuple[Books, dict[str, UUID]]:
    """A new association with a ledger for 2025, 100,000 cents of operating
    cash and 50,000 of reserve cash, and a bank account behind each of the
    cash accounts named, by role."""
    books = new_books(
        world.admin,
        operating=OPENING["operating_cash"],
        reserve=OPENING["reserve_cash"],
    )
    accounts = {
        role: open_account(world.admin, books, role, OPENING[role]) for role in roles
    }
    return books, accounts


def quiet_statement(
    actor: Actor, bank_account_id: UUID, role: str, period: str = "2025-01"
) -> UUID:
    """Take in a statement with no line for a month in which the account
    did not move: it opens and closes with the account's opening cash."""
    return import_statement(actor, bank_account_id, period, OPENING[role], [])


def reconciled_statement(
    actor: Actor, bank_account_id: UUID, role: str, period: str = "2025-01"
) -> UUID:
    """A statement with no line, taken in and reconciled."""
    statement_id = quiet_statement(actor, bank_account_id, role, period)
    reconcile(actor, statement_id)
    return statement_id


def late_entry(actor: Actor, books: Books, entry_date: str = "2025-01-20") -> None:
    """Post an entry that takes 500 cents out of operating cash on a day of
    a month whose statement is already reconciled, so that the
    reconciliation no longer holds the books' figures."""
    executed(
        "post_journal_entry",
        books.entry(
            ("expense_plumbing", "debit", 500),
            ("operating_cash", "credit", 500),
            entry_date=entry_date,
            memo="A late entry",
        ),
        actor,
    )
