"""The four checks that tie the owner and vendor documents to the journal
(L3-12, L3-14, L3-14a): they pass on sound books, and each reports a problem
when the thing it guards is broken on purpose by rows the database accepts.
Since M1 child 7 the bank check runs beside them wherever these tests run
every check, and has its own kinds of damage (L7-13).
"""

import datetime
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import pytest
from django.db import IntegrityError, transaction

from actions.tests.world import World, table_counts
from conftest import TwoCompanies, executed, run_command
from ledger.balances import account_balances, fund_totals
from ledger.checks import (
    document_link_problems,
    interfund_problems,
    owner_ledger_problems,
    vendor_ledger_problems,
)
from ledger.models import JournalEntry, OwnerPayment
from ledger.tests.banking import (
    FEBRUARY_LINES,
    TwoMonths,
    cash_line,
    import_statement,
    insert_bank_account,
    insert_match,
    insert_reconciliation,
    insert_statement,
    line_ids,
    reconcile_january,
    two_months,
)
from ledger.tests.books import (
    OPERATING_PAIR,
    Books,
    books_of,
    check_constraints_now,
    insert_entry,
    insert_line,
    new_association,
    new_books,
)
from ledger.tests.documents import (
    CHECKS,
    assert_ties,
    bill,
    day,
    insert_application,
    insert_bill,
    insert_charge,
    insert_payment,
    invoice,
    new_vendor,
    no_problems,
    pay,
    problems,
    raw_charge,
    raw_payment,
    unit_balances,
)
from ledger.tests.payments import (
    approve,
    insert_approval,
    insert_vendor_payment,
    new_bill,
    raw_payment_entry,
    raw_vendor_payment,
)
from tenancy.context import set_company

YEAR_END = "2025-12-31"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _day_before(text: str) -> str:
    return (day(text) - datetime.timedelta(days=1)).isoformat()


def _sound_books(world: World) -> Books:
    """A new association whose books hold a little of everything the
    commands post, in January and February: a charge with a reserve share
    paid early, a charge paid late, an overpayment, and an invoice in each
    fund."""
    books = new_books(world.admin, operating=50_000, reserve=80_000)
    first, second = (world.fresh_unit(books.association_id) for _ in range(2))
    bill(world.admin, first, "2025-02", "2025-02-01", 34_700, 8_675)
    pay(world.admin, first, "2025-01-22", 34_700)
    bill(world.admin, second, "2025-01", "2025-01-01", 20_000, 5_000)
    pay(world.admin, second, "2025-01-18", 26_000)
    invoice(
        world.admin,
        books,
        world.company.vendor_id,
        "expense_landscaping",
        "2025-01-20",
        4_100,
    )
    invoice(
        world.admin,
        books,
        new_vendor(world.admin, "roofing"),
        "expense_roofing",
        "2025-02-12",
        9_900,
    )
    assert_ties(books.association_id)
    assert problems(books.association_id, YEAR_END) == no_problems()
    return books


# --- L3-12: the fixture's books -----------------------------------------------


@pytest.mark.django_db
def test_the_fixtures_books_tie(two_companies: TwoCompanies) -> None:
    """After the fixture's commands, in both companies, the four checks
    return no problem for every date from the earliest entry to the latest
    and at every month end, and the first unit has its overpayment in
    prepaid."""
    for company in (two_companies.a, two_companies.b):
        set_company(company.id)
        association_id = company.association_ids[0]
        books = books_of(association_id)
        # Read as of 2025-02-04: since M1 child 6 the fixture also pays its
        # bill, with an entry dated the day after.
        entries = JournalEntry.objects.filter(
            association_id=association_id, entry_date__lte="2025-02-04"
        )
        assert sorted(entries.values_list("kind", flat=True)) == [
            "assessment",
            "general",
            "opening",
            "owner_payment",
            "reversal",
            "vendor_invoice",
        ]
        assert_ties(association_id)
        for period in books.periods.values():
            assert problems(association_id, period.last_day) == no_problems()
            assert set(fund_totals(association_id, period.last_day).values()) == {0}
        assert unit_balances(books, company.unit_ids[0], "2025-01-09") == (30_000, 0)
        assert unit_balances(books, company.unit_ids[0], "2025-01-10") == (0, 15_000)
        balances = account_balances(association_id, day("2025-01-31"))
        assert balances[books.accounts["operating_payable"].id] == -12_500
        assert balances[books.accounts["operating_cash"].id] == 145_000
        # The second association, whose ledger has no entry and no
        # document, has nothing to report.
        assert problems(company.association_ids[1], YEAR_END) == no_problems()


@pytest.mark.django_db
def test_an_association_without_a_ledger_has_no_problem(world: World) -> None:
    """Each check returns an empty list for an association that has no
    ledger, and for one whose ledger has no entry."""
    assert problems(new_association(world.admin), YEAR_END) == no_problems()
    assert problems(new_books(world.admin).association_id, YEAR_END) == no_problems()


# --- L3-14: each check can fail -----------------------------------------------


@dataclass(frozen=True)
class Damage:
    """One kind of damage, done: the check that guards against it, the date
    the damage is dated, part of the problem the check must report, and
    whether every total still agrees, so that no other check can see it."""

    check: str
    dated: str
    reported: str
    totals_agree: bool


# A builder makes sound documents, calls `sound()` to prove they are, then
# does the damage by raw SQL.
Builder = Callable[[World, Books, Callable[[], None]], Damage]


