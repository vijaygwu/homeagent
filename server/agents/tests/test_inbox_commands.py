"""The two commands that work on a company's inbox with the stand-in model:
`code_invoice_emails`, and `seed_invoice_inbox`, which the inbox check of
`make check` runs for the browser test. Neither calls a model."""

from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.models import AutonomySetting, Proposal
from actions.tests.world import table_counts, table_rows
from agents import model as model_module
from agents.files import AgentFiles
from agents.model import CURRENT_PROMPT
from agents.models import InboundEmail, InvoiceCoding
from agents.prices import micro_to_dollars
from agents.tests.support import CannedTransport, Inbox, Ran, jsonl, manage, message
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
def test_seed_invoice_inbox_ends_well_at_auto(inbox: Inbox, tmp_path: Path) -> None:
    """protects=hosting rule 4: a visitor who set `record_vendor_invoice` to
    `auto` fails no release at this step, and nothing is read under it;
    fails_when=at `auto`, before the step first ran, it exits other than 0,
    takes in or codes an email, writes any row or says anything but its one
    line; `code_invoice_emails` then codes the email that waits or exits 0;
    the level is changed; once the level is back the step does not code its
    three; or at `auto` with the three coded it exits other than 0, writes a
    row or says that it was held back;
    no_claim=the level is set for the company; the one of an association is
    held by the runner's test.
    """
    folder = demo_world(tmp_path / "world", inbox, inbox.vendor_email)

    def set_level(level: str) -> None:
        executed(
            "set_autonomy_level",
            {"command_name": "record_vendor_invoice", "level": level},
            inbox.admin,
        )

    def stored_level() -> list[str]:
        return list(
            AutonomySetting.objects.filter(
                command_name="record_vendor_invoice"
            ).values_list("level", flat=True)
        )

    waits = inbox.take_in()
    set_level("auto")
    before = table_counts()
    ran = manage("seed_invoice_inbox", "--dir", str(folder))
    assert (ran.exit_code, ran.output.splitlines()) == (
        0,
        [
            (
                "invoice inbox: the level of record_vendor_invoice is auto, for the "
                "company or for an association; no email was taken in or read"
            )
        ],
    )
    by_a_person = manage(
        "code_invoice_emails", "--company", str(inbox.company_id), "--model", "stand-in"
    )
    assert by_a_person.exit_code == 1
    assert "is auto" in by_a_person.output
    assert table_counts() == before
    assert not InvoiceCoding.objects.filter(email_id=waits).exists()
    assert stored_level() == ["auto"]

    set_level("suggest")
    ran = manage("seed_invoice_inbox", "--dir", str(folder))
    assert ran.exit_code == 0, ran.output
    coded = InvoiceCoding.objects.filter(email__source_key__startswith="demo:")
    assert coded.count() == 3

    set_level("auto")
    before = table_counts()
    again = manage("seed_invoice_inbox", "--dir", str(folder))
    assert again.exit_code == 0, again.output
    assert [line.split(": ")[1] for line in again.output.splitlines()] == [
        "already coded"
    ] * 3
    assert table_counts() == before
    assert stored_level() == ["auto"]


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


# --- S2: --max-usd of code_invoice_emails (docs/specs/s2-work-on-temporal.md) ---------
#
# Criterion 6 of that spec. Where a model is named, every request goes to a
# transport in the provider's place: no test calls a model.

MODEL = "claude-opus-5-5"
# What `--max-usd` is refused for: words, an amount below nothing, one finer
# than a millionth of a dollar, nothing at all, and a number too large to
# reckon with, for which `dollars_to_micro` raises no `ValueError` but an
# overflow.
NO_AMOUNTS = ("a lot", "-1", "1.0000001", "", "1e1000000")


def code(inbox: Inbox, *arguments: str) -> Ran:
    """`code_invoice_emails` for the inbox's company, as manage.py runs it."""
    return manage("code_invoice_emails", "--company", str(inbox.company_id), *arguments)


def the_api(monkeypatch: pytest.MonkeyPatch, inbox: Inbox) -> CannedTransport:
    """A transport in the provider's place, handed to the real model: it
    answers every request with a coding that is right for an email of the
    inbox, and keeps what it was sent. Nothing leaves the process."""
    transport = CannedTransport(message(inbox.coded().model_dump()))
    monkeypatch.setattr(model_module, "testing_transport", transport)
    return transport


def ledger_lines(files: AgentFiles, kind: str) -> list[dict[str, Any]]:
    """The lines of one kind that the spend ledger holds, in order."""
    return [line for line in jsonl(files.spend_ledger) if line["type"] == kind]


