"""A drafted reply on Work and beside the side link (criterion 14 of
docs/specs/m4-2-2-owner-reply-agent.md, and work rules 2, 3, 4, 6 and 9):
an email whose status is `drafted` waits once, as its proposal, whose
link opens the email; an email that needs a person is an item of the kind
`owner_email`, as a new one is; the board's totals equal the queue's
counts; the shell's `owner_emails` is the number the list shows under
**Not finished**; and none of the three readings sends a statement more
for many drafted emails than for few.

The board, the queue and the shell's count are read over HTTP, as the
pages read them. An email with no draft on Work is test_work.py's. Every
test is rolled back.
"""

import datetime
from collections import Counter
from typing import Any
from uuid import UUID

import pytest

from actions.models import Proposal
from actions.tests.world import ROLES, World
from conftest import ApiClient, executed, run_command
from correspondence.models import OwnerEmail
from correspondence.status import owner_emails_with_status
from correspondence.tests.drafts_support import (
    AGENT_NAME,
    FINALIZE,
    a_draft_that_needs_a_person,
    a_draft_that_waits,
    letter_digest,
    quoting_body,
    reject,
)
from correspondence.tests.readings_support import (
    BOARD,
    KINDS,
    QUEUE,
    WAITING,
    board_of,
    email_thing,
    every_page,
    kind_of,
    naming,
    queue_of,
    statements,
    waiting_of,
)
from correspondence.tests.support import receive, set_aside
from tenancy.context import set_company
from work import api as work_api
from work import items as work_items


def _email_item(email_id: UUID, date: str, title: str | None) -> dict[str, Any]:
    """An owner's email as the queue sends it under the kind
    `owner_email`, every name written out: no association, the received
    day, the subject, a count of 1, and a target that holds the page and
    the email and nothing else."""
    return {
        "association": None,
        "date": date,
        "title": title,
        "agent": None,
        "reason": None,
        "period": None,
        "reconciliation": None,
        "count": 1,
        "target": _target(email_id),
        "thing": None,
        "total_cents": None,
        "due": None,
    }


def _target(email_id: UUID | None, page: str = "owner_email") -> dict[str, Any]:
    """A target that holds a page and an email, or a page alone."""
    return {
        "page": page,
        "association_id": None,
        "period": None,
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": None,
        "email_id": None if email_id is None else str(email_id),
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
    }


def _replies(body: dict[str, Any]) -> list[dict[str, Any]]:
    """The proposals of `finalize_owner_reply` among the queue's
    proposals, in the queue's order."""
    return [
        item for item in kind_of(body, "proposal")["items"] if item["title"] == FINALIZE
    ]


def _naming_the_email(body: dict[str, Any], email_id: UUID) -> list[str]:
    """The kinds of the queue's items whose target opens that email."""
    return [
        kind["kind"]
        for kind in body["kinds"]
        for item in kind["items"]
        if item["target"]["email_id"] == str(email_id)
    ]


