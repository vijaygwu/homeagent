"""close_period (L4-1 to L4-5, with L4-4a): a month whose books tie closes
and stores every account's figures; a closed month takes nothing more; a
month that is closed, out of order, missing or untied does not close.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.tests.world import (
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from conftest import executed, run_command
from ledger.commands import close_period
from ledger.models import JournalEntry, Period, PeriodBalance
from ledger.tests.books import (
    OPERATING_PAIR,
    check_constraints_now,
    insert_entry,
    insert_line,
    journal,
    new_association,
    new_books,
    run_sql,
)
from ledger.tests.closing import (
    JANUARY,
    ZEROS,
    Figures,
    close,
    close_payload,
    january_books,
    period_rows,
    stored_balances,
    with_zeros,
)
from ledger.tests.documents import (
    assert_ties,
    bill,
    bill_payload,
    document_rows,
    insert_application,
    invoice_payload,
    pay,
    payment_payload,
    problems,
    raw_charge,
    raw_payment,
)
from ledger.tests.test_checks import DAMAGE, _sound_books

# The order the close runs the five checks in, written out here and not
# taken from the command. The bank check is the last, since M1 child 7.
CHECK_ORDER = (
    "owner_ledger_problems",
    "vendor_ledger_problems",
    "interfund_problems",
    "document_link_problems",
    "bank_problems",
)


def _state(association_id: UUID) -> tuple[Any, ...]:
    """Everything a close or a post could change for an association: its
    journal, its documents, its periods and its stored balances."""
    return (
        journal(association_id),
        document_rows(association_id),
        period_rows(association_id),
        list(
            PeriodBalance.objects.filter(association_id=association_id)
            .order_by("id")
            .values_list()
        ),
    )


def _entries_in(period_id: UUID) -> list[tuple[Any, ...]]:
    """Every entry of a period, as stored."""
    return list(
        JournalEntry.objects.filter(period_id=period_id).order_by("id").values_list()
    )


def _refused(
    world: World, association_id: UUID, period: str, code: str, status: int = 409
) -> str:
    """close_period ends `rejected_invalid` with `code`, in process and over
    HTTP, and changes nothing but the audit log. Returns the detail."""
    payload = close_payload(association_id, period)
    before, counts = _state(association_id), table_counts()
    outcome = run_command("close_period", payload, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code)
    response = post_command(world.client("admin"), "close_period", payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    assert body["detail"] == outcome.detail
    assert _state(association_id) == before
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 2}
    assert outcome.detail is not None
    return outcome.detail


# --- L4-1: a month whose checks pass -------------------------------------------


@pytest.mark.django_db
def test_close_stores_every_accounts_figures(world: World) -> None:
    """`close_period` on a month whose checks pass ends `executed`, sets the
    period closed with the actor and a time, and writes one balance per
    account whose four figures are those of the lines, zero for an account
    with no line. The two totals in the result are equal."""
    books, _ = january_books(world)
    association_id = books.association_id
    january = books.periods["2025-01"]
    counts = table_counts()
    entries = journal(association_id)
    ((before_the_close,),) = run_sql("SELECT clock_timestamp()")

    outcome = run_command(
        "close_period", close_payload(association_id, "2025-01"), world.admin
    )

    assert outcome.outcome == "executed", outcome
    assert outcome.result == {
        "period_id": str(january.id),
        "accounts": 26,
        "closing_debit_cents": 340_000,
        "closing_credit_cents": 340_000,
    }
    closed = Period.objects.get(pk=january.id)
    assert (closed.status, closed.closed_by_type, closed.closed_by_id) == (
        "closed",
        "staff",
        world.staff_ids["admin"],
    )
    # The database's own clock, read by the statement that closed the month.
    ((after_the_close,),) = run_sql("SELECT clock_timestamp()")
    assert closed.closed_at is not None
    assert before_the_close <= closed.closed_at <= after_the_close
    assert audit_entry_of(outcome).association_id == association_id
    assert (closed.first_day, closed.last_day) == (january.first_day, january.last_day)

    stored = stored_balances(january.id)
    assert len(stored) == 26
    assert stored == with_zeros(JANUARY, books.accounts)
    assert sum(1 for figures in stored.values() if figures == ZEROS) == 15
    # One row per account of this association, under the company and the
    # period, and nothing else was written: no entry, no line, no document.
    rows = PeriodBalance.objects.filter(period_id=january.id)
    assert {row.account_id for row in rows} == {
        account.id for account in books.accounts.values()
    }
    assert {(row.company_id, row.association_id) for row in rows} == {
        (world.company.id, association_id)
    }
    assert journal(association_id) == entries
    assert table_counts() == {
        **counts,
        "period_balance": counts["period_balance"] + 26,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    # The other eleven months are as they were.
    assert (
        Period.objects.filter(association_id=association_id, status="open").count()
        == 11
    )


@pytest.mark.django_db
def test_close_by_the_system_actor_and_over_http(world: World) -> None:
    """Closed by the system actor, a period records the actor type and no
    id. Over HTTP the call answers 200 with the result, and a month with no
    line at all closes with 26 balances of zero."""
    books, _ = january_books(world)
    association_id = books.association_id
    system = Actor.system(world.company.id)
    result = close(system, association_id, "2025-01")
    assert result["accounts"] == 26
    closed = Period.objects.get(pk=books.periods["2025-01"].id)
    assert (closed.status, closed.closed_by_type, closed.closed_by_id) == (
        "closed",
        "system",
        None,
    )

    empty = new_books(world.admin)
    response = post_command(
        world.client("accountant"),
        "close_period",
        close_payload(empty.association_id, "2025-01"),
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert (body["outcome"], body["result"]) == (
        "executed",
        {
            "period_id": str(empty.periods["2025-01"].id),
            "accounts": 26,
            "closing_debit_cents": 0,
            "closing_credit_cents": 0,
        },
    )
    assert set(stored_balances(empty.periods["2025-01"].id).values()) == {ZEROS}
    closed = Period.objects.get(pk=empty.periods["2025-01"].id)
    assert (closed.closed_by_type, closed.closed_by_id) == (
        "staff",
        world.staff_ids["accountant"],
    )


@pytest.mark.django_db
def test_the_next_month_opens_with_the_last_months_closing(world: World) -> None:
    """A second month's stored opening figures are the first month's closing
    figures, and its debits and credits are its own lines only."""
    books, unit_id = january_books(world)
    association_id = books.association_id
    close(world.admin, association_id, "2025-01")
    pay(world.admin, unit_id, "2025-02-05", 10_000)
    result = close(world.admin, association_id, "2025-02")

    # February of `_january` and the payment above, written out by hand.
    february: dict[str, Figures] = {
        "operating_cash": (130_000, 10_000, 0, 140_000),
        "assessments_receivable": (0, 30_000, 10_000, 20_000),
        "operating_payable": (-4_000, 0, 0, -4_000),
        "due_to_reserve": (-6_000, 0, 6_000, -12_000),
        "operating_fund_balance": (-100_000, 0, 0, -100_000),
        "operating_assessment_revenue": (-24_000, 0, 24_000, -48_000),
        "expense_landscaping": (4_000, 0, 0, 4_000),
        "reserve_cash": (200_000, 0, 0, 200_000),
        "due_from_operating": (6_000, 6_000, 0, 12_000),
        "reserve_fund_balance": (-200_000, 0, 0, -200_000),
        "reserve_assessment_revenue": (-6_000, 0, 6_000, -12_000),
    }
    stored = stored_balances(books.periods["2025-02"].id)
    assert stored == with_zeros(february, books.accounts)
    assert (result["closing_debit_cents"], result["closing_credit_cents"]) == (
        376_000,
        376_000,
    )
    january = stored_balances(books.periods["2025-01"].id)
    assert {role: figures[0] for role, figures in stored.items()} == {
        role: figures[3] for role, figures in january.items()
    }


@pytest.mark.django_db
def test_a_replayed_close_returns_the_stored_result(world: World) -> None:
    """The same call under the same key returns the stored result and
    writes nothing more; the month stays closed by the first call."""
    books, _ = january_books(world)
    payload = close_payload(books.association_id, "2025-01")
    first = run_command("close_period", payload, world.admin, key="close-january")
    assert first.outcome == "executed" and not first.replayed
    before, counts = _state(books.association_id), table_counts()

    again = run_command("close_period", payload, world.admin, key="close-january")

    assert (again.outcome, again.replayed) == ("executed", True)
    assert (again.result, again.audit_id) == (first.result, first.audit_id)
    assert _state(books.association_id) == before
    assert table_counts() == counts


# --- L4-2: a closed month takes nothing more -----------------------------------


@pytest.mark.django_db
def test_close_locks_the_month(world: World) -> None:
    """protects=a closed month accepts nothing more;
    fails_when=a command dated in the closed month posts;
    no_claim=one association.
    """
    books, unit_id = january_books(world)
    association_id = books.association_id
    general = executed(
        "post_journal_entry",
        books.entry(*OPERATING_PAIR, entry_date="2025-02-03"),
        world.admin,
    )["entry_id"]
    close(world.admin, association_id, "2025-01")
    before, counts = _state(association_id), table_counts()
    january_entries = _entries_in(books.periods["2025-01"].id)
    assert len(january_entries) == 4

    # Each command that posts, with the field that dates it.
    dated: dict[str, tuple[str, dict[str, Any]]] = {
        "bill_assessment": (
            "due_date",
            bill_payload(unit_id, "2025-03", "2025-01-15", 30_000, 6_000),
        ),
        "record_owner_payment": (
            "received_date",
            payment_payload(unit_id, "2025-01-20", 10_000),
        ),
        "record_vendor_invoice": (
            "invoice_date",
            invoice_payload(
                books,
                world.company.vendor_id,
                "expense_landscaping",
                "2025-01-25",
                4_000,
            ),
        ),
        "post_journal_entry": (
            "entry_date",
            books.entry(*OPERATING_PAIR, entry_date="2025-01-28"),
        ),
        "reverse_journal_entry": (
            "entry_date",
            {"entry_id": general, "entry_date": "2025-01-28", "memo": "Undo"},
        ),
    }
    client = world.client("admin")
    for name, (_, payload) in dated.items():
        outcome = run_command(name, payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "period_closed",
        ), name
        response = post_command(client, name, payload)
        assert (response.status_code, response.json()["error_code"]) == (
            409,
            "period_closed",
        ), name
    # Nothing was posted and no document was kept: ten refusals, ten audit
    # entries.
    assert _state(association_id) == before
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 10}

    # The same commands dated in the next month, which is open.
    for name, (field, payload) in dated.items():
        next_month = {**payload, field: payload[field].replace("2025-01", "2025-02")}
        outcome = run_command(name, next_month, world.admin)
        assert outcome.outcome == "executed", (name, outcome)
    after = table_counts()
    # Five entries: the charge's, the receipt's, the invoice's, the general
    # entry and the reversal.
    assert after["journal_entry"] == counts["journal_entry"] + 5
    assert (after["owner_charge"], after["owner_payment"], after["vendor_bill"]) == (
        counts["owner_charge"] + 1,
        counts["owner_payment"] + 1,
        counts["vendor_bill"] + 1,
    )
    # January is as the close left it: the same stored balances, and no
    # line of the journal dated in it that was not there before.
    assert_ties(association_id)
    assert stored_balances(books.periods["2025-01"].id) == with_zeros(
        JANUARY, books.accounts
    )
    assert _entries_in(books.periods["2025-01"].id) == january_entries


# --- L4-3: closed, out of order, missing ---------------------------------------


@pytest.mark.django_db
def test_close_refuses_a_closed_an_out_of_order_and_a_missing_month(
    world: World,
) -> None:
    """`close_period` ends `period_closed` on a closed month,
    `earlier_period_open` when an earlier month is open, and `no_period` for
    a month with no period. Each changes nothing."""
    books, _ = january_books(world)
    association_id = books.association_id

    # February, and December, while January is open.
    assert _refused(world, association_id, "2025-02", "earlier_period_open") == (
        "earlier_period_open"
    )
    _refused(world, association_id, "2025-12", "earlier_period_open")
    # A month before and a month after the ledger's twelve.
    _refused(world, association_id, "2024-12", "no_period")
    _refused(world, association_id, "2026-01", "no_period")
    # An association with no ledger has no period either.
    _refused(world, new_association(world.admin), "2025-01", "no_period")

    close(world.admin, association_id, "2025-01")
    _refused(world, association_id, "2025-01", "period_closed")
    # March is still out of order; February is next.
    _refused(world, association_id, "2025-03", "earlier_period_open")
    close(world.admin, association_id, "2025-02")
    _refused(world, association_id, "2025-02", "period_closed")
    assert list(
        Period.objects.filter(association_id=association_id)
        .order_by("first_day")
        .values_list("status", flat=True)
    ) == ["closed", "closed", *["open"] * 10]


@pytest.mark.django_db
def test_close_refuses_a_period_that_is_not_a_month(world: World) -> None:
    """A `period` that is not a Month, an unknown association and another
    field end `validation_error` or `not_found`, and nothing closes."""
    books, _ = january_books(world)
    association_id = books.association_id
    before = _state(association_id)
    for period in ("2025-13", "1999-12", "0000-01", "2025-1", "2025-01-01", "", 202501):
        outcome = run_command(
            "close_period",
            {"association_id": str(association_id), "period": period},
            world.admin,
        )
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), period
    extra = {**close_payload(association_id), "force": True}
    assert run_command("close_period", extra, world.admin).error_code == (
        "validation_error"
    )
    unknown = close_payload(UUID("01960000-0000-7000-8000-00000000dead"))
    outcome = run_command("close_period", unknown, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", "not_found")
    response = post_command(world.client("admin"), "close_period", unknown)
    assert response.status_code == 404
    assert _state(association_id) == before


# --- L4-4: a ledger that does not tie ------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("kind", DAMAGE)
def test_close_refuses_an_untied_ledger(world: World, kind: str) -> None:
    """protects=a month cannot close while the books do not tie;
    fails_when=a ledger broken in one of nine ways closes;
    no_claim=nine kinds of damage only.
    """
    assert len(DAMAGE) == 9
    books = _sound_books(world)
    association_id = books.association_id
    was_sound: list[bool] = []

    def sound() -> None:
        check_constraints_now()
        assert_ties(association_id)
        was_sound.append(True)

    # Every kind of damage is dated in March.
    damage = DAMAGE[kind](world, books, sound)
    check_constraints_now()
    assert was_sound == [True]
    assert damage.dated.startswith("2025-03")
    # January and February are sound, and close.
    close(world.admin, association_id, "2025-01")
    close(world.admin, association_id, "2025-02")

    found = problems(association_id, "2025-03-31")
    assert found[damage.check], kind
    # The problem the damage was built to cause, as it reads at month end.
    assert (
        damage.reported.replace(f"as of {damage.dated}", "as of 2025-03-31")
        in found[damage.check]
    )
    first = next(found[name][0] for name in CHECK_ORDER if found[name])
    if damage.totals_agree:
        # Only the check that guards against this damage can see it.
        assert first == found[damage.check][0]

    detail = _refused(world, association_id, "2025-03", "not_tied")

    # The detail names the problem: the first one, cut to 200 characters.
    assert detail == first[:200]
    assert len(detail) <= 200
    march = Period.objects.get(pk=books.periods["2025-03"].id)
    assert (march.status, march.closed_at, march.closed_by_type) == (
        "open",
        None,
        None,
    )
    assert not PeriodBalance.objects.filter(period_id=march.id).exists()
    # March stays open, so April cannot close either.
    _refused(world, association_id, "2025-04", "earlier_period_open")


@pytest.mark.django_db
def test_close_refuses_a_fund_out_of_balance_and_cuts_a_long_detail(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fund whose lines do not sum to zero is the first problem a close
    reports, and a problem longer than 200 characters is cut to 200. Each of
    the four checks stops the close on its own."""
    books, _ = january_books(world)
    association_id = books.association_id

    # The database refuses an unbalanced entry, so the totals are stood in
    # for here.
    operating, reserve = (
        books.accounts["operating_cash"].fund_id,
        books.accounts["reserve_cash"].fund_id,
    )
    with monkeypatch.context() as patch:
        patch.setattr(
            close_period, "fund_totals", lambda *args: {reserve: -3, operating: 0}
        )
        assert _refused(world, association_id, "2025-01", "not_tied") == (
            "the reserve fund is off by -3 cents as of 2025-01-31"
        )

    as_of = datetime.date(2025, 1, 31)
    for position in range(4):
        seen: list[tuple[UUID, datetime.date]] = []
        checks = [_no_problem] * 4
        checks[position] = _long_problem(seen)
        with monkeypatch.context() as patch:
            patch.setattr(close_period, "CHECKS", tuple(checks))
            assert _refused(world, association_id, "2025-01", "not_tied") == "x" * 200
        # Asked about this association as of the month's last day.
        assert set(seen) == {(association_id, as_of)}

    # With the real totals and checks the month closes.
    close(world.admin, association_id, "2025-01")


