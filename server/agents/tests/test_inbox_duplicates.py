"""The one rule of a possible duplicate, and the pair a person called
different (I2-13, I2-14 of docs/specs/i2-a-next-step-in-the-inbox.md).

Two emails of a company are a pair when both name an invoice number, the
numbers are equal character for character, and the senders' addresses are
equal. The rule is `agents/duplicates.py`, it reads the stored sender and
the stored body and nothing a model said, and the mark it gives warns and
refuses nothing. Every test here is rolled back.
"""

import ast
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

import agents.commands
import ledger.commands
from agents import duplicates
from agents.duplicates import (
    are_a_pair,
    invoice_number,
    is_pair,
    names,
    same_letter,
    sender_pattern,
)
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import DifferentInvoices, InboundEmail, InvoiceCoding
from agents.tests.support import Inbox, ScriptedInvoiceModel, plain_body
from agents.tests.test_inbox_by_hand import (
    bill_payload,
    record_by_hand,
    record_under_key,
    refused,
    set_email_aside,
)
from conftest import ApiClient, TwoCompanies, executed, run_command, staff_actor
from tenancy.context import set_company

LIST = "/api/invoice-emails"
DIFFERENT = "mark_emails_different"


def _listed(client: ApiClient, limit: int = 5) -> dict[str, list[str]]:
    """Every email of the list, read one page of `limit` at a time, with
    the ids of its possible duplicates in the order the row gives them."""
    found: dict[str, list[str]] = {}
    cursor = None
    for _ in range(100):
        query: dict[str, Any] = {"limit": limit}
        if cursor is not None:
            query["cursor"] = cursor
        response = client.get(LIST, query)
        assert response.status_code == 200, response.content
        page = response.json()
        for item in page["items"]:
            assert "duplicate_details" not in item
            found[item["id"]] = [other["id"] for other in item["possible_duplicates"]]
        cursor = page["next_cursor"]
        if cursor is None:
            return found
    raise AssertionError("the list did not end")


def _opened(client: ApiClient, email_id: UUID) -> list[str]:
    """The ids of the possible duplicates the reading of one email gives."""
    response = client.get(f"{LIST}/{email_id}")
    assert response.status_code == 200, response.content
    body = response.json()
    assert "possible_duplicates" not in body
    return [detail["email"]["id"] for detail in body["duplicate_details"]]


def _by_the_rule() -> dict[str, set[str]]:
    """The pairs of the company that is set, by the rule asked of every
    email with every other, less the pairs a person called different."""
    emails = list(InboundEmail.objects.values_list("id", "from_address", "body"))
    different = set(
        DifferentInvoices.objects.values_list("first_email_id", "second_email_id")
    )
    pairs: dict[str, set[str]] = {str(email_id): set() for email_id, _, _ in emails}
    for one, one_sender, one_body in emails:
        for other, other_sender, other_body in emails:
            if one == other or (min(one, other), max(one, other)) in different:
                continue
            if is_pair(names(one_sender, one_body), names(other_sender, other_body)):
                pairs[str(one)].add(str(other))
    return pairs


# --- I2-13: the rule ------------------------------------------------------------


def test_the_number_an_email_names() -> None:
    """protects=I2-13: the invoice number an email names is read one way,
    from the first line of its body that begins `Invoice number:`;
    fails_when=the number is not the line's rest with the white space at
    its two ends removed; the second such line is read and not the first;
    or a number is read from a body with no such line, from the label
    with nothing after it, from the label in small letters, or from a
    line that only holds the label, as "Our Invoice number: 7";
    no_claim=hand-written bodies; a line is what stands between two line
    feeds.
    """
    assert invoice_number("Invoice number: 7") == "7"
    assert invoice_number("Bill to: A\nInvoice number:  INV-9 \t\nAmount") == "INV-9"
    assert invoice_number("Invoice number:INV 9 A") == "INV 9 A"
    # A carriage return before the line feed is white space at the end.
    assert invoice_number("Invoice number: 7\r\nInvoice date: x") == "7"
    # The first such line of two, also where it names nothing.
    assert invoice_number("Invoice number: A\nInvoice number: B") == "A"
    assert invoice_number("Invoice number:\nInvoice number: B") is None
    for body in (
        "An invoice for work done.",
        "Invoice number:",
        "Invoice number:   ",
        "invoice number: 7",
        "INVOICE NUMBER: 7",
        "Our Invoice number: 7",
        " Invoice number: 7",
        "Invoice number 7",
        "Invoice no: 7",
    ):
        assert invoice_number(body) is None, body
    # The number is kept as written: no case is changed.
    assert invoice_number("Invoice number: Ab-1") == "Ab-1"


