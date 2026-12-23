"""The counts beside six links of the side navigation (U5-11 of
docs/specs/u5-rows-that-name-the-thing.md, and the count's half of U5-12).

`GET /api/work/waiting` answers seven whole numbers, and none has a rule
of its own: `work` is what the Work page counts for the person who asks,
`invoice_emails` what the inbox opens on, and `questionnaires` what the
lender questionnaires open on. Each is held here to the reading of the page
it stands beside, over HTTP, as the shell reads it.

Nothing is imported from another test file but `support.py`: the work of
every kind is made here. Every test is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts, table_rows
from agents import api as agents_api
from agents.api import emails_with_status
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import StandInQuestionnaireModel
from agents.tests import lender_support
from agents.tests.lender_support import ScriptedQuestionnaireModel, build_desk
from agents.tests.support import Inbox
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, staff_actor
from ledger.tests.books import books_of, new_books
from ledger.tests.closing import close
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill, pay_bill
from tenancy.context import set_company
from work import api as work_api
from work.tests.support import (
    BOARD,
    banked_books,
    board,
    emails_in_every_state,
    queue,
    quiet_statement,
    reconciled_statement,
)
from world.questions import KINDS_BY_CODE

WAITING = "/api/work/waiting"
EMAILS = "/api/invoice-emails"
QUESTIONNAIRES = "/api/lender-questionnaires"
OWNER_EMAILS = "/api/owner-emails"
OWNER_QUESTIONS = "/api/owner-questions"
VENDOR_SUBMISSIONS = "/api/vendor-submissions"
ARCHITECTURAL_REQUESTS = "/api/architectural-requests"
RESERVE_CASH = KINDS_BY_CODE["F01"].wordings[0]
# A statement that reads the bank's figures of one statement's month.
FIGURES = "WITH cash AS"


def _waiting(client: ApiClient) -> dict[str, int]:
    """The seven counts, which must answer 200 with their seven keys."""
    response = client.get(WAITING)
    assert response.status_code == 200, response.content
    body: dict[str, int] = response.json()
    assert set(body) == {
        "work",
        "invoice_emails",
        "questionnaires",
        "owner_emails",
        "owner_questions",
        "vendor_submissions",
        "architectural_requests",
    }
    return body


def _paged(client: ApiClient, path: str) -> list[dict[str, Any]]:
    """Every item of a list under `status=waiting`, two to a page,
    following each cursor to the end."""
    items: list[dict[str, Any]] = []
    cursor = None
    for _ in range(200):
        asked: dict[str, Any] = {"status": "waiting", "limit": 2}
        if cursor is not None:
            asked["cursor"] = cursor
        response = client.get(path, asked)
        assert response.status_code == 200, response.content
        items += response.json()["items"]
        cursor = response.json()["next_cursor"]
        if cursor is None:
            return items
    raise AssertionError("the list has no end")


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


def _assign(world: World, role: str, association_id: UUID) -> None:
    executed(
        "assign_staff",
        {
            "association_id": str(association_id),
            "staff_user_id": str(world.staff_ids[role]),
            "assigned": True,
        },
        world.admin,
    )


def _work_of_every_kind(inbox: Inbox) -> dict[str, UUID]:
    """Company A with an item of every kind, an email in each of its five
    states and a questionnaire in each of its four.

    The emails: the fixture's, which needs a person, and a new one, one
    whose coding waits, one that needs a person, an approved and a rejected
    one. The approved coding left one bill to approve in the inbox's
    association, which is the admin's.

    `admins`: one open bill and two approved ones, assigned to the admin.
    `managers`: four open bills and a paid one, assigned to the manager.
    `unreconciled`: a bank statement that is not reconciled.
    `ready`: its one bank account is reconciled, so January is ready.
    `closed`: January is closed and has no packet.
    `lenders`: the lender's desk, whose January is closed and has no
    packet, with a new questionnaire, one whose draft waits, one that needs
    a person and one that was finalized by an approval. The fixture's own
    questionnaire is finalized too.
    """
    world = inbox.world
    admin = world.admin
    emails_in_every_state(inbox)
    vendor_id = new_vendor(admin)
    admins = new_books(admin, operating=100_000)
    new_bill(admin, admins, vendor_id, 1_000, "2025-03-10")
    for number in range(2):
        approved = new_bill(admin, admins, vendor_id, 2_000 + number, "2025-03-11")
        approve(world.actors["manager"], approved, "2025-03-12")
    _assign(world, "admin", admins.association_id)
    managers = new_books(admin, operating=100_000)
    for number in range(4):
        new_bill(admin, managers, vendor_id, 4_000 + number, "2025-03-13")
    paid = new_bill(admin, managers, vendor_id, 5_000, "2025-03-14")
    approve(world.actors["manager"], paid, "2025-03-15")
    pay_bill(world.actors["accountant"], paid, "2025-03-16", 5_000)
    _assign(world, "manager", managers.association_id)
    unreconciled, accounts = banked_books(world, "operating_cash")
    quiet_statement(admin, accounts["operating_cash"], "operating_cash")
    ready, accounts = banked_books(world, "operating_cash")
    reconciled_statement(admin, accounts["operating_cash"], "operating_cash")
    closed = new_books(admin)
    close(admin, closed.association_id, "2025-01")
    # Questionnaires: a new one, one whose draft waits, one whose request
    # was too large to send, and one that was approved and so finalized.
    desk = build_desk(world)
    desk.take_in([RESERVE_CASH])
    drafted = desk.take_in([RESERVE_CASH], unit_id=str(desk.unit_ids[1]))
    finalized = desk.take_in([RESERVE_CASH], unit_id=str(desk.unit_ids[2]))
    draft_questionnaires(
        desk.company_id, [drafted, finalized], StandInQuestionnaireModel()
    )
    handed = desk.take_in([RESERVE_CASH])
    draft_questionnaires(
        desk.company_id,
        [handed],
        ScriptedQuestionnaireModel(lender_support.no_draft("too_large")),
    )
    proposal = desk.proposal_of(finalized)
    assert proposal is not None
    executed(
        "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors["manager"]
    )
    set_company(world.company.id)
    return {
        "admins": admins.association_id,
        "managers": managers.association_id,
        "unreconciled": unreconciled.association_id,
        "ready": ready.association_id,
        "closed": closed.association_id,
        "lenders": desk.association_id,
    }


def _of_the_pages(client: ApiClient) -> dict[str, int]:
    """What the seven readings count for the person who asks: the sum of the
    queue's fourteen counts under no scope, and the items each of the six
    lists gives under `waiting`, paged to its end."""
    counts = [kind["count"] for kind in queue(client)["kinds"]]
    assert len(counts) == 14
    return {
        "work": sum(counts),
        "invoice_emails": len(_paged(client, EMAILS)),
        "questionnaires": len(_paged(client, QUESTIONNAIRES)),
        "owner_emails": len(_paged(client, OWNER_EMAILS)),
        "owner_questions": len(_paged(client, OWNER_QUESTIONS)),
        "vendor_submissions": len(_paged(client, VENDOR_SUBMISSIONS)),
        "architectural_requests": len(_paged(client, ARCHITECTURAL_REQUESTS)),
    }


@pytest.mark.django_db
def test_each_count_is_the_number_its_page_counts(
    inbox: Inbox, two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U5-11: the number beside Work, beside Invoice inbox and
    beside Lender questionnaires is the number its own page shows, for the
    person who asks;
    fails_when=`work` is not the sum of the fourteen counts of the queue
    asked with no scope, or not the sum of the board's totals; for a
    manager with one association assigned it is the count of `all`, or
    holds another person's bills; `invoice_emails` is not the number of
    emails the list gives under `waiting`, as when a new one or one to
    decide is left out or an approved one is counted; `questionnaires` is
    not the number the questionnaires' list gives under `waiting`, as when
    a new one is left out or a finalized one counted; a paid bill or a
    decided proposal is counted; anything of company B is counted; either
    list's count does not follow when the name the reading reads for its
    rule is replaced; or the answer holds another key than the seven;
    no_claim=one company with an item of every kind, an email in each of
    its five states and a questionnaire in each of its four; the admin has
    three associations assigned, the manager one, and the read-only user
    none.
    """
    world = inbox.world
    a, b = two_companies.a, two_companies.b
    _work_of_every_kind(inbox)
    clients = {role: world.client(role) for role in ROLES}

    counted = {role: _waiting(client) for role, client in clients.items()}

    for role, client in clients.items():
        # Each count is what its page counts, for this person.
        assert counted[role] == _of_the_pages(client), role
        # And Work's is the sum of the board's totals, under no scope.
        assert counted[role]["work"] == sum(board(client)["totals"].values()), role
    # Written out. Everybody's work, for the two with no association
    # assigned: three proposals, three emails, six bills to approve and two
    # to pay, a bank account, a month and two packets.
    assert counted["read_only"] == {
        "work": 18,
        "invoice_emails": 4,
        "questionnaires": 3,
        "owner_emails": 0,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }
    assert counted["accountant"] == counted["read_only"]
    # The admin's own: two proposals, three emails, two bills to approve
    # and two to pay. The manager's four open bills are not in it.
    assert counted["admin"] == {
        "work": 9,
        "invoice_emails": 4,
        "questionnaires": 3,
        "owner_emails": 0,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }
    # The manager's own: the proposal of no association, three emails and
    # the four open bills. The admin's bills are not in it, and it is the
    # count of `mine` and not of `all`.
    assert counted["manager"] == {
        "work": 8,
        "invoice_emails": 4,
        "questionnaires": 3,
        "owner_emails": 0,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }
    manager = clients["manager"]
    assert counted["manager"]["work"] == sum(
        kind["count"] for kind in queue(manager, scope="mine")["kinds"]
    )
    assert sum(kind["count"] for kind in queue(manager, scope="all")["kinds"]) == 18
    # The two lists count their three states that are not finished: a new
    # one among them, and neither a finished one.
    reader = clients["read_only"]
    assert sorted(item["status"] for item in _paged(reader, EMAILS)) == [
        "needs_person",
        "needs_person",
        "new",
        "proposed",
    ]
    assert sorted(item["status"] for item in _paged(reader, QUESTIONNAIRES)) == [
        "drafted",
        "needs_person",
        "new",
    ]
    for path, finished in ((EMAILS, 3), (QUESTIONNAIRES, 2)):
        every = reader.get(path, {"limit": 200}).json()["items"]
        assert len(every) - len(_paged(reader, path)) == finished, path

    # Nothing of company B is counted, and company B counts its own: its
    # fixture's proposal and email, and then a bill, an email and a
    # questionnaire more, which change nothing for company A.
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    assert _waiting(as_b) == {
        "work": 2,
        "invoice_emails": 1,
        "questionnaires": 0,
        "owner_emails": 0,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }
    set_company(b.id)
    theirs = staff_actor(b.admin_id)
    new_bill(theirs, books_of(b.association_ids[0]), b.vendor_id, 9_900, "2025-03-10")
    executed(
        "receive_invoice_email",
        {
            "source_key": "birch:waiting:1",
            "received_date": "2025-03-02",
            "from_address": "Birch Landscaping <billing@example.com>",
            "subject": "Invoice Birch-0003",
            "body": "Invoice Birch-0003 for work done.",
        },
        theirs,
    )
    executed(
        "receive_lender_questionnaire",
        {
            "association_id": str(b.association_ids[1]),
            "unit_id": str(b.unit_ids[1]),
            "lender_name": "Larkmoor Home Loans",
            "received_date": "2025-02-11",
            "questions": ["How many units are in the project?"],
        },
        theirs,
    )
    assert _waiting(as_b) == {
        "work": 4,
        "invoice_emails": 2,
        "questionnaires": 1,
        "owner_emails": 0,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }
    set_company(a.id)
    assert {role: _waiting(client) for role, client in clients.items()} == counted

    # Each list's rule is read by its name when the count is asked:
    # replaced by a condition that selects the approved emails, the count
    # follows, and so does the questionnaires' for the finalized ones, the
    # fixture's and the one that was approved.
    monkeypatch.setattr(
        work_api, "emails_not_finished", lambda: emails_with_status("approved")
    )
    assert _waiting(reader) == {
        "work": 18,
        "invoice_emails": 1,
        "questionnaires": 3,
        "owner_emails": 0,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }
    monkeypatch.setattr(
        work_api,
        "questionnaires_not_finished",
        lambda: agents_api._of_status("finalized"),
    )
    assert _waiting(reader) == {
        "work": 18,
        "invoice_emails": 1,
        "questionnaires": 2,
        "owner_emails": 0,
        "owner_questions": 0,
        "vendor_submissions": 0,
        "architectural_requests": 0,
    }


