"""A person records an email's bill by hand, or sets the email aside
(I2-1, I2-2, I2-4 to I2-7, I2-10, I2-12, I2-43, I2-44 and the commands'
half of I2-41 of docs/specs/i2-a-next-step-in-the-inbox.md).

The bill is the ledger's own command, `record_vendor_invoice`, as it is,
under the key made of the email's own id; `mark_email_recorded` then names
the bill that stands under that key. Every test here is rolled back.

The helpers of this file, `bill_payload`, `record_under_key`,
`record_by_hand`, `set_email_aside` and `emails_in_seven_states`, are what
the other tests of the inbox's next step build their emails with.
"""

import ast
import hashlib
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.apps import apps
from django.db import connection
from django.db.models import Exists, OuterRef
from django.test.utils import CaptureQueriesContext

import agents.commands
from accounts.bootstrap import create_company
from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import CommandResult, Proposal
from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import (
    ROLES,
    audit_entry_of,
    post_command,
    table_counts,
    table_rows,
)
from agents import handling
from agents.api import email_status, emails_with_status
from agents.handling import bill_key, bills_under_keys, waits_for_a_person
from agents.invoice import code_emails, uncoded_email_ids
from agents.model import StandInInvoiceModel
from agents.models import (
    SET_ASIDE_REASONS,
    DifferentInvoices,
    EmailHandling,
    InboundEmail,
    InvoiceCoding,
)
from agents.tests.support import DESCRIPTION, Inbox, manage
from conftest import PASSWORD, executed, run_command, staff_actor
from ledger import checks
from ledger.commands.record_vendor_invoice import RecordVendorInvoicePayload
from ledger.models import JournalEntry, JournalLine, VendorBill
from ledger.tests.books import run_sql
from tenancy.context import set_company
from vendors.standing import standing_facts, vendor_standing
from vendors.tests.support import ON, state_of, vendors_in_every_state
from work.tests.support import emails_a_person_finished, emails_in_every_state

RECORD = "record_vendor_invoice"
RECORDED = "mark_email_recorded"
SET_ASIDE = "mark_email_set_aside"
DIFFERENT = "mark_emails_different"
THE_THREE = (RECORDED, SET_ASIDE, DIFFERENT)
SERVER = Path(__file__).resolve().parents[2]

# Every status and code the ledger's command can answer a form with, which
# are the rows of the page's table of refusals, written out here and in
# web/src/pages/InvoiceInboxNextStep.test.tsx (I2-26).
FORM_REFUSALS = {
    "duplicate": 409,
    "no_period": 409,
    "period_closed": 409,
    "vendor_inactive": 409,
    "wrong_association": 409,
    "not_expense_account": 409,
    "key_reuse_mismatch": 409,
    "not_found": 404,
    "validation_error": 422,
    "forbidden": 403,
}


# --- What the tests of the inbox's next step build with --------------------------


def bill_payload(inbox: Inbox, number: str, **fields: Any) -> dict[str, Any]:
    """The seven fields of `record_vendor_invoice` as a form sends them:
    1,250.00 of landscaping for the inbox's association and its vendor,
    dated 2025-03-10, unless `fields` say otherwise."""
    payload: dict[str, Any] = {
        "association_id": str(inbox.association_id),
        "vendor_id": str(inbox.vendor_id),
        "invoice_number": number,
        "invoice_date": "2025-03-10",
        "amount_cents": 125_000,
        "expense_account_id": str(inbox.account_id("expense_landscaping")),
        "description": DESCRIPTION,
    }
    payload.update(fields)
    return payload


def record_under_key(
    email_id: UUID, payload: dict[str, Any], actor: Actor
) -> CommandOutcome:
    """The first of the page's two requests: the ledger's own command,
    under the email's key."""
    return execute(RECORD, payload, bill_key(email_id), actor)


def record_by_hand(
    inbox: Inbox, email_id: UUID, actor: Actor, number: str, **fields: Any
) -> tuple[UUID, UUID]:
    """Record an email's bill by hand as the page does, in its two
    requests, and return the bill's id and the handling's."""
    recorded = record_under_key(email_id, bill_payload(inbox, number, **fields), actor)
    assert recorded.outcome == "executed", recorded
    marked = executed(RECORDED, {"email_id": str(email_id)}, actor)
    assert recorded.result is not None
    assert marked["bill_id"] == recorded.result["bill_id"]
    return UUID(marked["bill_id"]), UUID(marked["handling_id"])


def set_email_aside(
    email_id: UUID, actor: Actor, reason: str = "not_invoice", note: str | None = None
) -> UUID:
    """Set an email aside, and return the handling's id."""
    result = executed(
        SET_ASIDE, {"email_id": str(email_id), "reason": reason, "note": note}, actor
    )
    return UUID(result["handling_id"])


def emails_in_seven_states(inbox: Inbox) -> dict[str, UUID]:
    """An email in each of the seven states, by its status: the five the
    stand-in and two deciders make, one whose bill a manager recorded by
    hand and one a manager set aside."""
    return {**emails_in_every_state(inbox), **emails_a_person_finished(inbox)}


def handling_rows() -> list[tuple[Any, ...]]:
    """Every row of `email_handling` the company that is set can see."""
    return run_sql(
        "SELECT email_id, kind, bill_id, reason, note, staff_user_id "
        "FROM email_handling ORDER BY id"
    )


def refused(outcome: CommandOutcome) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code


def _ledger_tables() -> list[str]:
    """The tables of the ledger's own app."""
    return sorted(
        model._meta.db_table for model in apps.get_app_config("ledger").get_models()
    )


def _ledger_rows() -> dict[str, list[tuple[Any, ...]]]:
    rows = table_rows()
    return {table: rows[table] for table in _ledger_tables()}


def _detail(client: Any, email_id: UUID) -> Any:
    response = client.get(f"/api/invoice-emails/{email_id}")
    assert response.status_code == 200, response.content
    return response.json()


def _status(email_id: UUID) -> str:
    """An email's status by the one function, asked with its rows."""
    handled = (
        EmailHandling.objects.filter(email_id=email_id)
        .values_list("kind", flat=True)
        .first()
    )
    coding = (
        InvoiceCoding.objects.filter(email_id=email_id)
        .values_list("outcome", "proposal_id")
        .first()
    )
    outcome, proposal_id = coding or (None, None)
    proposal = (
        None
        if proposal_id is None
        else Proposal.objects.values_list("status", flat=True).get(pk=proposal_id)
    )
    return email_status(handled, outcome, proposal)


# --- I2-1 -----------------------------------------------------------------------


