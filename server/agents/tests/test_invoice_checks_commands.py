"""The three commands by which a person says how right the invoice agent was:
`check_invoice_coding`, `settle_invoice_check` and `report_invoice_mistake`
(docs/specs/a1-agent-track-record.md, criteria 6, 7, 8, 12 and 13).
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest

from actions.execute import CommandOutcome
from actions.models import AutonomySetting, Proposal
from actions.tests.world import audit_entry_of, table_counts
from agents.models import (
    EmailHandling,
    InvoiceCheck,
    InvoiceCheckRuling,
    InvoiceMistake,
)
from agents.tests.check_rows import one_of_each
from agents.tests.check_support import (
    Read,
    approve,
    as_read,
    check,
    opened,
    read_bill,
    record_by_hand,
    reject,
    report,
    settle,
    track_record,
    try_check,
    try_report,
    try_settle,
    version_of,
)
from agents.tests.support import Inbox
from conftest import TwoCompanies, executed, run_command, staff_actor
from ledger.models import JournalEntry, VendorBill
from ledger.tests.actors import system_actor
from ledger.tests.books import new_books
from ledger.tests.documents import new_vendor
from tenancy.context import set_company

COMMANDS = ("check_invoice_coding", "settle_invoice_check", "report_invoice_mistake")
DENIED = ("denied_permission", "forbidden")


def _ended(outcome: CommandOutcome) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code


def _refused(
    code: str, call: Callable[..., CommandOutcome], *args: Any, **more: Any
) -> CommandOutcome:
    """The call is refused with this code, and leaves its audit entry and no
    other row."""
    before = table_counts()
    outcome = call(*args, **more)
    assert _ended(outcome) == ("rejected_invalid", code), outcome
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    return outcome


def _calls(inbox: Inbox) -> dict[str, dict[str, Any]]:
    """A payload of each of the three that an accountant may send now."""
    to_check = read_bill(inbox)
    to_settle = check(inbox, read_bill(inbox), amount_cents=1)
    approved = read_bill(inbox)
    check(inbox, approved)
    approve(inbox, approved)
    return {
        "check_invoice_coding": {
            "email_id": str(to_check.email_id),
            "not_a_bill": False,
            "bill": as_read(to_check),
        },
        "settle_invoice_check": {"check_id": str(to_settle), "verdict": "agent_right"},
        "report_invoice_mistake": {
            "email_id": str(approved.email_id),
            "fields": ["account"],
            "note": None,
        },
    }


# --- Who (criterion 6) ------------------------------------------------------------------


@pytest.mark.django_db
def test_only_a_person_who_may_keep_books_says_how_right_the_agent_was(
    inbox: Inbox,
) -> None:
    """protects=criterion 6: an agent has no part in its own record;
    fails_when=an agent's call of one of the three ends anything but
    `denied_permission` at `off`, `suggest` or `auto`, or leaves a
    proposal; the system's or a read-only member's does; a refused call
    leaves another row than its audit entry; or the same payload is then
    refused from an accountant, a manager or an admin, so that something
    else was what refused it;
    no_claim=the levels are written through the ORM, since the command that
    sets one refuses these three.
    """
    world = inbox.world
    actors = [
        world.agent,
        system_actor(inbox.company_id),
        world.actors["read_only"],
    ]
    for role in ("accountant", "manager", "admin"):
        payloads = _calls(inbox)
        assert set(payloads) == set(COMMANDS)
        for name, payload in payloads.items():
            if role == "accountant":
                setting = AutonomySetting.objects.create(
                    company_id=inbox.company_id, command_name=name, level="off"
                )
                for level in ("off", "suggest", "auto"):
                    setting.level = level
                    setting.save(update_fields=["level"])
                    for actor in actors:
                        before = table_counts()
                        assert _ended(run_command(name, payload, actor)) == DENIED, (
                            name,
                            level,
                            actor.type,
                        )
                        assert table_counts() == {
                            **before,
                            "audit_entry": before["audit_entry"] + 1,
                        }
                setting.delete()
            proposals = Proposal.objects.count()
            assert _ended(run_command(name, payload, world.actors[role])) == (
                "executed",
                None,
            ), (name, role)
            assert Proposal.objects.count() == proposals


# --- What a check stores (criterion 7) ------------------------------------------------------


@pytest.mark.django_db
def test_a_check_stores_what_was_entered_and_in_what_it_differs(inbox: Inbox) -> None:
    """protects=criterion 7: a check compares what a person entered with the
    bill the agent proposed, and stores both the answer and the difference;
    fails_when=a check that says what the agent said differs in anything;
    one with another value in one field, or in three, gives other names than
    those; one that says there is no bill holds a part of one or differs in
    anything but `not_a_bill`; a number with white space at its two ends
    differs; or a check moves the proposal, records a bill or posts an
    entry;
    no_claim=the comparison of every field and spelling is
    test_invoice_checks_rule.py's.
    """
    other_vendor = str(new_vendor(inbox.admin))
    other = new_books(inbox.admin)
    elsewhere = {
        "association_id": str(other.association_id),
        "expense_account_id": str(
            inbox.account_id("expense_landscaping", other.association_id)
        ),
    }
    roofing = str(inbox.account_id("expense_roofing"))
    cases: list[tuple[dict[str, Any], list[str]]] = [
        ({}, []),
        # An account belongs to one association, so the two go together.
        (elsewhere, ["association", "account"]),
        ({"vendor_id": other_vendor}, ["vendor"]),
        ({"invoice_number": "GW-0"}, ["invoice_number"]),
        ({"invoice_date": "2025-03-11"}, ["invoice_date"]),
        ({"amount_cents": 105_000}, ["amount"]),
        ({"expense_account_id": roofing}, ["account"]),
        (
            {
                "vendor_id": other_vendor,
                "amount_cents": 1,
                "expense_account_id": roofing,
            },
            ["vendor", "amount", "account"],
        ),
    ]
    bills, entries = VendorBill.objects.count(), JournalEntry.objects.count()
    for change, differs in cases:
        read = read_bill(inbox)
        outcome = try_check(inbox, read, **change)
        assert outcome.outcome == "executed" and outcome.result is not None
        assert outcome.result["differs"] == differs, change
        row = InvoiceCheck.objects.get(pk=outcome.result["check_id"])
        entered = as_read(read, **change)
        assert {
            "association_id": str(row.association_id),
            "vendor_id": str(row.vendor_id),
            "invoice_number": row.invoice_number,
            "invoice_date": None
            if row.invoice_date is None
            else row.invoice_date.isoformat(),
            "amount_cents": row.amount_cents,
            "expense_account_id": str(row.expense_account_id),
        } == entered
        assert (row.not_a_bill, row.differs, row.coding_id, row.staff_user_id) == (
            False,
            differs,
            read.coding_id,
            inbox.world.staff_ids["accountant"],
        )
        assert Proposal.objects.get(pk=read.proposal_id).status == "pending"

    spaced = read_bill(inbox)
    outcome = try_check(
        inbox, spaced, invoice_number=f"  {spaced.payload['invoice_number']} "
    )
    assert outcome.result is not None and outcome.result["differs"] == []

    none = read_bill(inbox)
    result = executed(
        "check_invoice_coding",
        {"email_id": str(none.email_id), "not_a_bill": True, "bill": None},
        inbox.world.actors["accountant"],
    )
    row = InvoiceCheck.objects.get(pk=result["check_id"])
    assert result["differs"] == row.differs == ["not_a_bill"]
    assert (row.association_id, row.amount_cents, row.invoice_number) == (None,) * 3
    assert VendorBill.objects.count() == bills
    assert JournalEntry.objects.count() == entries


# --- Each refusal (criterion 8) --------------------------------------------------------------


@pytest.mark.django_db
def test_each_refusal_of_a_check(inbox: Inbox, two_companies: TwoCompanies) -> None:
    """protects=criterion 8: a check is taken for a bill that was picked and
    waits, once, and of one association's own expense account;
    fails_when=a check of an email that has no coding, was not picked, needs
    a person or is checked already, or whose proposal was approved or
    rejected, ends anything but its own code; an account of another
    association, or one that is no expense account, is taken; a payload with
    both a bill and `not_a_bill`, or with neither, is; an id of company B's
    is anything but `not_found`; a refusal writes a row; or the call that
    was refused for its account is refused with the right one;
    no_claim=one call for each cause.
    """
    accountant = inbox.world.actors["accountant"]
    b = two_companies.b

    def none(email_id: UUID) -> CommandOutcome:
        return run_command(
            "check_invoice_coding",
            {"email_id": str(email_id), "not_a_bill": True, "bill": None},
            accountant,
        )

    new = inbox.take_in()
    for email_id in (
        new,
        inbox.world.company.email_id,
        read_bill(inbox, drawn=False).email_id,
        read_bill(inbox, drawn=None).email_id,
    ):
        _refused("not_drawn", none, email_id)

    for decide in (approve, reject):
        decided = read_bill(inbox)
        decide(inbox, decided)
        _refused("proposal_not_pending", try_check, inbox, decided)

    read = read_bill(inbox)
    other = new_books(inbox.admin)
    income = other.account_id("operating_assessment_revenue")
    for account in (other.account_id("expense_landscaping"), income):
        _refused(
            "account_not_of_association",
            try_check,
            inbox,
            read,
            expense_account_id=str(account),
        )
    whole = {
        "email_id": str(read.email_id),
        "not_a_bill": False,
        "bill": as_read(read),
    }
    broken: list[dict[str, Any]] = [{"not_a_bill": True}, {"bill": None}]
    for change in broken:
        outcome = _refused(
            "validation_error",
            run_command,
            "check_invoice_coding",
            {**whole, **change},
            accountant,
        )
        assert outcome.detail == "payload: bill_not_of_answer"
    crossed: list[dict[str, Any]] = [
        {"email_id": str(b.email_id)},
        {"bill": as_read(read, vendor_id=str(b.vendor_id))},
        {"bill": as_read(read, association_id=str(b.association_ids[0]))},
    ]
    for change in crossed:
        _refused(
            "not_found",
            run_command,
            "check_invoice_coding",
            {**whole, **change},
            accountant,
        )
    # With nothing left to refuse it the same call goes through, once.
    check(inbox, read)
    _refused("already_checked", try_check, inbox, read, "manager")
    assert InvoiceCheck.objects.filter(email_id=read.email_id).count() == 1


@pytest.mark.django_db
def test_a_refused_check_puts_no_association_of_the_agents_in_the_log(
    inbox: Inbox,
) -> None:
    """protects=the cover: the entry of a refused check says what the person
    entered, and nothing of what the agent found;
    fails_when=a check refused for its account is entered under the agent's
    association, or under none, instead of the one the person gave; or one
    that says there is no bill, refused since the bill was decided, is
    entered under any;
    no_claim=the entry's association alone; its payload is what was sent.
    """
    read = read_bill(inbox)
    entered = new_books(inbox.admin).association_id
    assert str(entered) != read.payload["association_id"]
    # The account stays the agent's, which is not one of that association.
    outcome = _refused(
        "account_not_of_association",
        try_check,
        inbox,
        read,
        association_id=str(entered),
    )
    assert audit_entry_of(outcome).association_id == entered

    decided = read_bill(inbox)
    approve(inbox, decided)
    outcome = _refused(
        "proposal_not_pending",
        run_command,
        "check_invoice_coding",
        {"email_id": str(decided.email_id), "not_a_bill": True, "bill": None},
        inbox.world.actors["accountant"],
    )
    assert audit_entry_of(outcome).association_id is None


@pytest.mark.django_db
def test_each_refusal_of_a_ruling(inbox: Inbox, two_companies: TwoCompanies) -> None:
    """protects=criteria 8 and 12: a check that differs is ruled on by one
    person and once more by another, who says otherwise;
    fails_when=a ruling on a check that differs in nothing is taken; a
    second by the first person is, or one by another that says the same; a
    third is; a refusal writes a row or has another code; or the second
    that says otherwise is refused, or takes the first one's row away;
    no_claim=one check that differs and one that does not.
    """
    same = check(inbox, read_bill(inbox))
    _refused("nothing_to_settle", try_settle, inbox, same, "agent_right")
    differs = check(inbox, read_bill(inbox), amount_cents=1)
    # The one who checked may rule.
    settle(inbox, differs, "agent_wrong")
    for verdict in ("agent_right", "agent_wrong"):
        _refused("same_person", try_settle, inbox, differs, verdict)
    _refused("same_verdict", try_settle, inbox, differs, "agent_wrong", "manager")
    settle(inbox, differs, "agent_right", "manager")
    for role in ("admin", "accountant", "manager"):
        _refused("already_settled", try_settle, inbox, differs, "agent_wrong", role)
    assert list(
        InvoiceCheckRuling.objects.filter(invoice_check_id=differs)
        .order_by("number")
        .values_list("number", "verdict", "staff_user_id")
    ) == [
        (1, "agent_wrong", inbox.world.staff_ids["accountant"]),
        (2, "agent_right", inbox.world.staff_ids["manager"]),
    ]
    # Company B's check is not found from A, and A's not from B.
    b = two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id)["invoice_check"]
    _refused(
        "not_found",
        run_command,
        "settle_invoice_check",
        {"check_id": str(differs), "verdict": "agent_right"},
        staff_actor(b.admin_id),
    )
    set_company(inbox.company_id)
    _refused("not_found", try_settle, inbox, theirs, "agent_right")


@pytest.mark.django_db
def test_each_refusal_of_a_mistake(inbox: Inbox) -> None:
    """protects=criteria 8 and 13: a mistake is reported in a bill that was
    recorded from the agent's own reading, once;
    fails_when=a report is taken for an email the agent never read or
    stopped at, or whose proposal waits or was rejected; one that names a
    field twice, one that says nothing, or one of an unknown field is taken;
    the entry of a refused report names the association, which for a bill
    that waits for its check gives a part of the hidden answer away; the
    same report is refused once the proposal is approved; or a second report
    is taken;
    no_claim=one report for each cause.
    """
    accountant = inbox.world.actors["accountant"]
    read = read_bill(inbox)
    turned_down = read_bill(inbox)
    reject(inbox, turned_down)
    for email_id in (
        inbox.take_in(),
        inbox.world.company.email_id,
        read.email_id,
        turned_down.email_id,
    ):
        outcome = _refused(
            "not_carried_out",
            run_command,
            "report_invoice_mistake",
            {"email_id": str(email_id), "fields": ["amount"], "note": None},
            accountant,
        )
        assert audit_entry_of(outcome).association_id is None
    for fields, note, detail in (
        (["amount", "amount"], None, "payload.fields: repeated_field"),
        ([], None, "payload: mistake_says_nothing"),
        ([], "", "payload.note: string_too_short"),
        (["amount"], "n" * 501, "payload.note: string_too_long"),
        (["description"], None, "payload.fields.0: literal_error"),
    ):
        outcome = _refused("validation_error", try_report, inbox, read, fields, note)
        assert outcome.detail == detail
    approve(inbox, read)
    report(inbox, read, ["account", "amount"], "The hoses were billed twice.")
    _refused("already_reported", try_report, inbox, read, ["amount"])
    row = InvoiceMistake.objects.get(email_id=read.email_id)
    # In the order of the list, whatever the order of the call.
    assert (row.fields, row.note) == (
        ["amount", "account"],
        "The hoses were billed twice.",
    )


@pytest.mark.django_db
def test_a_bill_a_person_recorded_by_hand_is_no_bill_of_the_agents(
    inbox: Inbox,
) -> None:
    """protects=criterion 13 and what a mistake is: one of the agent's own,
    in a bill that came of its proposal. A bill a person recorded by hand
    from the same email is that person's, whatever the agent read;
    fails_when=a report is taken for an email with a bill in the books that
    a person recorded by hand, where the agent's proposal waits or was
    rejected, as it would be if the bill were what is asked for; the page
    is told that one may be reported; or the report is refused where the
    proposal was approved;
    no_claim=the three cases side by side; what a bill that is taken back
    would change is of no phase of this piece.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)

    def handed(read: Read) -> UUID:
        """A person's own bill of the email, under another number."""
        bill_id = record_by_hand(inbox, read, invoice_number=inbox.number())
        assert EmailHandling.objects.get(email_id=read.email_id).bill_id == bill_id
        assert VendorBill.objects.filter(pk=bill_id).exists()
        return bill_id

    waits, turned_down, carried_out = (read_bill(inbox) for _ in range(3))
    handed(waits)
    reject(inbox, turned_down)
    handed(turned_down)
    approve(inbox, carried_out)
    for read, status in ((waits, "pending"), (turned_down, "rejected")):
        assert Proposal.objects.get(pk=read.proposal_id).status == status
        _refused("not_carried_out", try_report, inbox, read, ["amount"])
        assert opened(client, read.email_id)["can_report_mistake"] is False
    assert opened(client, carried_out.email_id)["can_report_mistake"] is True
    report(inbox, carried_out, ["amount"])
    assert opened(client, carried_out.email_id)["can_report_mistake"] is False
    assert list(InvoiceMistake.objects.values_list("email_id", flat=True)) == [
        carried_out.email_id
    ]


