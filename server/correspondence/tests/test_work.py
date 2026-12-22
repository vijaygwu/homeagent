"""An owner's email on Work and beside the side link (criterion 14 of
docs/specs/m4-2-1-owner-emails.md, and work rules 2, 3, 4, 6 and 9): the
tenth kind of work, `owner_email`, is one item for each email that is not
finished; the board's totals are the queue's counts with the kind among
them; the shell's `owner_emails` is the number the list shows under **Not
finished**; and none of the three readings sends a statement more for
thirty emails than for none.

The board, the queue and the shell's count are read over HTTP, as the
pages read them. The lists of the kinds and of the counts are this file's
own, in `readings_support.py`. Every test is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import ROLES, World
from conftest import ApiClient, TwoCompanies
from correspondence.models import OwnerEmail
from correspondence.status import owner_emails_with_status
from correspondence.tests.readings_support import (
    BOARD,
    KINDS,
    QUEUE,
    WAITING,
    board_of,
    every_page,
    kind_of,
    naming,
    one_of_each,
    queue_of,
    staff_session,
    statements,
    their_email,
    waiting_of,
)
from correspondence.tests.support import (
    finalize,
    part,
    receive,
    reply_body,
    set_aside,
)
from tenancy.context import set_company
from work import api as work_api
from work import items as work_items


def _item(email_id: UUID, date: str, title: str | None) -> dict[str, Any]:
    """An owner's email as the queue sends it, every name written out: no
    association, the received day, the subject, a count of 1, and a
    target that holds the page and the email and nothing else."""
    return {
        "association": None,
        "date": date,
        "title": title,
        "agent": None,
        "reason": None,
        "period": None,
        "reconciliation": None,
        "count": 1,
        "target": {
            "page": "owner_email",
            "association_id": None,
            "period": None,
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": None,
            "email_id": str(email_id),
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
        },
        "thing": None,
        "total_cents": None,
        "due": None,
    }


@pytest.mark.django_db
def test_an_email_that_is_not_finished_is_an_item_and_a_finished_one_is_none(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 14 and work rules 3, 4 and 9: Work holds one
    item for each owner's email that is not finished and none for one
    that is, and an item carries names and values: no association, the
    subject as its title, the received day, and a target of the page
    `owner_email` with the email's id;
    fails_when=the kind `owner_email` is not the tenth of the thirteen kinds;
    a replied email or one set aside is an item, or a new one is none;
    the kind's count is not the number of its items; an item holds
    another name than the twelve or another value than those written
    out here; an email with no subject has a title; the target holds
    anything but the page and the email; an item holds a thing, an
    association, a reason, or a count other than 1; or an email is still
    an item after a person replied to it or set it aside;
    no_claim=four emails: a new one, one with no subject, a replied one
    and one set aside; asked under `all` by the read-only staff member.
    """
    company = world.company
    manager = world.actors["manager"]
    emails = one_of_each(world, clients["manager"])
    bare = receive(
        manager, "nobody-on-record@example.com", subject="", received_date="2025-03-05"
    )
    client = clients["read_only"]

    body = queue_of(client, scope="all")

    assert [kind["kind"] for kind in body["kinds"]][9] == "owner_email"
    assert kind_of(body) == {
        "kind": "owner_email",
        "count": 2,
        "items": [
            # An email with no subject has no title: the page words it.
            _item(bare, "2025-03-05", None),
            _item(emails["new"], "2025-03-10", "A made-up new one"),
        ],
    }
    for finished in ("replied", "set_aside"):
        assert str(emails[finished]) not in str(kind_of(body))

    # A person finishes each of the two: the item is gone with it.
    finalize(
        clients["manager"],
        manager,
        emails["new"],
        reply_body(company, [part("Thank you for writing.")]),
    )
    after_reply = kind_of(queue_of(client, scope="all"))
    assert after_reply == {
        "kind": "owner_email",
        "count": 1,
        "items": [_item(bare, "2025-03-05", None)],
    }
    assert set_aside(world.actors["accountant"], bare).outcome == "executed"
    assert kind_of(queue_of(client, scope="all")) == {
        "kind": "owner_email",
        "count": 0,
        "items": [],
    }