def _application_with_no_lines(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """An application row inserted with no lines behind it, pointing at an
    existing entry."""
    unit_id = world.fresh_unit(books.association_id)
    charge_id, _ = raw_charge(books, unit_id, "2025-03-01", 100)
    payment_id, receipt_id = raw_payment(books, unit_id, "2025-03-05", 100)
    sound()
    insert_application(
        books, unit_id, charge_id, payment_id, receipt_id, "2025-03-05", 100
    )
    return Damage(
        "owner_ledger_problems",
        "2025-03-05",
        f"unit {unit_id}: receivable lines sum to 100 cents as of 2025-03-05, "
        "its charges and applications give 0",
        totals_agree=False,
    )


def _receivable_line_with_no_charge(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A balanced entry that debits a unit's receivable and credits revenue,
    with no charge."""
    unit_id = world.fresh_unit(books.association_id)
    sound()
    entry_id = insert_entry(books, "2025-03-10", 2)
    insert_line(books, entry_id, 1, "assessments_receivable", 100, unit_id=unit_id)
    insert_line(books, entry_id, 2, "operating_assessment_revenue", -100)
    return Damage(
        "owner_ledger_problems",
        "2025-03-10",
        f"unit {unit_id}: receivable lines sum to 100 cents as of 2025-03-10, "
        "its charges and applications give 0",
        totals_agree=False,
    )


def _bill_with_no_lines(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A bill row inserted pointing at an unrelated existing entry."""
    vendor_id = new_vendor(world.admin)
    unrelated = executed(
        "post_journal_entry",
        books.entry(*OPERATING_PAIR, entry_date="2025-03-10"),
        world.admin,
    )["entry_id"]
    sound()
    insert_bill(books, vendor_id, UUID(unrelated), "2025-03-10", 500)
    return Damage(
        "vendor_ledger_problems",
        "2025-03-10",
        f"vendor {vendor_id}: operating_payable lines sum to 0 cents as of "
        "2025-03-10, its bills give -500",
        totals_agree=False,
    )


def _interfund_one_side_only(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A balanced entry that debits `due_from_operating` and credits
    `reserve_fund_balance`."""
    sound()
    entry_id = insert_entry(books, "2025-03-10", 2)
    insert_line(books, entry_id, 1, "due_from_operating", 300)
    insert_line(books, entry_id, 2, "reserve_fund_balance", -300)
    return Damage(
        "interfund_problems",
        "2025-03-10",
        "due_to_reserve is -13675 cents and due_from_operating is 13975 cents "
        "as of 2025-03-10: they do not sum to zero",
        totals_agree=True,
    )


def _bills_exchanged(world: World, books: Books, sound: Callable[[], None]) -> Damage:
    """Two bills of equal amount for two vendors, each pointing at the
    other's entry, so that every total still agrees."""
    first_vendor, second_vendor = new_vendor(world.admin), new_vendor(world.admin)
    sound()
    entry_ids = []
    for vendor_id in (first_vendor, second_vendor):
        entry_id = insert_entry(books, "2025-03-10", 2, kind="vendor_invoice")
        insert_line(books, entry_id, 1, "expense_plumbing", 700)
        insert_line(books, entry_id, 2, "operating_payable", -700, vendor_id=vendor_id)
        entry_ids.append(entry_id)
    insert_bill(
        books, first_vendor, entry_ids[1], "2025-03-10", 700, "expense_plumbing"
    )
    insert_bill(
        books, second_vendor, entry_ids[0], "2025-03-10", 700, "expense_plumbing"
    )
    return Damage(
        "document_link_problems",
        "2025-03-10",
        f"vendor_invoice entry {min(entry_ids)} dated 2025-03-10: its lines "
        "are not the lines its documents give",
        totals_agree=True,
    )


def _application_a_day_early(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """An application with an `effective_date` one day earlier than the rule
    gives."""
    unit_id = world.fresh_unit(books.association_id)
    charge_id, _ = raw_charge(books, unit_id, "2025-03-10", 100)
    payment_id, _ = raw_payment(books, unit_id, "2025-03-03", 100)
    sound()
    entry_id = insert_entry(books, "2025-03-09", 2, kind="prepaid_application")
    insert_line(books, entry_id, 1, "prepaid_assessments", 100, unit_id=unit_id)
    insert_line(books, entry_id, 2, "assessments_receivable", -100, unit_id=unit_id)
    application_id = insert_application(
        books, unit_id, charge_id, payment_id, entry_id, "2025-03-09", 100
    )
    return Damage(
        "document_link_problems",
        "2025-03-09",
        f"application {application_id} takes effect on 2025-03-09; its charge "
        "is due 2025-03-10 and its payment was received 2025-03-03, which "
        "gives 2025-03-10",
        totals_agree=False,
    )


def _charge_without_its_reserve_lines(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A charge of 100 with `reserve_cents` of 25 pointing at a balanced
    entry that debits the receivable 100 and credits operating revenue 100,
    with no reserve lines."""
    unit_id = world.fresh_unit(books.association_id)
    sound()
    _, entry_id = raw_charge(books, unit_id, "2025-03-10", 100, reserve_cents=25)
    return Damage(
        "document_link_problems",
        "2025-03-10",
        f"assessment entry {entry_id} dated 2025-03-10: its lines are not the "
        "lines its documents give",
        totals_agree=True,
    )


def _prepaid_lines_exchanged(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """Two units with equal payments on one date and no charges, each
    payment's receipt entry crediting the other unit's prepaid account,
    which leaves every unit's balance right."""
    first_unit, second_unit = (world.fresh_unit(books.association_id) for _ in range(2))
    sound()
    entry_ids = []
    for payer, credited in ((first_unit, second_unit), (second_unit, first_unit)):
        entry_id = insert_entry(books, "2025-03-10", 2, kind="owner_payment")
        insert_line(books, entry_id, 1, "operating_cash", 100)
        insert_line(books, entry_id, 2, "prepaid_assessments", -100, unit_id=credited)
        insert_payment(books, payer, entry_id, "2025-03-10", 100)
        entry_ids.append(entry_id)
    return Damage(
        "document_link_problems",
        "2025-03-10",
        f"owner_payment entry {min(entry_ids)} dated 2025-03-10: its lines are "
        "not the lines its documents give",
        totals_agree=True,
    )


def _documents_on_a_general_entry(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A charge of 100, a payment of 100 and an application of 100 between
    them, all on one date and all pointing at an existing `general` entry,
    which nets to zero in every balance."""
    unit_id = world.fresh_unit(books.association_id)
    general = UUID(
        executed(
            "post_journal_entry",
            books.entry(*OPERATING_PAIR, entry_date="2025-03-10"),
            world.admin,
        )["entry_id"]
    )
    sound()
    charge_id = insert_charge(books, unit_id, general, "2025-03-10", 100)
    payment_id = insert_payment(books, unit_id, general, "2025-03-10", 100)
    insert_application(
        books, unit_id, charge_id, payment_id, general, "2025-03-10", 100
    )
    return Damage(
        "document_link_problems",
        "2025-03-10",
        f"charge {charge_id} dated 2025-03-10 points at the general entry "
        f"{general} dated 2025-03-10",
        totals_agree=True,
    )


# The nine kinds of damage of L3-14, by the check that guards against each.
DAMAGE: dict[str, Builder] = {
    "an application with no lines behind it": _application_with_no_lines,
    "a receivable line with no charge": _receivable_line_with_no_charge,
    "a bill with no lines behind it": _bill_with_no_lines,
    "one interfund account moved alone": _interfund_one_side_only,
    "two bills pointing at each other's entry": _bills_exchanged,
    "an application a day early": _application_a_day_early,
    "a charge without its reserve lines": _charge_without_its_reserve_lines,
    "two receipts crediting each other's unit": _prepaid_lines_exchanged,
    "documents on a general entry": _documents_on_a_general_entry,
}


@pytest.mark.django_db
@pytest.mark.parametrize("kind", DAMAGE)
def test_checks_catch_a_broken_ledger(world: World, kind: str) -> None:
    """protects=each of the four checks is able to fail, including when
    every total still agrees;
    fails_when=a deliberately broken ledger passes the check that guards it;
    no_claim=nine kinds of damage only.
    """
    assert len(DAMAGE) == 9
    books = _sound_books(world)
    association_id = books.association_id
    was_sound: list[bool] = []

    def sound() -> None:
        # Straight before the damage, with everything the damage will be
        # done to already in place, the books tie on every date.
        check_constraints_now()
        assert_ties(association_id)
        assert problems(association_id, YEAR_END) == no_problems()
        was_sound.append(True)

    damage = DAMAGE[kind](world, books, sound)

    assert was_sound == [True]
    # The rows are ones the database accepts: every entry balances and has
    # the lines it declares.
    check_constraints_now()
    assert set(fund_totals(association_id, day(YEAR_END)).values()) == {0}
    # The check that guards against this damage reports it, from the date
    # the damage is dated and not before.
    assert problems(association_id, _day_before(damage.dated)) == no_problems()
    for as_of in (damage.dated, YEAR_END):
        found = problems(association_id, as_of)
        assert found[damage.check], (kind, as_of)
        if damage.totals_agree:
            # Every total still agrees: no other check can see it.
            assert {
                name: reported
                for name, reported in found.items()
                if name != damage.check
            } == {name: [] for name in CHECKS if name != damage.check}, kind
    assert damage.reported in problems(association_id, damage.dated)[damage.check]


def test_the_nine_kinds_of_damage_cover_all_four_checks() -> None:
    """The damage table names nine kinds, and its builders are documented
    with the words of L3-14."""
    assert len(DAMAGE) == 9
    assert all(builder.__doc__ for builder in DAMAGE.values())


@pytest.mark.django_db
def test_an_application_cannot_join_two_units(world: World) -> None:
    """An application that names one unit's charge and another unit's
    payment is refused by the database, under either unit and under a third."""
    books = new_books(world.admin)
    first_unit, second_unit, third_unit = (
        world.fresh_unit(books.association_id) for _ in range(3)
    )
    charge_id, charge_entry = raw_charge(books, first_unit, "2025-03-01", 100)
    payment_id, _ = raw_payment(books, second_unit, "2025-03-01", 100)
    for unit_id, constraint in (
        (first_unit, "owner_application_payment_id_same_unit"),
        (second_unit, "owner_application_charge_id_same_unit"),
        (third_unit, "owner_application_charge_id_same_unit"),
    ):
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_application(
                books, unit_id, charge_id, payment_id, charge_entry, "2025-03-01", 100
            )
        assert _constraint(error.value) == constraint
    # With a payment of the charge's own unit the same row is accepted.
    own_payment, _ = raw_payment(books, first_unit, "2025-03-01", 100)
    insert_application(
        books, first_unit, charge_id, own_payment, charge_entry, "2025-03-01", 100
    )
    check_constraints_now()


# --- The rules of the link check, one at a time -------------------------------


@pytest.mark.django_db
def test_each_rule_of_the_link_check_reports_on_its_own(world: World) -> None:
    """Each rule of `document_link_problems` that the nine kinds of damage
    do not single out reports its own problem: a `prepaid_application` entry
    with no application, one whose applications are for two units, one that a
    document points at, a document that points at an entry of a later date,
    an application that points at an unrelated entry or at an entry of
    another date, and sub-ledger lines in a `general` entry that net to
    zero."""
    books = _sound_books(world)
    association_id = books.association_id
    as_of = day("2025-03-31")

    def link_problems() -> list[str]:
        check_constraints_now()
        return document_link_problems(association_id, as_of)

    def prepaid_entry(entry_date: str, *unit_ids: UUID) -> UUID:
        entry_id = insert_entry(
            books, entry_date, 2 * len(unit_ids), kind="prepaid_application"
        )
        for number, unit_id in enumerate(unit_ids):
            insert_line(
                books,
                entry_id,
                2 * number + 1,
                "prepaid_assessments",
                100,
                unit_id=unit_id,
            )
            insert_line(
                books,
                entry_id,
                2 * number + 2,
                "assessments_receivable",
                -100,
                unit_id=unit_id,
            )
        return entry_id

    def a_charge_and_a_payment(unit_id: UUID) -> tuple[UUID, UUID]:
        charge_id, _ = raw_charge(books, unit_id, "2025-03-10", 100)
        payment_id, _ = raw_payment(books, unit_id, "2025-03-05", 100)
        return charge_id, payment_id

    units = [world.fresh_unit(association_id) for _ in range(10)]
    seen: list[str] = []

    def new_problems() -> list[str]:
        found = [problem for problem in link_problems() if problem not in seen]
        seen.extend(found)
        return found

    assert new_problems() == []

    # A prepaid_application entry no application points at.
    empty = prepaid_entry("2025-03-10", units[0])
    assert new_problems() == [
        (
            f"prepaid_application entry {empty} dated 2025-03-10: no application "
            "points at it"
        )
    ]

    # One whose applications are for two units.
    two_units = prepaid_entry("2025-03-10", units[1], units[2])
    for unit_id in (units[1], units[2]):
        charge_id, payment_id = a_charge_and_a_payment(unit_id)
        insert_application(
            books, unit_id, charge_id, payment_id, two_units, "2025-03-10", 100
        )
    assert new_problems() == [
        (
            f"prepaid_application entry {two_units} dated 2025-03-10: the "
            "applications that point at it are for 2 units"
        )
    ]

    # One that a bill points at as well. Its own lines and application are
    # right.
    pointed_at = prepaid_entry("2025-03-10", units[3])
    charge_id, payment_id = a_charge_and_a_payment(units[3])
    insert_application(
        books, units[3], charge_id, payment_id, pointed_at, "2025-03-10", 100
    )
    assert new_problems() == []
    bill_id = insert_bill(books, world.company.vendor_id, pointed_at, "2025-03-10", 1)
    assert new_problems() == [
        (
            f"prepaid_application entry {pointed_at} dated 2025-03-10: 1 charges, "
            "payments or bills point at it"
        ),
        (
            f"bill {bill_id} dated 2025-03-10 points at the prepaid_application "
            f"entry {pointed_at} dated 2025-03-10"
        ),
    ]

    # A charge that points at an entry dated later than it is due. The entry
    # is out of scope; the link is followed to it all the same.
    late_entry = insert_entry(books, "2025-04-05", 2, kind="assessment")
    insert_line(books, late_entry, 1, "assessments_receivable", 100, unit_id=units[4])
    insert_line(books, late_entry, 2, "operating_assessment_revenue", -100)
    early_charge = insert_charge(books, units[4], late_entry, "2025-03-20", 100)
    assert new_problems() == [
        (
            f"charge {early_charge} dated 2025-03-20 points at the assessment entry "
            f"{late_entry} dated 2025-04-05"
        )
    ]

    # An application that points at an entry which is neither its charge's,
    # its payment's nor a prepaid_application entry: another unit's receipt.
    charge_id, payment_id = a_charge_and_a_payment(units[5])
    _, unrelated = raw_payment(books, units[6], "2025-03-10", 100)
    stray = insert_application(
        books, units[5], charge_id, payment_id, unrelated, "2025-03-10", 100
    )
    found = new_problems()
    assert (
        f"application {stray} points at the owner_payment entry {unrelated}, "
        "which is neither its charge's entry, its payment's entry nor a "
        "prepaid_application entry"
    ) in found
    # The receipt it points at reports it too, as not from its own payment.
    assert (
        f"owner_payment entry {unrelated} dated 2025-03-10: an application "
        "that points at it is from another payment"
    ) in found

    # The same with another unit's assessment entry, which reports it as not
    # for its own charge.
    charge_id, payment_id = a_charge_and_a_payment(units[8])
    _, other_assessment = raw_charge(books, units[9], "2025-03-10", 100)
    insert_application(
        books, units[8], charge_id, payment_id, other_assessment, "2025-03-10", 100
    )
    assert (
        f"assessment entry {other_assessment} dated 2025-03-10: an application "
        "that points at it is for another charge"
    ) in new_problems()

    # An application that takes effect on the right day and points at a
    # prepaid_application entry of a later day, which is out of scope.
    charge_id, payment_id = a_charge_and_a_payment(units[7])
    later = prepaid_entry("2025-04-02", units[7])
    misdated = insert_application(
        books, units[7], charge_id, payment_id, later, "2025-03-10", 100
    )
    assert new_problems() == [
        (
            f"application {misdated} takes effect on 2025-03-10 and points at the "
            f"entry {later} dated 2025-04-02"
        )
    ]

    # Two lines on a unit's receivable in a general entry, which net to zero
    # in every balance.
    general = insert_entry(books, "2025-03-15", 2)
    insert_line(books, general, 1, "assessments_receivable", 50, unit_id=units[0])
    insert_line(books, general, 2, "assessments_receivable", -50, unit_id=units[0])
    assert new_problems() == [
        (
            f"line 1 of the general entry {general} is on the sub-ledger account "
            "assessments_receivable"
        ),
        (
            f"line 2 of the general entry {general} is on the sub-ledger account "
            "assessments_receivable"
        ),
    ]


@pytest.mark.django_db
def test_owner_and_vendor_checks_report_each_thing_they_guard(world: World) -> None:
    """`owner_ledger_problems` reports a charge and a payment applied beyond
    their amounts and a unit whose applications exceed what is due or
    received; `vendor_ledger_problems` compares each payable account on its
    own, so a bill of one fund is not covered by lines in the other."""
    books = _sound_books(world)
    association_id = books.association_id
    as_of = day("2025-03-31")

    unit_id = world.fresh_unit(association_id)
    charge_id, charge_entry = raw_charge(books, unit_id, "2025-03-01", 100)
    payment_id, _ = raw_payment(books, unit_id, "2025-03-01", 100)
    for _ in range(2):
        insert_application(
            books, unit_id, charge_id, payment_id, charge_entry, "2025-03-01", 75
        )
    check_constraints_now()
    found = owner_ledger_problems(association_id, as_of)
    assert found[:4] == [
        f"charge {charge_id} of 100 cents has applications of 150 cents by 2025-03-31",
        (
            f"payment {payment_id} of 100 cents has applications of 150 cents by "
            "2025-03-31"
        ),
        (
            f"unit {unit_id}: applications exceed the charges due by 2025-03-31 by "
            "50 cents"
        ),
        (
            f"unit {unit_id}: applications exceed the payments received by "
            "2025-03-31 by 50 cents"
        ),
    ]
    assert len(found) == 6

    # A bill coded to the reserve fund, behind an entry that credits the
    # operating fund's payable: the vendor's total over both accounts agrees.
    vendor_id = new_vendor(world.admin)
    entry_id = insert_entry(books, "2025-03-10", 2, kind="vendor_invoice")
    insert_line(books, entry_id, 1, "expense_plumbing", 500)
    insert_line(books, entry_id, 2, "operating_payable", -500, vendor_id=vendor_id)
    insert_bill(books, vendor_id, entry_id, "2025-03-10", 500, "expense_roofing")
    check_constraints_now()
    assert sorted(vendor_ledger_problems(association_id, as_of)) == sorted(
        [
            (
                f"vendor {vendor_id}: operating_payable lines sum to -500 cents as "
                "of 2025-03-31, its bills give 0"
            ),
            (
                f"vendor {vendor_id}: reserve_payable lines sum to 0 cents as of "
                "2025-03-31, its bills give -500"
            ),
        ]
    )
    assert interfund_problems(association_id, as_of) == []


# --- L3-14a: scope by date ----------------------------------------------------


@pytest.mark.django_db
def test_damage_dated_in_february_is_not_reported_as_of_january(world: World) -> None:
    """With January and February both open and both sound, an application
    inserted with an `effective_date` in February that is one day earlier
    than the rule gives is reported by `document_link_problems` as of
    February 28, and the four checks return no problem as of January 31."""
    books = _sound_books(world)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    charge = bill(world.admin, unit_id, "2025-02", "2025-02-10", 100)
    payment = pay(world.admin, unit_id, "2025-02-10", 50)
    assert problems(association_id, "2025-01-31") == no_problems()
    assert problems(association_id, "2025-02-28") == no_problems()

    application_id = insert_application(
        books,
        unit_id,
        UUID(charge["charge_id"]),
        UUID(payment["payment_id"]),
        UUID(payment["entry_id"]),
        "2025-02-09",
        10,
    )

    assert problems(association_id, "2025-01-31") == no_problems()
    assert problems(association_id, "2025-02-08") == no_problems()
    for as_of in ("2025-02-09", "2025-02-28"):
        assert (
            f"application {application_id} takes effect on 2025-02-09; its "
            "charge is due 2025-02-10 and its payment was received 2025-02-10, "
            "which gives 2025-02-10"
        ) in document_link_problems(association_id, day(as_of))


@pytest.mark.django_db
def test_an_application_dated_before_its_charge_is_due_is_reported_at_once(
    world: World,
) -> None:
    """Across the month boundary: an application with an `effective_date` of
    January 31 between a payment received in January and a charge due
    February 1 is reported by `document_link_problems` as of January 31,
    because its effective date is earlier than its charge's due date, though
    the charge itself is not yet in scope."""
    books = _sound_books(world)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    payment_id, _ = raw_payment(books, unit_id, "2025-01-20", 100)
    charge_id, _ = raw_charge(books, unit_id, "2025-02-01", 100)
    check_constraints_now()
    assert problems(association_id, "2025-01-31") == no_problems()
    assert problems(association_id, "2025-02-28") == no_problems()

    entry_id = insert_entry(books, "2025-01-31", 2, kind="prepaid_application")
    insert_line(books, entry_id, 1, "prepaid_assessments", 100, unit_id=unit_id)
    insert_line(books, entry_id, 2, "assessments_receivable", -100, unit_id=unit_id)
    application_id = insert_application(
        books, unit_id, charge_id, payment_id, entry_id, "2025-01-31", 100
    )
    check_constraints_now()

    assert problems(association_id, "2025-01-30") == no_problems()
    reported = (
        f"application {application_id} takes effect on 2025-01-31; its charge "
        "is due 2025-02-01 and its payment was received 2025-01-20, which "
        "gives 2025-02-01"
    )
    assert reported in document_link_problems(association_id, day("2025-01-31"))
    assert reported in document_link_problems(association_id, day("2025-02-28"))
    # The payment is the only document of the unit in scope on January 31.
    assert (
        OwnerPayment.objects.filter(
            unit_id=unit_id, received_date__lte="2025-01-31"
        ).count()
        == 1
    )


# --- L6-11: each rule about approvals and payments can fail --------------------


def _approved_bill(
    world: World,
    books: Books,
    vendor_id: UUID,
    amount_cents: int,
    approved_on: str | None = "2025-03-10",
    role: str = "manager",
) -> UUID:
    """A bill of `vendor_id` coded to plumbing and dated March 10, through
    the commands: approved by the staff member with `role` on `approved_on`,
    or left open if that is None."""
    bill_id = new_bill(
        world.admin, books, vendor_id, amount_cents, "2025-03-10", "expense_plumbing"
    )
    if approved_on is not None:
        approve(world.actors[role], bill_id, approved_on)
    return bill_id


def _payment_with_no_lines(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A payment row inserted with no lines behind it, pointing at an
    existing entry."""
    vendor_id = new_vendor(world.admin)
    bill_id = _approved_bill(world, books, vendor_id, 500)
    unrelated = executed(
        "post_journal_entry",
        books.entry(*OPERATING_PAIR, entry_date="2025-03-12"),
        world.admin,
    )["entry_id"]
    sound()
    insert_vendor_payment(books, bill_id, vendor_id, UUID(unrelated), "2025-03-12", 500)
    return Damage(
        "vendor_ledger_problems",
        "2025-03-12",
        f"vendor {vendor_id}: operating_payable lines sum to -500 cents as of "
        "2025-03-12, its bills and payments give 0",
        totals_agree=False,
    )


def _payments_exchanged(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """Two payments of equal amount to two vendors, each pointing at the
    other's entry, so that every total still agrees."""
    vendors = [new_vendor(world.admin), new_vendor(world.admin)]
    bill_ids = [_approved_bill(world, books, vendor_id, 700) for vendor_id in vendors]
    sound()
    entry_ids = [
        raw_payment_entry(books, vendor_id, "2025-03-12", 700) for vendor_id in vendors
    ]
    insert_vendor_payment(
        books, bill_ids[0], vendors[0], entry_ids[1], "2025-03-12", 700
    )
    insert_vendor_payment(
        books, bill_ids[1], vendors[1], entry_ids[0], "2025-03-12", 700
    )
    return Damage(
        "document_link_problems",
        "2025-03-12",
        f"vendor_payment entry {min(entry_ids)} dated 2025-03-12: its lines "
        "are not the lines its documents give",
        totals_agree=True,
    )


def _payment_from_the_other_funds_cash(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A payment whose cash account is the other fund's: a bill of the
    operating fund paid from reserve cash, by an entry that keeps inside the
    reserve fund, so that every total still agrees."""
    vendor_id = new_vendor(world.admin)
    bill_id = _approved_bill(world, books, vendor_id, 600)
    sound()
    payment_id, _ = raw_vendor_payment(
        books, bill_id, vendor_id, "2025-03-12", 600, "reserve"
    )
    return Damage(
        "document_link_problems",
        "2025-03-12",
        f"vendor payment {payment_id} dated 2025-03-12: its cash account is "
        "not the cash account of the fund of its bill's expense account",
        totals_agree=True,
    )


def _payment_of_an_unapproved_bill(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A payment of a bill that has no approval."""
    vendor_id = new_vendor(world.admin)
    bill_id = _approved_bill(world, books, vendor_id, 500, approved_on=None)
    sound()
    payment_id, _ = raw_vendor_payment(books, bill_id, vendor_id, "2025-03-12", 500)
    return Damage(
        "document_link_problems",
        "2025-03-12",
        f"vendor payment {payment_id} dated 2025-03-12: its bill has no approval",
        totals_agree=True,
    )


def _payment_before_its_approval(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A payment dated before its approval."""
    vendor_id = new_vendor(world.admin)
    bill_id = _approved_bill(world, books, vendor_id, 500, approved_on="2025-03-15")
    sound()
    payment_id, _ = raw_vendor_payment(books, bill_id, vendor_id, "2025-03-14", 500)
    return Damage(
        "document_link_problems",
        "2025-03-14",
        f"vendor payment {payment_id} dated 2025-03-14: its bill was approved "
        "on 2025-03-15",
        totals_agree=True,
    )


def _approval_before_its_invoice(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """An approval dated before its invoice."""
    vendor_id = new_vendor(world.admin)
    bill_id = _approved_bill(world, books, vendor_id, 500, approved_on=None)
    sound()
    approval_id = insert_approval(books, bill_id, "2025-03-09")
    return Damage(
        "document_link_problems",
        "2025-03-09",
        f"approval {approval_id} is dated 2025-03-09; its bill is dated 2025-03-10",
        totals_agree=True,
    )


def _payer_is_the_approver(
    world: World, books: Books, sound: Callable[[], None]
) -> Damage:
    """A payment whose payer is its bill's approver."""
    vendor_id = new_vendor(world.admin)
    bill_id = _approved_bill(world, books, vendor_id, 500, role="accountant")
    sound()
    payment_id, _ = raw_vendor_payment(
        books,
        bill_id,
        vendor_id,
        "2025-03-12",
        500,
        paid_by_type="staff",
        paid_by_id=world.staff_ids["accountant"],
    )
    return Damage(
        "document_link_problems",
        "2025-03-12",
        f"vendor payment {payment_id} dated 2025-03-12: its payer is the actor "
        "that approved its bill",
        totals_agree=True,
    )


# The seven kinds of damage of L6-11, by the check that guards against each.
# They are kept apart from the nine above: the tests of children 3 and 4
# that run those nine say nine, and stay as they are.
PAYMENT_DAMAGE: dict[str, Builder] = {
    "a payment with no lines behind it": _payment_with_no_lines,
    "two payments pointing at each other's entry": _payments_exchanged,
    "a payment from the other fund's cash": _payment_from_the_other_funds_cash,
    "a payment of a bill with no approval": _payment_of_an_unapproved_bill,
    "a payment dated before its approval": _payment_before_its_approval,
    "an approval dated before its invoice": _approval_before_its_invoice,
    "a payment by the bill's approver": _payer_is_the_approver,
}


@pytest.mark.django_db
@pytest.mark.parametrize("kind", PAYMENT_DAMAGE)
def test_checks_catch_broken_payments(world: World, kind: str) -> None:
    """protects=each new rule is able to fail, including when every total
    still agrees;
    fails_when=a deliberately broken payment or approval passes;
    no_claim=seven kinds of damage only.
    """
    assert len(PAYMENT_DAMAGE) == 7
    books = _sound_books(world)
    association_id = books.association_id
    was_sound: list[bool] = []

    def sound() -> None:
        # Straight before the damage, with everything the damage will be
        # done to already in place, the books tie on every date.
        check_constraints_now()
        assert_ties(association_id)
        assert problems(association_id, YEAR_END) == no_problems()
        was_sound.append(True)

    damage = PAYMENT_DAMAGE[kind](world, books, sound)

    assert was_sound == [True]
    # The rows are ones the database accepts: every entry balances and has
    # the lines it declares.
    check_constraints_now()
    assert set(fund_totals(association_id, day(YEAR_END)).values()) == {0}
    # The check that guards against this damage reports it, from the date
    # the damage is dated and not before.
    assert problems(association_id, _day_before(damage.dated)) == no_problems()
    for as_of in (damage.dated, YEAR_END):
        found = problems(association_id, as_of)
        assert found[damage.check], (kind, as_of)
        if damage.totals_agree:
            # Every total still agrees: no other check can see it.
            assert {
                name: reported
                for name, reported in found.items()
                if name != damage.check
            } == {name: [] for name in CHECKS if name != damage.check}, kind
    assert damage.reported in problems(association_id, damage.dated)[damage.check]


def test_the_seven_kinds_of_payment_damage_cover_both_checks() -> None:
    """The second damage table names seven kinds, its builders are
    documented with the words of L6-11, and it shares no name with the
    first."""
    assert len(PAYMENT_DAMAGE) == 7
    assert all(builder.__doc__ for builder in PAYMENT_DAMAGE.values())
    assert not set(PAYMENT_DAMAGE) & set(DAMAGE)
    assert len(set(PAYMENT_DAMAGE.values())) == 7


@pytest.mark.django_db
def test_each_rule_about_payments_reports_on_its_own(world: World) -> None:
    """Each rule about a bill's payment that the seven kinds of damage do
    not single out reports its own problem: a `vendor_payment` entry with no
    payment, one with two, a payment that points at an entry of another
    date, in scope and out of it, at a `general` entry, one that names
    another vendor than its bill's, and one of another amount than its
    bill's. A payable account's lines are compared with the payments from
    that fund's cash, so a payment the journal does not hold is reported."""
    books = _sound_books(world)
    association_id = books.association_id
    as_of = day("2025-03-31")
    seen: list[str] = []

    def new_problems() -> list[str]:
        check_constraints_now()
        found = [
            problem
            for problem in document_link_problems(association_id, as_of)
            if problem not in seen
        ]
        seen.extend(found)
        return found

    def a_vendor_and_a_bill(amount_cents: int = 100) -> tuple[UUID, UUID]:
        vendor_id = new_vendor(world.admin)
        return vendor_id, _approved_bill(world, books, vendor_id, amount_cents)

    assert new_problems() == []

    # A vendor_payment entry no payment points at.
    vendor_id, _ = a_vendor_and_a_bill()
    alone = raw_payment_entry(books, vendor_id, "2025-03-12", 100)
    assert new_problems() == [
        (
            f"vendor_payment entry {alone} dated 2025-03-12: 0 vendor payments point "
            "at it, not 1"
        )
    ]

    # One that two payments point at. Each payment is right in itself.
    vendor_id, first_bill = a_vendor_and_a_bill()
    second_bill = _approved_bill(world, books, vendor_id, 100)
    shared = raw_payment_entry(books, vendor_id, "2025-03-12", 100)
    for bill_id in (first_bill, second_bill):
        insert_vendor_payment(books, bill_id, vendor_id, shared, "2025-03-12", 100)
    assert new_problems() == [
        (
            f"vendor_payment entry {shared} dated 2025-03-12: 2 vendor payments point "
            "at it, not 1"
        )
    ]

    # A payment that points at an entry of a later date, which is out of
    # scope; the link is followed to it all the same.
    vendor_id, bill_id = a_vendor_and_a_bill()
    later = raw_payment_entry(books, vendor_id, "2025-04-05", 100)
    early = insert_vendor_payment(books, bill_id, vendor_id, later, "2025-03-20", 100)
    assert new_problems() == [
        (
            f"vendor payment {early} dated 2025-03-20 points at the vendor_payment "
            f"entry {later} dated 2025-04-05"
        )
    ]

    # The same with both in scope: the entry says so as well.
    vendor_id, bill_id = a_vendor_and_a_bill()
    misdated = raw_payment_entry(books, vendor_id, "2025-03-18", 100)
    payment_id = insert_vendor_payment(
        books, bill_id, vendor_id, misdated, "2025-03-20", 100
    )
    assert new_problems() == [
        (
            f"vendor_payment entry {misdated} dated 2025-03-18: its payment was made "
            "2025-03-20"
        ),
        (
            f"vendor payment {payment_id} dated 2025-03-20 points at the "
            f"vendor_payment entry {misdated} dated 2025-03-18"
        ),
    ]

    # A payment that points at a general entry of its own date.
    vendor_id, bill_id = a_vendor_and_a_bill()
    general = UUID(
        executed(
            "post_journal_entry",
            books.entry(*OPERATING_PAIR, entry_date="2025-03-20"),
            world.admin,
        )["entry_id"]
    )
    payment_id = insert_vendor_payment(
        books, bill_id, vendor_id, general, "2025-03-20", 100
    )
    assert new_problems() == [
        (
            f"vendor payment {payment_id} dated 2025-03-20 points at the general "
            f"entry {general} dated 2025-03-20"
        )
    ]
    # The vendor's payable has no line for it, which is the vendor check's
    # to say, with the payment named among what it compared.
    assert (
        f"vendor {vendor_id}: operating_payable lines sum to -100 cents as of "
        "2025-03-31, its bills and payments give 0"
    ) in vendor_ledger_problems(association_id, as_of)

    # A payment that names another vendor than its bill's. Its entry is the
    # one the bill gives.
    vendor_id, bill_id = a_vendor_and_a_bill()
    other_vendor = new_vendor(world.admin)
    entry_id = raw_payment_entry(books, vendor_id, "2025-03-20", 100)
    payment_id = insert_vendor_payment(
        books, bill_id, other_vendor, entry_id, "2025-03-20", 100
    )
    assert new_problems() == [
        (
            f"vendor payment {payment_id} dated 2025-03-20 names the vendor "
            f"{other_vendor}; its bill is from the vendor {vendor_id}"
        )
    ]

    # A payment of another amount than its bill's, behind an entry of the
    # payment's own amount.
    vendor_id, bill_id = a_vendor_and_a_bill(100)
    payment_id, _ = raw_vendor_payment(books, bill_id, vendor_id, "2025-03-20", 90)
    assert new_problems() == [
        (
            f"vendor payment {payment_id} dated 2025-03-20 is of 90 cents; its bill "
            "is of 100"
        )
    ]

    # A bill of the operating fund paid from reserve cash, by an entry that
    # stays inside the reserve fund. The entry is not the one the bill
    # gives, and the payment names the wrong account: each rule says so.
    vendor_id, bill_id = a_vendor_and_a_bill()
    payment_id, entry_id = raw_vendor_payment(
        books, bill_id, vendor_id, "2025-03-20", 100, "reserve"
    )
    assert new_problems() == [
        (
            f"vendor_payment entry {entry_id} dated 2025-03-20: its lines are "
            "not the lines its documents give"
        ),
        (
            f"vendor payment {payment_id} dated 2025-03-20: its cash account is "
            "not the cash account of the fund of its bill's expense account"
        ),
    ]

    # A sound payment adds no problem to any check: one made by an agent,
    # on the very day the bill was invoiced and approved.
    before = problems(association_id, as_of)
    vendor_id, bill_id = a_vendor_and_a_bill()
    raw_vendor_payment(
        books,
        bill_id,
        vendor_id,
        "2025-03-10",
        100,
        paid_by_type="agent",
        paid_by_id=world.company.agent_id,
    )
    check_constraints_now()
    assert problems(association_id, as_of) == before


# --- L7-13: the bank check can fail -------------------------------------------


@dataclass(frozen=True)
class BankDamage:
    """One kind of damage to the bank's side, done: the association it was
    done to, the check that guards against it, the date from which it is
    reported, and the one problem that check must report from then on.
    `always` is a problem it reports as well, whatever the date, and
    before the other."""

    association_id: UUID
    check: str
    dated: str
    reported: str
    always: str | None = None


# A builder is handed the books of L7-9 with January reconciled. It adds
# what the damage needs through commands, calls `sound()` to prove the books
# are sound, then does the damage by raw SQL.
BankBuilder = Callable[[World, TwoMonths, Callable[[], None]], BankDamage]

# The name of the bank account of the books of L7-9, as a problem names it.
_OPERATING = "bank account Bank account behind operating_cash"


def _statement_that_does_not_add_up(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """A statement inserted with a closing balance that its lines do not
    give: February continues from January's 116,000, has no line, and
    closes with 116,001."""
    sound()
    insert_statement(months.books, months.bank_account_id, "2025-02", 116_000, 116_001)
    return BankDamage(
        months.books.association_id,
        "bank_problems",
        "2025-02-28",
        f"{_OPERATING}, 2025-02: the statement closes with 116001 cents and its "
        "lines give 116000",
    )


def _february_statement(world: World, months: TwoMonths) -> UUID:
    """February's statement of the books of L7-9, taken in through the
    command, with nothing matched: a deposit of 20,000 on the 2nd and a
    check of 7,000 on the 5th."""
    return import_statement(
        world.admin, months.bank_account_id, "2025-02", 116_000, FEBRUARY_LINES
    )


def _match_to_another_cash_account(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """A `bank_match` to a journal line of another cash account: the
    deposit of the operating account joined to a debit of the same amount
    on reserve cash."""
    entry_id = executed(
        "post_journal_entry",
        months.books.entry(
            ("reserve_cash", "debit", 20_000),
            ("reserve_fund_balance", "credit", 20_000),
            entry_date="2025-02-01",
        ),
        world.admin,
    )["entry_id"]
    statement = _february_statement(world, months)
    sound()
    insert_match(
        months.books, line_ids(statement)[0], cash_line(entry_id, "reserve_cash")
    )
    return BankDamage(
        months.books.association_id,
        "bank_problems",
        "2025-02-28",
        f"{_OPERATING}, 2025-02: line 1 is matched to a journal line that is not "
        "on its cash account",
    )


def _match_dated_after_the_bank_line(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """A `bank_match` to a journal line dated after the bank line: the
    deposit posted February 2 joined to a payment received February 3."""
    late = pay(world.admin, months.unit_id, "2025-02-03", 20_000)
    statement = _february_statement(world, months)
    sound()
    insert_match(months.books, line_ids(statement)[0], cash_line(late["entry_id"]))
    return BankDamage(
        months.books.association_id,
        "bank_problems",
        "2025-02-28",
        f"{_OPERATING}, 2025-02: line 1 is matched to a journal line dated after it",
    )


def _deposit_joined_to_both_sides(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """Two `bank_match` rows that join a deposit of 100 to a debit of 150
    and a credit of 50: the two net to the deposit, and a credit does not
    account for money that came in."""
    books = months.books
    debit = pay(world.admin, months.unit_id, "2025-02-01", 150)
    bill_id = new_bill(world.admin, books, world.company.vendor_id, 50, "2025-02-01")
    approve(world.actors["manager"], bill_id, "2025-02-01")
    credit = executed(
        "pay_vendor_bill",
        {
            "bill_id": str(bill_id),
            "paid_date": "2025-02-01",
            "amount_cents": 50,
            "method": "check",
            "check_number": 2001,
        },
        world.admin,
    )
    statement = import_statement(
        world.admin,
        months.bank_account_id,
        "2025-02",
        116_000,
        [("2025-02-02", "deposit", 100, "Counter deposit")],
    )
    sound()
    (line_id,) = line_ids(statement)
    insert_match(books, line_id, cash_line(debit["entry_id"]))
    insert_match(books, line_id, cash_line(credit["entry_id"]))
    return BankDamage(
        books.association_id,
        "bank_problems",
        "2025-02-28",
        f"{_OPERATING}, 2025-02: line 1 is matched to a journal line of the other side",
    )


def _reconciliation_a_cent_off(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """A reconciliation inserted with a ledger balance one cent off. It is
    the latest of January's statement, so it is the one that counts."""
    sound()
    insert_reconciliation(
        months.books, months.january, (116_000, 129_001, 20_000, 7_000)
    )
    return BankDamage(
        months.books.association_id,
        "bank_problems",
        "2025-01-31",
        f"{_OPERATING}, 2025-01: its reconciliation no longer agrees with the "
        "books: it holds (116000, 129001, 20000, 7000) and the books now give "
        "(116000, 129000, 20000, 7000)",
    )


def _true_figures_that_do_not_agree(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """A bank account inserted with an opening balance of 90 against 100 in
    the opening entry, with an empty statement closing at 90 and a
    reconciliation whose four figures, 90, 100, 0 and 0, are the true ones
    and do not satisfy rule 9."""
    sound()
    books = new_books(world.admin, operating=100)
    assert problems(books.association_id, YEAR_END) == no_problems()
    account = insert_bank_account(books, "operating_cash", 90)
    statement = insert_statement(books, account, "2025-01", 90, 90)
    insert_reconciliation(books, statement, (90, 100, 0, 0))
    name = "bank account Raw account behind operating_cash"
    return BankDamage(
        books.association_id,
        "bank_problems",
        "2025-01-31",
        f"{name}, 2025-01: the statement closes with 90 cents and the books give "
        "100 after deposits in transit and outstanding payments",
        always=f"{name}: it opened with 90 cents and the opening entry gives its "
        "cash account 100",
    )


def _transfer_with_three_lines(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """An `interfund_transfer` entry with three lines. It balances inside
    the operating fund and moves neither interfund account, so no total
    shows it."""
    sound()
    books = months.books
    entry_id = insert_entry(books, "2025-03-10", 3, kind="interfund_transfer")
    insert_line(books, entry_id, 1, "expense_bank_fees", 100)
    insert_line(books, entry_id, 2, "operating_cash", -60)
    insert_line(books, entry_id, 3, "operating_cash", -40)
    return BankDamage(
        books.association_id,
        "document_link_problems",
        "2025-03-10",
        f"interfund_transfer entry {entry_id} dated 2025-03-10: its lines are not "
        "the four lines of a transfer between the funds",
    )


def _bank_item_with_no_bank_line(
    world: World, months: TwoMonths, sound: Callable[[], None]
) -> BankDamage:
    """A `bank_item` entry with no bank line matched to it: the two lines
    of a fee, and no statement that shows the fee."""
    sound()
    books = months.books
    entry_id = insert_entry(books, "2025-03-10", 2, kind="bank_item")
    insert_line(books, entry_id, 1, "expense_bank_fees", 25)
    insert_line(books, entry_id, 2, "operating_cash", -25)
    return BankDamage(
        books.association_id,
        "document_link_problems",
        "2025-03-10",
        f"bank_item entry {entry_id} dated 2025-03-10: it is not matched to "
        "exactly one fee line of the bank posted that day for 25 cents",
    )


# The eight kinds of damage of L7-13, by the check that guards against each.
# They are kept apart from the nine and the seven above, whose tests say
# nine and seven.
BANK_DAMAGE: dict[str, BankBuilder] = {
    "a statement that does not add up": _statement_that_does_not_add_up,
    "a match to another cash account": _match_to_another_cash_account,
    "a match dated after the bank line": _match_dated_after_the_bank_line,
    "a deposit joined to a debit and a credit": _deposit_joined_to_both_sides,
    "a reconciliation a cent off": _reconciliation_a_cent_off,
    "true figures that do not agree": _true_figures_that_do_not_agree,
    "a transfer with three lines": _transfer_with_three_lines,
    "a bank item with no bank line": _bank_item_with_no_bank_line,
}


@pytest.mark.django_db
@pytest.mark.parametrize("kind", BANK_DAMAGE)
def test_bank_checks_catch_a_broken_reconciliation(world: World, kind: str) -> None:
    """protects=the bank check is able to fail, including when the stored
    figures are true and still do not agree;
    fails_when=a deliberately broken statement, match, opening balance or
    reconciliation passes;
    no_claim=eight kinds of damage only.
    """
    assert len(BANK_DAMAGE) == 8
    months = two_months(world)
    assert reconcile_january(world.admin, months)["ledger_balance_cents"] == 129_000
    was_sound: list[bool] = []

    def sound() -> None:
        # Straight before the damage, with everything the damage will be
        # done to already in place, the books are sound on every date.
        check_constraints_now()
        assert_ties(months.books.association_id)
        assert problems(months.books.association_id, YEAR_END) == no_problems()
        was_sound.append(True)

    damage = BANK_DAMAGE[kind](world, months, sound)

    assert was_sound == [True]
    # The rows are ones the database accepts: every entry balances and has
    # the lines it declares.
    check_constraints_now()
    association_id = damage.association_id
    assert set(fund_totals(association_id, day(YEAR_END)).values()) == {0}
    # The check that guards against this damage reports it, from the date
    # the damage is dated and not before, and no other check sees anything.
    always = [] if damage.always is None else [damage.always]
    assert problems(association_id, _day_before(damage.dated)) == {
        **no_problems(),
        damage.check: always,
    }, kind
    for as_of in (damage.dated, YEAR_END):
        assert problems(association_id, as_of) == {
            **no_problems(),
            damage.check: [*always, damage.reported],
        }, (kind, as_of)

    if kind == "true figures that do not agree":
        # With that last one in place the month does not close: the detail
        # is the first problem of the bank check.
        counts = table_counts()
        outcome = run_command(
            "close_period",
            {"association_id": str(association_id), "period": "2025-01"},
            world.admin,
        )
        assert damage.always is not None
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            "not_tied",
            damage.always,
        )
        assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 1}


def test_the_eight_kinds_of_bank_damage_cover_both_checks() -> None:
    """The third damage table names eight kinds, its builders are documented
    with the words of L7-13, it shares no name with the first two, and its
    kinds are the bank check's and the link check's."""
    assert len(BANK_DAMAGE) == 8
    assert all(builder.__doc__ for builder in BANK_DAMAGE.values())
    assert not set(BANK_DAMAGE) & (set(DAMAGE) | set(PAYMENT_DAMAGE))
    assert len(set(BANK_DAMAGE.values())) == 8
