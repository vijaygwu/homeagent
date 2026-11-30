"""The two commands that work on a company's inbox with the stand-in model:
`code_invoice_emails`, and `seed_invoice_inbox`, which the inbox check of
`make check` runs for the browser test. Neither calls a model."""

from pathlib import Path
from uuid import UUID

import pytest

from actions.models import Proposal
from actions.tests.world import table_counts, table_rows
from agents.files import AgentFiles
from agents.models import InboundEmail, InvoiceCoding
from agents.tests.support import Inbox, manage
from agents.tests.test_inbox_by_hand import record_by_hand, set_email_aside
from conftest import executed
from tenancy.context import set_company
from world.generator import dump_line

NO_ASSOCIATION = "no association has the name on the Bill to line"
NO_VENDOR = "the sender is not a vendor on file"
STRANGER = "Lakeside Supply Co. <lakeside-billing@example.com>"


def proposal_of(email_id: UUID) -> Proposal:
    proposal_id = InvoiceCoding.objects.get(email_id=email_id).proposal_id
    assert proposal_id is not None
    return Proposal.objects.get(pk=proposal_id)


def nothing_was_spent(files: AgentFiles) -> bool:
    """The stand-in takes no lock, keeps no ledger and adds no line to the
    record of runs."""
    return not (
        files.spend_lock.exists()
        or files.spend_ledger.exists()
        or files.runs_record.exists()
    )


@pytest.mark.django_db
def test_code_invoice_emails_codes_what_has_no_coding_oldest_first(
    inbox: Inbox, files: AgentFiles
) -> None:
    """`code_invoice_emails` takes the company's emails that have no coding,
    oldest first and at most `--limit` of them, prints one line per email
    and the totals, and with nothing left says so and exits 0."""
    plain = inbox.take_in(number="GW-3001")
    nobody = inbox.take_in(number="GW-3002", bill_to="Property Manager")
    stranger = inbox.take_in(number="GW-3003", from_address=STRANGER)
    emails = [plain, nobody, stranger]
    command = (
        "code_invoice_emails",
        "--company",
        str(inbox.company_id),
        "--model",
        "stand-in",
    )

    ran = manage(*command, "--limit", "0")
    assert (ran.exit_code, ran.output) == (1, "--limit must be at least 1")
    assert not InvoiceCoding.objects.filter(email_id__in=emails).exists()

    # The two oldest, in the order they arrived.
    ran = manage(*command, "--limit", "2")
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        f"{plain}: proposed, proposal {proposal_of(plain).id}",
        f"{nobody}: needs a person (declined): {NO_ASSOCIATION}",
        "2 emails: 1 proposed, 1 need a person, 0 left uncoded, 0 already coded",
    ]
    assert not InvoiceCoding.objects.filter(email_id=stranger).exists()

    # The one that is left, and then nothing.
    ran = manage(*command)
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        f"{stranger}: needs a person (declined): {NO_VENDOR}",
        "1 emails: 0 proposed, 1 need a person, 0 left uncoded, 0 already coded",
    ]
    assert InvoiceCoding.objects.filter(email_id__in=emails).count() == 3
    ran = manage(*command)
    assert (ran.exit_code, ran.output.strip()) == (0, "no email to code")
    assert InvoiceCoding.objects.filter(email_id__in=emails).count() == 3
    assert nothing_was_spent(files)


@pytest.mark.django_db
def test_code_invoice_emails_exits_1_when_the_run_stops(inbox: Inbox) -> None:
    """A run that stops before its end exits 1 with the reason, and codes
    nothing."""
    email_id = inbox.take_in()
    executed(
        "set_autonomy_level",
        {"command_name": "record_vendor_invoice", "level": "auto"},
        inbox.admin,
    )
    ran = manage(
        "code_invoice_emails", "--company", str(inbox.company_id), "--model", "stand-in"
    )
    assert ran.exit_code == 1
    assert "the level of record_vendor_invoice is auto" in ran.output
    assert not InvoiceCoding.objects.filter(email_id=email_id).exists()


def demo_world(folder: Path, inbox: Inbox, first_vendor_email: str) -> Path:
    """A folder that stands in for a loaded world: `assoc-001` is the
    inbox's association that has a ledger, and the world's first vendor in
    key order, which the file does not list first, is the inbox's vendor."""
    world = {
        "seed": 1,
        "scale": "fixture",
        "associations": [
            {"key": "assoc-002", "name": "Birch Association 2"},
            {"key": "assoc-001", "name": inbox.association_name},
        ],
        "vendors": [
            {
                "key": "vendor-002",
                "name": "Second Vendor",
                "email": "second-vendor@example.com",
            },
            {
                "key": "vendor-001",
                "name": inbox.vendor_name,
                "email": first_vendor_email,
            },
        ],
    }
    id_map = {
        "company": str(inbox.company_id),
        "associations": {"assoc-001": str(inbox.association_id)},
        "vendors": {"vendor-001": str(inbox.vendor_id)},
    }
    folder.mkdir(parents=True)
    (folder / "world.json").write_text(dump_line(world), encoding="ascii")
    (folder / "id-map.json").write_text(dump_line(id_map), encoding="ascii")
    return folder