def test_two_emails_are_a_pair_by_the_senders_address_and_the_number() -> None:
    """protects=I2-13: two emails are a pair exactly when both name a
    number, the numbers are equal character for character, and the
    senders' addresses are equal, whatever the display name and the
    letter case of the address;
    fails_when=the rule compares the whole sender, display name and all,
    or the address with its case; it marks two senders with one number, or
    two numbers that differ by one character or by letter case; or it
    marks an email that names no number;
    no_claim=the rule alone, on hand-written senders and bodies; what the
    readings do with it is held below.
    """

    def named(sender: str, number: str | None) -> Any:
        body = "No number here" if number is None else f"Invoice number: {number}"
        return names(sender, body)

    one = named("Greenway Lawn Care <greenway-billing@example.com>", "GW-1")
    assert one == ("greenway-billing@example.com", "GW-1")
    # The same address: with another display name, with none, in capitals,
    # and with white space inside the brackets.
    for sender in (
        "Accounts <greenway-billing@example.com>",
        "greenway-billing@example.com",
        "GREENWAY LAWN <Greenway-Billing@Example.COM>",
        "Greenway <  greenway-billing@example.com >",
    ):
        assert is_pair(one, named(sender, "GW-1")), sender
    # Another sender with the same number, and the same display name.
    for sender in (
        "Greenway Lawn Care <other-billing@example.com>",
        "Greenway Lawn Care <greenway-billing@example.org>",
        "greenway-billing@example.com.invalid",
    ):
        assert not is_pair(one, named(sender, "GW-1")), sender
    # Another number: by one character, by letter case, by a space inside.
    for number in ("GW-2", "GW-10", "gw-1", "GW -1", "GW-1."):
        assert not is_pair(
            one, named("Greenway Lawn Care <greenway-billing@example.com>", number)
        ), number
    # An email that names no number is in no pair, also with another that
    # names none.
    nothing = named("Greenway Lawn Care <greenway-billing@example.com>", None)
    assert nothing is None
    assert not is_pair(one, nothing)
    assert not is_pair(nothing, one)
    assert not is_pair(nothing, nothing)


def test_the_databases_first_reading_is_never_narrower_than_the_rule() -> None:
    """protects=I2-13: the pattern the database is asked with finds every
    sender the rule would call equal, so the first reading can never leave
    a pair out;
    fails_when=a character Python writes in lower case as a letter or a
    sign of the plain alphabet is not among those the pattern lets stand
    for it, as the Kelvin sign for `k`; a sign that means more than itself
    to PostgreSQL is not written as itself; or a pattern is written for an
    address that holds anything but printable characters of the plain
    alphabet;
    no_claim=every character Python knows, each alone; the pattern is read
    here as text, and asked of the database in the test below.
    """
    for point in range(0x110000):
        character = chr(point)
        lowered = character.lower()
        if not lowered.isascii():
            continue
        # One character, and one the pattern lets stand for it.
        assert len(lowered) == 1, hex(point)
        if lowered.isalpha():
            assert character in same_letter(lowered), hex(point)
        else:
            assert character == lowered, hex(point)
    assert same_letter("k") == "kKK"
    assert same_letter("a") == "aA"

    assert sender_pattern("ab-1@x.com") == r"[aA][bB]-1@[xX]\.[cC][oO][mM]"
    assert sender_pattern("a+b(c)[d]{e}^$|*?\\") == (
        r"[aA]\+[bB]\([cC]\)\[[dD]\]\{[eE]\}\^\$\|\*\?" + "\\\\"
    )
    assert sender_pattern("") == ""
    # No pattern: the senders are then not narrowed at all.
    for address in ("büro@example.com", "tab\there@example.com", "K@x.com"):
        assert sender_pattern(address) is None, address