def _no_problem(association_id: UUID, as_of: datetime.date) -> list[str]:
    return []


def _long_problem(seen: list[tuple[UUID, datetime.date]]) -> Any:
    """A check that notes what it was asked and reports two problems, the
    first of them 250 characters long."""

    def check(association_id: UUID, as_of: datetime.date) -> list[str]:
        seen.append((association_id, as_of))
        return ["x" * 250, "a second problem"]

    return check


def test_the_close_runs_the_five_checks() -> None:
    """The close runs exactly the five check functions of ledger/checks.py,
    the bank check last."""
    assert tuple(check.__name__ for check in close_period.CHECKS) == CHECK_ORDER
    assert all(check.__module__ == "ledger.checks" for check in close_period.CHECKS)


# --- L4-4a: damage dated in a later month --------------------------------------


@pytest.mark.django_db
def test_a_later_months_damage_does_not_stop_an_earlier_close(world: World) -> None:
    """With an application in place whose `effective_date` in February is one
    day earlier than the rule gives, `close_period` for January ends
    `executed`, and `close_period` for February ends `rejected_invalid /
    not_tied`."""
    books = _sound_books(world)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    charge = bill(world.admin, unit_id, "2025-02", "2025-02-10", 100)
    payment = pay(world.admin, unit_id, "2025-02-10", 50)
    application_id = insert_application(
        books,
        unit_id,
        UUID(charge["charge_id"]),
        UUID(payment["payment_id"]),
        UUID(payment["entry_id"]),
        "2025-02-09",
        10,
    )

    result = close(world.admin, association_id, "2025-01")
    assert result["accounts"] == 26
    assert Period.objects.get(pk=books.periods["2025-01"].id).status == "closed"

    detail = _refused(world, association_id, "2025-02", "not_tied")
    reported = problems(association_id, "2025-02-28")
    assert (
        detail
        == next(reported[name][0] for name in CHECK_ORDER if reported[name])[:200]
    )
    assert (
        f"application {application_id} takes effect on 2025-02-09; its charge is "
        "due 2025-02-10 and its payment was received 2025-02-10, which gives "
        "2025-02-10"
    ) in reported["document_link_problems"]
    assert Period.objects.get(pk=books.periods["2025-02"].id).status == "open"


