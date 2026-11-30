"""What the Bank reading says of who checked (R1-4, R1-14): the name
`review` of `GET /api/bank-accounts/{id}/reconciliation`, set beside the
nine names the reading had.
"""

import datetime
import re
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import World
from conftest import ApiClient, TwoCompanies
from ledger import api as ledger_api
from ledger.bank import Figures
from ledger.models import BankReconciliation, VendorPayment
from ledger.tests.actors import system_actor
from ledger.tests.banking import (
    FEBRUARY_LINES,
    import_statement,
    insert_reconciliation,
    match_statement,
    open_account,
    reconcile,
    reconcile_january,
    two_months,
)
from ledger.tests.books import Books, new_books
from ledger.tests.payments import approve, new_bill, pay_bill
from signoffs.models import ReconciliationReview
from signoffs.tests.support import one_more, review
from tenancy.context import set_company

ISO_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z")
# The nine names the reading had before it said who checked.
NINE = {
    "bank_account",
    "association",
    "period",
    "statement",
    "ledger_balance_cents",
    "deposits_in_transit",
    "outstanding_payments",
    "difference_cents",
    "reconciliation",
}
REVIEW_NAMES = {
    "reconciliation_id",
    "reconciled_by",
    "reviewed_at",
    "reviewed_by",
    "reviewer_payments",
}
NO_REVIEW = {"reviewed_at": None, "reviewed_by": None, "reviewer_payments": None}


def _url(bank_account_id: UUID) -> str:
    return f"/api/bank-accounts/{bank_account_id}/reconciliation"


def _reading(client: ApiClient, bank_account_id: UUID, period: str) -> dict[str, Any]:
    """The reading of one account and one month: its nine names and
    `review`, and under `review` its five names or null."""
    response = client.get(_url(bank_account_id), {"period": period})
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == NINE | {"review"}
    if body["review"] is not None:
        assert set(body["review"]) == REVIEW_NAMES
    return body


def _counted(
    client: ApiClient, bank_account_id: UUID, period: str
) -> tuple[dict[str, Any], int, int]:
    """One reading, with how many statements it sent and how many of them
    name `journal_line`."""
    with CaptureQueriesContext(connection) as captured:
        body = _reading(client, bank_account_id, period)
    statements = [query["sql"] for query in captured.captured_queries]
    return (
        body,
        len(statements),
        len([sql for sql in statements if "journal_line" in sql]),
    )


def _staff(world: World, role: str) -> dict[str, Any]:
    """A staff member of the world as the reading sends one: no name is
    set, so the label is the email."""
    return {
        "type": "staff",
        "id": str(world.staff_ids[role]),
        "label": world.emails[role],
    }


def _written(moment: datetime.datetime) -> str:
    """A stored time as the reading writes `reconciled_at`."""
    return moment.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _paid(
    world: World,
    books: Books,
    payer: Actor,
    paid_on: str,
    role: str = "expense_landscaping",
) -> None:
    """One bill of 1,000 cents of the books' association, dated and
    approved by the manager on 2025-01-01, paid by `payer` on `paid_on`
    through `pay_vendor_bill`: from operating cash, or from reserve cash
    for a bill coded to an expense of the reserve fund."""
    bill_id = new_bill(
        world.admin, books, world.company.vendor_id, 1_000, "2025-01-01", role
    )
    approve(world.actors["manager"], bill_id, "2025-01-01")
    pay_bill(payer, bill_id, paid_on, 1_000)