@pytest.mark.django_db
def test_the_readings_give_the_pairs_the_rule_gives(
    inbox: Inbox, two_companies: TwoCompanies
) -> None:
    """protects=I2-13 and work rule 7: a row of the list and an opened
    email name exactly the emails the rule gives, oldest first, however
    the list is paged, and nothing of another company;
    fails_when=for twelve emails of three senders and four numbers, read
    in pages of five, a row's possible duplicates are not the pairs the
    rule gives when it is asked of every email of the company with every
    other: as when the database's first reading compares the sender as
    written, or with its case, and loses a pair whose two emails stand on
    different pages; the reading of one email gives others than its row;
    three emails of one sender and one number are not three pairs, oldest
    first; or another company's email of the same sender and number is in
    a pair;
    no_claim=emails taken in by a command; each sender is written with
    two display names and in two letter cases, so that the two of a pair
    differ in both.
    """
    client = inbox.world.client("read_only")
    addresses = [f"billing-{sender}@vendor{sender}.example.com" for sender in range(3)]
    numbers = ["INV-100", "INV-101", "INV-1000", "inv-100"]
    taken: list[UUID] = []
    # The first six, each with a sender and a number of its own; then the
    # same six again, each sender under another display name and in
    # capitals. So the two of a pair are six emails apart, on two pages.
    for position in range(12):
        sender, number = position % 3, numbers[position % 6 % 4]
        written = (
            f"Vendor {sender} <{addresses[sender]}>"
            if position < 6
            else f"ACCOUNTS RECEIVABLE <{addresses[sender].upper()}>"
        )
        taken.append(
            inbox.take_in(
                source_key=f"pairs:{position}",
                from_address=written,
                subject=f"Statement {position}",
                body=plain_body(inbox.association_name, number),
            )
        )
    expected = {
        str(taken[position]): [str(taken[(position + 6) % 12])]
        for position in range(12)
    }

    listed = _listed(client)
    by_rule = _by_the_rule()

    assert {email_id: set(others) for email_id, others in listed.items()} == by_rule
    for email_id, others in expected.items():
        assert listed[email_id] == others, email_id
    # The fixture's two were called different, and name no other.
    for of_fixture in (
        inbox.world.company.email_id,
        inbox.world.company.set_aside_email_id,
    ):
        assert listed[str(of_fixture)] == []
    # A page of any length gives the same.
    assert _listed(client, limit=1) == listed
    assert _listed(client, limit=200) == listed
    # And so does the reading of each email.
    for one in taken:
        assert _opened(client, one) == listed[str(one)], one

    # A third of one sender and one number: three pairs, each row naming
    # the two others, oldest first.
    third = inbox.take_in(
        source_key="pairs:third",
        from_address=addresses[0],
        subject="Statement, sent a third time",
        body=f"Invoice number: {numbers[0]}",
    )
    trio = [str(taken[0]), str(taken[6]), str(third)]
    listed = _listed(client)
    for email_id in trio:
        assert listed[email_id] == [other for other in trio if other != email_id]
        assert _opened(client, UUID(email_id)) == listed[email_id]
    assert {email_id: set(others) for email_id, others in listed.items()} == (
        _by_the_rule()
    )

    # Another company's email with the same sender and number is in no
    # pair: neither company's readings name the other's email.
    b = two_companies.b
    set_company(b.id)
    theirs = executed(
        "receive_invoice_email",
        {
            "source_key": "pairs:theirs",
            "received_date": "2025-03-10",
            "from_address": addresses[0],
            "subject": "Statement of another company",
            "body": f"Invoice number: {numbers[0]}",
        },
        staff_actor(b.admin_id),
    )["email_id"]
    other_client = ApiClient()
    assert other_client.login(b.admin_email).status_code == 200
    assert _listed(other_client)[theirs] == []
    assert _opened(other_client, UUID(theirs)) == []
    set_company(inbox.company_id)
    assert _listed(client) == listed
    assert theirs not in {other for others in listed.values() for other in others}


