"""One owner's email, `GET /api/owner-emails/{email_id}` (the second
reading of docs/specs/m4-2-1-owner-emails.md): the row and the body, the
reply with every field, what finished the email, the sender as the one
rule gives it when the email is read, and 404 for an id that is not the
company's.

The email is read over HTTP, as the page reads it. Every test is rolled
back.
"""

import hashlib
from uuid import uuid4

import pytest

from actions.tests.world import World
from audit.api import iso_utc
from conftest import ApiClient, TwoCompanies, executed
from correspondence.models import OwnerEmailHandling, OwnerReply
from correspondence.tests.readings_support import (
    LIST,
    MISSING,
    NOT_FOUND,
    a_home,
    one_email,
    one_of_each,
    sold,
    their_email,
)
from correspondence.tests.support import (
    database_day,
    figure,
    finalize,
    part,
    receive,
    reply_body,
    section,
    set_aside,
)
from inspections.letter import day_in_words
from tenancy.context import set_company

BODY = "Hello,\n\nMay I keep a second cat?\r\nAnd what do I owe?\n\nA made-up owner"


@pytest.mark.django_db
def test_an_email_is_read_with_its_text_and_nothing_that_finished_it(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the second reading: one email is its row of the list and
    its body as it was stored, with no reply and no handling while nobody
    has finished it;
    fails_when=the answer holds another name than the row's six, `body`,
    `reply`, `handling`, `draft` and `agent_drafts`; a value of the row is
    not the list's for the same email; the body is not the text as it
    came, line ends and all; or `reply`, `handling`, `draft` or
    `agent_drafts` is not null for a new email of an owner of one home,
    which nothing has drafted and nothing stands in the way of;
    no_claim=one email of the fixture's owner, written with a name; every
    staff role's reading is the test of who reads. What `draft` and
    `agent_drafts` hold where they hold something is
    test_draft_reading.py's.
    """
    company = world.company
    line = f"A Made-up Sender <{company.owner_email}>"
    email_id = receive(
        world.actors["manager"],
        line,
        subject="Two questions",
        body=BODY,
        received_date="2025-03-11",
    )
    client = clients["read_only"]

    shown = one_email(client, email_id)

    row = {
        "id": str(email_id),
        "received_date": "2025-03-11",
        "from_address": line,
        "subject": "Two questions",
        "status": "new",
        "sender": {
            "standing": "owner_of_one",
            "name": "Alder Resident 1",
            "people": 1,
            "homes": [
                {
                    "unit_id": str(company.unit_ids[0]),
                    "unit_label": "101",
                    "association_id": str(company.association_ids[0]),
                    "association_name": "Alder Association 1",
                }
            ],
        },
    }
    assert shown == {
        **row,
        "body": BODY,
        "reply": None,
        "handling": None,
        "draft": None,
        "agent_drafts": None,
    }
    # The row is the list's own.
    listed = client.get(LIST).json()["items"]
    assert listed == [row]


@pytest.mark.django_db
def test_a_reply_is_read_with_every_field(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the second reading and name rule 2: a replied email is
    read with its reply, the association and the home by their names, the
    day its figures are of, its parts, each section source with its
    document's title and its section's heading, each figure source with
    the text and the value it was finalized with, the letter and its
    digest, who finalized it, by the person's label of the day it is read,
    and when; and with what finished it;
    fails_when=the reply holds another name than its eleven or a value
    that is not the stored row's; a section source has no title or
    heading, or the stored part holds them; a figure source's text or
    value is not what was stored; `finalized_by` or the handling's `by` is
    the email address once a name is set, or anything but the address
    while none is; `finalized_at` or `at` is not the stored time; the
    status is not `replied`; or the handling of a reply holds a reason or
    a note;
    no_claim=one reply of three parts for the fixture's home, whose
    account is 15,000 cents ahead; the letter is worked out here in words
    for the database's own day.
    """
    company = world.company
    manager = world.actors["manager"]
    email_id = receive(manager, company.owner_email, subject="Two questions")
    today = database_day()
    parts = [
        part(
            "The community's name is set in the declaration.",
            section(company.document_id, "1"),
            point="What the community is called",
        ),
        part(
            "Your account is paid ahead.",
            figure("paid_ahead", "$150.00"),
            figure("latest_payment_day", "January 10, 2025"),
        ),
        part("Thank you for writing."),
    ]
    result = finalize(
        clients["manager"],
        manager,
        email_id,
        reply_body(company, parts, unit_id=company.unit_ids[0]),
    )
    set_company(company.id)
    reply = OwnerReply.objects.get()
    handling = OwnerEmailHandling.objects.get()
    letter = (
        "The community's name is set in the declaration.\n"
        "Source: Declaration of Alder Association 1, section 1, Name.\n"
        "\n"
        "Your account is paid ahead.\n"
        f"Source: your account for home 101, as of {day_in_words(today)}. "
        "Amount paid ahead: $150.00.\n"
        f"Source: your account for home 101, as of {day_in_words(today)}. "
        "Day of the latest payment: January 10, 2025.\n"
        "\n"
        "Thank you for writing."
    )
    client = clients["read_only"]

    shown = one_email(client, email_id)

    assert set(shown) == {
        "id",
        "received_date",
        "from_address",
        "subject",
        "status",
        "sender",
        "body",
        "reply",
        "handling",
        "draft",
        "agent_drafts",
    }
    # A person wrote this reply: the agent made nothing of the email, and
    # what stands in the way of a draft is said of a new email alone.
    assert (shown["draft"], shown["agent_drafts"]) == (None, None)
    assert shown["status"] == "replied"
    # No name is set: the label is the address the manager signs in with.
    address = world.emails["manager"]
    assert shown["reply"] == {
        "id": result["reply_id"],
        "association_id": str(company.association_ids[0]),
        "association_name": "Alder Association 1",
        "unit_id": str(company.unit_ids[0]),
        "unit_label": "101",
        "as_of": today.isoformat(),
        "parts": [
            {
                "point": "What the community is called",
                "answer": "The community's name is set in the declaration.",
                "sources": [
                    {
                        "kind": "section",
                        "document_id": str(company.document_id),
                        "section": "1",
                        "title": "Declaration of Alder Association 1",
                        "heading": "Name",
                    }
                ],
            },
            {
                "point": None,
                "answer": "Your account is paid ahead.",
                "sources": [
                    {
                        "kind": "figure",
                        "figure": "paid_ahead",
                        "text": "Amount paid ahead",
                        "value": "$150.00",
                    },
                    {
                        "kind": "figure",
                        "figure": "latest_payment_day",
                        "text": "Day of the latest payment",
                        "value": "January 10, 2025",
                    },
                ],
            },
            {"point": None, "answer": "Thank you for writing.", "sources": []},
        ],
        "letter": letter,
        "letter_sha256": hashlib.sha256(letter.encode("utf-8")).hexdigest(),
        "finalized_by": address,
        "finalized_at": iso_utc(reply.created_at),
    }
    assert shown["reply"]["letter_sha256"] == result["letter_sha256"]
    assert shown["handling"] == {
        "kind": "replied",
        "reason": None,
        "note": None,
        "by": address,
        "at": iso_utc(handling.created_at),
    }
    # A title and a heading are read when the email is: the stored part
    # holds the document's id and the section's number and nothing more.
    assert reply.parts[0]["sources"] == [
        {"kind": "section", "document_id": str(company.document_id), "section": "1"}
    ]

    # Once the person has a name, every reading shows them by it, on a
    # reply they finalized before.
    executed(
        "set_staff_name",
        {"staff_user_id": str(world.staff_ids["manager"]), "name": "A Made-up Manager"},
        world.admin,
    )
    named = one_email(client, email_id)
    assert named["reply"]["finalized_by"] == "A Made-up Manager"
    assert named["handling"]["by"] == "A Made-up Manager"
    assert address not in (named["reply"]["finalized_by"], named["handling"]["by"])
    assert {**named["reply"], "finalized_by": address} == shown["reply"]
    assert {**named["handling"], "by": address} == shown["handling"]


@pytest.mark.django_db
def test_what_finished_an_email_is_read_for_a_reply_and_for_a_setting_aside(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the second reading: `handling` says what finished an
    email, its kind, the reason and the note of a setting aside, the
    person's label and the time, and the status is the one rule's;
    fails_when=an email set aside reads with a reply, with another status
    than `set_aside`, or with a handling that is not its kind, its reason,
    its note, the label of the person who set it aside and the stored
    time; a setting aside with no note reads with one; a reply that names
    no home reads with a home; a replied email's handling holds a reason;
    or a new email holds a handling;
    no_claim=four emails: a new one, one the manager replied to with no
    home, one the manager set aside with no note, and one the accountant,
    who has a name, set aside as `other` with a note.
    """
    company = world.company
    emails = one_of_each(world, clients["manager"])
    noted = receive(world.actors["manager"], company.owner_email, subject="Noted")
    executed(
        "set_staff_name",
        {
            "staff_user_id": str(world.staff_ids["accountant"]),
            "name": "A Made-up Accountant",
        },
        world.admin,
    )
    outcome = set_aside(
        world.actors["accountant"], noted, "other", note="  A made-up note  "
    )
    assert outcome.outcome == "executed", outcome
    set_company(company.id)
    times = {
        email_id: iso_utc(created_at)
        for email_id, created_at in OwnerEmailHandling.objects.values_list(
            "email_id", "created_at"
        )
    }
    client = clients["read_only"]

    new = one_email(client, emails["new"])
    assert (new["status"], new["reply"], new["handling"]) == ("new", None, None)

    replied = one_email(client, emails["replied"])
    assert replied["status"] == "replied"
    assert replied["handling"] == {
        "kind": "replied",
        "reason": None,
        "note": None,
        "by": world.emails["manager"],
        "at": times[emails["replied"]],
    }
    # A reply that names no home.
    assert (replied["reply"]["unit_id"], replied["reply"]["unit_label"]) == (None, None)
    assert replied["reply"]["association_name"] == "Alder Association 1"
    assert replied["reply"]["letter"] == "Thank you for writing."

    aside = one_email(client, emails["set_aside"])
    assert (aside["status"], aside["reply"]) == ("set_aside", None)
    assert aside["handling"] == {
        "kind": "set_aside",
        "reason": "no_reply_needed",
        "note": None,
        "by": world.emails["manager"],
        "at": times[emails["set_aside"]],
    }

    with_note = one_email(client, noted)
    assert (with_note["status"], with_note["reply"]) == ("set_aside", None)
    assert with_note["handling"] == {
        "kind": "set_aside",
        "reason": "other",
        "note": "A made-up note",
        "by": "A Made-up Accountant",
        "at": times[noted],
    }


@pytest.mark.django_db
def test_the_sender_is_whose_record_the_address_is_on_when_the_email_is_read(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the second reading and owner email rule 3: who sent an
    email is asked of the one rule when the email is read and is stored
    nowhere but as a reply's home, so an owner who has since sold reads
    as owning no home while the reply keeps the home it was made for;
    fails_when=after the home has passed to another person the email
    reads with the standing or the homes it had before, as when the
    sender is taken from the reply; the reply loses its home or its
    label; the list's row and the email's reading disagree on the sender;
    or an owner's home that was bought since is not among the homes;
    no_claim=the fixture's owner, whose one home passes to a person with
    no address on 2024-06-01, a day far in the past: no clock is set. The
    second home is owned since 2024-02-01.
    """
    company = world.company
    manager = world.actors["manager"]
    home = company.unit_ids[0]
    email_id = receive(manager, company.owner_email, subject="Before the sale")
    finalize(
        clients["manager"],
        manager,
        email_id,
        reply_body(
            company,
            [part("Your account is paid ahead.", figure("paid_ahead", "$150.00"))],
            unit_id=home,
        ),
    )
    client = clients["read_only"]
    before = one_email(client, email_id)
    assert before["sender"]["standing"] == "owner_of_one"
    assert [found["unit_id"] for found in before["sender"]["homes"]] == [str(home)]

    sold(world, home)

    after = one_email(client, email_id)
    assert after["sender"] == {
        "standing": "owns_no_home",
        "name": "Alder Resident 1",
        "people": 1,
        "homes": [],
    }
    # The reply is as it was made: for the home, with its figure.
    assert after["reply"] == before["reply"]
    assert (after["reply"]["unit_id"], after["reply"]["unit_label"]) == (
        str(home),
        "101",
    )
    assert after["status"] == "replied"
    (row,) = client.get(LIST).json()["items"]
    assert row["sender"] == after["sender"]

    # A home the owner holds now is the sender's, whenever the email came.
    bought = a_home(world, "410", [company.person_ids[0]])
    now = one_email(client, email_id)
    assert now["sender"]["standing"] == "owner_of_one"
    assert [found["unit_id"] for found in now["sender"]["homes"]] == [str(bought)]
    assert now["reply"] == before["reply"]


@pytest.mark.django_db
def test_an_id_that_is_not_the_companys_answers_404(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=the second reading and work rule 7: an email of another
    company and an id that is no email's both answer 404, with one body;
    fails_when=company B's email is read by a staff member of company A,
    its 404 differs from that of an id that exists nowhere, in its status
    or in its body, an id that is no id answers anything but 422, or the
    email is not read by its own company;
    no_claim=one email of each company; the home's sheet and the letter
    of another company's email are the test of who reads.
    """
    ours = receive(world.actors["manager"], world.company.owner_email)
    theirs = their_email(two_companies, subject="Theirs")
    client = clients["admin"]

    assert client.get(f"{LIST}/{ours}").status_code == 200
    answers = [
        client.get(f"{LIST}/{email_id}") for email_id in (theirs, MISSING, uuid4())
    ]
    for answer in answers:
        assert (answer.status_code, answer.json()) == (404, NOT_FOUND)
    assert len({answer.content for answer in answers}) == 1
    assert client.get(f"{LIST}/not-an-id").status_code == 422
    # Their own company reads it.
    as_b = ApiClient()
    assert as_b.login(two_companies.b.admin_email).status_code == 200
    assert as_b.get(f"{LIST}/{theirs}").json()["subject"] == "Theirs"
    assert as_b.get(f"{LIST}/{ours}").status_code == 404