@pytest.mark.django_db
def test_a_bill_recorded_by_hand_is_the_ledgers_own(inbox: Inbox) -> None:
    """protects=I2-1 and ledger rules 1, 2, 3 and 7: a bill a person records
    from an email is the bill the ledger's own command records, by that
    person, with the entry that command posts and nothing beside it;
    fails_when=the bill or its entry differs from the one the same person
    records through `record_vendor_invoice` alone in anything but its id,
    its number, its time and its request; the entry's request is not its
    own call's audit entry's, or that entry names another command or
    another actor; one of the four checks of `ledger/checks.py` finds a
    problem; or the tables rise by anything but two bills, two entries,
    four lines, one handling, three stored results and three audit
    entries;
    no_claim=one association with a ledger and one vendor; the two bills
    are of one day and one amount.
    """
    manager = inbox.world.actors["manager"]
    manager_id = inbox.world.staff_ids["manager"]
    email_id = inbox.take_in(number="GW-H1", bill_to="Property Manager")
    before = table_counts()

    # As the page does: the ledger's command under the email's key, then
    # the command that names the bill.
    by_hand = record_under_key(email_id, bill_payload(inbox, "GW-H1"), manager)
    assert by_hand.outcome == "executed" and by_hand.result is not None
    marked = run_command(RECORDED, {"email_id": str(email_id)}, manager)
    assert marked.outcome == "executed" and marked.result is not None
    # The same payload, but for its number, through the ledger's command
    # alone, under a key of the test's own.
    alone = run_command(RECORD, bill_payload(inbox, "GW-H2"), manager)
    assert alone.outcome == "executed" and alone.result is not None

    def bill(outcome: CommandOutcome) -> dict[str, Any]:
        assert outcome.result is not None
        row: dict[str, Any] = dict(
            VendorBill.objects.values().get(pk=outcome.result["bill_id"])
        )
        for name in ("id", "created_at", "invoice_number", "entry_id"):
            del row[name]
        return row

    def entry(outcome: CommandOutcome) -> tuple[dict[str, Any], list[Any]]:
        assert outcome.result is not None
        row: dict[str, Any] = dict(
            JournalEntry.objects.values().get(pk=outcome.result["entry_id"])
        )
        lines = list(
            JournalLine.objects.filter(entry_id=row["id"])
            .order_by("line_number")
            .values_list(
                "account_id", "fund_id", "vendor_id", "amount_cents", "line_number"
            )
        )
        # Each entry's request is its own call's audit entry's, which names
        # the ledger's command and the manager.
        audited = audit_entry_of(outcome)
        assert row["request_id"] == audited.request_id
        assert (audited.command_name, audited.actor_type, audited.actor_id) == (
            RECORD,
            "staff",
            manager_id,
        )
        for name in ("id", "posted_at", "request_id", "memo"):
            del row[name]
        return row, lines

    assert bill(by_hand) == bill(alone)
    hand_entry, hand_lines = entry(by_hand)
    alone_entry, alone_lines = entry(alone)
    assert hand_entry == alone_entry
    assert hand_lines == alone_lines
    assert (hand_entry["kind"], str(hand_entry["entry_date"])) == (
        "vendor_invoice",
        "2025-03-10",
    )
    assert (
        hand_entry["actor_type"],
        hand_entry["actor_id"],
        hand_entry["command_name"],
    ) == ("staff", manager_id, RECORD)
    # A debit of the expense account and a credit of its fund's payable,
    # for the vendor.
    assert [(line[3], line[4]) for line in hand_lines] == [(125_000, 1), (-125_000, 2)]
    assert hand_lines[1][2] == inbox.vendor_id
    assert [
        JournalEntry.objects.get(pk=outcome.result["entry_id"]).memo
        for outcome in (by_hand, alone)
        if outcome.result is not None
    ] == ["Invoice GW-H1", "Invoice GW-H2"]

    as_of = hand_entry["entry_date"]
    for check in (
        checks.owner_ledger_problems,
        checks.vendor_ledger_problems,
        checks.interfund_problems,
        checks.document_link_problems,
    ):
        assert check(inbox.association_id, as_of) == [], check.__name__

    after = table_counts()
    assert {table: after[table] - before[table] for table in after} == {
        **dict.fromkeys(before, 0),
        "vendor_bill": 2,
        "journal_entry": 2,
        "journal_line": 4,
        "email_handling": 1,
        "command_result": 3,
        "audit_entry": 3,
    }
    assert handling_rows()[-1] == (
        email_id,
        "recorded_by_hand",
        UUID(by_hand.result["bill_id"]),
        None,
        None,
        manager_id,
    )


# --- I2-2 -----------------------------------------------------------------------


