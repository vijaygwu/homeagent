"""close_period and the approval and payment of bills (L6-14): a month that
holds a broken payment or approval does not close, and a month whose
payments are sound stores what they did to cash and to what vendors are
owed.
"""

import pytest

from actions.tests.world import World
from ledger.models import Period, PeriodBalance
from ledger.tests.books import check_constraints_now, new_books
from ledger.tests.closing import close, stored_balances
from ledger.tests.documents import assert_ties, new_vendor, problems
from ledger.tests.payments import approve, new_bill, pay_bill
from ledger.tests.test_checks import PAYMENT_DAMAGE, _sound_books
from ledger.tests.test_close import CHECK_ORDER, _refused


@pytest.mark.django_db
@pytest.mark.parametrize("kind", PAYMENT_DAMAGE)
def test_close_refuses_broken_payments(world: World, kind: str) -> None:
    """`close_period` ends `rejected_invalid / not_tied` for a month that
    holds any one of the seven kinds of damage of L6-11, with the first
    problem the checks report as its detail, and the months before it
    close."""
    assert len(PAYMENT_DAMAGE) == 7
    books = _sound_books(world)
    association_id = books.association_id
    was_sound: list[bool] = []

    def sound() -> None:
        check_constraints_now()
        assert_ties(association_id)
        was_sound.append(True)

    # Every kind of damage is dated in March.
    damage = PAYMENT_DAMAGE[kind](world, books, sound)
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


@pytest.mark.django_db
def test_a_month_with_sound_payments_closes_and_stores_them(world: World) -> None:
    """A month in which bills are approved and paid through the commands
    closes, and its stored balances hold the cash that left each fund and
    what each fund's vendors are still owed."""
    books = new_books(world.admin, operating=100_000, reserve=200_000)
    association_id = books.association_id
    plumber, roofer = new_vendor(world.admin), new_vendor(world.admin, "roofing")
    paid = new_bill(
        world.admin, books, plumber, 12_500, "2025-01-10", "expense_plumbing"
    )
    owed = new_bill(
        world.admin, books, plumber, 4_000, "2025-01-12", "expense_plumbing"
    )
    roof = new_bill(world.admin, books, roofer, 90_000, "2025-01-15", "expense_roofing")
    for bill_id in (paid, owed, roof):
        approve(world.actors["manager"], bill_id, "2025-01-16")
    pay_bill(world.admin, paid, "2025-01-20", 12_500)
    pay_bill(world.actors["accountant"], roof, "2025-01-21", 90_000, method="ach")

    result = close(world.admin, association_id, "2025-01")

    assert (result["closing_debit_cents"], result["closing_credit_cents"]) == (
        300_000 + 4_000,
        300_000 + 4_000,
    )
    stored = stored_balances(books.periods["2025-01"].id)
    # (opening, debits, credits, closing) of the accounts the payments moved.
    assert stored["operating_cash"] == (0, 100_000, 12_500, 87_500)
    assert stored["operating_payable"] == (0, 12_500, 16_500, -4_000)
    assert stored["expense_plumbing"] == (0, 16_500, 0, 16_500)
    assert stored["reserve_cash"] == (0, 200_000, 90_000, 110_000)
    assert stored["reserve_payable"] == (0, 90_000, 90_000, 0)
    assert stored["expense_roofing"] == (0, 90_000, 0, 90_000)
    # The bill still owed is paid in February, which then closes too.
    assert pay_bill(world.admin, owed, "2025-02-03", 4_000)["payment_id"]
    close(world.admin, association_id, "2025-02")
    february = stored_balances(books.periods["2025-02"].id)
    assert february["operating_cash"] == (87_500, 0, 4_000, 83_500)
    assert february["operating_payable"] == (-4_000, 4_000, 0, 0)