@pytest.mark.django_db
def test_an_application_dated_before_its_charge_is_due_stops_the_close(
    world: World,
) -> None:
    """With an application in place dated January 31 between a payment
    received in January and a charge due February 1, `close_period` for
    January ends `rejected_invalid / not_tied`."""
    books = _sound_books(world)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    payment_id, _ = raw_payment(books, unit_id, "2025-01-20", 100)
    charge_id, _ = raw_charge(books, unit_id, "2025-02-01", 100)
    entry_id = insert_entry(books, "2025-01-31", 2, kind="prepaid_application")
    insert_line(books, entry_id, 1, "prepaid_assessments", 100, unit_id=unit_id)
    insert_line(books, entry_id, 2, "assessments_receivable", -100, unit_id=unit_id)
    application_id = insert_application(
        books, unit_id, charge_id, payment_id, entry_id, "2025-01-31", 100
    )
    check_constraints_now()

    detail = _refused(world, association_id, "2025-01", "not_tied")

    reported = problems(association_id, "2025-01-31")
    assert (
        detail
        == next(reported[name][0] for name in CHECK_ORDER if reported[name])[:200]
    )
    assert (
        f"application {application_id} takes effect on 2025-01-31; its charge "
        "is due 2025-02-01 and its payment was received 2025-01-20, which "
        "gives 2025-02-01"
    ) in reported["document_link_problems"]
    # The day before, the books tie: the damage is what stops the close.
    assert not any(problems(association_id, "2025-01-30").values())
    assert Period.objects.get(pk=books.periods["2025-01"].id).status == "open"