@pytest.mark.django_db
def test_the_oldest_received_day_stands_first_and_the_count_is_exact_past_twenty(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 14 and work rule 4: the kind shows its twenty
    oldest emails, by received day and then by id, and its count is the
    number of all that are not finished;
    fails_when=of 26 emails that wait the items are not the twenty with
    the earliest received days, each day's by id; the items stand by the
    time they were taken in, or newest first as the list has them; the
    kind shows more than twenty; the count is 20 and not 26; or a
    finished email is counted;
    no_claim=the emails are taken in on five days in an order unlike that
    of their ids, and two more are finished: one replied and one set
    aside.
    """
    company = world.company
    manager = world.actors["manager"]
    days = ["2025-03-07", "2025-03-03", "2025-03-06", "2025-03-04", "2025-03-05"]
    taken = [
        (
            days[number % 5],
            receive(
                manager,
                company.owner_email,
                subject=f"A made-up question {number}",
                received_date=days[number % 5],
            ),
        )
        for number in range(26)
    ]
    # Two finished ones, of the earliest day there is.
    early = [
        receive(manager, company.owner_email, received_date="2025-03-01")
        for _ in range(2)
    ]
    finalize(
        clients["manager"],
        manager,
        early[0],
        reply_body(company, [part("Thank you for writing.")]),
    )
    assert set_aside(manager, early[1]).outcome == "executed"
    waiting = sorted(taken)
    assert [day for day, _ in waiting] != [day for day, _ in taken]

    kind = kind_of(queue_of(clients["manager"], scope="all"))

    assert kind["count"] == 26
    assert len(kind["items"]) == 20
    assert [item["target"]["email_id"] for item in kind["items"]] == [
        str(email_id) for _, email_id in waiting[:20]
    ]
    assert [item["date"] for item in kind["items"]] == [day for day, _ in waiting[:20]]
    assert kind["items"][0]["date"] == "2025-03-03"
    assert kind["items"][-1]["date"] == "2025-03-06"
    assert sum(item["count"] for item in kind["items"]) == 20


@pytest.mark.django_db
def test_the_kind_holds_nothing_for_an_association(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 14: an owner's email has no association, as an
    invoice email has none, so the work of one association holds none,
    and no square of the board counts one;
    fails_when=the queue asked for an association holds an owner's email
    or counts one; a square of the board holds the kind; the queue or the
    tally of a scope that does not hold the items of no association
    counts an owner's email; or a scope that holds them does not;
    no_claim=three emails that wait and both associations of the
    fixture; the scope that is not unplaced is asked of the two functions
    themselves, since the queue's endpoint makes one only for an
    association.
    """
    company = world.company
    manager = world.actors["manager"]
    for number in range(3):
        receive(manager, company.owner_email, subject=f"A made-up question {number}")
    client = clients["admin"]

    for association_id in company.association_ids:
        body = queue_of(client, association_id=str(association_id))
        assert kind_of(body) == {"kind": "owner_email", "count": 0, "items": []}
    for scope in ("all", "mine"):
        board = board_of(client, scope=scope)
        assert board["totals"]["owner_email"] == 3, scope
        for square in board["items"]:
            assert "owner_email" not in square["kinds"], scope
        assert kind_of(queue_of(client, scope=scope))["count"] == 3, scope

    # The two functions, under a scope that does not hold the items of no
    # association, and under ones that do.
    def of_scope(scope: work_items.Scope) -> tuple[int, int, int]:
        (found,) = [
            kind for kind in work_items.queue(scope) if kind.kind == "owner_email"
        ]
        counted = work_items.tally(scope)
        assert len(found.items) == found.count
        return (
            found.count,
            counted.unplaced_by_kind["owner_email"],
            sum(kinds["owner_email"] for kinds in counted.by_association.values()),
        )

    both = frozenset(company.association_ids)
    set_company(company.id)
    assert of_scope(work_items.Scope(association_ids=both, unplaced=False)) == (0, 0, 0)
    assert of_scope(work_items.Scope(association_ids=None, unplaced=False)) == (0, 0, 0)
    assert of_scope(work_items.Scope(association_ids=both, unplaced=True)) == (3, 3, 0)
    assert of_scope(work_items.Scope(association_ids=None, unplaced=True)) == (3, 3, 0)
    nobodys = work_items.Scope(association_ids=frozenset(), unplaced=True)
    assert of_scope(nobodys) == (3, 3, 0)


@pytest.mark.django_db
def test_the_boards_totals_are_the_queues_counts_with_the_kind_among_them(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 14 and work rule 9: the board says what waits
    by kind, and its totals are the queue's counts, the owners' emails
    among them, so a total of Today leads to a card of Work headed by the
    same number;
    fails_when=under `all`, under `mine` or with no scope asked, for any
    of the four roles, the board's total of a kind is not that kind's
    count in the queue, or a kind that is missing from the totals has a
    count other than 0; the total of `owner_email` is not the three
    emails that wait, as when the board does not count the kind or
    counts a finished one; the kind is not the last key of the totals;
    the emails are not among the items of no association; or the totals
    do not add up to the squares and the unplaced;
    no_claim=the fixture's company, with its proposal and its invoice
    email, and five owners' emails: three that wait, one replied and one
    set aside. The other nine kinds are held to the queue here only as
    far as the fixture has them; their own test is the work's.
    """
    manager = world.actors["manager"]
    one_of_each(world, clients["manager"])
    for number in range(2):
        receive(manager, "nobody-on-record@example.com", subject=f"One more {number}")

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
            # Written out: the three that wait, of no association.
            assert totals["owner_email"] == counts["owner_email"] == 3, (role, query)
            assert list(totals)[-1] == "owner_email", (role, query)
            assert sum(totals.values()) == (
                sum(square["waiting"] for square in board["items"]) + board["unplaced"]
            ), (role, query)
    # The fixture's proposal and its invoice email, and the three.
    everything = board_of(clients["read_only"], scope="all")
    assert everything["totals"] == {
        "proposal": 1,
        "invoice_email": 1,
        "owner_email": 3,
    }
    assert everything["unplaced"] == 5


@pytest.mark.django_db
def test_the_count_beside_the_link_is_the_number_the_list_shows_as_not_finished(
    world: World,
    clients: dict[str, ApiClient],
    two_companies: TwoCompanies,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=criterion 14, work rule 2 and look rule 4: the shell's
    `owner_emails` is the number the list of owners' emails shows under
    **Not finished**, by that page's own rule, and `work` grows by one
    for each such email;
    fails_when=the answer holds another key than the seven; for any of
    the four roles `owner_emails` is not the number of rows the list
    gives under `status=waiting`, every page counted, as when every email
    is counted or a finished one; `work` does not grow by exactly the
    emails that wait, or is not the sum of the queue's thirteen counts; any
    of the three other counts moves; a finished email is still counted;
    anything of company B is counted, or company B counts company A's;
    or the count does not follow when the name the reading reads for its
    rule is replaced;
    no_claim=seven emails of company A, five that wait and two finished,
    and one of company B; the admin has the fixture's two associations
    assigned and the three others none.
    """
    company = world.company
    manager = world.actors["manager"]
    before = {role: waiting_of(clients[role]) for role in ROLES}
    for counted in before.values():
        assert counted["owner_emails"] == 0

    emails = one_of_each(world, clients["manager"])
    more = [
        receive(manager, company.owner_email, subject=f"A made-up question {number}")
        for number in range(4)
    ]

    for role in ROLES:
        client = clients[role]
        counted = waiting_of(client)
        not_finished = every_page(client, 2, status="waiting")
        assert {row["status"] for row in not_finished} == {"new"}
        assert counted["owner_emails"] == len(not_finished) == 5, role
        assert len(every_page(client, 2)) == 7, role
        assert counted == {
            **before[role],
            "owner_emails": 5,
            "work": before[role]["work"] + 5,
        }, role
        # Work's is what its page counts, with the tenth kind in it.
        assert counted["work"] == sum(
            kind["count"] for kind in queue_of(client)["kinds"]
        ), role
        assert counted["work"] == sum(board_of(client)["totals"].values()), role
    # Written out for one who has no association: the fixture's proposal
    # and invoice email, and the five.
    assert waiting_of(clients["read_only"]) == {
        "work": 7,
        "invoice_emails": 1,
        "questionnaires": 0,
        "owner_emails": 5,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }

    # Finishing one takes it from both counts.
    assert set_aside(manager, more[0]).outcome == "executed"
    finalize(
        clients["manager"],
        manager,
        more[1],
        reply_body(company, [part("Thank you for writing.")]),
    )
    reader = clients["read_only"]
    assert waiting_of(reader) == {
        "work": 5,
        "invoice_emails": 1,
        "questionnaires": 0,
        "owner_emails": 3,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }
    assert len(every_page(reader, 2, status="waiting")) == 3

    # Company B counts its own one and none of company A's.
    as_b = staff_session(two_companies.b)
    theirs_before = waiting_of(as_b)
    assert theirs_before["owner_emails"] == 0
    their_email(two_companies)
    assert waiting_of(as_b) == {
        **theirs_before,
        "owner_emails": 1,
        "work": theirs_before["work"] + 1,
    }
    assert waiting_of(reader)["owner_emails"] == 3

    # The rule is read by its name when the count is asked: replaced by
    # the condition of the replied emails, the count follows.
    monkeypatch.setattr(
        work_api,
        "owner_emails_not_finished",
        lambda: owner_emails_with_status("replied"),
    )
    assert waiting_of(reader)["owner_emails"] == 2
    assert str(emails["replied"]) in {
        row["id"] for row in every_page(reader, 2, status="replied")
    }


@pytest.mark.django_db
def test_work_asks_the_one_rule_of_an_emails_status(
    world: World, clients: dict[str, ApiClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=work rule 2: which owners' emails wait on Work is the one
    rule of `correspondence/status.py`, read by its name, and Work has
    no condition of its own: the kind `owner_email` reads the emails a
    person writes the reply to, `owner_emails_to_answer`, and the shell's
    count the emails that are not finished, `owner_emails_not_finished`
    (docs/specs/m4-2-2-owner-reply-agent.md, "Work's kind and the
    status's names");
    fails_when=the queue's items, its count or the board's total of the
    kind do not follow when the name `work/items.py` reads for the rule
    is replaced, as when the condition is written out again there; the
    kind reads the name the shell's count reads, or the shell's count the
    kind's; or the shell's `owner_emails` does not follow when the name
    `work/api.py` reads is replaced;
    no_claim=the rule is replaced by the condition of the emails set
    aside, and for the shell's count by that of the replied; what the
    real ones select is the test of the list's and test_draft_work.py's.
    """
    emails = one_of_each(world, clients["manager"])
    client = clients["accountant"]
    kind = kind_of(queue_of(client, scope="all"))
    assert [item["target"]["email_id"] for item in kind["items"]] == [
        str(emails["new"])
    ]
    assert waiting_of(client)["owner_emails"] == 1
    # Each file of the work reads one name of the rule and not the
    # other's.
    assert not hasattr(work_items, "owner_emails_not_finished")
    assert not hasattr(work_api, "owner_emails_to_answer")

    monkeypatch.setattr(
        work_items,
        "owner_emails_to_answer",
        lambda: owner_emails_with_status("set_aside"),
    )

    kind = kind_of(queue_of(client, scope="all"))
    assert (kind["count"], [item["target"]["email_id"] for item in kind["items"]]) == (
        1,
        [str(emails["set_aside"])],
    )
    assert board_of(client, scope="all")["totals"]["owner_email"] == 1
    # The shell's count reads its own name: it has not moved with the
    # kind's, and follows when its own is replaced, by the condition of
    # the two finished emails.
    assert waiting_of(client)["owner_emails"] == 1
    monkeypatch.setattr(
        work_api,
        "owner_emails_not_finished",
        lambda: (
            owner_emails_with_status("replied") | owner_emails_with_status("set_aside")
        ),
    )
    assert waiting_of(client)["owner_emails"] == 2
    # And the kind has not moved with the shell's.
    assert kind_of(queue_of(client, scope="all"))["count"] == 1


# How many statements each of the three readings sends for the owners'
# emails, written out: the queue a count and the first twenty, the board a
# count, and the shell's count the board's and its own list's.
OF_THE_KIND = {"queue": 2, "board": 1, "count": 2}


@pytest.mark.django_db
def test_no_reading_sends_a_statement_more_for_thirty_emails_than_for_none(
    world: World, clients: dict[str, ApiClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 14's statements and work rule 6: the board, the
    queue and the shell's count send a number of statements that does not
    grow with the owners' emails: two for the kind in the queue, a count
    and the first twenty, one in the board, and two in the shell's
    count, the board's and the list's own;
    fails_when=one of the three sends a statement more with thirty
    emails that wait than with none; the queue reads the table
    `owner_email` with another number of statements than two, the board
    than one, or the shell's count than two; or, with the kind's two
    functions of `work/items.py` put aside, the queue does not send
    exactly two statements fewer, the board one, and the shell's count
    one, the one that is left being its list's own count;
    no_claim=the fixture's company, asked under `all` by the manager;
    the numbers of the three readings as wholes are not written out
    here, since they grow with what the board holds of other kinds: they
    are compared with each other, and the kind's own are held.
    """
    company = world.company
    manager = world.actors["manager"]
    client = clients["manager"]

    def asked() -> dict[str, list[str]]:
        return {
            "queue": statements(client, QUEUE, scope="all"),
            "board": statements(client, BOARD, scope="all"),
            "count": statements(client, WAITING),
        }

    with_none = asked()
    for number in range(30):
        receive(manager, company.owner_email, subject=f"A made-up question {number}")
    with_thirty = asked()

    assert kind_of(queue_of(client, scope="all"))["count"] == 30
    assert waiting_of(client)["owner_emails"] == 30
    for name, sent in with_thirty.items():
        assert len(sent) == len(with_none[name]), name
        # The kind's own statements, with thirty emails as with none.
        assert len(naming(sent, "owner_email")) == OF_THE_KIND[name], name
        assert len(naming(with_none[name], "owner_email")) == OF_THE_KIND[name], name

    # What the kind added: with its two functions put aside the queue
    # sends two fewer and the board one. The shell's count sends one
    # fewer, the board's, and keeps its list's own.
    monkeypatch.setattr(
        work_items, "_waiting_owner_emails", lambda: OwnerEmail.objects.none()
    )
    monkeypatch.setattr(work_items, "_first_owner_emails", list)
    without = asked()
    assert {
        name: len(with_thirty[name]) - len(sent) for name, sent in without.items()
    } == {"queue": 2, "board": 1, "count": 1}
    assert {
        name: len(naming(sent, "owner_email")) for name, sent in without.items()
    } == {
        "queue": 0,
        "board": 0,
        "count": 1,
    }