@pytest.mark.django_db
def test_the_count_reads_and_answers_every_role(
    inbox: Inbox, api_client: ApiClient
) -> None:
    """protects=U5-12 and work rule 1: the count of what waits reads; it
    writes no row and no audit entry and takes no lock, and every staff
    role may read it;
    fails_when=it answers anything but 401 with no session or anything but
    200 to one of the four roles, it accepts a POST, a request runs a
    statement that changes a row other than the session's or takes a lock,
    or a fenced table holds another row afterwards;
    no_claim=one company with an item of every kind; an owner's session is
    refused by the test that walks every operation of the schema.
    """
    world = inbox.world
    _work_of_every_kind(inbox)
    response = api_client.get(WAITING)
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        client = world.client(role)
        assert _waiting(client)["invoice_emails"] == 4, role
        assert client.post(WAITING, {}).status_code == 405, role

    # Signed in before the rows are read: a sign-in writes its own time.
    clients = [world.client(role) for role in ROLES]
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    statements: list[str] = []
    for client in clients:
        statements += _statements(client, WAITING)

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    assert not any("FOR SHARE" in sql or "FOR KEY SHARE" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries


@pytest.mark.django_db
def test_the_count_grows_as_the_board_does_and_by_no_more(world: World) -> None:
    """protects=U5-12 and work rule 6: the count of the shell is a count
    of the board: it asks the database the same number of times whatever
    the associations, and grows as the board does, with the reconciled
    statements of open months, and by no more;
    fails_when=the count runs a statement more with thirty associations
    that each hold bills and a proposal than with three, sends another
    number of statements more than the board than the six of its lists,
    reads the bank's figures for a statement that is not reconciled, reads
    them more or less than once for a reconciled statement of an open
    month, or runs another statement more with three such statements than
    with none;
    no_claim=asked by the fixture's manager, who has no association
    assigned, so that the count is of `all`: the associations made here
    are assigned to nobody. The numbers are compared inside this test, not
    pinned.
    """
    admin = world.admin
    client = world.client("manager")
    vendor_id = new_vendor(admin)

    def one_more() -> None:
        """An association with an open bill, an approved one and a
        proposal."""
        books = new_books(admin, operating=100_000)
        new_bill(admin, books, vendor_id, 1_000, "2025-03-10")
        bill_id = new_bill(admin, books, vendor_id, 2_000, "2025-03-11")
        approve(world.actors["manager"], bill_id, "2025-03-12")
        world.propose(
            "create_unit",
            {
                "association_id": str(books.association_id),
                "label": "1",
                "street": "1 Counted Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
        )

    for _ in range(3):
        one_more()
    with_three = _statements(client, WAITING)
    # The fixture's proposal and email, and three of each of three kinds.
    assert _waiting(client)["work"] == 2 + 9
    for _ in range(27):
        one_more()
    with_thirty = _statements(client, WAITING)
    assert _waiting(client)["work"] == 2 + 90
    assert len(with_thirty) == len(with_three)
    # Beside the board's own statements, the count sends one for each of
    # its six lists and no other: the board reads the associations' names,
    # which the count does not.
    of_the_board = _statements(client, BOARD)
    assert len(with_thirty) == len(of_the_board) - 1 + 6
    assert len([sql for sql in with_thirty if '"lender_questionnaire"' in sql]) == 1
    # The emails are counted twice, by two rules: once among the work, the
    # new ones and those that need a person, and once for the inbox, with
    # those to decide.
    assert len([sql for sql in with_thirty if '"inbound_email"' in sql]) == 2
    # The fixture's one statement is reconciled and of a closed month: its
    # figures are not read.
    assert not any(FIGURES in sql for sql in with_thirty)

    # A statement of an open month that is not reconciled: no figures.
    _, unreconciled = banked_books(world, "operating_cash")
    quiet_statement(admin, unreconciled["operating_cash"], "operating_cash")
    with_none = _statements(client, WAITING)
    board_with_none = _statements(client, BOARD)
    assert not any(FIGURES in sql for sql in with_none)

    # Three reconciled statements of open months, in two associations: the
    # figures are read three times, once for each, and nothing else is
    # asked that was not asked before.
    _, both = banked_books(world, "operating_cash", "reserve_cash")
    reconciled_statement(admin, both["operating_cash"], "operating_cash")
    reconciled_statement(admin, both["reserve_cash"], "reserve_cash")
    _, one = banked_books(world, "operating_cash")
    reconciled_statement(admin, one["operating_cash"], "operating_cash")
    with_reconciled = _statements(client, WAITING)
    assert len([sql for sql in with_reconciled if FIGURES in sql]) == 3
    assert len(with_reconciled) == len(with_none) + 3
    # The board grows by the same three, and the count by no more than the
    # board: it still sends the board's statements, less the one that
    # reads the names, and its own six.
    board_with_reconciled = _statements(client, BOARD)
    assert len(board_with_reconciled) == len(board_with_none) + 3
    assert len(with_reconciled) == len(board_with_reconciled) - 1 + 6
