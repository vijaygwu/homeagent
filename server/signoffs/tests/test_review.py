"""`review_bank_reconciliation`: a person records that they reviewed a
reconciliation (R1-1, R1-2, R1-3, and the command's half of R1-38).

Every reconciliation a test reviews is one the test made on books of its
own, built by commands. The trigger that refuses the one who reconciled
beside the command is in test_tables.py.
"""

from uuid import UUID

import pytest

from actions.actor import Actor
from actions.models import Proposal
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import ApiClient, executed, run_command
from ledger.models import BankReconciliation, VendorPayment
from ledger.tests.actors import system_actor
from ledger.tests.banking import (
    import_statement,
    insert_reconciliation,
    open_account,
    reconcile,
    reconcile_january,
    two_months,
)
from ledger.tests.books import Books, new_books
from ledger.tests.documents import pay
from ledger.tests.payments import approve, new_bill, pay_bill
from signoffs.models import ReconciliationReview
from signoffs.tests.support import (
    REVIEW,
    one_more,
    review,
    review_payload,
    signoff_rows,
)
from tenancy.context import set_company

# What a statement of no line shows for books that open with this much
# operating cash and hold nothing else.
OPENING = 50_000


def _statement(world: World, opening: int = OPENING) -> tuple[Books, UUID]:
    """New books that open with operating cash, a bank account behind it,
    and January's statement of no line, which agrees with those books and
    is not reconciled yet: the books and the statement's id."""
    books = new_books(world.admin, operating=opening)
    account = open_account(world.admin, books, "operating_cash", opening)
    return books, import_statement(world.admin, account, "2025-01", opening, [])


def _reconciled(world: World, by: Actor) -> UUID:
    """A reconciliation `by` made, of a statement of its own on books of
    its own: its id."""
    _, statement = _statement(world)
    return UUID(reconcile(by, statement)["reconciliation_id"])


def _reviews_of(reconciliation_id: UUID) -> list[tuple[UUID, UUID, UUID]]:
    """The reviews of a reconciliation, as (company, reconciliation,
    reviewer)."""
    return list(
        ReconciliationReview.objects.filter(
            reconciliation_id=reconciliation_id
        ).values_list("company_id", "reconciliation_id", "reviewed_by_id")
    )


def _refused(actor: Actor, reconciliation_id: UUID, code: str) -> None:
    """A review that must end `rejected_invalid` with that code, and store
    nothing in the four tables."""
    before = signoff_rows()
    outcome = run_command(REVIEW, review_payload(reconciliation_id), actor)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert outcome.result is None
    assert signoff_rows() == before


@pytest.mark.django_db
def test_a_review_is_stored(world: World) -> None:
    """protects=R1-1: a second person can record that they reviewed a
    reconciliation, and the record names that reconciliation and that
    person;
    fails_when=an accountant's review of a reconciliation the admin made
    does not end `executed`, stores no row, more than one, or a row that
    names another reconciliation or another person, the result names
    another row, the call's audit entry is not of the reconciliation's
    association, or any other table gains a row besides the stored result
    and the audit entry;
    no_claim=books built by commands, one statement of January 2025; who
    is refused is the next test.
    """
    months = two_months(world)
    reconciliation_id = UUID(
        reconcile_january(world.admin, months)["reconciliation_id"]
    )
    accountant_id = world.staff_ids["accountant"]
    counts = table_counts()
    rows = signoff_rows()

    outcome = run_command(
        REVIEW, review_payload(reconciliation_id), world.actors["accountant"]
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"review_id"}

    # One row, with that reconciliation and that accountant.
    assert _reviews_of(reconciliation_id) == [
        (world.company.id, reconciliation_id, accountant_id)
    ]
    stored = ReconciliationReview.objects.get(reconciliation_id=reconciliation_id)
    assert outcome.result == {"review_id": str(stored.id)}
    assert stored.created_at is not None

    # The entry is of the reconciliation's association, by the accountant.
    entry = audit_entry_of(outcome)
    assert (
        entry.command_name,
        entry.outcome,
        entry.association_id,
        entry.actor_type,
        entry.actor_id,
        entry.payload,
    ) == (
        REVIEW,
        "executed",
        months.books.association_id,
        "staff",
        accountant_id,
        {"reconciliation_id": str(reconciliation_id)},
    )

    # Nothing else was written: one row of the command's own table, one
    # stored result and one audit entry.
    after = table_counts()
    assert {
        table: after[table] - counts[table]
        for table in after
        if after[table] != counts[table]
    } == {"reconciliation_review": 1, "command_result": 1, "audit_entry": 1}
    now = signoff_rows()
    assert {table: now[table] for table in now if table != "reconciliation_review"} == {
        table: rows[table] for table in rows if table != "reconciliation_review"
    }
    # The reconciliation's row is as it was: a review is beside it.
    assert BankReconciliation.objects.filter(statement_id=months.january).count() == 1