@pytest.mark.django_db
def test_the_reviewers_payments_are_counted_from_the_books(world: World) -> None:
    """protects=R1-4: the page can state how many payments of the
    account's association, dated in the month, the reviewer made, from the
    books as they stand when the reading is asked;
    fails_when=`reviewer_payments` is anything but 5 for a reviewer who
    made five payments of the association dated in January, one on its
    first day and one on its last, from both funds, as it is when the
    month's last or first day is left out, when the reviewer's payments of
    another association or of the month after are counted, or when
    another person's payments are; it is not null before the review; or it
    is not 6 once the reviewer has made one more payment dated in the
    month, as when the count is kept from the first time it was asked or
    stored with the review;
    no_claim=books of two associations built by commands, with every
    payment made through `pay_vendor_bill`; the system reconciled, so the
    reviewer is nobody who reconciled; a payment the system made counts
    for nobody and is not shown here.
    """
    admin = world.actors["admin"]
    reviewer = world.actors["accountant"]
    reviewer_id = world.staff_ids["accountant"]
    other, other_id = one_more(world, "accountant")
    books = new_books(admin, operating=100_000, reserve=100_000)
    account = open_account(admin, books, "operating_cash", 100_000)
    second = new_books(admin, operating=100_000)

    # Five by the reviewer in January: one on the month's first day and
    # one on its last, three from operating cash and two from reserve cash.
    for paid_on, role in (
        ("2025-01-01", "expense_landscaping"),
        ("2025-01-14", "expense_roofing"),
        ("2025-01-20", "expense_landscaping"),
        ("2025-01-27", "expense_roofing"),
        ("2025-01-31", "expense_landscaping"),
    ):
        _paid(world, books, reviewer, paid_on, role)
    # Two by the reviewer in the month after, one on its first day.
    for paid_on in ("2025-02-01", "2025-02-10"):
        _paid(world, books, reviewer, paid_on)
    # Three by another person in January.
    for paid_on in ("2025-01-01", "2025-01-15", "2025-01-31"):
        _paid(world, books, other, paid_on)
    # One by the reviewer in the second association, in January.
    _paid(world, second, reviewer, "2025-01-15")

    january = (datetime.date(2025, 1, 1), datetime.date(2025, 1, 31))
    assert {
        (payment.association_id, payment.paid_by_id, payment.cash_account.role)
        for payment in VendorPayment.objects.filter(
            association_id=books.association_id, paid_date__range=january
        ).select_related("cash_account")
    } == {
        (books.association_id, reviewer_id, "operating_cash"),
        (books.association_id, reviewer_id, "reserve_cash"),
        (books.association_id, other_id, "operating_cash"),
    }
    assert (
        VendorPayment.objects.filter(
            association_id=books.association_id, paid_date__range=january
        ).count()
        == 8
    )

    # January's statement of the operating account shows what it opened
    # with: none of the six checks drawn on it has reached the bank. The
    # system reconciles it.
    statement = import_statement(admin, account, "2025-01", 100_000, [])
    reconciliation_id = UUID(
        reconcile(system_actor(world.company.id), statement)["reconciliation_id"]
    )
    client = world.client("read_only")

    # Before the review the count is null.
    before = _reading(client, account, "2025-01")
    assert before["review"] == {
        "reconciliation_id": str(reconciliation_id),
        "reconciled_by": {"type": "system", "id": None, "label": None},
        **NO_REVIEW,
    }

    set_company(world.company.id)
    review(reviewer, reconciliation_id)
    reviewed = _reading(client, account, "2025-01")["review"]
    assert reviewed["reviewed_by"] == _staff(world, "accountant")
    assert reviewed["reviewer_payments"] == 5

    # One more payment by the reviewer dated in the month, which is still
    # open, from the reserve account, so that the operating account's
    # reconciliation stays as it was: the same reading answers 6. The
    # count is worked out when it is read.
    set_company(world.company.id)
    _paid(world, books, reviewer, "2025-01-31", "expense_roofing")
    again = _reading(client, account, "2025-01")
    assert again["reconciliation"]["current"] is True
    assert again["review"] == {**reviewed, "reviewer_payments": 6}
    # A payment by the other person since moves nothing.
    set_company(world.company.id)
    _paid(world, books, other, "2025-01-31", "expense_roofing")
    assert _reading(client, account, "2025-01")["review"]["reviewer_payments"] == 6