# --- L4-5: roles ----------------------------------------------------------------


@pytest.mark.django_db
def test_close_period_roles_and_an_agents_proposal(world: World) -> None:
    """`admin` and `accountant` get `executed`; `manager` and `read_only`
    get `denied_permission`; an agent at the default level gets `proposed`
    and the month stays open, and approving the proposal closes it in the
    approver's name."""
    books, _ = january_books(world)
    association_id = books.association_id
    january, february, march = (
        books.periods[month].id for month in ("2025-01", "2025-02", "2025-03")
    )

    for role in ("manager", "read_only"):
        outcome = run_command(
            "close_period", close_payload(association_id), world.actors[role]
        )
        assert (outcome.outcome, outcome.error_code) == (
            "denied_permission",
            "forbidden",
        ), role
        response = post_command(
            world.client(role), "close_period", close_payload(association_id)
        )
        assert response.status_code == 403, role
    assert Period.objects.get(pk=january).status == "open"
    assert not PeriodBalance.objects.filter(association_id=association_id).exists()

    for role, month, period_id in (
        ("admin", "2025-01", january),
        ("accountant", "2025-02", february),
    ):
        outcome = run_command(
            "close_period", close_payload(association_id, month), world.actors[role]
        )
        assert outcome.outcome == "executed", (role, outcome)
        closed = Period.objects.get(pk=period_id)
        assert (closed.status, closed.closed_by_type, closed.closed_by_id) == (
            "closed",
            "staff",
            world.staff_ids[role],
        )

    proposed = run_command(
        "close_period", close_payload(association_id, "2025-03"), world.agent
    )
    assert proposed.outcome == "proposed" and proposed.result is not None
    assert Period.objects.get(pk=march).status == "open"
    assert not PeriodBalance.objects.filter(period_id=march).exists()

    executed(
        "approve_proposal",
        {"proposal_id": proposed.result["proposal_id"]},
        world.actors["accountant"],
    )
    closed = Period.objects.get(pk=march)
    assert (closed.status, closed.closed_by_type, closed.closed_by_id) == (
        "closed",
        "staff",
        world.staff_ids["accountant"],
    )
    assert PeriodBalance.objects.filter(period_id=march).count() == 26