@pytest.mark.django_db
def test_the_one_who_reconciled_is_refused_and_no_one_else(world: World) -> None:
    """protects=R1-2: a person does not review a reconciliation they made,
    and every other person of the three roles may, also one who paid bills;
    fails_when=the admin's review of the admin's own reconciliation, or an
    accountant's of the accountant's own, ends anything but `same_person`
    or stores a row, as it does when the handler leaves the check to the
    database and the call fails there; an admin, a manager or a second
    accountant is refused a reconciliation an accountant made; a read-only
    member's call ends anything but `denied_permission`; one of the three
    roles is refused a reconciliation the system made; the person who
    approved an agent's proposal of a reconciliation is not taken for the
    one who reconciled; an agent's proposal of a review is carried out for
    the person who reconciled, or is no longer pending after that
    refusal; or a person who paid three bills of the association in the
    month is refused;
    no_claim=each reconciliation is of a statement of its own, of January
    2025, on books built by commands; that the type is compared with the
    id is `test_an_agents_id_is_no_persons`, and the database's own
    refusal is in test_tables.py.
    """
    admin = world.actors["admin"]
    manager = world.actors["manager"]
    accountant = world.actors["accountant"]
    read_only = world.actors["read_only"]
    second_accountant, second_accountant_id = one_more(world, "accountant")
    ids = {
        "admin": world.staff_ids["admin"],
        "manager": world.staff_ids["manager"],
        "accountant": world.staff_ids["accountant"],
        "second accountant": second_accountant_id,
    }
    actors = {
        "admin": admin,
        "manager": manager,
        "accountant": accountant,
        "second accountant": second_accountant,
    }

    # The admin's review of a reconciliation the admin made, and an
    # accountant's of one the accountant made: the same person, and
    # nothing is stored.
    own = _reconciled(world, admin)
    _refused(admin, own, "same_person")
    assert _reviews_of(own) == []
    accountants_own = _reconciled(world, accountant)
    _refused(accountant, accountants_own, "same_person")
    assert _reviews_of(accountants_own) == []

    # On three reconciliations an accountant made, an admin, a manager and
    # a second accountant each record a review.
    for who in ("admin", "manager", "second accountant"):
        made = _reconciled(world, accountant)
        outcome = run_command(REVIEW, review_payload(made), actors[who])
        assert (outcome.outcome, outcome.error_code) == ("executed", None), who
        assert _reviews_of(made) == [(world.company.id, made, ids[who])], who

    # A read-only member is not allowed, and nothing is stored.
    made = _reconciled(world, accountant)
    before = signoff_rows()
    denied = run_command(REVIEW, review_payload(made), read_only)
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert signoff_rows() == before

    # Where the system reconciled there is no person to refuse: each of the
    # three roles reviews, each a reconciliation of its own.
    system = system_actor(world.company.id)
    for who in ("admin", "manager", "accountant"):
        made = _reconciled(world, system)
        row = BankReconciliation.objects.get(pk=made)
        assert (row.reconciled_by_type, row.reconciled_by_id) == ("system", None)
        outcome = run_command(REVIEW, review_payload(made), actors[who])
        assert (outcome.outcome, outcome.error_code) == ("executed", None), who
        assert _reviews_of(made) == [(world.company.id, made, ids[who])], who

    # A reconciliation carried out by approving an agent's proposal: the
    # approver is the one who reconciled, and is refused. Another person
    # is not.
    _, statement = _statement(world)
    proposal_id = world.propose(
        "reconcile_bank_account", {"statement_id": str(statement)}
    )
    approved = executed(
        "approve_proposal", {"proposal_id": str(proposal_id)}, accountant
    )
    by_approval = UUID(approved["result"]["reconciliation_id"])
    row = BankReconciliation.objects.get(pk=by_approval)
    assert (row.reconciled_by_type, row.reconciled_by_id) == (
        "staff",
        ids["accountant"],
    )
    _refused(accountant, by_approval, "same_person")
    outcome = run_command(REVIEW, review_payload(by_approval), manager)
    assert (outcome.outcome, outcome.error_code) == ("executed", None)
    assert _reviews_of(by_approval) == [(world.company.id, by_approval, ids["manager"])]

    # An agent's proposal of a review, approved by the person who
    # reconciled: the same person, and the proposal still waits.
    made = _reconciled(world, admin)
    proposed = world.propose(REVIEW, review_payload(made))
    before = signoff_rows()
    refused = run_command("approve_proposal", {"proposal_id": str(proposed)}, admin)
    assert (refused.outcome, refused.error_code) == ("rejected_invalid", "same_person")
    assert signoff_rows() == before
    assert Proposal.objects.values_list("status", flat=True).get(pk=proposed) == (
        "pending"
    )
    # Approved by another person, it is carried out as that person.
    executed("approve_proposal", {"proposal_id": str(proposed)}, accountant)
    assert _reviews_of(made) == [(world.company.id, made, ids["accountant"])]

    # A person who paid three bills of the association in the month, and
    # did not reconcile, reviews: whether the caller paid is not looked at.
    books = new_books(admin, operating=100_000)
    account = open_account(admin, books, "operating_cash", 100_000)
    for paid_on in ("2025-01-10", "2025-01-15", "2025-01-20"):
        bill_id = new_bill(admin, books, world.company.vendor_id, 1_000, "2025-01-05")
        approve(manager, bill_id, "2025-01-06")
        pay_bill(accountant, bill_id, paid_on, 1_000)
    assert (
        VendorPayment.objects.filter(
            association_id=books.association_id,
            paid_date__gte="2025-01-01",
            paid_date__lte="2025-01-31",
            paid_by_type="staff",
            paid_by_id=ids["accountant"],
        ).count()
        == 3
    )
    # The three checks have not reached the bank: the statement shows what
    # the account opened with.
    statement = import_statement(admin, account, "2025-01", 100_000, [])
    paid_month = UUID(reconcile(admin, statement)["reconciliation_id"])
    outcome = run_command(REVIEW, review_payload(paid_month), accountant)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert _reviews_of(paid_month) == [
        (world.company.id, paid_month, ids["accountant"])
    ]