@pytest.mark.django_db
def test_the_first_reading_finds_senders_and_numbers_written_oddly(
    inbox: Inbox,
) -> None:
    """protects=I2-13: the pairs the readings give are the rule's also
    where a sender or a number holds a character that means something to
    the database's own matching;
    fails_when=a pair is lost whose sender is written with the Kelvin
    sign for a `k`, with a letter outside the plain alphabet, or with
    signs a pattern reads as more than themselves; or whose number holds
    `%`, `_` or a backslash; or two emails are marked whose numbers only
    match as a pattern;
    no_claim=five pairs and two emails that are no pair, taken in by a
    command, read through the list one email to a page.
    """
    client = inbox.world.client("read_only")

    def taken(key: str, sender: str, number: str) -> str:
        return str(
            inbox.take_in(
                source_key=f"odd:{key}",
                from_address=sender,
                subject=f"Odd {key}",
                body=f"Invoice number: {number}",
            )
        )

    pairs = [
        # The Kelvin sign is a `k` in lower case.
        (
            taken("kelvin-1", "oak-billing@example.com", "K-1"),
            taken("kelvin-2", "OAK-BILLING@EXAMPLE.COM", "K-1"),
        ),
        # A letter outside the plain alphabet: no pattern is written.
        (
            taken("umlaut-1", "Büro <büro@example.com>", "U-1"),
            taken("umlaut-2", "BÜRO@EXAMPLE.COM", "U-1"),
        ),
        # Signs a pattern reads as more than themselves: left as they are,
        # each would keep the pattern from finding the sender.
        (
            taken("signs-1", "first+last@example.com", "S-1"),
            taken("signs-2", "Signs <FIRST+LAST@EXAMPLE.COM>", "S-1"),
        ),
        (
            taken("signs-3", "pay^roll$1*2?[x]{3}\\y(z)|w@example.com", "S-2"),
            taken("signs-4", "PAY^ROLL$1*2?[X]{3}\\Y(Z)|W@EXAMPLE.COM", "S-2"),
        ),
        # A number with the signs of the database's other matching.
        (
            taken("percent-1", "numbers@example.com", "50%_off\\1"),
            taken("percent-2", "NUMBERS@example.com", "50%_off\\1"),
        ),
    ]
    # No pair: a sender that only matches as a pattern, and a number that
    # only matches as one.
    alone = [
        taken("signs-5", "firstXlast@example.com", "S-1"),
        taken("percent-3", "numbers@example.com", "50x1off\\1"),
    ]

    # One email to a page: each pair is found by its own email's sender
    # and number alone.
    listed = _listed(client, limit=1)

    for one, other in pairs:
        assert listed[one] == [other], one
        assert listed[other] == [one], other
    for email_id in alone:
        assert listed[email_id] == [], email_id
    assert {email_id: set(others) for email_id, others in listed.items()} == (
        _by_the_rule()
    )
    assert _listed(client, limit=200) == listed


@pytest.mark.django_db
def test_the_rule_reads_no_proposal(inbox: Inbox) -> None:
    """protects=I2-13 and rule 7 of the piece: the mark is worked out from
    what is stored of an email, its sender and its body, and from nothing
    a model said;
    fails_when=two emails of one sender and one number are no pair once
    the coding of one names another number in its proposal; or an email of
    another sender is in a pair because its coding's proposal names the
    number;
    no_claim=two codings by a scripted model, whose answers name a number
    the body does not hold.
    """
    client = inbox.world.client("read_only")
    one = inbox.take_in(number="GW-77")
    other = inbox.take_in(number="GW-77", source_key="test:GW-77:again")
    stranger = inbox.take_in(
        number="GW-78", from_address="Lakeside Supply Co. <lakeside@example.com>"
    )
    # The agent reads another number than the body's for the first, and
    # the first one's number for the stranger's email.
    code_emails(
        inbox.company_id,
        [one],
        ScriptedInvoiceModel(inbox.coded(invoice_number="GW-99")),
    )
    code_emails(
        inbox.company_id,
        [stranger],
        ScriptedInvoiceModel(inbox.coded(invoice_number="GW-77")),
    )
    payloads = {
        coding.email_id: coding.proposal.payload["invoice_number"]
        for coding in InvoiceCoding.objects.filter(
            email_id__in=[one, stranger]
        ).select_related("proposal")
        if coding.proposal is not None
    }
    assert payloads == {one: "GW-99", stranger: "GW-77"}

    listed = _listed(client)

    assert listed[str(one)] == [str(other)]
    assert listed[str(other)] == [str(one)]
    assert listed[str(stranger)] == []
    assert are_a_pair(one, other) is True
    assert are_a_pair(one, stranger) is False


# --- I2-14: the mark, taken away for good -----------------------------------------