@pytest.mark.django_db
def test_seed_invoice_inbox_gives_one_proposal_and_two_for_a_person(
    inbox: Inbox, files: AgentFiles, tmp_path: Path
) -> None:
    """`seed_invoice_inbox` takes in the three emails `demo:1` to `demo:3`,
    dated 2025-03-10, and codes them with the stand-in: the first, billed
    to `assoc-001` by the world's first vendor in key order, becomes a
    proposal for DEMO-0001 and 1,250.00; the second, billed to Property
    Manager, and the third, from a sender in no vendor's record, need a
    person. Run again, it changes nothing."""
    folder = demo_world(tmp_path / "world", inbox, inbox.vendor_email)
    emails_before = InboundEmail.objects.count()

    ran = manage("seed_invoice_inbox", "--dir", str(folder))
    assert ran.exit_code == 0, ran.output

    demo = {
        email.source_key: email
        for email in InboundEmail.objects.filter(source_key__startswith="demo:")
    }
    assert sorted(demo) == ["demo:1", "demo:2", "demo:3"]
    assert InboundEmail.objects.count() == emails_before + 3
    first, second, third = (demo[f"demo:{n}"] for n in (1, 2, 3))
    assert {str(email.received_date) for email in demo.values()} == {"2025-03-10"}
    assert (first.from_address, second.from_address, third.from_address) == (
        inbox.sender,
        inbox.sender,
        STRANGER,
    )
    assert first.body.split("\n")[0] == f"Bill to: {inbox.association_name}"
    assert second.body.split("\n")[0] == "Bill to: Property Manager"
    assert third.body.split("\n")[0] == f"Bill to: {inbox.association_name}"

    proposal = proposal_of(first.id)
    assert proposal.status == "pending"
    assert proposal.payload == {
        "association_id": str(inbox.association_id),
        "vendor_id": str(inbox.vendor_id),
        "expense_account_id": str(inbox.account_id("expense_landscaping")),
        "invoice_number": "DEMO-0001",
        "invoice_date": "2025-03-10",
        "amount_cents": 125_000,
        "description": "Spring cleanup of the common area beds",
    }
    handed_over = [
        (coding.outcome, coding.disposition, coding.proposal_id, coding.reason)
        for coding in (
            InvoiceCoding.objects.get(email_id=second.id),
            InvoiceCoding.objects.get(email_id=third.id),
        )
    ]
    assert handed_over == [
        ("needs_person", "declined", None, NO_ASSOCIATION),
        ("needs_person", "declined", None, NO_VENDOR),
    ]
    assert ran.output.splitlines() == [
        f"{first.id}: proposed, proposal {proposal.id}",
        f"{second.id}: needs a person (declined): {NO_ASSOCIATION}",
        f"{third.id}: needs a person (declined): {NO_VENDOR}",
    ]

    # Run again: the same three emails, each already coded, and no row more.
    counts = (
        InboundEmail.objects.count(),
        InvoiceCoding.objects.count(),
        Proposal.objects.count(),
    )
    again = manage("seed_invoice_inbox", "--dir", str(folder))
    assert again.exit_code == 0, again.output
    assert again.output.splitlines() == [
        f"{email.id}: already coded" for email in (first, second, third)
    ]
    assert counts == (
        InboundEmail.objects.count(),
        InvoiceCoding.objects.count(),
        Proposal.objects.count(),
    )
    assert nothing_was_spent(files)


@pytest.mark.django_db
def test_seed_invoice_inbox_exits_1_when_the_three_come_to_anything_else(
    inbox: Inbox, tmp_path: Path
) -> None:
    """When the first email does not become a proposal, here because the
    world's first vendor writes from an address the company does not have
    on file, the command exits 1 and says what the three came to. So does a
    folder with no loaded world."""
    folder = demo_world(tmp_path / "world", inbox, "another-address@example.com")
    ran = manage("seed_invoice_inbox", "--dir", str(folder))
    assert ran.exit_code == 1
    assert ran.output.endswith(
        "the three emails did not come to one proposal and two that need a "
        "person: needs_person, needs_person, needs_person"
    )

    ran = manage("seed_invoice_inbox", "--dir", str(tmp_path / "no-world"))
    assert ran.exit_code == 1
    assert "does not exist; run generate_world first" in ran.output


@pytest.mark.django_db
def test_seed_invoice_inbox_ends_well_after_a_person_finished_two_of_its_emails(
    inbox: Inbox, files: AgentFiles, tmp_path: Path
) -> None:
    """protects=I2-20 and hosting rule 4: the inbox's step of the demo ends
    well on a copy where a visitor has recorded a bill by hand from one of
    its emails and set another aside;
    fails_when=after a manager recorded a bill from `demo:3` and set
    `demo:2` aside, `seed_invoice_inbox` exits anything but 0, prints
    anything but the three as already coded, or adds or changes a row of
    any table;
    no_claim=the world this file writes, with the stand-in; the bill is
    1,250.00 of landscaping for the inbox's association.
    """
    folder = demo_world(tmp_path / "world", inbox, inbox.vendor_email)
    ran = manage("seed_invoice_inbox", "--dir", str(folder))
    assert ran.exit_code == 0, ran.output
    set_company(inbox.company_id)
    first, second, third = (
        InboundEmail.objects.get(source_key=f"demo:{number}") for number in (1, 2, 3)
    )
    manager = inbox.world.actors["manager"]
    record_by_hand(inbox, third.id, manager, "DEMO-0003")
    set_email_aside(second.id, manager, "duplicate")
    codings = list(InvoiceCoding.objects.order_by("id").values())
    counts = table_counts()
    rows = table_rows()

    again = manage("seed_invoice_inbox", "--dir", str(folder))

    assert again.exit_code == 0, again.output
    assert again.output.splitlines() == [
        f"{email.id}: already coded" for email in (first, second, third)
    ]
    set_company(inbox.company_id)
    assert table_counts() == counts
    assert table_rows() == rows
    # The three codings are as they were: one proposal and two that need
    # a person, whatever a person did with the emails since.
    assert list(InvoiceCoding.objects.order_by("id").values()) == codings
    assert proposal_of(first.id).status == "pending"
    assert nothing_was_spent(files)