@pytest.mark.django_db
def test_a_review_belongs_to_one_reconciliation(world: World) -> None:
    """protects=R1-3: a review names one reconciliation, the statement's
    latest, while its figures are the books', and a reconciliation has one
    review; an account that is reconciled again has a reconciliation that
    is not reviewed;
    fails_when=a review of a reconciliation that went stale after a late
    entry ends anything but `not_current`; a review of an earlier
    reconciliation of the statement ends anything but `superseded`, also
    where its figures are still the books'; a second review of one
    reconciliation ends anything but `already_reviewed`, whoever calls; a
    refusal stores a row; the earlier review is gone once the account is
    reconciled again; the reading shows the review of an earlier
    reconciliation for the new one; or the new one cannot be reviewed by
    the person who reviewed the earlier one;
    no_claim=one statement, of January 2025, of an open month, on books
    built by commands, reconciled four times by the admin; the reading's
    other names are in ledger/tests/test_bank_review_api.py.
    """
    months = two_months(world)
    admin = world.actors["admin"]
    manager = world.actors["manager"]
    accountant = world.actors["accountant"]
    second_accountant, _ = one_more(world, "accountant")
    accountant_id = world.staff_ids["accountant"]
    first = UUID(reconcile_january(admin, months)["reconciliation_id"])

    # A late entry in the open month: the first reconciliation's figures
    # are no longer the books', and it is not one a review may name.
    pay(admin, months.unit_id, "2025-01-28", 5_000)
    _refused(accountant, first, "not_current")
    assert _reviews_of(first) == []

    # The account is reconciled again: the earlier one is superseded.
    second = UUID(reconcile(admin, months.january)["reconciliation_id"])
    assert second != first
    _refused(accountant, first, "superseded")
    assert _reviews_of(first) == []

    # The new one is reviewed, once, whoever calls after that. The admin,
    # who reconciled, is told so first, as the handler's order has it.
    review_id = review(accountant, second)
    for caller in (manager, second_accountant, accountant):
        _refused(caller, second, "already_reviewed")
    _refused(admin, second, "same_person")
    assert _reviews_of(second) == [(world.company.id, second, accountant_id)]

    # A second late entry: the reviewed reconciliation went stale too.
    pay(admin, months.unit_id, "2025-01-29", 3_000)
    _refused(manager, second, "not_current")

    # Reconciled again, and once more with nothing in the books changed:
    # each earlier one is superseded, the third though its figures are
    # still the books'.
    third = UUID(reconcile(admin, months.january)["reconciliation_id"])
    _refused(manager, second, "superseded")
    fourth = UUID(reconcile(admin, months.january)["reconciliation_id"])
    assert len({first, second, third, fourth}) == 4
    stored = {
        row.id: (
            row.statement_closing_cents,
            row.ledger_balance_cents,
            row.deposits_in_transit_cents,
            row.outstanding_payments_cents,
        )
        for row in BankReconciliation.objects.filter(statement_id=months.january)
    }
    assert stored[third] == stored[fourth]
    _refused(manager, third, "superseded")
    assert _reviews_of(third) == []

    # The earlier review is still in its table, as it was recorded.
    assert list(
        ReconciliationReview.objects.filter(
            reconciliation__statement_id=months.january
        ).values_list("id", "reconciliation_id", "reviewed_by_id")
    ) == [(review_id, second, accountant_id)]

    # The reading names the new reconciliation, with no review.
    client: ApiClient = world.client("read_only")
    url = f"/api/bank-accounts/{months.bank_account_id}/reconciliation"
    response = client.get(url, {"period": "2025-01"})
    assert response.status_code == 200, response.content
    assert response.json()["review"] == {
        "reconciliation_id": str(fourth),
        "reconciled_by": {
            "type": "staff",
            "id": str(world.staff_ids["admin"]),
            "label": world.emails["admin"],
        },
        "reviewed_at": None,
        "reviewed_by": None,
        "reviewer_payments": None,
    }
    set_company(world.company.id)

    # And the new one can be reviewed, also by the person who reviewed the
    # earlier one.
    again = run_command(REVIEW, review_payload(fourth), accountant)
    assert (again.outcome, again.error_code) == ("executed", None), again
    assert list(
        ReconciliationReview.objects.filter(reconciliation__statement_id=months.january)
        .order_by("id")
        .values_list("reconciliation_id", "reviewed_by_id")
    ) == [(second, accountant_id), (fourth, accountant_id)]
    response = client.get(url, {"period": "2025-01"})
    assert response.status_code == 200, response.content
    reviewed = response.json()["review"]
    assert (reviewed["reconciliation_id"], reviewed["reviewed_by"]["id"]) == (
        str(fourth),
        str(accountant_id),
    )