@pytest.mark.django_db
def test_one_email_cannot_lead_to_two_bills(inbox: Inbox) -> None:
    """protects=I2-2 and design rule 1: one email leads to at most one bill
    by hand, since its key holds one result, and the email names the bill
    under its key and no other;
    fails_when=the same call again records a second bill or writes a row;
    another payload or another person under the key is carried out; a
    refused call keeps the key; `mark_email_recorded` names another bill of
    the vendor, takes a bill from its payload, or takes an agent's proposal
    or the system actor's call under the key for a bill; it is carried out
    twice; or `bill_key` is made of anything but the email's id;
    no_claim=calls one after another, in process; two at once are held by
    agents/tests/test_inbox_real_commit.py.
    """
    world = inbox.world
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    email_id = inbox.take_in(number="GW-K1")
    payload = bill_payload(inbox, "GW-K1")

    first = record_under_key(email_id, payload, manager)
    assert first.outcome == "executed" and first.result is not None
    bill_id = UUID(first.result["bill_id"])
    stored = table_counts()

    # The same call again is a replay: the same bill, and no row.
    again = record_under_key(email_id, payload, manager)
    assert (again.outcome, again.replayed, again.result) == (
        "executed",
        True,
        first.result,
    )
    assert table_counts() == stored
    # Another amount, and the same call by another person: refused, with
    # an audit entry and nothing else.
    for other_payload, actor in (
        ({**payload, "amount_cents": 125_001}, manager),
        (payload, accountant),
    ):
        outcome = record_under_key(email_id, other_payload, actor)
        assert refused(outcome) == ("rejected_invalid", "key_reuse_mismatch")
        stored["audit_entry"] += 1
        assert table_counts() == stored
    assert bills_under_keys([email_id]) == {email_id: bill_id}

    # A later bill of the same vendor, under another key: the email still
    # names the bill under its own.
    later = run_command(RECORD, bill_payload(inbox, "GW-K2"), manager)
    assert later.outcome == "executed" and later.result is not None
    assert later.result["bill_id"] != str(bill_id)
    # A bill's id in the payload is refused: the command takes none.
    with_a_bill = run_command(
        RECORDED,
        {"email_id": str(email_id), "bill_id": later.result["bill_id"]},
        manager,
    )
    assert refused(with_a_bill) == ("rejected_invalid", "validation_error")
    marked = run_command(RECORDED, {"email_id": str(email_id)}, manager)
    assert marked.outcome == "executed" and marked.result is not None
    assert marked.result["bill_id"] == str(bill_id)
    assert EmailHandling.objects.get(email_id=email_id).bill_id == bill_id
    # Sent again, by anyone.
    for actor in (manager, accountant):
        twice = run_command(RECORDED, {"email_id": str(email_id)}, actor)
        assert refused(twice) == ("rejected_invalid", "already_finished")
    assert EmailHandling.objects.filter(email_id=email_id).count() == 1

    # A first call that was refused leaves the key free: a day in a closed
    # month of the fixture's second association, and then the same bill in
    # an open one.
    closed_association = world.company.association_ids[1]
    correctable = inbox.take_in(number="GW-K3")
    in_closed_month = bill_payload(
        inbox,
        "GW-K3",
        association_id=str(closed_association),
        expense_account_id=str(
            inbox.account_id("expense_landscaping", closed_association)
        ),
        invoice_date="2025-01-15",
    )
    refusal = record_under_key(correctable, in_closed_month, manager)
    assert refused(refusal) == ("rejected_invalid", "period_closed")
    assert not CommandResult.objects.filter(
        idempotency_key=bill_key(correctable)
    ).exists()
    corrected = record_under_key(
        correctable, {**in_closed_month, "invoice_date": "2025-03-15"}, manager
    )
    assert corrected.outcome == "executed"

    # No call under the key; an agent's proposal under it; and a call the
    # system actor carried out under it: none is a bill recorded by hand.
    nothing = inbox.take_in(number="GW-K4")
    proposed = inbox.take_in(number="GW-K5")
    by_system = inbox.take_in(number="GW-K6")
    of_agent = record_under_key(proposed, bill_payload(inbox, "GW-K5"), world.agent)
    assert of_agent.outcome == "proposed"
    of_system = record_under_key(
        by_system, bill_payload(inbox, "GW-K6"), Actor.system(inbox.company_id)
    )
    assert of_system.outcome == "executed"
    for unrecorded in (nothing, proposed, by_system):
        outcome = run_command(RECORDED, {"email_id": str(unrecorded)}, manager)
        assert refused(outcome) == ("rejected_invalid", "no_bill"), unrecorded
        assert not EmailHandling.objects.filter(email_id=unrecorded).exists()

    # The key is made of the email's id, and the reading sends that text.
    assert bill_key(email_id) == f"invoice-inbox:bill:{email_id}"
    assert bill_key(email_id) != bill_key(nothing)
    assert (
        _detail(world.client("read_only"), email_id)["bill_key"]
        == f"invoice-inbox:bill:{email_id}"
    )


# --- I2-4 -----------------------------------------------------------------------


@pytest.mark.django_db
def test_every_refusal_of_the_ledgers_command_is_one_the_form_words(
    inbox: Inbox,
) -> None:
    """protects=I2-4: whatever the ledger's command refuses under an
    email's key, the form has words for it, nothing is recorded, and the
    person can correct the form and send again;
    fails_when=a refusal comes with another status or code than the
    page's table holds, leaves a bill, an entry or the key behind, or
    changes what the email reads; `mark_email_recorded` is carried out for
    the email after a refusal, so that the email reads as recorded with no
    bill of its own; the corrected call under the same key is not carried
    out; a second payload under a key that holds a bill is
    carried out or changes that bill; or a code comes that the table does
    not hold, or the table holds one that never came;
    no_claim=over HTTP, as four signed-in people; the words themselves are
    held by web/src/pages/InvoiceInboxNextStep.test.tsx.
    """
    world = inbox.world
    manager = world.client("manager")
    read_only = world.client("read_only")
    closed_association = world.company.association_ids[1]
    closed_account = str(inbox.account_id("expense_landscaping", closed_association))
    inactive = executed(
        "create_vendor", {"name": "Dormant Paving", "trade": "landscaping"}, world.admin
    )["vendor_id"]
    executed("update_vendor", {"vendor_id": inactive, "is_active": False}, world.admin)
    # A number the vendor has already.
    taken = run_command(RECORD, bill_payload(inbox, "GW-TAKEN"), world.admin)
    assert taken.outcome == "executed"

    # Each refusal: what the form holds, who sends it, the status and the
    # code. The corrected call is the plain payload, by the manager.
    refusals: list[tuple[str, dict[str, Any], Any, int, str]] = [
        (
            "a number that vendor has",
            {"invoice_number": "GW-TAKEN"},
            manager,
            409,
            "duplicate",
        ),
        (
            "a day in no month",
            {"invoice_date": "2024-12-31"},
            manager,
            409,
            "no_period",
        ),
        (
            "a day in a closed month",
            {
                "association_id": str(closed_association),
                "expense_account_id": closed_account,
                "invoice_date": "2025-01-15",
            },
            manager,
            409,
            "period_closed",
        ),
        (
            "an inactive vendor",
            {"vendor_id": inactive},
            manager,
            409,
            "vendor_inactive",
        ),
        (
            "an account of another association",
            {"expense_account_id": closed_account},
            manager,
            409,
            "wrong_association",
        ),
        (
            "a cash account",
            {"expense_account_id": str(inbox.account_id("operating_cash"))},
            manager,
            409,
            "not_expense_account",
        ),
        (
            "a vendor's id of nothing",
            {"vendor_id": str(uuid4())},
            manager,
            404,
            "not_found",
        ),
        ("an amount of 0", {"amount_cents": 0}, manager, 422, "validation_error"),
        (
            "a number of 101 characters",
            {"invoice_number": "N" * 101},
            manager,
            422,
            "validation_error",
        ),
        ("an empty description", {"description": ""}, manager, 422, "validation_error"),
        (
            "a day written another way",
            {"invoice_date": "03/10/2025"},
            manager,
            422,
            "validation_error",
        ),
        ("a read-only person", {}, read_only, 403, "forbidden"),
    ]
    came: dict[str, int] = {}
    for number, (label, change, client, status, code) in enumerate(refusals):
        email_id = inbox.take_in(number=f"GW-R{number}")
        key = bill_key(email_id)
        plain = bill_payload(inbox, f"GW-R{number}")
        shown = _detail(manager, email_id)
        books = _ledger_rows()

        response = post_command(client, RECORD, {**plain, **change}, key)
        assert (response.status_code, response.json()["error_code"]) == (
            status,
            code,
        ), label
        came[code] = status
        # No bill, no entry, the key free and the email as it was.
        assert _ledger_rows() == books, label
        assert not CommandResult.objects.filter(idempotency_key=key).exists(), label
        assert bills_under_keys([email_id]) == {}, label
        assert _detail(manager, email_id) == shown, label
        # A refusal is no bill: the command that names an email's bill
        # refuses, and the email is not marked as recorded.
        marked = run_command(
            RECORDED, {"email_id": str(email_id)}, world.actors["manager"]
        )
        assert refused(marked) == ("rejected_invalid", "no_bill"), label
        assert not EmailHandling.objects.filter(email_id=email_id).exists(), label

        # The corrected call under the same key is carried out.
        corrected = post_command(manager, RECORD, plain, key)
        assert corrected.status_code == 200, (label, corrected.content)
        assert bills_under_keys([email_id]) == {
            email_id: UUID(corrected.json()["result"]["bill_id"])
        }, label

    # A second payload under a key that holds a bill, also from a
    # read-only person: the key is looked at before the role.
    email_id = inbox.take_in(number="GW-HELD")
    held = bill_payload(inbox, "GW-HELD")
    first = post_command(manager, RECORD, held, bill_key(email_id))
    assert first.status_code == 200
    bill = VendorBill.objects.values().get(pk=first.json()["result"]["bill_id"])
    books = _ledger_rows()
    for client in (manager, read_only):
        second = post_command(
            client, RECORD, {**held, "amount_cents": 99}, bill_key(email_id)
        )
        assert (second.status_code, second.json()["error_code"]) == (
            409,
            "key_reuse_mismatch",
        )
        came["key_reuse_mismatch"] = second.status_code
    assert _ledger_rows() == books
    assert VendorBill.objects.values().get(pk=bill["id"]) == bill

    # The codes that came are exactly the codes of the page's table.
    assert came == FORM_REFUSALS


