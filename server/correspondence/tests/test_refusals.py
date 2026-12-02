"""What `finalize_owner_reply` refuses (criterion 4 of
docs/specs/m4-2-1-owner-emails.md, the command's side): each of the ten
codes of its table in a test of its own, the earlier of two, an id of
another company, and the payload's own rules. Every test here is rolled
back.

A test of one refusal breaks that one thing, and then shows the same
reply carried out with the thing put right. A refused call ends
`rejected_invalid` with its code and its detail, says so in its audit
entry and stores nothing: `refused` of `commands_support.py` holds all of
it for every call here. The letter's reading of the same codes is another
file's.
"""

import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.actor import CommandContext
from actions.tests.world import World
from conftest import TwoCompanies, executed, run_command, staff_actor
from correspondence import rules
from correspondence.commands.finalize_owner_reply import FinalizeOwnerReply
from correspondence.models import OwnerEmailHandling, OwnerReply
from correspondence.tests.commands_support import (
    AMENDMENT,
    ANOTHER_DIGEST,
    DECLARATION,
    FINALIZE,
    REFUSALS_IN_ORDER,
    Desk,
    LongPapers,
    digest,
    ended,
    figure_line,
    home_with_no_books,
    long_papers,
    new_address,
    new_home,
    new_person,
    refused,
    section_line,
    text_of,
    twelve_answers,
)
from correspondence.tests.support import (
    correspondence_rows,
    database_day,
    figure,
    finalize_payload,
    part,
    receive,
    reply_body,
    section,
    set_aside,
)
from tenancy.context import set_company
from tenancy.models import Unit

THANKS = "Thank you for writing."


@pytest.fixture
def desk(world: World) -> Desk:
    return Desk(world)


def _label(unit_id: UUID) -> str:
    label: str = Unit.objects.values_list("label", flat=True).get(pk=unit_id)
    return label


def _pay(desk: Desk, unit_id: UUID, received_date: str, amount_cents: int) -> None:
    """Record a payment of a home, as the admin."""
    executed(
        "record_owner_payment",
        {
            "unit_id": str(unit_id),
            "received_date": received_date,
            "amount_cents": amount_cents,
            "method": "check",
            "reference": f"Made-up check {desk.world.number()}",
        },
        desk.world.admin,
    )


# --- 1. already_finished ---------------------------------------------------------


@pytest.mark.django_db
def test_an_email_that_is_finished_takes_no_reply(desk: Desk) -> None:
    """protects=criterion 4, the first refusal, `already_finished`, and
    owner email rule 1: an email is finished once, and a reply to one that
    has a handling is refused by the command itself;
    fails_when=a reply to an email that has a reply, or that was set
    aside, is carried out, or ends as anything but `rejected_invalid`
    with `already_finished`, as with `duplicate` where only a unique key
    stopped it, whoever sends it and whatever its parts; a refused call
    stores a reply or a handling; or the same payload is refused for an
    email that waits;
    no_claim=calls one after another in one transaction; two that overlap
    are in test_finished_once_real_commit.py.
    """
    company = desk.company
    body = reply_body(company, [part(THANKS)])
    other = reply_body(company, [part("We will look into it.")])
    accountant = desk.world.actors["accountant"]

    replied = desk.email()
    desk.carries_out(replied, body, digest(THANKS))
    aside = desk.email()
    assert set_aside(desk.manager, aside, "not_for_us").outcome == "executed"

    for email_id in (replied, aside):
        # The very payload that was carried out, and another reply with
        # its own letter's digest.
        desk.refuses(email_id, body, digest(THANKS), "already_finished")
        desk.refuses(
            email_id, other, digest("We will look into it."), "already_finished"
        )
        refused(
            FINALIZE,
            finalize_payload(email_id, body, digest(THANKS)),
            accountant,
            "already_finished",
        )
    assert OwnerReply.objects.filter(email_id=replied).count() == 1
    assert not OwnerReply.objects.filter(email_id=aside).exists()

    # The same payload for an email that waits is carried out.
    desk.carries_out(desk.email(), body, digest(THANKS))


# --- 2. wrong_association --------------------------------------------------------


@pytest.mark.django_db
def test_a_home_of_another_association_is_refused(desk: Desk) -> None:
    """protects=criterion 4, the second refusal, `wrong_association`: the
    home a reply names is a home of the association whose documents it
    cites, which the database holds as well, and the command refuses first;
    fails_when=a reply that names the sender's own home with another
    association of the company is carried out, or ends as anything but
    `rejected_invalid` with `wrong_association`, or stores a reply whose
    home is not of its association; or the same reply with the home's own
    association is refused;
    no_claim=the fixture's home `101`, of the first association, named
    with the second; the reply cites nothing, so its letter is the same
    under either association.
    """
    company = desk.company
    email_id = desk.email()
    first, second = company.association_ids
    wrong = reply_body(
        company, [part(THANKS)], association_id=second, unit_id=company.unit_ids[0]
    )
    desk.refuses(email_id, wrong, digest(THANKS), "wrong_association")

    right = {**wrong, "association_id": str(first)}
    reply = desk.carries_out(email_id, right, digest(THANKS))
    assert (reply.association_id, reply.unit_id) == (first, company.unit_ids[0])


# --- 3. not_the_senders_home -----------------------------------------------------


