"""An owner's email's status with the Owner reply agent's two states
(criterion 13 of docs/specs/m4-2-2-owner-reply-agent.md, and its section
"Status, readings, Work and what the log names"): `drafted` for a draft
whose proposal is pending, `needs_person` for a draft that needs a person
and for one whose proposal was rejected; the list under each status holds
the rows whose own status names it, on a company with an email of each of
the five; the emails a person writes the reply to are the `new` and the
`needs_person`; and a page of two and a page of fifty send the same
number of statements, five of the list's own.

The list is read over HTTP, as the page reads it. The three states a
person's work gives an email, and the list's own shape, are
test_list.py's. Every test is rolled back.
"""

import itertools
from typing import Any
from uuid import UUID

import pytest

from actions.models import PROPOSAL_STATUSES
from actions.tests.world import World, table_counts, table_rows
from conftest import ApiClient, executed
from correspondence.models import (
    DRAFT_OUTCOMES,
    HANDLING_KINDS,
    OwnerEmail,
    OwnerEmailHandling,
    OwnerReplyDraft,
)
from correspondence.status import (
    OWNER_EMAIL_STATUSES,
    OWNER_EMAILS_NOT_FINISHED,
    OWNER_EMAILS_TO_ANSWER,
    owner_email_status,
    owner_emails_not_finished,
    owner_emails_to_answer,
    owner_emails_with_status,
)
from correspondence.tests.drafts_support import (
    REASONS,
    a_draft_that_needs_a_person,
    a_draft_that_waits,
    quoting_body,
    reject,
)
from correspondence.tests.readings_support import (
    LIST,
    every_page,
    listed,
    naming,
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

# The status of an email for every combination of what the rule is handed,
# written out: the kind of its handling or none, the outcome of its draft
# or none, and the state of that draft's proposal or none. A handling
# decides whatever else is there; with none, no draft is `new`; a proposed
# draft whose proposal is pending is `drafted`; and every other draft
# needs a person.
STATUS_OF: dict[tuple[str | None, str | None, str | None], str] = {
    # Nothing has finished the email, and the agent has made nothing of it.
    (None, None, None): "new",
    (None, None, "pending"): "new",
    (None, None, "approved"): "new",
    (None, None, "rejected"): "new",
    # A draft that waits as its proposal, and what becomes of it once the
    # proposal is decided, or where the row names none.
    (None, "proposed", "pending"): "drafted",
    (None, "proposed", "approved"): "needs_person",
    (None, "proposed", "rejected"): "needs_person",
    (None, "proposed", None): "needs_person",
    # A draft that needs a person, whatever a proposal beside it says.
    (None, "needs_person", None): "needs_person",
    (None, "needs_person", "pending"): "needs_person",
    (None, "needs_person", "approved"): "needs_person",
    (None, "needs_person", "rejected"): "needs_person",
    # A person replied: the email is finished, whatever the agent made.
    ("replied", None, None): "replied",
    ("replied", None, "pending"): "replied",
    ("replied", None, "approved"): "replied",
    ("replied", None, "rejected"): "replied",
    ("replied", "proposed", "pending"): "replied",
    ("replied", "proposed", "approved"): "replied",
    ("replied", "proposed", "rejected"): "replied",
    ("replied", "proposed", None): "replied",
    ("replied", "needs_person", None): "replied",
    ("replied", "needs_person", "pending"): "replied",
    ("replied", "needs_person", "approved"): "replied",
    ("replied", "needs_person", "rejected"): "replied",
    # A person set it aside: the same.
    ("set_aside", None, None): "set_aside",
    ("set_aside", None, "pending"): "set_aside",
    ("set_aside", None, "approved"): "set_aside",
    ("set_aside", None, "rejected"): "set_aside",
    ("set_aside", "proposed", "pending"): "set_aside",
    ("set_aside", "proposed", "approved"): "set_aside",
    ("set_aside", "proposed", "rejected"): "set_aside",
    ("set_aside", "proposed", None): "set_aside",
    ("set_aside", "needs_person", None): "set_aside",
    ("set_aside", "needs_person", "pending"): "set_aside",
    ("set_aside", "needs_person", "approved"): "set_aside",
    ("set_aside", "needs_person", "rejected"): "set_aside",
}


def test_the_rule_gives_a_status_for_everything_it_may_be_handed() -> None:
    """protects=criterion 13 and the one rule of an email's status:
    `replied` or `set_aside` by the handling; else `new` with no draft;
    `drafted` where the draft's outcome is `proposed` and its proposal is
    pending; and `needs_person` in every other case;
    fails_when=for one of the thirty-six combinations of a handling's
    kind or none, a draft's outcome or none and a proposal's state or
    none, the function gives another status than the one written out
    here: a handling does not decide, a draft whose proposal was rejected
    or approved reads `drafted`, a draft that needs a person reads `new`
    or `drafted`, or an email with no draft reads anything but `new`; or
    the table written out here does not hold every combination;
    no_claim=the function alone, with no database; that a statement
    follows the same rule is the next test's.
    """
    combinations = set(
        itertools.product(
            (None, *HANDLING_KINDS), (None, *DRAFT_OUTCOMES), (None, *PROPOSAL_STATUSES)
        )
    )
    assert len(combinations) == 36
    assert set(STATUS_OF) == combinations
    for handed, expected in STATUS_OF.items():
        assert owner_email_status(*handed) == expected, handed
    assert set(STATUS_OF.values()) == set(OWNER_EMAIL_STATUSES)
    # Written out once more for the five an email of a company can be in.
    assert owner_email_status(None, None, None) == "new"
    assert owner_email_status(None, "proposed", "pending") == "drafted"
    assert owner_email_status(None, "needs_person", None) == "needs_person"
    assert owner_email_status(None, "proposed", "rejected") == "needs_person"
    assert owner_email_status("replied", "proposed", "approved") == "replied"
    assert owner_email_status("set_aside", "proposed", "pending") == "set_aside"


def _under(client: ApiClient, **query: Any) -> list[tuple[str, str]]:
    """The id and the status of every row of the list under a query, two
    to a page."""
    return [(row["id"], row["status"]) for row in every_page(client, 2, **query)]


def _ids(condition: Any) -> set[UUID]:
    """The emails of the company a condition selects."""
    return set(OwnerEmail.objects.filter(condition).values_list("id", flat=True))


@pytest.mark.django_db
def test_the_rows_under_each_status_are_those_whose_own_status_names_it(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 13: the status is one rule, for a row and for a
    statement: on a company with an email of each of the five statuses
    the list under each status holds the rows whose own status names it,
    `waiting` the three that are not finished, and the emails a person
    writes the reply to are the `new` and the `needs_person`;
    fails_when=an email whose draft waits as a pending proposal reads
    anything but `drafted`; one whose draft needs a person, or whose
    proposal a person rejected, reads anything but `needs_person`; one a
    person replied to or set aside reads by its draft and not by its
    handling, whether its proposal was approved, was left waiting or
    there was none; the rows under a status are not exactly those the
    list with no status gives that status; `waiting` is not the rows of
    the three statuses that are not finished; an email is under none or
    under two of the five; the function, handed what the rows hold, gives
    an email another status than the list; a condition of a status
    selects another set than the list shows under it;
    `owner_emails_to_answer` selects a drafted email or leaves out a
    `new` or a `needs_person` one; or the list answers a name that is no
    status with anything but 422;
    no_claim=ten emails, made in an order that sets the statuses apart
    from the order of the list: two new, one drafted, two that need a
    person, three replied and two set aside, by every way an email comes
    to each.
    """
    company = world.company
    manager = world.actors["manager"]
    client = clients["manager"]
    first = company.association_ids[0]
    body = quoting_body(first, company.document_id)

    def taken(subject: str, line: str | None = None) -> UUID:
        return receive(manager, line or company.owner_email, subject=subject)

    def replied_by_hand(email_id: UUID) -> None:
        finalize(client, manager, email_id, reply_body(company, [part("It is noted.")]))
        set_company(company.id)

    set_company(company.id)
    emails: dict[str, UUID] = {}
    # A new one of an owner, which the runner would take up.
    emails["new"] = taken("New, of an owner")
    # A drafted one: its proposal waits.
    emails["drafted"] = taken("Drafted")
    a_draft_that_waits(company.id, emails["drafted"], body)
    # A person replied by hand, with no draft.
    emails["replied by hand"] = taken("Replied by hand")
    replied_by_hand(emails["replied by hand"])
    # A draft that needs a person.
    emails["needs a person"] = taken("Needs a person")
    a_draft_that_needs_a_person(
        company.id,
        emails["needs a person"],
        first,
        disposition="refused",
        reason=REASONS["refused"],
    )
    # A person set one aside, with no draft.
    emails["set aside"] = taken("Set aside", "nobody-on-record@example.com")
    assert set_aside(manager, emails["set aside"]).outcome == "executed"
    # A draft whose proposal a person rejected.
    emails["rejected"] = taken("Its proposal was rejected")
    rejected = a_draft_that_waits(company.id, emails["rejected"], body)
    reject(manager, rejected.its_proposal, "A made-up reason")
    # A draft a person finalized as drafted: its proposal is approved.
    emails["approved"] = taken("Finalized as drafted")
    approved = a_draft_that_waits(company.id, emails["approved"], body)
    executed("approve_proposal", {"proposal_id": str(approved.proposal_id)}, manager)
    # A draft a person replied to by hand, whose proposal still waits.
    emails["replied beside a draft"] = taken("Replied beside a draft")
    a_draft_that_waits(company.id, emails["replied beside a draft"], body)
    replied_by_hand(emails["replied beside a draft"])
    # A draft that needed a person, which a person then set aside.
    emails["set aside after a draft"] = taken("Set aside after a draft")
    a_draft_that_needs_a_person(company.id, emails["set aside after a draft"], first)
    assert set_aside(manager, emails["set aside after a draft"]).outcome == "executed"
    # A new one of an address on no record, which the runner passes over.
    emails["new, of nobody"] = taken("New, of nobody", "nobody-on-record@example.com")

    expected = {
        "new": "new",
        "drafted": "drafted",
        "replied by hand": "replied",
        "needs a person": "needs_person",
        "set aside": "set_aside",
        "rejected": "needs_person",
        "approved": "replied",
        "replied beside a draft": "replied",
        "set aside after a draft": "set_aside",
        "new, of nobody": "new",
    }
    assert list(expected) == list(emails)
    assert set(expected.values()) == set(OWNER_EMAIL_STATUSES)

    reader = clients["read_only"]
    everything = _under(reader)
    # Newest first, each with its own status, written out.
    assert everything == [
        (str(emails[name]), expected[name]) for name in reversed(list(emails))
    ]
    assert OWNER_EMAIL_STATUSES == (
        "new",
        "drafted",
        "needs_person",
        "replied",
        "set_aside",
    )
    for name in OWNER_EMAIL_STATUSES:
        # The rows under a status: those whose own status names it.
        assert _under(reader, status=name) == [
            (email_id, own_status)
            for email_id, own_status in everything
            if own_status == name
        ], name
    assert _under(reader, status="drafted") == [(str(emails["drafted"]), "drafted")]
    assert _under(reader, status="needs_person") == [
        (str(emails["rejected"]), "needs_person"),
        (str(emails["needs a person"]), "needs_person"),
    ]
    assert _under(reader, status="new") == [
        (str(emails["new, of nobody"]), "new"),
        (str(emails["new"]), "new"),
    ]
    assert len(_under(reader, status="replied")) == 3
    assert len(_under(reader, status="set_aside")) == 2
    # `waiting`: the emails of the three statuses that are not finished,
    # each with its own status. No row reads `waiting`.
    assert OWNER_EMAILS_NOT_FINISHED == ("new", "drafted", "needs_person")
    waiting = _under(reader, status="waiting")
    assert waiting == [
        (email_id, own_status)
        for email_id, own_status in everything
        if own_status in OWNER_EMAILS_NOT_FINISHED
    ]
    assert [own_status for _, own_status in waiting] == [
        "new",
        "needs_person",
        "needs_person",
        "drafted",
        "new",
    ]
    assert "waiting" not in {own_status for _, own_status in everything + waiting}
    # Every email is under exactly one of the five.
    under = {name: _under(reader, status=name) for name in OWNER_EMAIL_STATUSES}
    assert sorted(found for rows in under.values() for found, _ in rows) == sorted(
        email_id for email_id, _ in everything
    )
    # A name that is no status of the list.
    for name in ("proposed", "needs_a_person", "Drafted", "to_answer", "finished"):
        assert reader.get(LIST, {"status": name}).status_code == 422, name

    # The function, handed what the rows hold, and the conditions of the
    # statement, say what the list says.
    set_company(company.id)
    kinds = dict(OwnerEmailHandling.objects.values_list("email_id", "kind"))
    drafts = {
        email_id: (outcome, proposal_status)
        for email_id, outcome, proposal_status in OwnerReplyDraft.objects.values_list(
            "email_id", "outcome", "proposal__status"
        )
    }
    assert {name: drafts.get(email_id) for name, email_id in emails.items()} == {
        "new": None,
        "drafted": ("proposed", "pending"),
        "replied by hand": None,
        "needs a person": ("needs_person", None),
        "set aside": None,
        "rejected": ("proposed", "rejected"),
        "approved": ("proposed", "approved"),
        "replied beside a draft": ("proposed", "pending"),
        "set aside after a draft": ("needs_person", None),
        "new, of nobody": None,
    }
    for name, email_id in emails.items():
        assert (
            owner_email_status(kinds.get(email_id), *drafts.get(email_id, (None, None)))
            == expected[name]
        ), name
    by_status = {
        status: {emails[name] for name, own in expected.items() if own == status}
        for status in OWNER_EMAIL_STATUSES
    }
    for status in OWNER_EMAIL_STATUSES:
        assert _ids(owner_emails_with_status(status)) == by_status[status], status
    assert _ids(owner_emails_not_finished()) == (
        by_status["new"] | by_status["drafted"] | by_status["needs_person"]
    )
    # The emails a person writes the reply to: the new and those that
    # need a person, and not the drafted one, which waits as its proposal.
    assert OWNER_EMAILS_TO_ANSWER == ("new", "needs_person")
    assert (
        _ids(owner_emails_to_answer()) == by_status["new"] | by_status["needs_person"]
    )
    assert emails["drafted"] not in _ids(owner_emails_to_answer())
    assert len(_ids(owner_emails_to_answer())) == 4


# How many statements one page of the list sends, written out: the five
# every signed-in request sends, and the reading's own five, ten in all.
OF_A_REQUEST = 5
OF_THE_LIST = 5
IN_ALL = 10


@pytest.mark.django_db
def test_a_page_with_drafts_sends_as_many_statements_as_a_page_without(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 13 and work rule 6: the list sends the same
    number of statements for a page of two as for a page of fifty, one
    more than before this piece at most: the page, its handlings, its
    drafts with the state of each draft's proposal, the people of all its
    addresses and their homes of today, five of its own; and it reads;
    fails_when=a page of fifty sends a statement more than a page of two,
    with no status, under `waiting` or under one of the two new statuses,
    as when a draft or its proposal is asked once for each row; a page
    sends another number of its own than five, or another in all than
    ten; the drafts are read with more than one statement, or a proposal
    is read by a statement of its own; a request changes a row other than
    the session's or takes a lock; or a fenced table holds another row
    afterwards;
    no_claim=fifty-four emails of the fixture's owner, of which eighteen
    are drafted and eighteen need a person, nine of those since their
    proposal was rejected. The number is counted with every statement
    the request sends, as test_list.py counts it for a company with no
    draft.
    """
    company = world.company
    manager = world.actors["manager"]
    first = company.association_ids[0]
    body = quoting_body(first, company.document_id)
    set_company(company.id)
    for number in range(54):
        email_id = receive(
            manager, company.owner_email, subject=f"A made-up question {number}"
        )
        if number % 3 == 1:
            a_draft_that_waits(company.id, email_id, body)
        elif number % 6 == 2:
            a_draft_that_needs_a_person(company.id, email_id, first)
        elif number % 6 == 5:
            waits = a_draft_that_waits(company.id, email_id, body)
            reject(manager, waits.its_proposal)

    client = clients["accountant"]
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()

    every_statement: list[str] = []
    for query, in_all in (
        ({}, 54),
        ({"status": "waiting"}, 54),
        ({"status": "drafted"}, 18),
        ({"status": "needs_person"}, 18),
        ({"status": "new"}, 18),
    ):
        of_two = statements(client, LIST, limit=2, **query)
        of_fifty = statements(client, LIST, limit=50, **query)
        assert len(listed(client, limit=2, **query)["items"]) == 2
        assert len(listed(client, limit=50, **query)["items"]) == min(in_all, 50)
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
            # The drafts' one statement reads each draft's proposal with
            # it: no statement reads the proposals by themselves.
            assert '"proposal"."status"' in reading[2], reading[2]
            assert naming(sent, "proposal") == [], query
            for table in ("owner_email", "owner_email_handling", "owner_reply_draft"):
                assert len(naming(sent, table)) == 1, (query, table)
        every_statement += [*of_two, *of_fifty]

    assert writes(every_statement) == []
    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert len(every_page(client, 50)) == 54
    assert len(every_page(client, 50, status="waiting")) == 54
    assert len(every_page(client, 50, status="drafted")) == 18