@pytest.mark.django_db
def test_the_reading_says_who_reviewed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=R1-14: the Bank reading says who made the statement's
    latest reconciliation and who reviewed that, beside the nine names it
    had, and costs at most three statements more;
    fails_when=`review` is not null for a month with no statement or for
    a statement with no reconciliation; with a reconciliation it does not
    hold the id of the latest one, who made it and three nulls; after a
    review it does not hold the time of the review's row, written as
    `reconciled_at` is, the reviewer and the count; `reconciled_by` is not
    a staff member with a label, the system with none or an agent with
    none, as when an agent's id is looked up as a staff member's; the
    review of an earlier reconciliation is shown once the account is
    reconciled again; one of the nine other names changes with a review;
    the reading sends more statements than the review's, the labels' and
    the count's beside those it sent, or one more that names
    `journal_line`; or a figure too large no longer answers 500;
    no_claim=the books of L7-9, two statements of one account; no staff
    member here has a name, so a label is an email: that a name is read
    is in signoffs/tests/test_readings.py. The counts are of this test's
    own readings, compared with each other.
    """
    months = two_months(world)
    account = months.bank_account_id
    admin = world.actors["admin"]
    accountant = world.actors["accountant"]
    client = world.client("manager")
    # One reading first, so that every counted one meets the same session.
    _reading(client, account, "2025-01")

    # A month with no statement, and a statement with no reconciliation.
    none, none_count, none_journal = _counted(client, account, "2025-02")
    assert (none["statement"], none["reconciliation"], none["review"]) == (
        None,
        None,
        None,
    )
    unreconciled, plain_count, plain_journal = _counted(client, account, "2025-01")
    assert unreconciled["statement"] is not None
    assert (unreconciled["reconciliation"], unreconciled["review"]) == (None, None)

    # The system reconciles January: the latest reconciliation, the system
    # as the one who made it, with no id and no label, and three nulls.
    set_company(world.company.id)
    system = system_actor(world.company.id)
    by_system = UUID(reconcile_january(system, months)["reconciliation_id"])
    reconciled, system_count, system_journal = _counted(client, account, "2025-01")
    assert reconciled["review"] == {
        "reconciliation_id": str(by_system),
        "reconciled_by": {"type": "system", "id": None, "label": None},
        **NO_REVIEW,
    }

    # The accountant reviews it: the time of the review's own row, written
    # as `reconciled_at` is, the reviewer, and the count, which is none
    # for an accountant who paid nothing.
    set_company(world.company.id)
    review_id = review(accountant, by_system)
    row = ReconciliationReview.objects.get(pk=review_id)
    reviewed, reviewed_count, reviewed_journal = _counted(client, account, "2025-01")
    assert reviewed["review"] == {
        "reconciliation_id": str(by_system),
        "reconciled_by": {"type": "system", "id": None, "label": None},
        "reviewed_at": _written(row.created_at),
        "reviewed_by": _staff(world, "accountant"),
        "reviewer_payments": 0,
    }
    assert ISO_UTC.fullmatch(reviewed["review"]["reviewed_at"])
    assert ISO_UTC.fullmatch(reviewed["reconciliation"]["reconciled_at"])
    # The other nine names are as they were before the review.
    assert {name: reviewed[name] for name in NINE} == {
        name: reconciled[name] for name in NINE
    }
    assert reviewed["reconciliation"] == {
        "reconciled_at": _written(
            BankReconciliation.objects.get(pk=by_system).created_at
        ),
        "by": {"type": "system", "id": None, "email": None},
        "current": True,
    }

    # What it costs, against the same account's reading of the same month
    # with no reconciliation. With a reconciliation the system made: one
    # statement more, the review's, and none for a label, since nobody is
    # named. With a review: three more, the review's, the labels' and the
    # count's. No reading sends a statement more that names `journal_line`.
    assert system_count == plain_count + 1
    assert reviewed_count == plain_count + 3
    assert none_journal == plain_journal == system_journal == reviewed_journal == 1
    # A month with no statement reads no line of a statement and no
    # reconciliation, and nothing of a review.
    assert none_count < plain_count

    # February, with its statement taken in and matched, and then
    # reconciled by a staff member.
    set_company(world.company.id)
    february = import_statement(admin, account, "2025-02", 116_000, FEBRUARY_LINES)
    assert match_statement(admin, february) == {"matched": 2, "unmatched": 0}
    _, february_count, february_journal = _counted(client, account, "2025-02")
    set_company(world.company.id)
    by_admin = UUID(reconcile(admin, february)["reconciliation_id"])
    by_staff, staff_count, staff_journal = _counted(client, account, "2025-02")
    assert by_staff["review"] == {
        "reconciliation_id": str(by_admin),
        "reconciled_by": _staff(world, "admin"),
        **NO_REVIEW,
    }
    # What a packet saves of that person is as it was: the email, under
    # `by`, and no label there.
    assert by_staff["reconciliation"]["by"] == {
        "type": "staff",
        "id": str(world.staff_ids["admin"]),
        "email": world.emails["admin"],
    }
    set_company(world.company.id)
    second_review = review(accountant, by_admin)
    staff_reviewed, staff_reviewed_count, staff_reviewed_journal = _counted(
        client, account, "2025-02"
    )
    assert staff_reviewed["review"] == {
        "reconciliation_id": str(by_admin),
        "reconciled_by": _staff(world, "admin"),
        "reviewed_at": _written(
            ReconciliationReview.objects.get(pk=second_review).created_at
        ),
        "reviewed_by": _staff(world, "accountant"),
        "reviewer_payments": 0,
    }
    # Where a staff member reconciled, one statement was there before this
    # piece: the one that reads that person's email for `by`. This piece
    # adds two with no review, the review's and the labels', and three
    # with one, the count's among them: both people are read with one
    # statement.
    email_of_by = 1
    assert staff_count == february_count + email_of_by + 2
    assert staff_reviewed_count == february_count + email_of_by + 3
    assert february_journal == staff_journal == staff_reviewed_journal == 1

    # An agent's reconciliation, written by raw SQL as the fixture's agent
    # and then with a staff member's id under the type `agent`: the agent
    # has its id and no label, and the id is not looked up as a person's.
    set_company(world.company.id)
    made = BankReconciliation.objects.get(pk=by_admin)
    figures = (
        made.statement_closing_cents,
        made.ledger_balance_cents,
        made.deposits_in_transit_cents,
        made.outstanding_payments_cents,
    )
    for agent_id in (world.company.agent_id, world.staff_ids["accountant"]):
        by_agent = insert_reconciliation(
            months.books,
            february,
            figures,
            reconciled_by_type="agent",
            reconciled_by_id=agent_id,
        )
        of_agent = _reading(client, account, "2025-02")
        # The account was reconciled again: the review of the earlier
        # reconciliation is not shown for the new one.
        assert of_agent["review"] == {
            "reconciliation_id": str(by_agent),
            "reconciled_by": {"type": "agent", "id": str(agent_id), "label": None},
            **NO_REVIEW,
        }
        assert of_agent["reconciliation"]["current"] is True
        set_company(world.company.id)
    # The earlier review is still in its table.
    assert ReconciliationReview.objects.filter(pk=second_review).exists()

    # A figure too large still answers 500, with and without a review.
    for period in ("2025-01", "2025-02"):
        monkeypatch.setattr(
            ledger_api,
            "figures",
            lambda association_id, cash_account_id, last_day: Figures(
                9007199254740992 + 116_000, (), ()
            ),
        )
        response = client.get(_url(account), {"period": period})
        assert response.status_code == 500, period
        assert response.json() == {"detail": "figure too large"}
        monkeypatch.undo()
    assert _reading(client, account, "2025-01")["review"] == reviewed["review"]


@pytest.mark.django_db
def test_another_companys_account_has_no_review_to_read(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=the reading of who checked stays inside the company's
    fence: the fixture's reviewed reconciliation is read by its own
    company and by no other;
    fails_when=company A's session reads company B's account, or the
    fixture's review is not shown to its own company as the admin's
    review of a reconciliation the system made;
    no_claim=the fixture's one statement of each company; the fence on
    the table itself is in signoffs/tests/test_tables.py.
    """
    a, b = world.company, two_companies.b
    client = world.client("read_only")
    own = _reading(client, a.bank_account_id, "2025-01")["review"]
    assert own["reconciliation_id"] == str(a.reconciliation_id)
    assert own["reconciled_by"] == {"type": "system", "id": None, "label": None}
    assert own["reviewed_by"] == _staff(world, "admin")
    # The fixture's admin paid one bill, of the first association and
    # dated in February: none of this association's in January.
    assert own["reviewer_payments"] == 0
    response = client.get(_url(b.bank_account_id), {"period": "2025-01"})
    assert response.status_code == 404
    assert response.json() == {"detail": "not found"}