@pytest.mark.django_db
def test_a_home_the_sender_does_not_own_is_refused(desk: Desk) -> None:
    """protects=criterion 4, the third refusal, `not_the_senders_home`: a
    reply names a home only where the sender's address is on the record of
    a person who owns it today;
    fails_when=a reply that names a home of the reply's association that
    another person owns is carried out, or ends as anything but
    `rejected_invalid` with `not_the_senders_home`, also where it cites no
    figure; or the same reply with the sender's own home is refused;
    no_claim=a new home of the fixture's first association, owned by a
    person with another address; the other ways a home is not the
    sender's are in test_figures.py.
    """
    company, world = desk.company, desk.world
    email_id = desk.email()
    theirs = new_home(world, [new_person(world, new_address(world))])
    wrong = reply_body(company, [part(THANKS)], unit_id=theirs)
    desk.refuses(email_id, wrong, digest(THANKS), "not_the_senders_home")

    right = {**wrong, "unit_id": str(company.unit_ids[0])}
    reply = desk.carries_out(email_id, right, digest(THANKS))
    assert reply.unit_id == company.unit_ids[0]


# --- 4. figure_without_home ------------------------------------------------------


@pytest.mark.django_db
def test_a_figure_with_no_home_named_is_refused(desk: Desk) -> None:
    """protects=criterion 4, the fourth refusal, `figure_without_home`: a
    figure is of a home's account, so a reply that cites one names the
    home;
    fails_when=a reply that cites a figure and names no home is carried
    out, or ends as anything but `rejected_invalid` with
    `figure_without_home`, whichever part and source the figure stands
    in; or the same reply with the sender's home named is refused, or its
    letter is not the one written out here;
    no_claim=the fixture's home `101`, 15,000 cents ahead; the letter's
    day is the database's own.
    """
    company = desk.company
    email_id = desk.email()
    parts = [
        part("The community's name is set in the declaration."),
        part(
            "Your account is paid ahead.",
            section(company.document_id, "1"),
            figure("paid_ahead", "$150.00"),
        ),
    ]
    letter = (
        "The community's name is set in the declaration.\n"
        "\n"
        "Your account is paid ahead.\n"
        f"{section_line(DECLARATION, '1', 'Name')}\n"
        f"{figure_line('101', database_day(), 'paid_ahead', '$150.00')}"
    )
    no_home = reply_body(company, parts)
    desk.refuses(email_id, no_home, digest(letter), "figure_without_home")

    named = {**no_home, "unit_id": str(company.unit_ids[0])}
    assert desk.carries_out(email_id, named, digest(letter)).letter == letter


# --- 5. no_books -----------------------------------------------------------------


@pytest.mark.django_db
def test_a_figure_of_a_home_whose_association_has_no_books_is_refused(
    desk: Desk,
) -> None:
    """protects=criterion 4, the fifth refusal, `no_books`: a figure is
    cited only where the home's association has books to read it from;
    fails_when=a reply that cites a figure for the sender's own home of an
    association with no ledger is carried out, ends as anything but
    `rejected_invalid` with `no_books`, as with `unknown_source` or
    `figure_changed`, or ends `failed`; the same reply with no figure is
    refused; or, once the association has books, the very payload that
    was refused is not carried out;
    no_claim=a new association with one home, which the fixture's first
    person owns since 2024-01-01; its books are set up for 2025 with
    nothing in them, so the home owes nothing.
    """
    company, world = desk.company, desk.world
    association_id, unit_id = home_with_no_books(world, [company.person_ids[0]])
    label = _label(unit_id)
    parts = [part("Nothing is owed on your account.", figure("owed", "$0.00"))]
    body = reply_body(company, parts, association_id=association_id, unit_id=unit_id)
    letter = (
        "Nothing is owed on your account.\n"
        f"{figure_line(label, database_day(), 'owed', '$0.00')}"
    )
    refused_email = desk.email()
    desk.refuses(refused_email, body, digest(letter), "no_books")
    # Whatever the figure's name and value.
    for source in (figure("balance", "$0.00"), figure("owed", "none")):
        other = {**body, "parts": [part("Nothing is owed.", source)]}
        desk.refuses(refused_email, other, ANOTHER_DIGEST, "no_books")

    # With no figure the home is named all the same.
    plain = {**body, "parts": [part(THANKS)]}
    assert desk.carries_out(desk.email(), plain, digest(THANKS)).unit_id == unit_id

    # Once the association has books, the payload that was refused is
    # carried out as it is.
    executed(
        "set_up_ledger",
        {
            "association_id": str(association_id),
            "first_period": "2025-01",
            "opening_operating_cash_cents": 0,
            "opening_reserve_cash_cents": 0,
        },
        world.admin,
    )
    assert desk.carries_out(refused_email, body, digest(letter)).letter == letter


# --- 6. unknown_source -----------------------------------------------------------