@pytest.mark.django_db
def test_an_agents_id_is_no_persons(world: World) -> None:
    """protects=R1-38, the command's half: the person who reconciled is
    found by the type and the id together, since `bank_reconciliation`
    holds an agent's id under the type `agent`, with any id;
    fails_when=an accountant's review of a reconciliation of the type
    `agent` that holds that accountant's id ends anything but `executed`,
    as it does when the handler compares the id alone; or the accountant's
    review of a reconciliation of the type `staff` with that id ends
    anything but `same_person`;
    no_claim=one statement the system reconciled, with two reconciliations
    more written by raw SQL as the app role, each with the first one's
    figures; the trigger's half, with a review inserted by raw SQL, is in
    test_tables.py.
    """
    accountant = world.actors["accountant"]
    accountant_id = world.staff_ids["accountant"]
    books, statement = _statement(world)
    first = BankReconciliation.objects.get(
        pk=reconcile(system_actor(world.company.id), statement)["reconciliation_id"]
    )
    figures = (
        first.statement_closing_cents,
        first.ledger_balance_cents,
        first.deposits_in_transit_cents,
        first.outstanding_payments_cents,
    )
    assert figures == (OPENING, OPENING, 0, 0)

    # The type `agent`, with the accountant's id: an agent's id is no
    # person's, whatever it equals, so the accountant reviews it.
    as_agent = insert_reconciliation(
        books,
        statement,
        figures,
        reconciled_by_type="agent",
        reconciled_by_id=accountant_id,
    )
    outcome = run_command(REVIEW, review_payload(as_agent), accountant)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert _reviews_of(as_agent) == [(world.company.id, as_agent, accountant_id)]

    # The type `staff`, with the same id: the accountant reconciled, and is
    # refused. Another person is not.
    as_staff = insert_reconciliation(
        books,
        statement,
        figures,
        reconciled_by_type="staff",
        reconciled_by_id=accountant_id,
    )
    assert as_staff > as_agent
    _refused(accountant, as_staff, "same_person")
    assert _reviews_of(as_staff) == []
    other = run_command(REVIEW, review_payload(as_staff), world.actors["manager"])
    assert (other.outcome, other.error_code) == ("executed", None), other
    assert _reviews_of(as_staff) == [
        (world.company.id, as_staff, world.staff_ids["manager"])
    ]