@pytest.mark.django_db
def test_two_emails_called_different_name_each_other_no_more(inbox: Inbox) -> None:
    """protects=I2-14: once a person has said that two emails are
    different invoices, neither names the other again, and a third email
    of the same sender and number is still marked with each;
    fails_when=the row does not hold the smaller id first, whichever of
    the two is named first; one of the two still names the other, in the
    list or opened, as when the pair is looked up from one side only; a
    third email taken in afterwards is not a pair with each of the two, or
    the first two are marked again; the same pair is recorded a second
    time, in either order; one id twice is taken; or two emails that are
    no pair are taken;
    no_claim=two pairs, each named in one of the two orders; calls one
    after another.
    """
    world = inbox.world
    manager = world.actors["manager"]
    manager_id = world.staff_ids["manager"]
    client = world.client("read_only")

    def pair(number: str) -> tuple[UUID, UUID]:
        one = inbox.take_in(number=number)
        other = inbox.take_in(number=number, source_key=f"test:{number}:again")
        assert one < other
        return one, other

    first, second = pair("GW-D1")
    third, fourth = pair("GW-D2")
    listed = _listed(client)
    assert listed[str(first)] == [str(second)] and listed[str(second)] == [str(first)]

    # Named smaller first, and named larger first: one form in the row.
    done = executed(
        DIFFERENT, {"email_id": str(first), "other_email_id": str(second)}, manager
    )
    executed(
        DIFFERENT, {"email_id": str(fourth), "other_email_id": str(third)}, manager
    )
    rows = {
        (row.first_email_id, row.second_email_id): row
        for row in DifferentInvoices.objects.filter(first_email_id__in=[first, third])
    }
    assert set(rows) == {(first, second), (third, fourth)}
    assert str(rows[(first, second)].id) == done["different_invoices_id"]
    assert {row.staff_user_id for row in rows.values()} == {manager_id}

    # Neither names the other, in the list or opened, read from either
    # side.
    listed = _listed(client)
    for email_id in (first, second, third, fourth):
        assert listed[str(email_id)] == [], email_id
        assert _opened(client, email_id) == [], email_id

    # Again, in either order; one id twice; and two that are no pair.
    for one, other in ((first, second), (second, first), (third, fourth)):
        again = run_command(
            DIFFERENT, {"email_id": str(one), "other_email_id": str(other)}, manager
        )
        assert refused(again) == ("rejected_invalid", "already_different")
    twice = run_command(
        DIFFERENT, {"email_id": str(first), "other_email_id": str(first)}, manager
    )
    assert refused(twice) == ("rejected_invalid", "validation_error")
    for one, other in ((first, third), (fourth, second)):
        no_pair = run_command(
            DIFFERENT, {"email_id": str(one), "other_email_id": str(other)}, manager
        )
        assert refused(no_pair) == ("rejected_invalid", "not_a_pair")
    assert (
        DifferentInvoices.objects.filter(first_email_id__in=[first, third]).count() == 2
    )

    # A third email of the same sender and number, taken in afterwards: a
    # pair with each of the two, and the first two are still none.
    late = inbox.take_in(number="GW-D1", source_key="test:GW-D1:late")
    listed = _listed(client)
    assert listed[str(first)] == [str(late)]
    assert listed[str(second)] == [str(late)]
    assert listed[str(late)] == [str(first), str(second)]
    assert _opened(client, late) == [str(first), str(second)]
    assert _opened(client, first) == [str(late)]