@pytest.mark.django_db
def test_a_source_that_is_none_is_refused(
    desk: Desk, two_companies: TwoCompanies
) -> None:
    """protects=criterion 4, the sixth refusal, `unknown_source`, and
    owner email rule 5: a cited section is a section of a document of the
    reply's own association, and a cited figure is one of the six of the
    home's sheet;
    fails_when=a reply is carried out, or ends as anything but
    `rejected_invalid` with `unknown_source` and the detail `part 1,
    source 1`, that cites a section of a document of another association
    of the company, a section number the document does not hold, a
    document of another company, a document that exists nowhere, a figure
    of no name of the sheet, or a figure of the lender's data sheet; or
    the same reply with a source that exists is refused, or the other
    association's document cannot be cited in a reply for that
    association;
    no_claim=one source at fault at a time, in the first place of the
    first part; which part and source the detail names is the next test's.
    """
    company, world = desk.company, desk.world
    first, second = company.association_ids
    home = company.unit_ids[0]
    elsewhere = UUID(
        executed(
            "record_document",
            {
                "association_id": str(second),
                "kind": "rules",
                "title": "Rules of the Other Made-up Association",
                "effective_date": "2021-06-01",
                "sections": [{"number": "1", "heading": "Quiet", "body": "Be quiet."}],
            },
            world.admin,
        )["document_id"]
    )

    def body(source: dict[str, Any], **named: Any) -> dict[str, Any]:
        return reply_body(company, [part("It is written here.", source)], **named)

    email_id = desk.email()
    unknown = [
        body(section(elsewhere, "1")),
        body(section(company.document_id, "9")),
        body(section(company.document_id, "1.1")),
        body(section(company.amendment_id, "1")),
        body(section(two_companies.b.document_id, "1")),
        body(section(uuid4(), "1")),
        body(figure("balance", "$150.00"), unit_id=home),
        body(figure("units_total", "2"), unit_id=home),
        body(figure("Paid_ahead", "$150.00"), unit_id=home),
    ]
    for wrong in unknown:
        desk.refuses(
            email_id, wrong, ANOTHER_DIGEST, "unknown_source", "part 1, source 1"
        )

    # The other association's document is cited in a reply of its own
    # association, to the same sender.
    theirs = body(section(elsewhere, "1"), association_id=second)
    letter = (
        "It is written here.\n"
        f"{section_line('Rules of the Other Made-up Association', '1', 'Quiet')}"
    )
    assert desk.carries_out(desk.email(), theirs, digest(letter)).letter == letter
    # A section the declaration holds, and a figure of the sheet.
    right = body(section(company.document_id, "1"))
    letter = f"It is written here.\n{section_line(DECLARATION, '1', 'Name')}"
    assert desk.carries_out(email_id, right, digest(letter)).association_id == first
    right = body(figure("paid_ahead", "$150.00"), unit_id=home)
    letter = (
        "It is written here.\n"
        f"{figure_line('101', database_day(), 'paid_ahead', '$150.00')}"
    )
    assert desk.carries_out(desk.email(), right, digest(letter)).letter == letter


@pytest.mark.django_db
def test_the_detail_names_the_first_part_and_source_at_fault(desk: Desk) -> None:
    """protects=criterion 4 and "Commands": refusals 6 and 7 carry a
    detail that names the first part and source at fault, counted from 1,
    and nothing of the payload;
    fails_when=the detail of `unknown_source` or of `replaced_source`
    counts a part or a source from 0, names a later one at fault than the
    first, names the source's place among all the sources and not within
    its part, or holds a section's number, a figure's name, a document's
    id or a word of an answer; or the audit entry's detail is another;
    no_claim=replies of up to three parts, on the fixture's declaration,
    whose section 2 is replaced.
    """
    company = desk.company
    document_id = company.document_id
    home = company.unit_ids[0]
    good = section(document_id, "1")
    no_such_section = section(document_id, "Zed.77")
    no_such_figure = figure("secret_figure", "$123.45")
    replaced = section(document_id, "2")
    email_id = desk.email()

    cases: list[tuple[list[dict[str, Any]], str, str]] = [
        (
            [part("One.", good), part("Two.", no_such_section, good)],
            "unknown_source",
            "part 2, source 1",
        ),
        (
            [part("One.", good, good, no_such_figure), part("Two.", no_such_section)],
            "unknown_source",
            "part 1, source 3",
        ),
        (
            [
                part("One."),
                part("Two.", good, no_such_section),
                part("Three.", no_such_figure),
            ],
            "unknown_source",
            "part 2, source 2",
        ),
        (
            [part("One.", good), part("Two.", good, replaced)],
            "replaced_source",
            "part 2, source 2",
        ),
        (
            [
                part("One.", good, good),
                part("Two."),
                part("Three.", replaced, replaced),
            ],
            "replaced_source",
            "part 3, source 1",
        ),
    ]
    for parts, code, detail in cases:
        outcome = desk.refuses(
            email_id,
            reply_body(company, parts, unit_id=home),
            ANOTHER_DIGEST,
            code,
            detail,
        )
        assert outcome.detail is not None
        assert re.fullmatch(r"part [1-9][0-9]*, source [1-9][0-9]*", outcome.detail)
        for sent in ("Zed", "77", "secret", "123", str(document_id), "One", "Two"):
            assert sent not in outcome.detail


# --- 7. replaced_source ----------------------------------------------------------


@pytest.mark.django_db
def test_a_section_an_amendment_has_replaced_is_refused(desk: Desk) -> None:
    """protects=criterion 4, the seventh refusal, `replaced_source`, and
    questionnaire rule 4: a section an amendment has replaced is no source
    of a reply, also where it was in force when the letter was read;
    fails_when=a reply that cites section 2 of the fixture's declaration
    is carried out, or ends as anything but `rejected_invalid` with
    `replaced_source` and the detail `part 1, source 1`; the amendment's
    own section 2 is refused, or its letter is not the one written out
    here; or a reply whose letter was read while its section was in force
    is carried out after an amendment replaced that section;
    no_claim=the fixture's declaration and amendment, and one amendment
    more recorded here; which section is replaced is asked of the
    documents piece and not worked out here.
    """
    company, world = desk.company, desk.world
    email_id = desk.email()
    answer = "A home may keep a cat, a dog or a caged bird."
    old = reply_body(company, [part(answer, section(company.document_id, "2"))])
    letter = f"{answer}\n{section_line(AMENDMENT, '2', 'Pets')}"
    desk.refuses(email_id, old, digest(letter), "replaced_source", "part 1, source 1")

    new = reply_body(company, [part(answer, section(company.amendment_id, "2"))])
    assert desk.carries_out(email_id, new, digest(letter)).letter == letter

    # A section that is replaced after the letter was read.
    later = desk.email()
    named = reply_body(
        company, [part("It is called so.", section(company.document_id, "1"))]
    )
    read, read_digest = desk.letter(later, named)
    assert read == f"It is called so.\n{section_line(DECLARATION, '1', 'Name')}"
    executed(
        "record_document",
        {
            "association_id": str(company.association_ids[0]),
            "kind": "amendment",
            "title": f"Second Amendment to {DECLARATION}",
            "effective_date": "2024-01-01",
            "amends_document_id": str(company.document_id),
            "sections": [
                {"number": "1", "heading": "Name", "body": "It has another name."}
            ],
        },
        world.admin,
    )
    desk.refuses(later, named, read_digest, "replaced_source", "part 1, source 1")