# --- I2-5 -----------------------------------------------------------------------


@pytest.mark.django_db
def test_mark_email_recorded_names_the_bill_whatever_the_emails_status(
    inbox: Inbox, two_companies: Any
) -> None:
    """protects=I2-5: a bill a person recorded can always be named by its
    email: the command asks nothing of the email's status, writes the one
    row, and gives the audit entry the bill's association;
    fails_when=the row holds another email, kind, bill or person, a reason
    or a note; the result or the entry's association is another's; the
    command refuses an email that is new, needs a person, is to decide,
    rejected or approved while a bill stands under its key and no person
    finished it, or such an email does not then read `recorded_by_hand`
    with that bill; the command's payload holds a field beside the email's
    id, or a call that carries a bill's id is carried out and not refused
    as not valid; or an email of another company or of nothing ends
    anything but `not_found`;
    no_claim=five emails, coded by the stand-in and decided by two staff
    members; each bill is recorded under the email's key with a number of
    its own.
    """
    world = inbox.world
    accountant = world.actors["accountant"]
    emails = emails_in_every_state(inbox)
    client = world.client("read_only")
    # The command takes the email's id and nothing else: no page names a
    # bill.
    assert list(get_command(RECORDED).Payload.model_fields) == ["email_id"]

    for state, email_id in emails.items():
        assert _status(email_id) == state
        recorded = record_under_key(
            email_id, bill_payload(inbox, f"HAND-{state}"), accountant
        )
        assert recorded.outcome == "executed" and recorded.result is not None
        bill_id = recorded.result["bill_id"]
        # The status is as it was: a bill under the key finishes nothing.
        assert _status(email_id) == state
        rows = handling_rows()
        # A call that carries a bill's id is refused as not valid, and
        # writes no row, whatever the email's status.
        with_a_bill = run_command(
            RECORDED, {"email_id": str(email_id), "bill_id": bill_id}, accountant
        )
        assert refused(with_a_bill) == ("rejected_invalid", "validation_error"), state
        assert handling_rows() == rows

        marked = run_command(RECORDED, {"email_id": str(email_id)}, accountant)

        assert marked.outcome == "executed", (state, marked)
        assert marked.result is not None
        (row,) = [row for row in handling_rows() if row not in rows]
        assert row == (
            email_id,
            "recorded_by_hand",
            UUID(bill_id),
            None,
            None,
            world.staff_ids["accountant"],
        ), state
        assert marked.result == {
            "handling_id": str(EmailHandling.objects.get(email_id=email_id).id),
            "bill_id": bill_id,
        }
        assert audit_entry_of(marked).association_id == inbox.association_id
        shown = _detail(client, email_id)
        assert shown["status"] == "recorded_by_hand", state
        assert shown["handling"]["bill"]["id"] == bill_id, state
        assert shown["unlinked_bill"] is None, state

    # An email of another company, and of nothing.
    rows = handling_rows()
    for email_id in (two_companies.b.email_id, uuid4()):
        outcome = run_command(RECORDED, {"email_id": str(email_id)}, accountant)
        assert refused(outcome) == ("rejected_invalid", "not_found")
        assert audit_entry_of(outcome).association_id is None
    assert handling_rows() == rows


# --- I2-6 -----------------------------------------------------------------------