def past_the_limit(amount: int, run: int, limit: int) -> str:
    """The guard's own line for an attempt that would take a run past its
    limit: what the attempt can cost, what the run counts as spent and the
    limit, each in millionths of a dollar."""
    return (
        f"an attempt that can cost {micro_to_dollars(amount)} dollars would take "
        f"this run, at {micro_to_dollars(run)}, past its limit of "
        f"{micro_to_dollars(limit)}"
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_max_usd_stops_the_run_at_the_reservation_that_would_pass_it(
    inbox: Inbox, files: AgentFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=`code_invoice_emails --max-usd` with a real model hands the
    guard the run's own limit: the run stops at the reservation that would
    pass it, exits 1 with the guard's one line, and the emails before it
    are coded (criterion 6 of docs/specs/s2-work-on-temporal.md);
    fails_when=the run goes on past its limit, by one request or to the
    last email; a `reserved` line is written for the refused attempt, or
    its request is sent; the email before it has no coding; the command
    exits 0 or says anything but the guard's line; a limit with room to
    spare stops a run; or the lock is kept;
    no_claim=a transport that answers from canned replies; nothing is
    sent. What an attempt reserves and what a reply cost are read from the
    ledger and not worked out here. The limit is one attempt's
    reservation, which admits one call and no second, since a settled
    call counts at its cost.
    """
    first, second, third = inbox.take_in(), inbox.take_in(), inbox.take_in()
    transport = the_api(monkeypatch, inbox)

    # A limit with room to spare lets a run through.
    ran = code(inbox, "--model", MODEL, "--limit", "1", "--max-usd", "5")
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        f"{first}: proposed, proposal {proposal_of(first).id}",
        "1 emails: 1 proposed, 0 need a person, 0 left uncoded, 0 already coded",
    ]
    (one,) = ledger_lines(files, "reserved")
    amount = one["amount_microusd"]

    # The run's limit is now what one attempt reserves, to the millionth:
    # the second email's attempt fits under it, and what its reply cost and
    # the third email's attempt come to pass it.
    stopped = code(inbox, "--model", MODEL, "--max-usd", micro_to_dollars(amount))

    assert stopped.exit_code == 1, stopped.output
    lines = jsonl(files.spend_ledger)
    assert [line["type"] for line in lines] == ["reserved", "settled"] * 2
    reserved, settled = lines[2:]
    # The run's one reservation is no more than its limit.
    assert reserved["for"] == {"email": str(second)}
    assert reserved["amount_microusd"] == amount
    cost = settled["cost_microusd"]
    assert 0 < cost < amount
    assert stopped.output == (
        f"{second}: proposed, proposal {proposal_of(second).id}\n"
        + past_the_limit(amount, cost, amount)
    )
    # No request was sent for the attempt that was refused, and the email
    # it was for has no coding.
    assert len(transport.requests) == 2
    assert not InvoiceCoding.objects.filter(email_id=third).exists()
    assert [line["kind"] for line in jsonl(files.runs_record)] == ["inbox"] * 2

    # The lock was given back, and a later run takes the third email up.
    later = code(inbox, "--model", MODEL, "--max-usd", "5")
    assert later.exit_code == 0, later.output
    assert later.output.splitlines() == [
        f"{third}: proposed, proposal {proposal_of(third).id}",
        "1 emails: 1 proposed, 0 need a person, 0 left uncoded, 0 already coded",
    ]
    assert len(transport.requests) == 3


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_without_max_usd_a_run_has_no_limit_of_its_own(
    inbox: Inbox, files: AgentFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=without `--max-usd` the command is as it was before it took
    the argument: it prints and reserves the same, and a run of two emails
    calls for both, though their reservations pass an amount that
    `--max-usd` would have stopped the run at;
    fails_when=a run with no `--max-usd` is refused, or stopped by a limit
    of its own; an email of it is not coded; a line it prints, a line of
    the ledger or the line of the record is another; or what the first
    reply cost and the second attempt's reservation do not pass the first
    attempt's reservation;
    no_claim=that `--max-usd` at that amount stops such a run at its second
    email is shown by the test before this one, which runs it. The limit
    of HA_MODEL_SPEND_LIMIT_USD stands over the run as it did.
    """
    first, second = inbox.take_in(), inbox.take_in()
    transport = the_api(monkeypatch, inbox)

    ran = code(inbox, "--model", MODEL)

    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        f"{first}: proposed, proposal {proposal_of(first).id}",
        f"{second}: proposed, proposal {proposal_of(second).id}",
        "2 emails: 2 proposed, 0 need a person, 0 left uncoded, 0 already coded",
    ]
    assert len(transport.requests) == 2
    lines = jsonl(files.spend_ledger)
    assert [line["type"] for line in lines] == ["reserved", "settled"] * 2
    assert [line["for"] for line in ledger_lines(files, "reserved")] == [
        {"email": str(first)},
        {"email": str(second)},
    ]
    # With the first attempt's reservation as its limit the run would have
    # stopped at the second email: what the first reply cost and the second
    # attempt's reservation pass it, which is what the guard refuses by.
    limit = lines[0]["amount_microusd"]
    assert lines[1]["cost_microusd"] + lines[2]["amount_microusd"] > limit
    # The record's one line is as it was.
    (line,) = jsonl(files.runs_record)
    assert line == {
        "kind": "inbox",
        "at": line["at"],
        "model": MODEL,
        "prompt_version": CURRENT_PROMPT.version,
    }


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_an_amount_that_is_none_is_refused_before_anything_is_looked_for(
    inbox: Inbox, files: AgentFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=`--max-usd` is read before anything is looked for: an
    amount that is none is refused with one line that begins `--max-usd:`,
    with a real model and with the stand-in, whether an email waits or not;
    fails_when=words, an amount below nothing, one finer than a millionth
    of a dollar, an empty one or a number too large to reckon with is
    taken as a limit or as no limit, or ends the command with an exception
    that is no `CommandError`; the command says "no email to code" for
    such an amount where none waits; or a refused call sends a request,
    codes an email, takes the lock or writes a line of the record or of
    the ledger;
    no_claim=the words after `--max-usd:` are `dollars_to_micro`'s, and
    the command's own for the number too large, and are not held here.
    """
    transport = the_api(monkeypatch, inbox)

    def each_is_refused() -> None:
        for model in (MODEL, "stand-in"):
            for amount in NO_AMOUNTS:
                ran = code(inbox, "--model", model, "--max-usd", amount)
                said = (model, amount, ran.output)
                assert ran.exit_code == 1, said
                assert ran.output.startswith("--max-usd: "), said
                assert "\n" not in ran.output, said

    # With no email to code: the amount is read before the emails are
    # looked for.
    each_is_refused()
    # And with one that waits, which stays as it is.
    email_id = inbox.take_in()
    each_is_refused()
    assert transport.requests == []
    assert not InvoiceCoding.objects.filter(email_id=email_id).exists()
    assert nothing_was_spent(files)


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_max_usd_0_reserves_nothing_and_makes_no_call(
    inbox: Inbox, files: AgentFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=`--max-usd 0` is a limit of nothing and not the lack of
    one: with a real model the guard refuses the first attempt, so nothing
    is reserved and no request is sent, and the command exits 1 with the
    guard's line;
    fails_when=a limit of 0 is taken as no limit, a `reserved` line is
    written, a request is sent, the email is coded, the command exits 0
    or says anything but the guard's line, or the lock is kept;
    no_claim=the run made ready before the guard refused: it took the
    lock, made the ledger and added its line to the record, as a run that
    stops before its first call does. What the refused attempt could cost
    is read from the next run's reservation.
    """
    email_id = inbox.take_in()
    transport = the_api(monkeypatch, inbox)

    ran = code(inbox, "--model", MODEL, "--max-usd", "0")

    assert ran.exit_code == 1, ran.output
    assert transport.requests == []
    assert jsonl(files.spend_ledger) == []
    assert not InvoiceCoding.objects.filter(email_id=email_id).exists()
    assert [line["kind"] for line in jsonl(files.runs_record)] == ["inbox"]

    # The lock was given back: a run with room for the call makes it, and
    # what it reserves is what the refused attempt could cost.
    again = code(inbox, "--model", MODEL, "--max-usd", "5")
    assert again.exit_code == 0, again.output
    (reserved,) = ledger_lines(files, "reserved")
    assert ran.output == past_the_limit(reserved["amount_microusd"], 0, 0)
    assert len(transport.requests) == 1


@pytest.mark.django_db
def test_max_usd_changes_nothing_with_the_stand_in(
    inbox: Inbox, files: AgentFiles
) -> None:
    """protects=with the stand-in `--max-usd` changes nothing: the command
    codes and prints the same with it and without it, also at a limit of
    nothing, and takes no lock, keeps no ledger and adds no line to the
    record;
    fails_when=the stand-in's run is refused or stopped by `--max-usd`, an
    email of it is coded another way, a line it prints differs but for the
    ids, or a lock, a ledger or a line of the record is written;
    no_claim=two pairs of emails that differ in their invoice numbers
    alone, one pair for each run.
    """

    def pair() -> tuple[UUID, UUID]:
        return inbox.take_in(), inbox.take_in(bill_to="Property Manager")

    def said(plain: UUID, nobody: UUID) -> list[str]:
        return [
            f"{plain}: proposed, proposal {proposal_of(plain).id}",
            f"{nobody}: needs a person (declined): {NO_ASSOCIATION}",
            "2 emails: 1 proposed, 1 need a person, 0 left uncoded, 0 already coded",
        ]

    emails = pair()
    without = code(inbox, "--model", "stand-in")
    assert without.exit_code == 0, without.output
    assert without.output.splitlines() == said(*emails)

    twins = pair()
    with_it = code(inbox, "--model", "stand-in", "--max-usd", "0")
    assert with_it.exit_code == 0, with_it.output
    assert with_it.output.splitlines() == said(*twins)
    assert nothing_was_spent(files)