# --- 8. figure_changed -----------------------------------------------------------


@pytest.mark.django_db
def test_a_figure_whose_value_is_not_the_sheets_is_refused(desk: Desk) -> None:
    """protects=criterion 4, the eighth refusal, `figure_changed`, and
    owner email rule 4: a cited figure's value is, to the letter, what the
    home's sheet gives when the reply is finalized;
    fails_when=a reply is carried out, or ends as anything but
    `rejected_invalid` with `figure_changed`, whose cited value is another
    amount, the amount written another way, another figure's value, or a
    value that was the sheet's until a payment was recorded; the refusal
    says which value the sheet holds; or the same reply with the sheet's
    values of now is refused, or stores another text or value than the
    sheet's;
    no_claim=the fixture's home `101`: 15,000 cents ahead, and 20,000
    once a payment of 5,000, dated 2025-03-05, is recorded here.
    """
    company = desk.company
    home = company.unit_ids[0]
    email_id = desk.email()

    def body(*sources: dict[str, Any]) -> dict[str, Any]:
        return reply_body(
            company, [part("Your account is paid ahead.", *sources)], unit_id=home
        )

    for name, value in (
        ("paid_ahead", "$151.00"),
        ("paid_ahead", "$150"),
        ("paid_ahead", "150.00"),
        ("paid_ahead", "$ 150.00"),
        ("paid_ahead", "$0.00"),
        ("owed", "$150.00"),
        ("latest_payment_day", "2025-01-10"),
        ("latest_payment_day", "January 10 2025"),
        ("latest_charge", "none"),
    ):
        outcome = desk.refuses(
            email_id, body(figure(name, value)), ANOTHER_DIGEST, "figure_changed"
        )
        assert outcome.detail == "figure_changed"

    # A value that is right until a payment is recorded.
    read = body(figure("paid_ahead", "$150.00"), figure("latest_payment", "$450.00"))
    letter, read_digest = desk.letter(email_id, read)
    today = database_day()
    assert letter == (
        "Your account is paid ahead.\n"
        f"{figure_line('101', today, 'paid_ahead', '$150.00')}\n"
        f"{figure_line('101', today, 'latest_payment', '$450.00')}"
    )
    _pay(desk, home, "2025-03-05", 5_000)
    desk.refuses(email_id, read, read_digest, "figure_changed")
    # One of the two put right is not enough, whichever of the two.
    for ahead, latest in (("$200.00", "$450.00"), ("$150.00", "$50.00")):
        half = body(figure("paid_ahead", ahead), figure("latest_payment", latest))
        desk.refuses(email_id, half, ANOTHER_DIGEST, "figure_changed")

    now = body(
        figure("paid_ahead", "$200.00"),
        figure("latest_payment", "$50.00"),
        figure("latest_payment_day", "March 5, 2025"),
    )
    letter = (
        "Your account is paid ahead.\n"
        f"{figure_line('101', today, 'paid_ahead', '$200.00')}\n"
        f"{figure_line('101', today, 'latest_payment', '$50.00')}\n"
        f"{figure_line('101', today, 'latest_payment_day', 'March 5, 2025')}"
    )
    reply = desk.carries_out(email_id, now, digest(letter))
    assert reply.letter == letter
    assert reply.parts[0]["sources"] == [
        {
            "kind": "figure",
            "figure": "paid_ahead",
            "text": "Amount paid ahead",
            "value": "$200.00",
        },
        {
            "kind": "figure",
            "figure": "latest_payment",
            "text": "Latest payment received",
            "value": "$50.00",
        },
        {
            "kind": "figure",
            "figure": "latest_payment_day",
            "text": "Day of the latest payment",
            "value": "March 5, 2025",
        },
    ]


# --- 9. letter_too_long ----------------------------------------------------------


@pytest.mark.django_db
def test_a_letter_past_sixty_thousand_characters_is_refused_and_is_no_failure(
    desk: Desk,
) -> None:
    """protects=criterion 4, the ninth refusal, `letter_too_long`: a
    letter is 1 to 60,000 characters, and one that would be longer is
    refused with its code, so a person is told why and the call does not
    end as a failure of the database's check;
    fails_when=a letter of 60,001 characters, or the longest a payload
    can make, is carried out, ends `failed`, or is refused with another
    code, `another_letter` among them for a digest that is not its own;
    a refused call stores a row; or a letter of exactly 60,000 characters
    is refused, or is stored cut or changed;
    no_claim=a document recorded here whose title and five headings are
    200 characters each, the most a document allows, and replies of
    twelve parts that each cite its five sections; the letters are
    written out by `LongPapers.letter`, apart from the product's code.
    """
    company, world = desk.company, desk.world
    papers = long_papers(world)
    email_id = desk.email()

    # The last answer is as long as makes the letter exactly 60,000
    # characters, and one character more makes it 60,001.
    exact, over = twelve_answers(2_885), twelve_answers(2_886)
    assert (len(papers.letter(exact)), len(papers.letter(over))) == (60_000, 60_001)
    # The longest a payload can make: twelve answers of 4,000 characters.
    most = twelve_answers(4_000, others=4_000)
    assert len(papers.letter(most)) == 73_402

    for answers in (over, most):
        body = reply_body(company, papers.parts(answers))
        for letter_sha256 in (digest(papers.letter(answers)), ANOTHER_DIGEST):
            outcome = desk.refuses(email_id, body, letter_sha256, "letter_too_long")
            assert outcome.outcome != "failed"
            assert outcome.detail == "letter_too_long"

    # Exactly 60,000 characters: carried out, and stored whole.
    reply = desk.carries_out(
        email_id,
        reply_body(company, papers.parts(exact)),
        digest(papers.letter(exact)),
    )
    assert reply.letter == papers.letter(exact)
    assert len(reply.letter) == 60_000