@pytest.mark.django_db
def test_the_mark_refuses_nothing(inbox: Inbox) -> None:
    """protects=I2-14 and ledger rule 3: the mark warns and refuses
    nothing: the ledger's key on a vendor's invoice number is the only
    thing that refuses a second bill;
    fails_when=with the mark standing on two emails, the approval of one
    email's proposal is refused, a bill by hand from the other with
    another number is refused, or a bill by hand with the same vendor and
    number ends anything but `duplicate`;
    no_claim=two emails of one sender and one number, the first coded by
    the stand-in; the mark is read from the list before each call.
    """
    world = inbox.world
    manager = world.actors["manager"]
    client = world.client("read_only")
    coded = inbox.take_in(number="GW-M1")
    other = inbox.take_in(number="GW-M1", source_key="test:GW-M1:again")
    third = inbox.take_in(number="GW-M1", source_key="test:GW-M1:third")
    code_emails(inbox.company_id, [coded], StandInInvoiceModel())
    proposal_id = InvoiceCoding.objects.get(email_id=coded).proposal_id
    listed = _listed(client)
    assert listed[str(coded)] == [str(other), str(third)]

    approved = run_command(
        "approve_proposal", {"proposal_id": str(proposal_id)}, manager
    )
    assert approved.outcome == "executed", approved
    # The same vendor and the same number: refused by the ledger's key,
    # and by nothing of the mark. The key is then free.
    same = record_under_key(other, bill_payload(inbox, "GW-M1"), manager)
    assert refused(same) == ("rejected_invalid", "duplicate")
    # Another number: carried out, with the mark still standing.
    record_by_hand(inbox, other, manager, "GW-M1-B")
    set_email_aside(third, manager, "duplicate")
    listed = _listed(client)
    assert listed[str(other)] == [str(coded), str(third)]
    assert listed[str(coded)] == [str(other), str(third)]


@pytest.mark.django_db
def test_one_command_asks_the_rule_and_no_other(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=I2-14 and rule 7 of the piece: `mark_emails_different`
    asks the rule whether its two emails are a pair, and no other command
    reads it: the ledger's command never does;
    fails_when=with the rule's function replaced by one that calls no two
    emails a pair, `mark_emails_different` still takes a pair; or
    `record_vendor_invoice`, `approve_proposal`, `mark_email_recorded` or
    `mark_email_set_aside` ends otherwise than it ends with the rule as it
    is, as a setting aside that refuses an email with no possible
    duplicate; or a command module other than `mark_emails_different`
    imports the rule's module;
    no_claim=the function is replaced whole; what the real one gives is
    held by the tests above.
    """
    world = inbox.world
    manager = world.actors["manager"]

    def pair(number: str) -> tuple[UUID, UUID]:
        return (
            inbox.take_in(number=number),
            inbox.take_in(number=number, source_key=f"test:{number}:again"),
        )

    # With the rule as it is, a pair is taken.
    one, other = pair("GW-O1")
    executed(DIFFERENT, {"email_id": str(one), "other_email_id": str(other)}, manager)

    def ends() -> list[str]:
        """How the four other commands end, on emails of their own."""
        number = inbox.number()
        coded, by_hand = pair(number)
        aside = inbox.take_in(number=number, source_key=f"test:{number}:third")
        code_emails(inbox.company_id, [coded], StandInInvoiceModel())
        proposal_id = InvoiceCoding.objects.get(email_id=coded).proposal_id
        outcomes = [
            run_command("approve_proposal", {"proposal_id": str(proposal_id)}, manager),
            record_under_key(by_hand, bill_payload(inbox, f"{number}-B"), manager),
            run_command("mark_email_recorded", {"email_id": str(by_hand)}, manager),
            run_command(
                "mark_email_set_aside",
                {"email_id": str(aside), "reason": "duplicate", "note": None},
                manager,
            ),
        ]
        return [outcome.error_code or outcome.outcome for outcome in outcomes]

    as_it_is = ends()
    assert as_it_is == ["executed"] * 4

    monkeypatch.setattr(duplicates, "is_pair", lambda first, second: False)
    one, other = pair("GW-O2")
    refusal = run_command(
        DIFFERENT, {"email_id": str(one), "other_email_id": str(other)}, manager
    )
    assert refused(refusal) == ("rejected_invalid", "not_a_pair")
    assert not DifferentInvoices.objects.filter(first_email_id=min(one, other)).exists()
    assert ends() == as_it_is


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def test_no_other_command_imports_the_rule() -> None:
    """protects=I2-14 and rule 7 of the piece: of every command of the
    agents' app and of the ledger, `mark_emails_different` alone can ask
    the rule of a possible duplicate;
    fails_when=another command module imports `agents.duplicates`, or
    that one does not;
    no_claim=the import statements of the files, read as text.
    """
    importing = sorted(
        path.name
        for package in (agents.commands, ledger.commands)
        for path in Path(package.__file__ or "").parent.glob("*.py")
        if any(
            name == "agents.duplicates" or name.startswith("agents.duplicates.")
            for name in _imports(path)
        )
    )
    assert importing == ["mark_emails_different.py"]