# --- What a second ruling changes (criterion 12) --------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("first", ["agent_right", "agent_wrong"])
def test_a_second_ruling_turns_the_count_and_moves_nothing_else(
    inbox: Inbox, first: str
) -> None:
    """protects=criterion 12: the ruling that stands is the second, and a
    ruling is about the record alone;
    fails_when=the state of the email, `right` or `wrong` follows the first
    ruling after the second was made; the count of the turned ones goes up
    under the wrong name, by another number or before the second; or a
    ruling moves the proposal, a bill or an entry;
    no_claim=both directions, one check each.
    """
    client = inbox.world.client("read_only")
    set_company(inbox.company_id)
    second = "agent_wrong" if first == "agent_right" else "agent_right"
    state = {"agent_right": "right", "agent_wrong": "wrong"}
    read = read_bill(inbox)
    check_id = check(inbox, read, amount_cents=1)

    def counted() -> dict[str, Any]:
        return version_of(track_record(client))

    assert opened(client, read.email_id)["check_state"] == "to_settle"
    assert (counted()["to_settle"], counted()["checked"]) == (1, 0)
    bills, entries = VendorBill.objects.count(), JournalEntry.objects.count()

    settle(inbox, check_id, first)
    after = counted()
    assert opened(client, read.email_id)["check_state"] == state[first]
    assert (after["checked"], after[state[first]], after["to_settle"]) == (1, 1, 0)
    assert (after["turned_right"], after["turned_wrong"]) == (0, 0)
    assert after["ruled_right"] == (1 if first == "agent_right" else 0)

    settle(inbox, check_id, second, "manager")
    after = counted()
    shown = opened(client, read.email_id)
    assert shown["check_state"] == state[second]
    assert (after["checked"], after[state[second]], after[state[first]]) == (1, 1, 0)
    assert (after["turned_right"], after["turned_wrong"]) == (
        (1, 0) if second == "agent_right" else (0, 1)
    )
    assert after["ruled_right"] == (1 if second == "agent_right" else 0)
    # Both rulings are kept and shown, and the second is the one that counts.
    assert [
        (ruling["verdict"], ruling["counts"]) for ruling in shown["check"]["rulings"]
    ] == [(first, False), (second, True)]
    assert shown["check"]["ruling_key"] is None
    assert Proposal.objects.get(pk=read.proposal_id).status == "pending"
    assert VendorBill.objects.count() == bills
    assert JournalEntry.objects.count() == entries