# --- 10. another_letter ----------------------------------------------------------


@pytest.mark.django_db
def test_a_digest_of_another_letter_is_refused(desk: Desk) -> None:
    """protects=criterion 4, the tenth refusal, `another_letter`, and
    owner email rule 5: a person finalizes the letter they read, so the
    command is handed that letter's SHA-256 and refuses another;
    fails_when=a reply is carried out, or ends as anything but
    `rejected_invalid` with `another_letter`, whose digest is of another
    text, of the letter before an answer was changed, of the letter with
    its two sources in the other order, of the same parts with no home
    named in the figure's line, or of the letter with a line end at its
    end; or the changed reply with its own letter's digest is refused;
    no_claim=the letters are written out here, for the fixture's home
    `101` on the database's day.
    """
    company = desk.company
    home = company.unit_ids[0]
    today = database_day()
    name = section(company.document_id, "1")
    ahead = figure("paid_ahead", "$150.00")
    name_line = section_line(DECLARATION, "1", "Name")
    ahead_line = figure_line("101", today, "paid_ahead", "$150.00")
    email_id = desk.email()

    before = reply_body(
        company, [part("You are paid ahead.", name, ahead)], unit_id=home
    )
    letter_before = f"You are paid ahead.\n{name_line}\n{ahead_line}"
    after = reply_body(
        company, [part("You are paid ahead, thank you.", name, ahead)], unit_id=home
    )
    letter_after = f"You are paid ahead, thank you.\n{name_line}\n{ahead_line}"
    # The reading gives the letters written out here.
    assert desk.letter(email_id, before) == (letter_before, digest(letter_before))
    assert desk.letter(email_id, after) == (letter_after, digest(letter_after))

    for letter_sha256 in (
        ANOTHER_DIGEST,
        "0" * 64,
        # The letter before the answer was changed.
        digest(letter_before),
        # The sources in the other order.
        digest(f"You are paid ahead, thank you.\n{ahead_line}\n{name_line}"),
        # A line end at the letter's end, and the letter as bytes of
        # another encoding.
        digest(f"{letter_after}\n"),
        digest(letter_after.replace("\n", "\r\n")),
    ):
        outcome = desk.refuses(email_id, after, letter_sha256, "another_letter")
        assert outcome.detail == "another_letter"

    assert desk.carries_out(email_id, after, digest(letter_after)).letter == (
        letter_after
    )


# --- The earlier of two ----------------------------------------------------------


def test_the_nine_of_the_one_function_are_the_tables_first_nine() -> None:
    """protects="Commands": the nine refusals `reply_draft` gives are the
    first nine of the spec's table, in its order, and the tenth is the
    handler's own;
    fails_when=`REFUSALS` of `correspondence/rules.py` holds another
    code, another order or the tenth;
    no_claim=the tuple alone; that the function tries them in that order
    is the next test's.
    """
    assert REFUSALS_IN_ORDER[:9] == rules.REFUSALS
    assert REFUSALS_IN_ORDER[9] == "another_letter"
    assert len(set(REFUSALS_IN_ORDER)) == 10