@pytest.mark.django_db
def test_mark_email_set_aside(inbox: Inbox) -> None:
    """protects=I2-6 and ledger rule 4: an email that waits is finished
    with a reason and nothing recorded in the books, and only an email
    that waits;
    fails_when=a row holds another reason, a bill, another person, or a
    note with a reason that is not `other`; a note that does not go with
    its reason, one of 201 characters or a reason outside the four is
    taken; an email that is to decide, approved or rejected is set aside,
    or a finished one, or one with a bill under its key; a new email or one
    that needs a person is refused; `waits_for_a_person` and
    `email_status` disagree for an email in one of the seven states; a
    command module or `handling.py` imports `agents/api.py`; or a row of a
    ledger table is new or changed after a setting aside;
    no_claim=emails coded by the stand-in; the note of `other` is twelve
    characters, and one of exactly 200.
    """
    world = inbox.world
    manager = world.actors["manager"]
    manager_id = world.staff_ids["manager"]
    books = _ledger_rows()

    # Each of the four reasons, for a new email; the note for `other`
    # alone.
    assert SET_ASIDE_REASONS == ["not_invoice", "duplicate", "wrong_company", "other"]
    for reason in SET_ASIDE_REASONS:
        email_id = inbox.take_in()
        note = "A newsletter" if reason == "other" else None
        rows = handling_rows()
        handling_id = set_email_aside(email_id, manager, reason, note)
        (row,) = [row for row in handling_rows() if row not in rows]
        assert row == (email_id, "set_aside", None, reason, note, manager_id)
        assert EmailHandling.objects.get(pk=handling_id).email_id == email_id
        assert _ledger_rows() == books, reason
    # A note of exactly 200 characters is taken, with its ends trimmed.
    email_id = inbox.take_in()
    set_email_aside(email_id, manager, "other", f"  {'n' * 200}  ")
    assert EmailHandling.objects.get(email_id=email_id).note == "n" * 200
    # One that needs a person is set aside as well.
    emails = emails_in_seven_states(inbox)
    books = _ledger_rows()

    # What is not valid.
    waiting = inbox.take_in()
    rows = handling_rows()
    not_valid: list[dict[str, Any]] = [
        {"reason": "duplicate", "note": "Seen before"},
        {"reason": "other", "note": None},
        {"reason": "other"},
        {"reason": "other", "note": "   "},
        {"reason": "other", "note": "n" * 201},
        {"reason": "spam", "note": None},
        {"note": None},
    ]
    for fields in not_valid:
        outcome = run_command(SET_ASIDE, {"email_id": str(waiting), **fields}, manager)
        assert refused(outcome) == ("rejected_invalid", "validation_error"), fields
    assert handling_rows() == rows

    # For an email in each of the seven states, the function a command
    # asks says "waits" exactly where the one rule says new or needs a
    # person; and the command follows it.
    assert set(emails) == {
        "new",
        "proposed",
        "needs_person",
        "approved",
        "rejected",
        "recorded_by_hand",
        "set_aside",
    }
    expected = {
        "new": "executed",
        "needs_person": "executed",
        "proposed": "not_waiting",
        "approved": "not_waiting",
        "rejected": "not_waiting",
        "recorded_by_hand": "already_finished",
        "set_aside": "already_finished",
    }
    for state, email_id in emails.items():
        assert _status(email_id) == state
        assert waits_for_a_person(email_id) is (state in ("new", "needs_person")), state
    for state, email_id in emails.items():
        outcome = run_command(
            SET_ASIDE,
            {"email_id": str(email_id), "reason": "duplicate", "note": None},
            manager,
        )
        ended = outcome.error_code or outcome.outcome
        assert ended == expected[state], (state, outcome)
        if ended == "executed":
            assert _status(email_id) == "set_aside"
            assert EmailHandling.objects.get(email_id=email_id).bill_id is None
        assert _ledger_rows() == books, state

    # An email with a bill under its key is named by the email, and not
    # set aside.
    with_a_bill = inbox.take_in(number="GW-SB")
    assert (
        record_under_key(with_a_bill, bill_payload(inbox, "GW-SB"), manager).outcome
        == "executed"
    )
    outcome = run_command(
        SET_ASIDE,
        {"email_id": str(with_a_bill), "reason": "not_invoice", "note": None},
        manager,
    )
    assert refused(outcome) == ("rejected_invalid", "bill_recorded")
    assert not EmailHandling.objects.filter(email_id=with_a_bill).exists()


