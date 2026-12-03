"""The list of owners' emails, `GET /api/owner-emails` (the first reading
of docs/specs/m4-2-1-owner-emails.md, and its criteria 11 and 12): what a
row holds, the order and the pages, the status filter held to each row's
own status, the one rule of an email's status, and the statements a page
sends.

The list is read over HTTP, as the page reads it. Every test is rolled
back.
"""

import json
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World, table_counts, table_rows
from audit.models import AuditEntry
from conftest import ApiClient
from correspondence import api as correspondence_api
from correspondence import status
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReplyDraft
from correspondence.status import (
    OWNER_EMAIL_STATUSES,
    OWNER_EMAILS_NOT_FINISHED,
    owner_email_status,
    owner_emails_not_finished,
    owner_emails_with_status,
)
from correspondence.tests.drafts_support import (
    a_draft_that_needs_a_person,
    a_draft_that_waits,
    quoting_body,
)
from correspondence.tests.readings_support import (
    LIST,
    a_home,
    a_person,
    every_page,
    listed,
    naming,
    one_of_each,
    own,
    statements,
    writes,
)
from correspondence.tests.support import (
    finalize,
    part,
    receive,
    reply_body,
    set_aside,
)
from tenancy.context import set_company

# A text that stands in one email's body and nowhere else.
BODY_MARKER = "BODY-MARKER-41c7"