@dataclass
class Reply:
    """A reply that would be carried out as it stands, which a test breaks
    in one way or in two: a new email of the owner of `101`, the fixture's
    first association, that home, and one part that cites nothing."""

    desk: Desk
    email_id: UUID = field(init=False)
    # The association whose documents the reply cites, and the one the
    # home is a home of.
    association_id: UUID = field(init=False)
    home_association_id: UUID = field(init=False)
    unit_id: UUID | None = field(init=False)
    parts: list[dict[str, Any]] = field(init=False)
    # The letter as a test can write it, or None once a source is at
    # fault: such a reply has no letter, and so no digest that is right.
    letter: str | None = THANKS
    another_digest: bool = False
    papers: LongPapers | None = None
    # Where a source at fault stands: its part and its place in the part,
    # from 1, by the refusal's code.
    at: dict[str, tuple[int, int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        company = self.desk.company
        self.email_id = self.desk.email()
        self.association_id = self.home_association_id = company.association_ids[0]
        self.unit_id = company.unit_ids[0]
        self.parts = [part(THANKS)]

    def cite(self, code: str, source: dict[str, Any]) -> None:
        """Add a source that is at fault: in a part of its own, or, where
        the reply already holds its twelve parts, in the last place of the
        last part."""
        if self.papers is None:
            self.parts.append(part("More is written here.", source))
            self.at[code] = (len(self.parts), 1)
        else:
            self.parts[-1]["sources"][-1] = source
            self.at[code] = (len(self.parts), len(self.parts[-1]["sources"]))
        self.letter = None

    def body(self) -> dict[str, Any]:
        return reply_body(
            self.desk.company,
            self.parts,
            association_id=self.association_id,
            unit_id=self.unit_id,
        )

    def digest(self) -> str:
        if self.another_digest or self.letter is None:
            return ANOTHER_DIGEST
        return digest(self.letter)


def _finished(reply: Reply) -> None:
    assert set_aside(reply.desk.manager, reply.email_id).outcome == "executed"


def _wrong_association(reply: Reply) -> None:
    # A home the sender owns, of the company's second association, named
    # with the first, whose documents the reply may still cite.
    company, world = reply.desk.company, reply.desk.world
    reply.home_association_id = company.association_ids[1]
    reply.unit_id = new_home(
        world, [company.person_ids[0]], association_id=reply.home_association_id
    )


def _no_books(reply: Reply) -> None:
    # A home the sender owns, of an association with no books, and a
    # figure of it.
    company, world = reply.desk.company, reply.desk.world
    association_id, reply.unit_id = home_with_no_books(world, [company.person_ids[0]])
    reply.association_id = reply.home_association_id = association_id
    reply.cite("no_books", figure("owed", "$0.00"))


def _not_the_senders_home(reply: Reply) -> None:
    # A home of the association the reply's home is of, owned by a person
    # with another address.
    world = reply.desk.world
    reply.unit_id = new_home(
        world,
        [new_person(world, new_address(world))],
        association_id=reply.home_association_id,
    )


def _figure_without_home(reply: Reply) -> None:
    reply.unit_id = None
    reply.cite("figure_without_home", figure("paid_ahead", "$150.00"))


def _figure_changed(reply: Reply) -> None:
    # No home of these tests is one dollar ahead.
    reply.cite("figure_changed", figure("paid_ahead", "$1.00"))


def _replaced_source(reply: Reply) -> None:
    reply.cite("replaced_source", section(reply.desk.company.document_id, "2"))


def _unknown_source(reply: Reply) -> None:
    reply.cite("unknown_source", section(reply.desk.company.document_id, "9"))


def _letter_too_long(reply: Reply) -> None:
    # Twelve answers of 4,000 characters, each with the five sections of
    # the long document: 73,402 characters, and far past 60,000 with one
    # of its sixty lines replaced.
    reply.papers = long_papers(reply.desk.world)
    answers = twelve_answers(4_000, others=4_000)
    reply.parts = reply.papers.parts(answers)
    reply.letter = reply.papers.letter(answers)


def _another_letter(reply: Reply) -> None:
    reply.another_digest = True


# How each thing is broken, in the order the breaks are made. The long
# letter comes first, since a source at fault then takes a place in it;
# the home with no books before the home that is not the sender's, which
# is then a home of that association; and of the sources at fault the
# later of the table stands earlier in the reply, so that the order a
# reply is refused in is the table's and not the reply's own.
BREAKS = {
    "letter_too_long": _letter_too_long,
    "already_finished": _finished,
    "wrong_association": _wrong_association,
    "no_books": _no_books,
    "not_the_senders_home": _not_the_senders_home,
    "figure_without_home": _figure_without_home,
    "figure_changed": _figure_changed,
    "replaced_source": _replaced_source,
    "unknown_source": _unknown_source,
    "another_letter": _another_letter,
}
# The refusals whose detail names a part and a source.
WITH_A_PLACE = ("unknown_source", "replaced_source")

# Every pair of neighbours of the table that can both be broken, and
# some that stand far apart. Two pairs of neighbours cannot: a reply that
# names a home that is not the sender's (3) names a home, and one that
# cites a figure with no home (4) names none; and with no home named (4)
# no sheet is asked that could say there are no books (5). In their place
# stand 3 with 5 and 4 with 6.
PAIRS = [
    ("already_finished", "wrong_association"),
    ("wrong_association", "not_the_senders_home"),
    ("not_the_senders_home", "no_books"),
    ("figure_without_home", "unknown_source"),
    ("no_books", "unknown_source"),
    ("unknown_source", "replaced_source"),
    ("replaced_source", "figure_changed"),
    ("figure_changed", "letter_too_long"),
    ("letter_too_long", "another_letter"),
    ("already_finished", "another_letter"),
    ("already_finished", "letter_too_long"),
    ("already_finished", "unknown_source"),
    ("wrong_association", "replaced_source"),
    ("wrong_association", "another_letter"),
    ("not_the_senders_home", "unknown_source"),
    ("not_the_senders_home", "figure_changed"),
    ("figure_without_home", "letter_too_long"),
    ("no_books", "another_letter"),
    ("unknown_source", "figure_changed"),
    ("unknown_source", "another_letter"),
    ("replaced_source", "letter_too_long"),
    ("figure_changed", "another_letter"),
]


def _broken(desk: Desk, *codes: str) -> Reply:
    """A reply with those things broken, and nothing else."""
    reply = Reply(desk)
    for code, break_it in BREAKS.items():
        if code in codes:
            break_it(reply)
    return reply


def _refused_with(reply: Reply, code: str) -> None:
    place = reply.at.get(code) if code in WITH_A_PLACE else None
    reply.desk.refuses(
        reply.email_id,
        reply.body(),
        reply.digest(),
        code,
        None if place is None else f"part {place[0]}, source {place[1]}",
    )


@pytest.mark.django_db
def test_the_reply_the_pairs_start_from_is_carried_out(desk: Desk) -> None:
    """protects=the test of the pairs below: the reply each of its cases
    breaks is one the command carries out, so what a case is refused for
    is what the case broke;
    fails_when=the reply with nothing broken is refused;
    no_claim=one reply, of one part that cites nothing, for the fixture's
    home `101`.
    """
    reply = _broken(desk)
    assert reply.letter is not None
    stored = desk.carries_out(reply.email_id, reply.body(), reply.digest())
    assert (stored.letter, stored.unit_id) == (THANKS, desk.company.unit_ids[0])


@pytest.mark.django_db
@pytest.mark.parametrize(("earlier", "later"), PAIRS)
def test_with_two_things_broken_the_earlier_of_the_table_is_refused(
    desk: Desk, earlier: str, later: str
) -> None:
    """protects=criterion 4: `finalize_owner_reply` refuses with the
    first of its ten that does not hold, in the order of the spec's
    table, so a person is told the same thing by the command and by the
    letter's reading;
    fails_when=a reply with two things broken is refused with the later
    of the two, as when two checks are asked in another order; either of
    the two, broken alone, is not refused with its own code, so that the
    pair did not break both; or the detail of an unknown or a replaced
    source names another place than the source's;
    no_claim=the pairs written out above: every pair of neighbours of the
    table but the two that cannot both be broken, 3 with 4 and 4 with 5,
    and thirteen pairs more; each thing is broken one way, and a source
    at fault of the later code stands before one of the earlier code in
    the reply.
    """
    assert REFUSALS_IN_ORDER.index(earlier) < REFUSALS_IN_ORDER.index(later)
    # Each alone is refused with its own code.
    _refused_with(_broken(desk, earlier), earlier)
    _refused_with(_broken(desk, later), later)
    # Both: the earlier of the table.
    _refused_with(_broken(desk, earlier, later), earlier)


# --- An id of another company ----------------------------------------------------


@pytest.mark.django_db
def test_an_id_that_is_not_the_companys_is_not_found(
    desk: Desk, two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 4 and ledger rule 8: an email, an association or
    a unit of another company ends `not_found` before the handler is
    asked, and reads as an id that exists nowhere does;
    fails_when=a reply that names an email, an association or a unit of
    another company, or an id of none, is carried out, ends as anything
    but `rejected_invalid` with `not_found` and the detail `not found`,
    reaches the handler, or stores a row in either company; or the same
    reply with the company's own three is refused;
    no_claim=the handler is replaced for the refused calls by one that
    fails, so a call that reached it would end `failed`; a document of
    another company is no reference and ends `unknown_source`, in the
    test of that refusal.
    """
    company, other = desk.company, two_companies.b
    set_company(other.id)
    their_email = receive(staff_actor(other.admin_id), other.owner_email)
    their_rows = correspondence_rows()
    set_company(company.id)
    email_id = desk.email()
    ours = {
        "email_id": str(email_id),
        "association_id": str(company.association_ids[0]),
        "unit_id": str(company.unit_ids[0]),
        "parts": [part(THANKS)],
        "letter_sha256": digest(THANKS),
    }

    def reached(payload: Any, ctx: CommandContext) -> Any:
        raise AssertionError("the handler was asked")

    with monkeypatch.context() as patch:
        patch.setattr(FinalizeOwnerReply, "handle", staticmethod(reached))
        for name, theirs in (
            ("email_id", their_email),
            ("association_id", other.association_ids[0]),
            ("unit_id", other.unit_ids[0]),
            ("email_id", uuid4()),
            ("association_id", uuid4()),
            ("unit_id", uuid4()),
        ):
            refused(
                FINALIZE,
                {**ours, name: str(theirs)},
                desk.manager,
                "not_found",
                "not found",
            )
        # The handler that fails is the one a call of the company's own
        # three reaches.
        assert run_command(FINALIZE, ours, desk.manager).outcome == "failed"
    assert not OwnerEmailHandling.objects.filter(email_id=email_id).exists()

    # The same payload, with the real handler, is carried out.
    outcome = run_command(FINALIZE, ours, desk.manager)
    assert ended(outcome) == ("executed", None, None), outcome
    set_company(other.id)
    assert correspondence_rows() == their_rows
    set_company(company.id)


# --- The payload's own rules -----------------------------------------------------


def _valid(desk: Desk) -> dict[str, Any]:
    """A payload the command carries out: one part with a point, an
    answer and a section."""
    company = desk.company
    answer = "The community's name is set in the declaration."
    return {
        "email_id": str(desk.email()),
        "association_id": str(company.association_ids[0]),
        "unit_id": None,
        "parts": [
            part(answer, section(company.document_id, "1"), point="The name"),
        ],
        "letter_sha256": digest(f"{answer}\n{section_line(DECLARATION, '1', 'Name')}"),
    }


def _with_part(**fields: Any) -> Any:
    """The valid payload with its one part changed."""

    def change(payload: dict[str, Any]) -> dict[str, Any]:
        return {**payload, "parts": [{**payload["parts"][0], **fields}]}

    return change


def _with_source(source: dict[str, Any]) -> Any:
    return _with_part(sources=[source])


def _with(**fields: Any) -> Any:
    def change(payload: dict[str, Any]) -> dict[str, Any]:
        return {**payload, **fields}

    return change


def _without(name: str) -> Any:
    def change(payload: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in payload.items() if key != name}

    return change


A_DOCUMENT = "01960000-0000-7000-8000-00000000d0c1"
SIX_SOURCES = [{"kind": "section", "document_id": A_DOCUMENT, "section": "1"}] * 6

NOT_VALID: list[tuple[str, Any, str]] = [
    ("no part", _with(parts=[]), "payload.parts: too_short"),
    (
        "thirteen parts",
        _with(parts=[{"point": None, "answer": "A.", "sources": []}] * 13),
        "payload.parts: too_long",
    ),
    (
        "six sources",
        _with_part(sources=SIX_SOURCES),
        "payload.parts.0.sources: too_long",
    ),
    (
        "an answer of no character",
        _with_part(answer=""),
        "payload.parts.0.answer: string_too_short",
    ),
    (
        "an answer of white space alone",
        _with_part(answer=" \r\n\t "),
        "payload.parts.0.answer: string_too_short",
    ),
    (
        "an answer of 4,001 characters",
        _with_part(answer="a" * 4_001),
        "payload.parts.0.answer: string_too_long",
    ),
    (
        "a point of 201 characters",
        _with_part(point="p" * 201),
        "payload.parts.0.point: string_too_long",
    ),
    (
        "a point of no character",
        _with_part(point=""),
        "payload.parts.0.point: string_too_short",
    ),
    (
        "a digest of 63 characters",
        _with(letter_sha256="a" * 63),
        "payload.letter_sha256: string_pattern_mismatch",
    ),
    (
        "a digest of 65 characters",
        _with(letter_sha256="a" * 65),
        "payload.letter_sha256: string_pattern_mismatch",
    ),
    (
        "a digest in capitals",
        _with(letter_sha256="A" * 64),
        "payload.letter_sha256: string_pattern_mismatch",
    ),
    (
        "a digest with a letter past f",
        _with(letter_sha256="g" * 64),
        "payload.letter_sha256: string_pattern_mismatch",
    ),
    (
        "a digest of null",
        _with(letter_sha256=None),
        "payload.letter_sha256: string_type",
    ),
    ("no digest", _without("letter_sha256"), "payload.letter_sha256: missing"),
    (
        "a day",
        _with(as_of="2025-03-10"),
        "payload.as_of: extra_forbidden",
    ),
    (
        "a letter",
        _with(letter="Thank you."),
        "payload.letter: extra_forbidden",
    ),
    (
        "a source of an unknown kind",
        _with_source({"kind": "page", "page": "12"}),
        "payload.parts.0.sources.0: union_tag_invalid",
    ),
    (
        "a source of no kind",
        _with_source({"document_id": A_DOCUMENT, "section": "1"}),
        "payload.parts.0.sources.0: union_tag_not_found",
    ),
    (
        "a figure with its text",
        _with_source(
            {
                "kind": "figure",
                "figure": "owed",
                "text": "Amount owed",
                "value": "$0.00",
            }
        ),
        "payload.parts.0.sources.0.figure.text: extra_forbidden",
    ),
    (
        "a figure with no value",
        _with_source({"kind": "figure", "figure": "owed"}),
        "payload.parts.0.sources.0.figure.value: missing",
    ),
    (
        "a section with no document",
        _with_source({"kind": "section", "section": "1"}),
        "payload.parts.0.sources.0.section.document_id: missing",
    ),
    (
        "a section of 21 characters",
        _with_source(
            {"kind": "section", "document_id": A_DOCUMENT, "section": "1" * 21}
        ),
        "payload.parts.0.sources.0.section.section: string_too_long",
    ),
    (
        "a part with a field that is not one",
        _with_part(label="supported"),
        "payload.parts.0.label: extra_forbidden",
    ),
    ("no association", _without("association_id"), "payload.association_id: missing"),
    ("no parts", _without("parts"), "payload.parts: missing"),
    (
        "a part with no sources",
        _with(parts=[{"answer": "A."}]),
        "payload.parts.0.sources: missing",
    ),
]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("change", "detail"),
    [case[1:] for case in NOT_VALID],
    ids=[case[0] for case in NOT_VALID],
)
def test_a_payload_that_breaks_a_rule_of_its_own_is_refused(
    desk: Desk, change: Any, detail: str
) -> None:
    """protects=criterion 4, the payload's own rules: a reply is 1 to 12
    parts, a part cites at most 5 sources, an answer is 1 to 4,000
    characters, a point 1 to 200 or none, the digest 64 lowercase
    hexadecimal characters and required, a source a section or a figure
    with the fields of its kind, and the payload holds no day;
    fails_when=a payload that breaks one of those is carried out, ends as
    anything but `rejected_invalid` with `validation_error` and the
    rule's own error, or stores a reply; or the payload it was made from,
    with nothing changed, is refused;
    no_claim=one thing wrong at a time; the detail names the place and
    the kind of error and holds nothing that was sent.
    """
    payload = _valid(desk)
    refused(FINALIZE, change(payload), desk.manager, "validation_error", detail)
    # The payload with nothing changed is carried out.
    outcome = run_command(FINALIZE, payload, desk.manager)
    assert ended(outcome) == ("executed", None, None), outcome


@pytest.mark.django_db
def test_the_most_a_payload_allows_is_taken(desk: Desk) -> None:
    """protects=criterion 4, the payload's own rules at their edges:
    twelve parts, five sources, an answer of 4,000 characters, a point of
    200, and the home left out;
    fails_when=a reply of twelve parts, the first with five sources and a
    point of 200 characters, and an answer of exactly 4,000 characters is
    refused, or is stored with a part, a source or a character missing;
    or a payload with no `unit_id` at all is refused;
    no_claim=one reply; its letter is written out here, and is under the
    letter's own limit.
    """
    company = desk.company
    name = section(company.document_id, "1")
    answers = [text_of(f"Answer {number} of twelve", 4_000) for number in range(1, 13)]
    parts = [
        part(answers[0], *[name] * 5, point="p" * 200),
        *(part(answer) for answer in answers[1:]),
    ]
    line = section_line(DECLARATION, "1", "Name")
    letter = "\n\n".join(("\n".join((answers[0], *[line] * 5)), *answers[1:]))
    assert 48_000 < len(letter) <= 60_000
    email_id = desk.email()
    payload = {
        "email_id": str(email_id),
        "association_id": str(company.association_ids[0]),
        "parts": parts,
        "letter_sha256": digest(letter),
    }
    outcome = run_command(FINALIZE, payload, desk.manager)
    assert ended(outcome) == ("executed", None, None), outcome
    reply = OwnerReply.objects.get(email_id=email_id)
    assert reply.letter == letter
    assert reply.unit_id is None
    assert len(reply.parts) == 12
    assert len(reply.parts[0]["sources"]) == 5
    assert reply.parts[0]["point"] == "p" * 200
    assert [len(stored["answer"]) for stored in reply.parts] == [4_000] * 12