def _imports(path: Path) -> set[str]:
    """Every module a file imports, with the names it imports from each."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def _command_files() -> list[Path]:
    files = sorted(Path(agents.commands.__file__).parent.glob("*.py"))
    assert len(files) == 11, files
    return files


def test_no_command_module_depends_on_an_api_module_or_a_vendors_record() -> None:
    """protects=I2-6, I2-41 and vendor record rule 6: the commands of the
    agents' app, and the two modules the inbox's commands ask, depend on no
    API module and read no record of a vendor, so a standing can refuse
    nothing here;
    fails_when=a file under `server/agents/commands/`, `handling.py` or
    `duplicates.py` imports `agents.api` or anything of `vendors`, or
    `handling.py` imports the runner's module;
    no_claim=the import statements of the files, read as text; what the
    commands do for a vendor that is not in good standing is held by the
    test below.
    """
    files = [
        *_command_files(),
        SERVER / "agents" / "handling.py",
        SERVER / "agents" / "duplicates.py",
    ]
    for path in files:
        imported = _imports(path)
        assert not {
            name
            for name in imported
            if name in ("agents.api", "vendors")
            or name.startswith(("agents.api.", "vendors."))
        }, path.name
    # The module the runner imports does not import the runner back.
    of_handling = _imports(SERVER / "agents" / "handling.py")
    assert not {name for name in of_handling if name.startswith("agents.invoice")}


# --- I2-7 -----------------------------------------------------------------------


def _ready(inbox: Inbox, command: str) -> dict[str, Any]:
    """A payload of one of the three commands that can be carried out
    right now, on emails of its own."""
    number = inbox.number()
    email_id = inbox.take_in(number=number)
    if command == SET_ASIDE:
        return {"email_id": str(email_id), "reason": "not_invoice", "note": None}
    if command == DIFFERENT:
        other = inbox.take_in(number=number, source_key=f"test:{number}:again")
        return {"email_id": str(email_id), "other_email_id": str(other)}
    recorded = record_under_key(
        email_id, bill_payload(inbox, number), inbox.world.actors["manager"]
    )
    assert recorded.outcome == "executed"
    return {"email_id": str(email_id)}


def _inbox_rows() -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    return (
        handling_rows(),
        run_sql(
            "SELECT first_email_id, second_email_id, staff_user_id "
            "FROM different_invoices ORDER BY id"
        ),
    )


@pytest.mark.django_db
@pytest.mark.parametrize("command", THE_THREE)
def test_only_a_person_carries_a_command_of_the_inbox_out(
    inbox: Inbox, command: str
) -> None:
    """protects=I2-7 and design rule 2: only a person finishes an email or
    calls two emails different, whatever level is set;
    fails_when=one of the three roles is refused or a read-only person is
    not; the system actor's call is carried out or writes a row;
    `agent_may_execute` is true or the name is a control command; an
    agent's call is carried out at any level, is not proposed with no
    level set or not blocked at Off, or writes a row of either table;
    `auto` can be set for the command; or the row a manager's approval of
    such a proposal writes names another person than the manager;
    no_claim=one agent; the stored row of `auto` is written by raw SQL,
    around `set_autonomy_level`.
    """
    world = inbox.world
    registered = get_command(command)
    assert registered.agent_may_execute is False
    assert registered.moves_money is False
    assert command not in CONTROL_COMMANDS
    assert registered.permission_roles == frozenset({"admin", "manager", "accountant"})

    for role in ROLES:
        rows = _inbox_rows()
        outcome = run_command(command, _ready(inbox, command), world.actors[role])
        if role == "read_only":
            assert refused(outcome) == ("denied_permission", "forbidden")
            assert _inbox_rows() == rows
        else:
            assert outcome.outcome == "executed", (role, outcome)
            before, after = sum(map(len, rows)), sum(map(len, _inbox_rows()))
            assert after == before + 1, role
            written = [
                row
                for table, old in zip(_inbox_rows(), rows, strict=True)
                for row in table
                if row not in old
            ]
            # The person of the row is the caller.
            assert written[0][-1] == world.staff_ids[role], role

    # The system actor passes the permission step and is refused by the
    # handler: the row's person is always a person.
    rows = _inbox_rows()
    by_system = run_command(
        command, _ready(inbox, command), Actor.system(inbox.company_id)
    )
    assert refused(by_system) == ("denied_permission", "forbidden")
    assert _inbox_rows() == rows

    # An agent: proposed with no level set, and nothing written.
    payload = _ready(inbox, command)
    assert not Proposal.objects.filter(command_name=command).exists()
    proposed = run_command(command, payload, world.agent)
    assert proposed.outcome == "proposed" and proposed.result is not None
    assert _inbox_rows() == rows
    # `auto` cannot be set for the command.
    not_allowed = run_command(
        "set_autonomy_level", {"command_name": command, "level": "auto"}, world.admin
    )
    assert (not_allowed.outcome, not_allowed.error_code, not_allowed.detail) == (
        "rejected_invalid",
        "validation_error",
        "payload: level_not_allowed",
    )
    # With a row of `auto` written around that command, the agent's call
    # still ends `proposed`.
    run_sql(
        "INSERT INTO autonomy_setting (company_id, association_id, command_name, "
        "level) VALUES (%s, NULL, %s, 'auto')",
        [inbox.company_id, command],
    )
    assert autonomy_level(None, command) == "auto"
    at_auto = run_command(command, payload, world.agent)
    assert at_auto.outcome == "proposed"
    assert _inbox_rows() == rows
    # At Off it is blocked.
    run_sql(
        "UPDATE autonomy_setting SET level = 'off' WHERE command_name = %s", [command]
    )
    assert autonomy_level(None, command) == "off"
    at_off = run_command(command, payload, world.agent)
    assert refused(at_off) == ("blocked_off", "blocked_off")
    assert _inbox_rows() == rows

    # A manager approves the first proposal: the manager is the person of
    # the row it writes.
    approved = run_command(
        "approve_proposal",
        {"proposal_id": proposed.result["proposal_id"]},
        world.actors["manager"],
    )
    assert approved.outcome == "executed", approved
    written = [
        row
        for table, old in zip(_inbox_rows(), rows, strict=True)
        for row in table
        if row not in old
    ]
    assert len(written) == 1
    assert written[0][-1] == world.staff_ids["manager"]


# --- I2-10 ----------------------------------------------------------------------


@pytest.mark.django_db
def test_nothing_stored_is_changed(inbox: Inbox) -> None:
    """protects=I2-10 and ledger rule 4: what a person does with an email
    is new rows, and no row that stood is changed or gone;
    fails_when=after a bill by hand, a setting aside and two emails called
    different, a row that stood in a fenced table is not there value for
    value; a table holds a new row that is no stored result, no audit
    entry, no bill, entry or line of the one bill, no handling and no
    pair; or a row of `inbound_email`, `invoice_coding` or `proposal` is
    new or changed;
    no_claim=company A's fenced tables, as its own connection sees them;
    emails in every state stand there before the three paths are taken.
    """
    manager = inbox.world.actors["manager"]
    emails_in_seven_states(inbox)
    by_hand = inbox.take_in(number="GW-N1")
    aside = inbox.take_in(number="GW-N2", bill_to="Property Manager")
    first = inbox.take_in(number="GW-N3")
    second = inbox.take_in(number="GW-N3", source_key="test:GW-N3:again")
    code_emails(inbox.company_id, [aside], StandInInvoiceModel())
    before = table_rows()

    record_by_hand(inbox, by_hand, manager, "GW-N1")
    set_email_aside(aside, manager, "duplicate")
    executed(
        DIFFERENT, {"email_id": str(second), "other_email_id": str(first)}, manager
    )

    after = table_rows()
    new_rows = {
        table: len([row for row in after[table] if row not in before[table]])
        for table in after
    }
    for table, rows in before.items():
        assert all(row in after[table] for row in rows), table
        assert len(after[table]) == len(rows) + new_rows[table], table
    assert {table: count for table, count in new_rows.items() if count} == {
        "vendor_bill": 1,
        "journal_entry": 1,
        "journal_line": 2,
        "email_handling": 2,
        "different_invoices": 1,
        # Four commands: the ledger's, and the inbox's three.
        "command_result": 4,
        "audit_entry": 4,
    }
    for table in ("inbound_email", "invoice_coding", "proposal"):
        assert after[table] == before[table], table
    # The pair is stored with its smaller id first, whichever was named
    # first.
    assert DifferentInvoices.objects.values_list(
        "first_email_id", "second_email_id"
    ).get(second_email_id=max(first, second)) == (
        min(first, second),
        max(first, second),
    )


# --- I2-12 ----------------------------------------------------------------------


@pytest.mark.django_db
def test_the_runner_takes_up_the_emails_the_one_rule_calls_new(inbox: Inbox) -> None:
    """protects=I2-12: the runner spends no model call on an email a
    person finished, and proposes no bill for an email whose bill a person
    recorded by hand, while it still takes up every email nobody has
    touched;
    fails_when=`uncoded_email_ids` gives an email a person set aside or
    recorded by hand before it was coded, or a new one with a bill under
    its key; it gives anything but the emails `emails_with_status("new")`
    selects, less those with a bill under their key; `code_invoice_emails`
    codes another email than the one left, or finds one to code the next
    time; or in a company where nobody finished an email it gives anything
    but every email with no coding, oldest first, cut at the limit;
    no_claim=the stand-in codes; the second company is made here by the
    bootstrap function, with five emails and nothing else.
    """
    world = inbox.world
    manager = world.actors["manager"]
    company_id = inbox.company_id
    # The fixture's own: one email that is coded, and one a person set
    # aside, which has no coding.
    assert uncoded_email_ids(company_id) == []

    new = inbox.take_in(number="GW-U1")
    aside = inbox.take_in(number="GW-U2")
    set_email_aside(aside, manager)
    by_hand = inbox.take_in(number="GW-U3")
    record_by_hand(inbox, by_hand, manager, "GW-U3")
    unnamed = inbox.take_in(number="GW-U4")
    assert (
        record_under_key(unnamed, bill_payload(inbox, "GW-U4"), manager).outcome
        == "executed"
    )
    later = inbox.take_in(number="GW-U5")

    assert uncoded_email_ids(company_id) == [new, later]
    # What the one rule calls new, less the email with a bill under its
    # key, oldest first.
    called_new = list(
        InboundEmail.objects.filter(emails_with_status("new"))
        .order_by("created_at", "id")
        .values_list("id", flat=True)
    )
    assert called_new == [new, unnamed, later]
    assert uncoded_email_ids(company_id) == [
        email_id for email_id in called_new if email_id != unnamed
    ]
    # The limit counts what is left.
    assert uncoded_email_ids(company_id, 1) == [new]
    assert uncoded_email_ids(company_id, 2) == [new, later]

    command = (
        "code_invoice_emails",
        "--company",
        str(company_id),
        "--model",
        "stand-in",
    )
    ran = manage(*command)
    assert ran.exit_code == 0, ran.output
    assert [line.split(":")[0] for line in ran.output.splitlines()[:-1]] == [
        str(new),
        str(later),
    ]
    assert ran.output.splitlines()[-1].startswith("2 emails: 2 proposed")
    set_company(company_id)
    assert set(InvoiceCoding.objects.values_list("email_id", flat=True)) >= {new, later}
    assert not InvoiceCoding.objects.filter(
        email_id__in=[aside, by_hand, unnamed]
    ).exists()
    ran = manage(*command)
    assert (ran.exit_code, ran.output.strip()) == (0, "no email to code")
    set_company(company_id)
    assert not InvoiceCoding.objects.filter(
        email_id__in=[aside, by_hand, unnamed]
    ).exists()

    # A company where nobody has finished an email and no bill was
    # recorded by hand: what the function gave before.
    other_company, admin_id = create_company(
        "Cedar Management", "admin@cedar.example.com", PASSWORD
    )
    set_company(other_company)
    admin = staff_actor(admin_id)
    taken = [
        UUID(
            executed(
                "receive_invoice_email",
                {
                    "source_key": f"cedar:{number}",
                    "received_date": "2025-03-10",
                    "from_address": "billing@example.com",
                    "subject": f"Invoice {number}",
                    "body": f"Invoice number: C-{number}",
                },
                admin,
            )["email_id"]
        )
        for number in range(5)
    ]
    with_no_coding = list(
        InboundEmail.objects.filter(
            ~Exists(InvoiceCoding.objects.filter(email_id=OuterRef("pk")))
        )
        .order_by("created_at", "id")
        .values_list("id", flat=True)
    )
    assert with_no_coding == taken
    assert uncoded_email_ids(other_company) == taken
    assert uncoded_email_ids(other_company, 3) == taken[:3]
    assert uncoded_email_ids(other_company, 9) == taken


# --- I2-41, the commands' half ---------------------------------------------------


@pytest.mark.django_db
def test_a_standing_refuses_nothing_in_the_inbox(inbox: Inbox) -> None:
    """protects=I2-41 and vendor record rule 6: a bill is recorded by hand
    for a vendor that is not in good standing as for one that is, and the
    email is finished with it;
    fails_when=`record_vendor_invoice` under an email's key or
    `mark_email_recorded` refuses, holds or proposes for the standing of
    the bill's vendor, in one of the seven states that are not good, or an
    email cannot be set aside while such a vendor's bills stand;
    no_claim=vendors made by commands, one in each of the eight states on
    the fixed day 2026-12-15; the bills are of March 2025.
    """
    manager = inbox.world.actors["manager"]
    vendors = vendors_in_every_state(inbox.admin)
    facts = standing_facts(vendors.values())
    states = {label: vendor_standing(facts[vendors[label]], ON) for label in vendors}
    assert states == {label: state_of(label) for label in vendors}
    not_good = {state for state in states.values() if state != "good"}
    assert len(not_good) == 7

    for number, (label, vendor_id) in enumerate(vendors.items()):
        email_id = inbox.take_in(number=f"GW-V{number}")
        bill_id, _ = record_by_hand(
            inbox, email_id, manager, f"GW-V{number}", vendor_id=str(vendor_id)
        )
        assert VendorBill.objects.get(pk=bill_id).vendor_id == vendor_id, label
        assert _status(email_id) == "recorded_by_hand", label
    # And an email is set aside as any other.
    set_email_aside(inbox.take_in(), manager, "wrong_company")


# --- I2-43, the server's half ---------------------------------------------------


@pytest.mark.django_db
def test_what_the_runner_and_the_form_do_not_let_through(inbox: Inbox) -> None:
    """protects=I2-43: once a person has recorded an email's bill by hand,
    the runner and the form lead to no second bill of that email, also
    while the email does not name the bill yet;
    fails_when=with a bill under a new email's key and the second request
    never sent, `uncoded_email_ids` gives the email, `code_invoice_emails`
    codes it or writes a proposal, the same payload by another person or
    another payload by anyone is carried out under the key, the email can
    be set aside, its reading does not hold the bill as `unlinked_bill`,
    `mark_email_recorded` does not finish it with that bill, or the
    company then holds more than the one bill of that email;
    no_claim=two orders stay open, which the spec's known limits say and
    no test closes: an approval of the email's proposal sent around the
    page after a bill was recorded by hand, which `approve_proposal`
    carries out; and a form that was drawn while the email was new and is
    sent after the agent coded the email and a person approved the coding.
    In both, only the ledger's key on a vendor's invoice number refuses.
    """
    world = inbox.world
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    email_id = inbox.take_in(number="GW-X1")
    payload = bill_payload(inbox, "GW-X1")
    bills = VendorBill.objects.count()

    recorded = record_under_key(email_id, payload, manager)
    assert recorded.outcome == "executed" and recorded.result is not None
    bill_id = recorded.result["bill_id"]
    # The second request is never sent: the email is still new.
    assert _status(email_id) == "new"

    # The runner.
    assert email_id not in uncoded_email_ids(inbox.company_id)
    codings, proposals = InvoiceCoding.objects.count(), Proposal.objects.count()
    ran = manage(
        "code_invoice_emails", "--company", str(inbox.company_id), "--model", "stand-in"
    )
    assert (ran.exit_code, ran.output.strip()) == (0, "no email to code")
    set_company(inbox.company_id)
    assert (InvoiceCoding.objects.count(), Proposal.objects.count()) == (
        codings,
        proposals,
    )
    # The form.
    for other_payload, actor in (
        (payload, accountant),
        ({**payload, "invoice_number": "GW-X2"}, manager),
        ({**payload, "invoice_number": "GW-X2"}, accountant),
    ):
        outcome = record_under_key(email_id, other_payload, actor)
        assert refused(outcome) == ("rejected_invalid", "key_reuse_mismatch")
    # Setting aside.
    aside = run_command(
        SET_ASIDE,
        {"email_id": str(email_id), "reason": "duplicate", "note": None},
        accountant,
    )
    assert refused(aside) == ("rejected_invalid", "bill_recorded")
    # The reading holds the bill, and the email is finished with it, by
    # another person than the one who recorded it.
    shown = _detail(world.client("read_only"), email_id)
    assert shown["status"] == "new" and shown["handling"] is None
    assert shown["unlinked_bill"]["id"] == bill_id
    assert shown["unlinked_bill"]["invoice_number"] == "GW-X1"
    marked = executed(RECORDED, {"email_id": str(email_id)}, accountant)
    assert marked["bill_id"] == bill_id
    shown = _detail(world.client("read_only"), email_id)
    assert (shown["status"], shown["unlinked_bill"]) == ("recorded_by_hand", None)
    assert shown["handling"]["bill"]["id"] == bill_id
    # One bill of that email.
    assert VendorBill.objects.count() == bills + 1


# --- I2-44 ----------------------------------------------------------------------


@pytest.mark.django_db
def test_the_bill_under_a_key_has_one_reading(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=I2-44 and work rule 2: the bill under an email's key has
    one reading, `bills_under_keys`, a bill a staff member recorded and no
    other, and every place that needs that bill asks there;
    fails_when=the function gives a bill for an agent's proposal under the
    key, for a call the system actor carried out, for a staff member's
    call of another command, or for a key that holds nothing; it sends
    more than one statement for five emails; for an email with no such
    bill `mark_email_recorded` names one, its audit entry names an
    association, the email cannot be set aside, its reading sends a bill,
    or the runner passes over it; or one of the five places does not
    follow the function when it is replaced, as when it reads
    `command_result` for itself;
    no_claim=the function is replaced by one that gives every email one
    fixed bill; that no other code of the piece reads `command_result` is
    held by reading the files as text.
    """
    world = inbox.world
    manager = world.actors["manager"]
    company_id = inbox.company_id
    emails = {
        label: inbox.take_in(number=f"GW-B{number}")
        for number, label in enumerate(
            ("staff", "agent", "system", "other command", "nothing")
        )
    }
    by_staff = record_under_key(emails["staff"], bill_payload(inbox, "GW-B0"), manager)
    assert by_staff.outcome == "executed" and by_staff.result is not None
    assert (
        record_under_key(
            emails["agent"], bill_payload(inbox, "GW-B1"), world.agent
        ).outcome
        == "proposed"
    )
    assert (
        record_under_key(
            emails["system"], bill_payload(inbox, "GW-B2"), Actor.system(company_id)
        ).outcome
        == "executed"
    )
    # A staff member's call of another command, under the key's text.
    assert (
        execute(
            "create_vendor",
            {"name": "Keyed Plumbing", "trade": "plumbing"},
            bill_key(emails["other command"]),
            manager,
        ).outcome
        == "executed"
    )

    with CaptureQueriesContext(connection) as captured:
        found = bills_under_keys(emails.values())
    assert found == {emails["staff"]: UUID(by_staff.result["bill_id"])}
    assert len(captured.captured_queries) == 1
    assert bills_under_keys([]) == {}

    client = world.client("read_only")
    for label in ("agent", "system", "other command", "nothing"):
        email_id = emails[label]
        assert _detail(client, email_id)["unlinked_bill"] is None, label
        assert email_id in uncoded_email_ids(company_id), label
        set_company(company_id)
        outcome = run_command(RECORDED, {"email_id": str(email_id)}, manager)
        assert refused(outcome) == ("rejected_invalid", "no_bill"), label
        assert audit_entry_of(outcome).association_id is None, label
    # The one with a bill is passed over by the runner, and its reading
    # holds the bill.
    assert emails["staff"] not in uncoded_email_ids(company_id)
    set_company(company_id)
    assert (
        _detail(client, emails["staff"])["unlinked_bill"]["id"]
        == by_staff.result["bill_id"]
    )
    for label in ("agent", "system", "other command", "nothing"):
        set_email_aside(emails[label], manager)

    # The function replaced by one that gives every email one fixed bill:
    # the fixture's own, of the first association.
    fixed = world.company.bill_id
    monkeypatch.setattr(
        handling,
        "bills_under_keys",
        lambda email_ids: dict.fromkeys(email_ids, fixed),
    )
    fresh = inbox.take_in(number="GW-B9")
    other = inbox.take_in(number="GW-B10")
    # The runner gives no email.
    assert uncoded_email_ids(company_id) == []
    set_company(company_id)
    # A setting aside ends `bill_recorded`.
    aside = run_command(
        SET_ASIDE, {"email_id": str(other), "reason": "other", "note": "x"}, manager
    )
    assert refused(aside) == ("rejected_invalid", "bill_recorded")
    # The reading sends that bill.
    assert _detail(client, fresh)["unlinked_bill"]["id"] == str(fixed)
    # The handler names that bill, and the entry that bill's association.
    marked = run_command(RECORDED, {"email_id": str(fresh)}, manager)
    assert marked.outcome == "executed" and marked.result is not None
    assert marked.result["bill_id"] == str(fixed)
    assert audit_entry_of(marked).association_id == world.company.association_ids[0]
    assert audit_entry_of(marked).command_name == RECORDED