@pytest.mark.django_db
def test_a_row_holds_the_email_and_whose_record_its_address_is_on(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the first reading: a row of the list holds the email's id,
    its received day, its sender's line as it was written, its subject,
    its status and the sender by the one rule, and nothing else;
    fails_when=a row holds another name than the six, or a body; the
    sender's line is sent trimmed to its address or in lower case; the
    sender's standing, name, number of people or homes are not the rule's
    for an address written with a name and in capitals, for an address two
    people's records hold and for an address on no record; a home holds
    another name than its four; or the homes are not in the order of the
    association's name and then of the label, as when they stand in the
    order they were made in;
    no_claim=three emails written out here; that the rule gives each
    standing is the test of the sender's own; the owner's three homes are
    made in the order `101`, `2B`, `100A`, unlike the order they are sent
    in.
    """
    company = world.company
    manager = world.actors["manager"]
    first, second = company.association_ids
    owner = company.person_ids[0]
    of_second = a_home(world, "2B", [owner], second)
    of_first = a_home(world, "100A", [owner])
    shared = "shared-address@example.com"
    one = a_person(world, "A Made-up Sharer", shared)
    a_person(world, "Another Made-up Sharer", shared)
    of_one = a_home(world, "300", [one])

    line = f"A Made-up Sender <{company.owner_email.upper()}>"
    named = receive(
        manager,
        line,
        subject="Is a second cat allowed?",
        body=f"Hello,\n\n{BODY_MARKER}\n\nA made-up owner",
        received_date="2025-03-09",
    )
    of_two = receive(manager, shared, subject="From two records")
    unknown = receive(
        manager, "nobody-on-record@example.com", subject="", received_date="2025-03-12"
    )

    page = listed(clients["read_only"])

    assert page == {
        "items": [
            {
                "id": str(unknown),
                "received_date": "2025-03-12",
                "from_address": "nobody-on-record@example.com",
                "subject": "",
                "status": "new",
                "sender": {
                    "standing": "unknown",
                    "name": None,
                    "people": 0,
                    "homes": [],
                },
            },
            {
                "id": str(of_two),
                "received_date": "2025-03-10",
                "from_address": shared,
                "subject": "From two records",
                "status": "new",
                "sender": {
                    "standing": "owner_of_one",
                    # Two people's records hold the address: no name.
                    "name": None,
                    "people": 2,
                    "homes": [
                        {
                            "unit_id": str(of_one),
                            "unit_label": "300",
                            "association_id": str(first),
                            "association_name": "Alder Association 1",
                        }
                    ],
                },
            },
            {
                "id": str(named),
                "received_date": "2025-03-09",
                "from_address": line,
                "subject": "Is a second cat allowed?",
                "status": "new",
                "sender": {
                    "standing": "owner_of_several",
                    "name": "Alder Resident 1",
                    "people": 1,
                    "homes": [
                        {
                            "unit_id": str(of_first),
                            "unit_label": "100A",
                            "association_id": str(first),
                            "association_name": "Alder Association 1",
                        },
                        {
                            "unit_id": str(company.unit_ids[0]),
                            "unit_label": "101",
                            "association_id": str(first),
                            "association_name": "Alder Association 1",
                        },
                        {
                            "unit_id": str(of_second),
                            "unit_label": "2B",
                            "association_id": str(second),
                            "association_name": "Alder Association 2",
                        },
                    ],
                },
            },
        ],
        "next_cursor": None,
    }
    # A row holds no body: no name for one, and no character of one.
    for row in page["items"]:
        assert set(row) == {
            "id",
            "received_date",
            "from_address",
            "subject",
            "status",
            "sender",
        }
    assert BODY_MARKER not in json.dumps(page)
    assert OwnerEmail.objects.filter(body__contains=BODY_MARKER).count() == 1


@pytest.mark.django_db
def test_the_list_is_newest_first_and_two_pages_hold_every_email_once(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the first reading: the list is newest first by the time an
    email was taken in, one page at a time by a cursor, and `limit` and a
    cursor that is none are answered as the invoice emails' list answers
    them;
    fails_when=the emails stand by their received day or oldest first; two
    pages of four and three lose an email or give one twice; a page before
    the last has no cursor or the last has one; a page holds more than its
    limit; the same under a status; or a limit of 0 or of 201, a cursor
    the list did not make, or a status sent empty answers anything but
    422, or writes an audit entry;
    no_claim=seven emails taken in one after another, their received days
    in an order unlike the order they were taken in; the order of two
    emails of one moment is by id, as `page_newest_first` has it, and is
    not shown apart here.
    """
    manager = world.actors["manager"]
    days = ["2025-03-07", "2025-03-03", "2025-03-09", "2025-03-04"]
    taken = [
        receive(
            manager,
            world.company.owner_email,
            subject=f"A made-up question {number}",
            received_date=days[number % 4],
        )
        for number in range(7)
    ]
    newest_first = [str(email_id) for email_id in reversed(taken)]
    client = clients["accountant"]

    first = listed(client, limit=4)
    assert [row["id"] for row in first["items"]] == newest_first[:4]
    assert first["next_cursor"] is not None
    second = listed(client, limit=4, cursor=first["next_cursor"])
    assert [row["id"] for row in second["items"]] == newest_first[4:]
    assert second["next_cursor"] is None
    # The received days are not what orders them.
    assert [row["received_date"] for row in first["items"]] == [
        "2025-03-09",
        "2025-03-03",
        "2025-03-07",
        "2025-03-04",
    ]
    for limit in (1, 2, 3, 7):
        assert [row["id"] for row in every_page(client, limit)] == newest_first, limit
    assert listed(client, limit=7)["next_cursor"] is None
    assert listed(client, limit=200)["next_cursor"] is None
    # The default is a page of fifty: the seven, and no cursor.
    assert [row["id"] for row in listed(client)["items"]] == newest_first

    # The same under a status: three of the seven are set aside.
    for email_id in (taken[1], taken[3], taken[6]):
        assert set_aside(manager, email_id).outcome == "executed"
    still_new = [str(taken[number]) for number in (5, 4, 2, 0)]
    page = listed(client, status="new", limit=3)
    assert [row["id"] for row in page["items"]] == still_new[:3]
    rest = listed(client, status="new", limit=3, cursor=page["next_cursor"])
    assert [row["id"] for row in rest["items"]] == still_new[3:]
    assert rest["next_cursor"] is None
    assert [row["id"] for row in every_page(client, 2, status="set_aside")] == [
        str(taken[number]) for number in (6, 3, 1)
    ]

    # What the list refuses, as the invoice emails' list does, and nothing
    # is written for it.
    entries = AuditEntry.objects.count()
    for query in (
        {"limit": 0},
        {"limit": 201},
        {"limit": "many"},
        {"cursor": "not-a-cursor"},
        {"status": ""},
    ):
        assert client.get(LIST, query).status_code == 422, query
    assert client.post(LIST, {}).status_code == 405
    assert AuditEntry.objects.count() == entries


def _under(client: ApiClient, **query: Any) -> list[tuple[str, str]]:
    """The id and the status of every row of the list under a query, two
    to a page."""
    return [(row["id"], row["status"]) for row in every_page(client, 2, **query)]


@pytest.mark.django_db
def test_the_rows_under_a_status_are_those_whose_own_status_names_it(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 11: the list's status filter and the status of
    each row are one rule, and `waiting` gives the emails that are not
    finished;
    fails_when=on a company with emails of each of the three statuses a
    person's work gives an email the rows under a status are not exactly
    those the list with no status gives that status; a row under a status
    reads another; `waiting` does not give exactly the emails whose status
    is one of `OWNER_EMAILS_NOT_FINISHED`, as when a replied one is let
    through or a new one left out; a row reads `waiting`; no status does
    not give every email; an email is under none or under two of the five
    statuses; or a status outside the list answers anything but 422;
    no_claim=five emails: two new, two replied and one set aside, made in
    an order that sets the statuses apart from the order of the list. No
    email here has a draft: the two statuses a draft gives an email are
    held with an email of each in test_draft_status.py.
    """
    company = world.company
    manager = world.actors["manager"]
    client = clients["read_only"]
    emails = one_of_each(world, clients["manager"])
    second_new = receive(manager, company.owner_email, subject="A second new one")
    second_replied = receive(manager, company.owner_email, subject="A second reply")
    finalize(
        clients["manager"],
        manager,
        second_replied,
        reply_body(company, [part("It is noted.")]),
    )

    everything = _under(client)

    # Newest first, each with its own status, written out.
    assert everything == [
        (str(second_replied), "replied"),
        (str(second_new), "new"),
        (str(emails["set_aside"]), "set_aside"),
        (str(emails["replied"]), "replied"),
        (str(emails["new"]), "new"),
    ]
    # The five there are since the Owner reply agent
    # (docs/specs/m4-2-2-owner-reply-agent.md). This company holds no
    # draft, so no email here is under either of the two new ones: an
    # email of each of the five is test_draft_status.py's.
    assert OWNER_EMAIL_STATUSES == (
        "new",
        "drafted",
        "needs_person",
        "replied",
        "set_aside",
    )
    assert OWNER_EMAILS_NOT_FINISHED == ("new", "drafted", "needs_person")
    for name in OWNER_EMAIL_STATUSES:
        # The rows under a status: those whose own status names it.
        assert _under(client, status=name) == [
            (email_id, own_status)
            for email_id, own_status in everything
            if own_status == name
        ], name
    assert _under(client, status="new") == [
        (str(second_new), "new"),
        (str(emails["new"]), "new"),
    ]
    assert _under(client, status="replied") == [
        (str(second_replied), "replied"),
        (str(emails["replied"]), "replied"),
    ]
    assert _under(client, status="set_aside") == [
        (str(emails["set_aside"]), "set_aside")
    ]
    # `waiting`: the emails of the statuses that are not finished, each
    # with its own status. No row reads `waiting`.
    waiting = _under(client, status="waiting")
    assert waiting == [
        (email_id, own_status)
        for email_id, own_status in everything
        if own_status in OWNER_EMAILS_NOT_FINISHED
    ]
    assert waiting == [(str(second_new), "new"), (str(emails["new"]), "new")]
    assert "waiting" not in {own_status for _, own_status in everything + waiting}
    # Every email is under exactly one of the five.
    under = {name: _under(client, status=name) for name in OWNER_EMAIL_STATUSES}
    for email_id, _ in everything:
        assert (
            len(
                [
                    name
                    for name, rows in under.items()
                    if email_id in [found for found, _ in rows]
                ]
            )
            == 1
        ), email_id
    # A status outside the list, and another spelling of one in it.
    # `needs_person` stood here until it became a status of an email.
    for name in ("finished", "Waiting", "open", "all", "proposed", "needs_a_person"):
        assert client.get(LIST, {"status": name}).status_code == 422, name


@pytest.mark.django_db
def test_an_emails_status_has_one_rule_for_a_row_and_for_a_statement(
    world: World, clients: dict[str, ApiClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the one rule of an email's status (work rule 2):
    `owner_email_status` for a row, and `owner_emails_with_status` and
    `owner_emails_not_finished` for a statement, are one rule, and the
    list asks it;
    fails_when=for an email in any of the five states the condition of a
    status selects it where the function gives it another status, or does
    not select it where the function gives it that one; the emails that
    are not finished are not those the function gives a status of
    `OWNER_EMAILS_NOT_FINISHED`; `owner_emails_with_status` gives a
    condition for a name that is no status, `waiting` among them; or the
    list under `waiting` or under a status does not follow when the name
    it reads for its rule is replaced, as when a condition is written out
    again in the reading;
    no_claim=five emails, one in each state, the two the Owner reply
    agent gives an email among them (docs/specs/m4-2-2-owner-reply-agent.md):
    a draft that waits as its proposal, and one that needs a person; the
    rule is replaced by one that gives the condition of `replied` whatever
    it is asked. Every combination of the function's three arguments, and
    a draft whose proposal was rejected, are test_draft_status.py's.
    """
    company = world.company
    manager = world.actors["manager"]
    emails = one_of_each(world, clients["manager"])
    set_company(company.id)
    # One the agent drafted, whose proposal waits, and one whose draft
    # needs a person.
    drafted = receive(manager, company.owner_email, subject="A made-up drafted one")
    a_draft_that_waits(
        company.id,
        drafted,
        quoting_body(company.association_ids[0], company.document_id),
    )
    for_a_person = receive(manager, company.owner_email, subject="One for a person")
    a_draft_that_needs_a_person(company.id, for_a_person, company.association_ids[0])
    emails = {**emails, "drafted": drafted, "needs_person": for_a_person}
    kinds = dict(OwnerEmailHandling.objects.values_list("email_id", "kind"))
    assert kinds == {emails["replied"]: "replied", emails["set_aside"]: "set_aside"}
    # The outcome of each email's draft, and the state of that draft's
    # proposal.
    drafts = {
        email_id: (outcome, proposal_status)
        for email_id, outcome, proposal_status in OwnerReplyDraft.objects.values_list(
            "email_id", "outcome", "proposal__status"
        )
    }
    assert drafts == {
        emails["drafted"]: ("proposed", "pending"),
        emails["needs_person"]: ("needs_person", None),
    }

    def status_of(email_id: UUID) -> str:
        """The function's answer for an email of this company."""
        return owner_email_status(
            kinds.get(email_id), *drafts.get(email_id, (None, None))
        )

    # The function, written out for the three it may be asked with no
    # draft.
    assert owner_email_status(None, None, None) == "new"
    assert owner_email_status("replied", None, None) == "replied"
    assert owner_email_status("set_aside", None, None) == "set_aside"

    selected = {
        name: set(
            OwnerEmail.objects.filter(owner_emails_with_status(name)).values_list(
                "id", flat=True
            )
        )
        for name in OWNER_EMAIL_STATUSES
    }
    named_states = set()
    for email_id in OwnerEmail.objects.values_list("id", flat=True):
        named = status_of(email_id)
        named_states.add(named)
        assert [
            name for name in OWNER_EMAIL_STATUSES if email_id in selected[name]
        ] == [named], email_id
    assert named_states == set(OWNER_EMAIL_STATUSES)
    assert selected == {name: {emails[name]} for name in OWNER_EMAIL_STATUSES}
    not_finished = set(
        OwnerEmail.objects.filter(owner_emails_not_finished()).values_list(
            "id", flat=True
        )
    )
    assert not_finished == {
        email_id
        for email_id in OwnerEmail.objects.values_list("id", flat=True)
        if status_of(email_id) in OWNER_EMAILS_NOT_FINISHED
    }
    assert not_finished == {
        emails["new"],
        emails["drafted"],
        emails["needs_person"],
    }
    # A name that is no status has no condition.
    for name in ("waiting", "finished", "", "New", "proposed"):
        with pytest.raises(ValueError):
            owner_emails_with_status(name)

    # The list reads the rule by its names when it is asked.
    client = clients["read_only"]
    assert _under(client, status="waiting") == [
        (str(emails["needs_person"]), "needs_person"),
        (str(emails["drafted"]), "drafted"),
        (str(emails["new"]), "new"),
    ]
    monkeypatch.setattr(
        correspondence_api,
        "owner_emails_not_finished",
        lambda: status.owner_emails_with_status("replied"),
    )
    assert _under(client, status="waiting") == [(str(emails["replied"]), "replied")]
    monkeypatch.setattr(
        correspondence_api,
        "owner_emails_with_status",
        lambda name: status.owner_emails_with_status("replied"),
    )
    assert _under(client, status="set_aside") == [(str(emails["replied"]), "replied")]
    monkeypatch.setattr(
        correspondence_api,
        "owner_email_status",
        lambda kind, outcome, proposal_status: "new",
    )
    assert _under(client) == [
        (str(emails["needs_person"]), "new"),
        (str(emails["drafted"]), "new"),
        (str(emails["set_aside"]), "new"),
        (str(emails["replied"]), "new"),
        (str(emails["new"]), "new"),
    ]


# How many statements one page of the list sends, written out: the five
# every signed-in request sends, and the reading's own five, ten in all.
# The reading sent four, nine in all, before the Owner reply agent: the
# fifth reads the page's drafts with the state of each draft's proposal
# (docs/specs/m4-2-2-owner-reply-agent.md: "one more than before at most").
OF_A_REQUEST = 5
OF_THE_LIST = 5
IN_ALL = 10


@pytest.mark.django_db
def test_a_page_of_fifty_sends_as_many_statements_as_a_page_of_two(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 12 and work rule 6: the list sends the same
    number of statements for a page of two as for a page of fifty, the
    sender's rule among them: the page, its handlings, its drafts, the
    people of all its addresses and their homes of today, five of its own;
    and it reads;
    fails_when=a page of fifty sends a statement more than a page of two,
    with no status or under `waiting`, as when the sender is asked once
    for each row; a page sends another number of its own than five, or
    another number in all than ten; the emails, the handlings, the drafts,
    the people or the ownerships are read with more than one statement; a
    request changes a row other than the session's or takes a lock; or a
    fenced table holds another row afterwards;
    no_claim=fifty-four emails of two owners in turn, each owner of one
    home, and of an address on no record, so that a page of two holds two
    senders with a home each; four of them are finished. The number is
    counted with every statement the request sends, as the invoice
    emails' test counts.
    """
    company = world.company
    manager = world.actors["manager"]
    second_owner = "second-owner@example.com"
    a_home(world, "102", [a_person(world, "A Made-up Second Owner", second_owner)])
    lines = [
        f"A Made-up Sender <{company.owner_email}>",
        second_owner,
        "nobody-on-record@example.com",
    ]
    taken = [
        receive(manager, lines[number % 3], subject=f"A made-up question {number}")
        for number in range(54)
    ]
    # Four are finished, among the oldest: two replied and two set aside.
    for email_id in taken[0:2]:
        finalize(
            clients["manager"],
            manager,
            email_id,
            reply_body(company, [part("Thank you for writing.")]),
        )
    for email_id in taken[2:4]:
        assert set_aside(manager, email_id).outcome == "executed"

    client = clients["accountant"]
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    def asked(limit: int, **query: Any) -> list[str]:
        """The statements one page of that size sends."""
        sent = statements(client, LIST, limit=limit, **query)
        page = listed(client, limit=limit, **query)
        assert len(page["items"]) == limit
        # A page holds senders who own a home: the rule has homes to read.
        assert {row["sender"]["standing"] for row in page["items"]} >= {"owner_of_one"}
        return sent

    every_statement: list[str] = []
    for query in ({}, {"status": "waiting"}, {"status": "new"}):
        of_two, of_fifty = asked(2, **query), asked(50, **query)
        assert len(of_two) == len(of_fifty) == IN_ALL, query
        assert IN_ALL == OF_A_REQUEST + OF_THE_LIST
        for sent in (of_two, of_fifty):
            reading = own(sent)
            assert len(reading) == OF_THE_LIST, (query, reading)
            # The page, its handlings, its drafts, the people and their
            # homes of today, each read once and in that order.
            assert 'FROM "owner_email"' in reading[0], reading[0]
            assert 'FROM "owner_email_handling"' in reading[1], reading[1]
            assert 'FROM "owner_reply_draft"' in reading[2], reading[2]
            assert 'FROM "person"' in reading[3], reading[3]
            assert "FROM ownership o" in reading[4], reading[4]
            for table in (
                "owner_email",
                "owner_email_handling",
                "owner_reply_draft",
                "person",
            ):
                assert len(naming(sent, table)) == 1, (query, table)
        every_statement += [*of_two, *of_fifty]
    # The whole list sends the same five for its last page, which is not
    # full, and for the finished ones.
    assert len(own(statements(client, LIST, limit=200))) == OF_THE_LIST
    assert len(own(statements(client, LIST, status="replied"))) == OF_THE_LIST

    assert writes(every_statement) == []
    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
    assert len(every_page(client, 50)) == 54
    assert len(every_page(client, 50, status="waiting")) == 50


@pytest.mark.django_db
def test_the_list_reads_no_text_of_an_email(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=owner email rule 7 and the list's own words: a row holds no
    text of an email, and the list's one statement that reads the emails
    asks the database for none, under every status, so that a page of two
    hundred emails of 20,000 characters each is not read to be thrown
    away;
    fails_when=the statement of the list that reads `owner_email` names
    the column `body`, with no status or under one; a row of the list
    holds a `body` or the email's text anywhere; or the reading of one
    email, which does show the text, no longer sends it;
    no_claim=the statements as the ORM writes them, read as text; three
    emails, one of each status, each with a text that stands nowhere else.
    """
    marker = "TEXT-MARKER-51c9"
    manager = world.actors["manager"]
    company = world.company
    taken = [
        receive(manager, company.owner_email, body=f"A made-up text. {marker} {number}")
        for number in range(3)
    ]
    finalize(
        clients["manager"],
        manager,
        taken[0],
        reply_body(company, [part("Thank you for writing.")]),
    )
    assert set_aside(manager, taken[1]).outcome == "executed"

    client = clients["read_only"]
    for query in ({}, {"status": "waiting"}, {"status": "replied"}, {"limit": 200}):
        sent = statements(client, LIST, **query)
        (page,) = naming(sent, "owner_email")
        assert '"owner_email"."subject"' in page, page
        assert '"owner_email"."body"' not in page, (query, page)
        assert len(own(sent)) == 5, query
    answer = client.get(LIST)
    assert answer.status_code == 200
    assert len(answer.json()["items"]) == 3
    assert all("body" not in row for row in answer.json()["items"])
    assert marker not in json.dumps(answer.json())
    # One email's reading does show its text.
    one = client.get(f"{LIST}/{taken[2]}")
    assert one.status_code == 200
    assert one.json()["body"] == f"A made-up text. {marker} 2"