@pytest.mark.django_db
def test_a_drafted_email_waits_once_as_its_proposal_whose_link_opens_the_email(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 14 and work rules 3, 4 and 9: Work holds a
    drafted email once, as its proposal, whose target is the page
    `owner_email` with the email's id, so that the proposal's link opens
    the email; an email that needs a person is an item of the kind
    `owner_email`, as a new one is; and a proposal of
    `finalize_owner_reply` that no draft names is decided on no page;
    fails_when=a drafted email is an item of the kind `owner_email`, or
    is on Work twice, or not at all; its proposal's target is the audit
    log, another email, or holds an association; the proposal's item
    holds another agent than the one that drafted, another thing than
    the email's, or another name than the twelve; an email that needs a
    person, by its draft or since its proposal was rejected, is no item
    of the kind `owner_email`; a rejected or an approved proposal still
    waits; an approved draft's email is still an item; or a proposal of
    the command by another agent, which no row of `owner_reply_draft`
    names, opens the email's page;
    no_claim=the fixture's company, asked under `all` by the read-only
    staff member: a new email, one that needs a person, two drafted
    ones, of which the manager then rejects one and approves the other,
    and one the fixture's own agent proposed a reply to.
    """
    company = world.company
    manager = world.actors["manager"]
    first = company.association_ids[0]
    body = quoting_body(first, company.document_id)
    set_company(company.id)

    def taken(subject: str, day: str) -> UUID:
        return receive(manager, company.owner_email, subject=subject, received_date=day)

    new = taken("A new one", "2025-03-04")
    first_drafted = taken("A drafted one", "2025-03-05")
    waits = a_draft_that_waits(company.id, first_drafted, body)
    for_a_person = taken("One for a person", "2025-03-06")
    a_draft_that_needs_a_person(company.id, for_a_person, first)
    second_drafted = taken("Another drafted one", "2025-03-07")
    also_waits = a_draft_that_waits(company.id, second_drafted, body)
    # A reply the fixture's own agent proposed, which nothing records as
    # a draft: the email is still new.
    stray = taken("Proposed by another agent", "2025-03-08")
    proposed = run_command(
        FINALIZE,
        {
            "email_id": str(stray),
            **body,
            "letter_sha256": letter_digest(stray, body),
        },
        world.agent,
    )
    assert proposed.outcome == "proposed", proposed
    today = Proposal.objects.get(pk=waits.its_proposal).created_at
    proposed_on = today.astimezone(datetime.UTC).date().isoformat()
    client = clients["read_only"]

    queue = queue_of(client, scope="all")

    # The kind `owner_email`: the new ones and the one that needs a
    # person, oldest received day first, and neither drafted one.
    assert kind_of(queue) == {
        "kind": "owner_email",
        "count": 3,
        "items": [
            _email_item(new, "2025-03-04", "A new one"),
            _email_item(for_a_person, "2025-03-06", "One for a person"),
            _email_item(stray, "2025-03-08", "Proposed by another agent"),
        ],
    }
    # The drafted replies' proposals, each of which opens its email.
    assert _replies(queue) == [
        {
            "association": {"id": str(first), "name": "Alder Association 1"},
            "date": proposed_on,
            "title": FINALIZE,
            "agent": agent,
            "reason": None,
            "period": None,
            "reconciliation": None,
            "count": 1,
            "target": target,
            "thing": email_thing(email_id, subject, day),
            "total_cents": None,
            "due": None,
        }
        for email_id, subject, day, agent, target in (
            (
                first_drafted,
                "A drafted one",
                "2025-03-05",
                AGENT_NAME,
                _target(first_drafted),
            ),
            (
                second_drafted,
                "Another drafted one",
                "2025-03-07",
                AGENT_NAME,
                _target(second_drafted),
            ),
            # No draft names this one: it is decided on no page.
            (
                stray,
                "Proposed by another agent",
                "2025-03-08",
                "Alder Agent",
                _target(None, "audit"),
            ),
        )
    ]
    # Each drafted email is on Work once, as its proposal; the others
    # once, as an email.
    assert _naming_the_email(queue, first_drafted) == ["proposal"]
    assert _naming_the_email(queue, second_drafted) == ["proposal"]
    for email_id in (new, for_a_person, stray):
        assert _naming_the_email(queue, email_id) == ["owner_email"]
    # The fixture's own proposal and the three.
    assert kind_of(queue, "proposal")["count"] == 4

    # A person rejects one draft: its email needs a person, and is an
    # item of the kind. A person approves the other: it is finished.
    set_company(company.id)
    reject(manager, waits.its_proposal, "A made-up reason")
    executed("approve_proposal", {"proposal_id": str(also_waits.its_proposal)}, manager)
    queue = queue_of(client, scope="all")
    assert kind_of(queue) == {
        "kind": "owner_email",
        "count": 4,
        "items": [
            _email_item(new, "2025-03-04", "A new one"),
            _email_item(first_drafted, "2025-03-05", "A drafted one"),
            _email_item(for_a_person, "2025-03-06", "One for a person"),
            _email_item(stray, "2025-03-08", "Proposed by another agent"),
        ],
    }
    assert [item["target"] for item in _replies(queue)] == [_target(None, "audit")]
    assert _naming_the_email(queue, first_drafted) == ["owner_email"]
    assert _naming_the_email(queue, second_drafted) == []
    assert kind_of(queue, "proposal")["count"] == 2


@pytest.mark.django_db
def test_the_boards_totals_are_the_queues_counts_with_drafts_among_them(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 14 and work rule 9: the board's totals equal
    the queue's counts on a company with an email of each status that is
    not finished, and a drafted email is counted once, among the
    proposals, and not among the owners' emails;
    fails_when=under `all`, under `mine` or with no scope asked, for any
    of the four roles, the board's total of a kind is not that kind's
    count in the queue; the total of `owner_email` is not the two emails
    a person writes the reply to, as when a drafted one is counted there
    too; the total of `proposal` does not hold the drafted reply's; or
    the totals do not add up to the squares and the unplaced;
    no_claim=the fixture's company, with its proposal and its invoice
    email, and three owners' emails: one new, one drafted and one that
    needs a person. The drafted reply's proposal is of the fixture's
    first association, which only the admin is assigned.
    """
    company = world.company
    manager = world.actors["manager"]
    first = company.association_ids[0]
    set_company(company.id)
    receive(manager, company.owner_email, subject="A new one")
    drafted = receive(manager, company.owner_email, subject="A drafted one")
    a_draft_that_waits(company.id, drafted, quoting_body(first, company.document_id))
    for_a_person = receive(manager, company.owner_email, subject="One for a person")
    a_draft_that_needs_a_person(company.id, for_a_person, first)

    for role in ROLES:
        client = clients[role]
        for query in ({"scope": "all"}, {"scope": "mine"}, {}):
            board = board_of(client, **query)
            totals = board["totals"]
            counts = {
                kind["kind"]: kind["count"]
                for kind in queue_of(client, **query)["kinds"]
            }
            assert list(counts) == KINDS
            for kind in KINDS:
                assert counts[kind] == totals.get(kind, 0), (role, query, kind)
            # Written out: the two a person writes the reply to.
            assert totals["owner_email"] == counts["owner_email"] == 2, (role, query)
            assert sum(totals.values()) == (
                sum(square["waiting"] for square in board["items"]) + board["unplaced"]
            ), (role, query)
    # The fixture's proposal and the drafted reply's, the fixture's
    # invoice email, and the two.
    everything = board_of(clients["read_only"], scope="all")
    assert everything["totals"] == {
        "proposal": 2,
        "invoice_email": 1,
        "owner_email": 2,
    }
    # The drafted reply's proposal is of an association: it stands in
    # that association's square, and the four others in none.
    assert everything["unplaced"] == 4
    (square,) = [
        square
        for square in everything["items"]
        if square["association_id"] == str(first)
    ]
    assert square["kinds"].get("proposal") == 1


@pytest.mark.django_db
def test_the_count_beside_the_link_holds_every_email_that_is_not_finished(
    world: World, clients: dict[str, ApiClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 14, work rule 2 and look rule 4: the shell's
    `owner_emails` is the number the list shows under **Not finished**,
    the drafted emails among them, while the kind `owner_email` of Work
    holds the emails a person writes the reply to; and `work` counts a
    drafted email once, as its proposal;
    fails_when=for any of the four roles `owner_emails` is not the number
    of rows the list gives under `status=waiting`, as when a drafted
    email is left out of the count; the kind `owner_email` counts a
    drafted email; `work` does not grow by one for each of the three
    emails, or is not the sum of the queue's ten counts; `owner_emails`
    still counts an email a person finished; or the shell's count and
    the kind read one name of the rule, so that both follow when the
    kind's is replaced;
    no_claim=three emails that are not finished, one of each status, and
    then the same after the manager set the new one aside; the read-only
    staff member has no association and the admin both.
    """
    company = world.company
    manager = world.actors["manager"]
    first = company.association_ids[0]
    before = {role: waiting_of(clients[role]) for role in ROLES}
    set_company(company.id)
    new = receive(manager, company.owner_email, subject="A new one")
    drafted = receive(manager, company.owner_email, subject="A drafted one")
    a_draft_that_waits(company.id, drafted, quoting_body(first, company.document_id))
    for_a_person = receive(manager, company.owner_email, subject="One for a person")
    a_draft_that_needs_a_person(company.id, for_a_person, first)

    for role in ROLES:
        client = clients[role]
        counted = waiting_of(client)
        not_finished = every_page(client, 2, status="waiting")
        assert sorted(row["status"] for row in not_finished) == [
            "drafted",
            "needs_person",
            "new",
        ]
        assert counted["owner_emails"] == len(not_finished) == 3, role
        queue = queue_of(client)
        assert kind_of(queue)["count"] == 2, role
        assert counted["work"] == sum(kind["count"] for kind in queue["kinds"]), role
        assert counted["work"] == sum(board_of(client)["totals"].values()), role
    # The three emails add three to Work, two as emails and one as a
    # proposal: for the admin, whose associations hold the drafted
    # reply's, and for one with no association, who is shown all.
    for role in ROLES:
        assert waiting_of(clients[role]) == {
            **before[role],
            "owner_emails": 3,
            "work": before[role]["work"] + 3,
        }, role

    # A person finishes the new one: both counts follow.
    assert set_aside(manager, new).outcome == "executed"
    reader = clients["admin"]
    assert waiting_of(reader)["owner_emails"] == 2
    assert kind_of(queue_of(reader))["count"] == 1

    # The two names of the rule are read apart: with the kind's replaced
    # by a condition that selects nothing, the kind is empty and the
    # shell's count is as it was; with the shell's replaced as well, the
    # count follows.
    monkeypatch.setattr(
        work_items,
        "owner_emails_to_answer",
        lambda: owner_emails_with_status("replied"),
    )
    assert not OwnerEmail.objects.filter(owner_emails_with_status("replied")).exists()
    assert kind_of(queue_of(reader))["count"] == 0
    assert waiting_of(reader)["owner_emails"] == 2
    monkeypatch.setattr(
        work_api,
        "owner_emails_not_finished",
        lambda: owner_emails_with_status("set_aside"),
    )
    assert waiting_of(reader)["owner_emails"] == 1


# How many statements each of the three readings sends that read the
# drafts' table, written out: the queue one, for where its proposals are
# decided, and the board and the shell's count none.
OF_THE_DRAFTS = {"queue": 1, "board": 0, "count": 0}


def _first_tables(sent: list[str]) -> Counter[str]:
    """How many statements read each table: the table a statement's first
    `FROM` names, as the ORM quotes it or as a statement written by hand
    names it."""
    return Counter(
        sql.split(" FROM ", 1)[1].split()[0].strip('"')
        for sql in sent
        if " FROM " in sql
    )


@pytest.mark.django_db
def test_no_reading_sends_a_statement_more_for_many_drafts_than_for_few(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 14's statements and work rule 6: the board, the
    queue and the shell's count send a number of statements that does not
    grow with the drafted emails; the queue reads the drafts' table once,
    for where its proposals are decided, and the board and the shell's
    count never: an email's status is part of the statements they sent
    before;
    fails_when=one of the three sends a statement more with twenty-four
    drafted emails than with three; the board or the shell's count sends
    one more with three than with none, or the queue any but the three
    it sends for a proposal of an association whose thing is an owner's
    email; or the queue reads `owner_reply_draft` with another number of
    statements than one, with no draft, with three or with many, or the
    board or the shell's count with any;
    no_claim=the fixture's company, asked under `all` by the manager;
    the numbers of the three readings as wholes are not written out
    here, since they grow with what the board holds of other kinds: they
    are compared with each other, and the drafts' own are held. Each
    drafted email has a proposal, of which the queue lists twenty.
    """
    company = world.company
    manager = world.actors["manager"]
    first = company.association_ids[0]
    client = clients["manager"]
    body = quoting_body(first, company.document_id)

    def asked() -> dict[str, list[str]]:
        sent = {
            "queue": statements(client, QUEUE, scope="all"),
            "board": statements(client, BOARD, scope="all"),
            "count": statements(client, WAITING),
        }
        set_company(company.id)
        return sent

    def draft(number: int) -> None:
        email_id = receive(
            manager, company.owner_email, subject=f"A made-up question {number}"
        )
        if number % 4 == 3:
            a_draft_that_needs_a_person(company.id, email_id, first)
        else:
            a_draft_that_waits(company.id, email_id, body)

    with_none = asked()
    for number in range(4):
        draft(number)
    with_three = asked()
    for number in range(4, 32):
        draft(number)
    with_many = asked()

    queue = queue_of(client, scope="all")
    # Twenty-four drafted and eight that need a person; the fixture's own
    # proposal beside the twenty-four.
    assert kind_of(queue, "proposal")["count"] == 25
    assert len(kind_of(queue, "proposal")["items"]) == work_items.QUEUE_LIMIT == 20
    assert kind_of(queue)["count"] == 8
    assert waiting_of(client)["owner_emails"] == 32
    for name in ("queue", "board", "count"):
        assert len(with_many[name]) == len(with_three[name]), name
        for sent in (with_none[name], with_three[name], with_many[name]):
            assert len(naming(sent, "owner_reply_draft")) == OF_THE_DRAFTS[name], name
        # What the first drafted replies add, which more of them do not
        # add to: nothing to the board and to the shell's count; and to
        # the queue three statements it sent before this piece for a
        # proposal of an association whose thing is an owner's email: the
        # association's name, the close's preparations of that
        # association, and the email its thing names.
        assert _first_tables(with_three[name]) - _first_tables(with_none[name]) == (
            {"association": 1, "close_preparation": 1, "owner_email": 1}
            if name == "queue"
            else {}
        ), name
        assert _first_tables(with_many[name]) == _first_tables(with_three[name]), name