def test_no_other_code_of_the_piece_reads_a_stored_result() -> None:
    """protects=I2-44: no code of the inbox's next step but
    `bills_under_keys` reads the action layer's stored results;
    fails_when=a file of the agents' app but `handling.py`, or the rule of
    what a command names, holds the model `CommandResult` or the table's
    name;
    no_claim=the files are read as text; the tests are left out.
    """
    files = [
        path
        for path in (SERVER / "agents").rglob("*.py")
        if "tests" not in path.parts and "migrations" not in path.parts
    ] + [SERVER / "audit" / "things.py"]
    reading = sorted(
        str(path.relative_to(SERVER))
        for path in files
        if "CommandResult" in path.read_text() or "command_result" in path.read_text()
    )
    assert reading == ["agents/follow.py", "agents/handling.py"]
    # And it is read there by the one function alone.
    assert (SERVER / "agents" / "handling.py").read_text().count(
        "CommandResult.objects"
    ) == 1


# --- The ledger's command, as it was ------------------------------------------------

# The SHA-256 of `server/ledger/commands/record_vendor_invoice.py` on the
# commit this piece was cut from, `fe54147`.
LEDGERS_COMMAND_SHA256 = (
    "c28ce523bb60b0270482375ed19d443bfe4d49c8f0beb2d3f121320332f6a5b4"
)


def test_the_ledgers_command_is_as_it_was() -> None:
    """protects=I2-38 and the money path: the inbox's next step records a
    bill with the ledger's own command and changed nothing of it;
    fails_when=one character of
    `server/ledger/commands/record_vendor_invoice.py` differs from the file
    this piece met, as a field for the email, a check of the email's
    status or a look at a vendor's record would; or its payload holds
    another field than the seven it held;
    no_claim=the file alone, by its digest: what it calls is held by the
    tests of the ledger, and by the branch's diff in the progress file. A
    later piece that changes the command by its own spec brings the digest
    to the change and says so.
    """
    command = SERVER / "ledger" / "commands" / "record_vendor_invoice.py"
    assert hashlib.sha256(command.read_bytes()).hexdigest() == LEDGERS_COMMAND_SHA256
    assert list(RecordVendorInvoicePayload.model_fields) == [
        "association_id",
        "vendor_id",
        "invoice_number",
        "invoice_date",
        "amount_cents",
        "expense_account_id",
        "description",
    ]
