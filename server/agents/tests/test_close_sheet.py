"""The month's sheet of the close desk (CD-2, CD-3): the place of each
line of a statement, the figures after the steps, the readiness, the steps
and the hash, on books built by commands in the test."""

import datetime
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World
from agents.close_sheet import (
    BY_RULE,
    MATCHED,
    NO_OPEN_MONTH,
    NO_STATEMENT,
    NOT_ENDED,
    NOT_TIED,
    OUT_OF_BALANCE,
    PRIOR_YEAR_OPEN,
    READY,
    TO_RECORD,
    UNPLACED,
    UNPLACED_LINE,
    After,
    SheetAccount,
    SheetLine,
    Step,
    close_sheet,
    close_steps,
    readiness_of,
    sha256_of,
)
from agents.tests.close_support import (
    AFTER_JANUARY,
    JANUARY,
    LAST_OF_JANUARY,
    OPERATING_CLOSING,
    OPERATING_FIGURES,
    RESERVE_CLOSING,
    RESERVE_FIGURES,
    SEVEN,
    Desk,
    build_desk,
)
from conftest import executed
from ledger.commands.close_period import CloseCondition
from ledger.models import JournalLine, VendorPayment
from ledger.tests.banking import (
    import_statement,
    match_line,
    match_statement,
    open_account,
    reconcile,
    reconciliations_of,
    record_item,
)
from ledger.tests.books import new_books, set_up_payload
from ledger.tests.closing import close
from ledger.tests.documents import pay
from ledger.tests.payments import approve, new_bill, pay_bill

HOLDS = (
    CloseCondition("earlier_period_open", True),
    CloseCondition("prior_year_open", True),
    CloseCondition("not_tied", True),
)


def _places(desk: Desk, statement_id: UUID) -> dict[int, str]:
    """The place of each line of one statement, by line number."""
    (account,) = (
        account
        for account in desk.sheet().accounts
        if account.statement_id == statement_id
    )
    return {line.line_no: line.place for line in account.lines}


# --- CD-2: the places and the figures -------------------------------------------


@pytest.mark.django_db
def test_each_line_has_the_place_the_table_gives_it(world: World) -> None:
    """protects=the desk and the runner read a statement's lines as
    `match_bank_statement` will: a line a rule places is `by_rule` only
    while no earlier line of the reading takes its journal lines;
    fails_when=a matched line, a fee or interest line on its own account,
    a fee on the reserve account, a check whose number no payment has, or
    the second of two deposits of one reference is given another place
    than the table's, or `match_bank_statement` matches another number of
    lines than were `by_rule`;
    no_claim=one statement of each account, written by hand.
    """
    desk = build_desk(
        world,
        operating_extra=[
            # 5: a check whose number no payment has.
            ("2025-01-28", "check", 900, "9999"),
            # 6: a second deposit under the reference of the first line.
            ("2025-01-29", "deposit", 30_000, "DEP-check-2025-01-10"),
        ],
        # 3: a fee on the reserve account, which the chart has no account for.
        reserve_extra=[("2025-01-31", "fee", 200, "FEE-R-2025-01")],
    )
    admin = world.admin
    # The first check is matched by hand before the sheet is read.
    check_entry = VendorPayment.objects.values_list("entry_id", flat=True).get(
        association_id=desk.association_id, check_number=1001
    )
    check_line = JournalLine.objects.values_list("id", flat=True).get(
        entry_id=check_entry, account__role="operating_cash"
    )
    match_line(admin, desk.line(desk.operating_statement, 3), [check_line])

    assert _places(desk, desk.operating_statement) == {
        1: BY_RULE,
        2: BY_RULE,
        3: MATCHED,
        4: TO_RECORD,
        5: UNPLACED,
        6: UNPLACED,
    }
    assert _places(desk, desk.reserve_statement) == {
        1: BY_RULE,
        2: TO_RECORD,
        3: UNPLACED,
    }
    sheet = desk.sheet()
    assert sheet.readiness == UNPLACED_LINE
    assert close_steps(sheet) == ()

    # The matching itself matches the lines that were `by_rule`, and no
    # other: the second deposit finds its journal lines taken.
    for statement_id, by_rule in (
        (desk.operating_statement, 2),
        (desk.reserve_statement, 1),
    ):
        assert match_statement(admin, statement_id)["matched"] == by_rule
    assert _places(desk, desk.operating_statement) == {
        1: MATCHED,
        2: MATCHED,
        3: MATCHED,
        4: TO_RECORD,
        5: UNPLACED,
        6: UNPLACED,
    }
    assert _places(desk, desk.reserve_statement) == {
        1: MATCHED,
        2: TO_RECORD,
        3: UNPLACED,
    }


@pytest.mark.django_db
def test_interest_on_the_operating_account_matches_no_rule(world: World) -> None:
    """protects=the sheet promises to record only what `record_bank_item`
    will record: a fee on the operating account and interest on the
    reserve account, and neither the other way round;
    fails_when=interest on the operating account is `to_record`, or a fee
    there is not;
    no_claim=one statement of two lines, written by hand; the fee on the
    reserve account is in the test of the places.
    """
    books = new_books(world.admin, operating=10_000)
    account = open_account(world.admin, books, "operating_cash", 10_000)
    import_statement(
        world.admin,
        account,
        JANUARY,
        10_000,
        [("2025-01-31", "interest", 5, "INT"), ("2025-01-31", "fee", 5, "FEE")],
    )
    (found,) = close_sheet(books.association_id, AFTER_JANUARY).accounts
    assert [line.place for line in found.lines] == [UNPLACED, TO_RECORD]


@pytest.mark.django_db
def test_the_figures_after_the_steps_are_what_a_reconciliation_stores(
    world: World,
) -> None:
    """protects=what the desk shows under "After the prepared steps" is what
    the books hold once the steps are carried out;
    fails_when=the four figures `reconcile_bank_account` stores for an
    account differ from the sheet's, read before any step was carried out
    or after any of them;
    no_claim=the desk's books, written by hand; the commands run as the
    accountant, with no proposal.
    """
    desk = build_desk(world)
    accountant = desk.accountant

    def figures() -> list[tuple[int, int, int, int, int]]:
        found = []
        for account in desk.sheet().accounts:
            assert account.after is not None
            found.append(
                (
                    account.after.statement_closing_cents,
                    account.after.ledger_balance_cents,
                    account.after.deposits_in_transit_cents,
                    account.after.outstanding_payments_cents,
                    account.after.difference_cents,
                )
            )
        return found

    expected = [(*OPERATING_FIGURES, 0), (*RESERVE_FIGURES, 0)]
    assert figures() == expected
    # The books have not moved: nothing is recorded or matched yet.
    lines = [
        {place: len(account.placed(place)) for place in (MATCHED, BY_RULE, TO_RECORD)}
        for account in desk.sheet().accounts
    ]
    assert lines == [
        {MATCHED: 0, BY_RULE: 3, TO_RECORD: 1},
        {MATCHED: 0, BY_RULE: 1, TO_RECORD: 1},
    ]

    for statement_id, item_line, stored in (
        (desk.operating_statement, 4, OPERATING_FIGURES),
        (desk.reserve_statement, 2, RESERVE_FIGURES),
    ):
        match_statement(accountant, statement_id)
        assert figures() == expected
        record_item(accountant, desk.line(statement_id, item_line))
        assert figures() == expected
        result = reconcile(accountant, statement_id)
        assert (
            result["statement_closing_cents"],
            result["ledger_balance_cents"],
            result["deposits_in_transit_cents"],
            result["outstanding_payments_cents"],
        ) == stored
        assert reconciliations_of(statement_id) == [stored]
        assert figures() == expected


# --- CD-3: the readiness ---------------------------------------------------------


@pytest.mark.django_db
def test_the_readiness_of_a_month(world: World) -> None:
    """protects=a month is prepared only when it has ended, its statements
    are in, the year before is closed, the books tie and every line has a
    place; and a month with two reasons is given the first;
    fails_when=a row of the readiness table gives another answer, a month
    whose last day is the day handed over counts as ended, or a statement
    whose reconciliation went stale is not `not_tied`;
    no_claim=`out_of_balance` is held by the next test, with figures handed
    over: clean books cannot be brought to it by commands.
    """
    admin = world.admin
    desk = build_desk(world)
    # A month has ended once its last day is before the day handed over.
    assert desk.sheet(LAST_OF_JANUARY).readiness == NOT_ENDED
    assert desk.sheet(LAST_OF_JANUARY + datetime.timedelta(days=1)).readiness == READY
    assert desk.sheet().readiness == READY

    # No statement of the month: the month waits. With the month not ended
    # as well, it has not ended.
    waiting = build_desk(world, statements=False)
    assert waiting.sheet().readiness == NO_STATEMENT
    assert waiting.sheet(LAST_OF_JANUARY).readiness == NOT_ENDED
    assert close_steps(waiting.sheet()) == ()

    # The fixture's second association: its January is closed, and its bank
    # account has no statement of February.
    second = close_sheet(world.company.association_ids[1], datetime.date(2025, 3, 1))
    assert (second.month, second.readiness) == ("2025-02", NO_STATEMENT)

    # The first month of a fiscal year whose year before is open.
    sheet = close_sheet(
        _books_with_a_year_from_february(world), datetime.date(2025, 3, 1)
    )
    assert (sheet.month, sheet.readiness) == ("2025-02", PRIOR_YEAR_OPEN)
    assert [c.code for c in sheet.conditions if not c.holds] == [PRIOR_YEAR_OPEN]
    assert close_steps(sheet) == ()

    # A statement whose reconciliation went stale: the operating account is
    # reconciled, and then an owner's payment is posted into the month.
    stale = build_desk(world)
    match_statement(admin, stale.operating_statement)
    record_item(admin, stale.line(stale.operating_statement, 4))
    reconcile(admin, stale.operating_statement)
    assert stale.sheet().readiness == READY
    pay(admin, stale.unit_id, "2025-01-25", 1_000)
    sheet = stale.sheet()
    assert sheet.readiness == NOT_TIED
    (not_tied,) = (c for c in sheet.conditions if c.code == NOT_TIED)
    assert not_tied.holds is False
    assert not_tied.detail is not None
    assert "its reconciliation no longer agrees with the books" in not_tied.detail
    assert close_steps(sheet) == ()

    # A line no rule places, in books that also do not tie: `not_tied` is
    # the earlier of the two.
    both = build_desk(world, operating_extra=[("2025-01-28", "check", 900, "9999")])
    assert both.sheet().readiness == UNPLACED_LINE
    match_statement(admin, both.reserve_statement)
    record_item(admin, both.line(both.reserve_statement, 2))
    reconcile(admin, both.reserve_statement)
    executed(
        "post_journal_entry",
        both.books.entry(
            ("reserve_cash", "debit", 100),
            ("reserve_fund_balance", "credit", 100),
            entry_date="2025-01-20",
        ),
        admin,
    )
    assert both.sheet().readiness == NOT_TIED


def _books_with_a_year_from_february(world: World) -> UUID:
    """An association whose fiscal year starts in February, with a ledger
    from January 2025 and no bank account, whose January is closed and
    whose fiscal year 2024-02 is not."""
    admin = world.admin
    association_id = UUID(
        executed(
            "create_association",
            {
                "name": f"Year From February {world.number()}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 2,
            },
            admin,
        )["association_id"]
    )
    executed("set_up_ledger", set_up_payload(association_id), admin)
    close(admin, association_id, JANUARY)
    return association_id


def _line(line_no: int, place: str) -> SheetLine:
    return SheetLine(
        id=UUID(int=line_no),
        line_no=line_no,
        posted_date=datetime.date(2025, 1, 10),
        kind="deposit",
        direction="in",
        amount_cents=100,
        reference="R",
        description="D",
        place=place,
    )


def _account(
    *,
    statement: bool = True,
    difference: int = 0,
    lines: tuple[SheetLine, ...] = (),
) -> SheetAccount:
    """A sheet's account written out by hand, whose figures after the
    steps differ by `difference`."""
    if not statement:
        return SheetAccount(UUID(int=1), "An account")
    return SheetAccount(
        bank_account_id=UUID(int=1),
        name="An account",
        statement_id=UUID(int=2),
        opening_balance_cents=0,
        closing_balance_cents=1_000 + difference,
        line_count=len(lines),
        lines=lines,
        after=After(1_000 + difference, 1_000, 0, 0),
    )


def test_the_readiness_in_its_order_for_figures_handed_over() -> None:
    """protects=a month whose bank and books would not agree after the steps
    is not prepared, and each reason gives way to the ones before it;
    fails_when=an account whose figures after the steps differ is `ready`,
    or two reasons are given in another order than the table's;
    no_claim=accounts and conditions written out in the test, with no
    database.
    """
    end, after = LAST_OF_JANUARY, AFTER_JANUARY
    prior = (HOLDS[0], CloseCondition("prior_year_open", False), HOLDS[2])
    untied = (HOLDS[0], HOLDS[1], CloseCondition("not_tied", False, "a problem"))
    neither = (HOLDS[0], prior[1], untied[2])
    unplaced = _account(lines=(_line(1, BY_RULE), _line(2, UNPLACED)))
    off = _account(difference=-3)

    assert readiness_of(end, after, HOLDS, [_account()]) == READY
    assert readiness_of(end, after, HOLDS, []) == READY
    assert readiness_of(end, after, HOLDS, [_account(), off]) == OUT_OF_BALANCE
    assert readiness_of(end, after, HOLDS, [_account(difference=1)]) == OUT_OF_BALANCE
    # Each reason gives way to the one before it.
    assert readiness_of(end, after, HOLDS, [unplaced, off]) == UNPLACED_LINE
    assert readiness_of(end, after, untied, [unplaced, off]) == NOT_TIED
    assert readiness_of(end, after, neither, [unplaced, off]) == PRIOR_YEAR_OPEN
    assert readiness_of(end, after, prior, [_account()]) == PRIOR_YEAR_OPEN
    missing = [_account(statement=False), off]
    assert readiness_of(end, after, neither, missing) == NO_STATEMENT
    assert readiness_of(end, end, neither, missing) == NOT_ENDED
    assert readiness_of(end, end - datetime.timedelta(days=1), HOLDS, []) == NOT_ENDED
    # A condition of the close that is no reason of the sheet's does not
    # stand in the way: the earliest open month has no earlier month open.
    reconciled = (*HOLDS, CloseCondition("not_reconciled", False, "An account"))
    assert readiness_of(end, after, reconciled, [_account()]) == READY


@pytest.mark.django_db
def test_an_association_with_no_open_month(world: World) -> None:
    """protects=an association whose every month is closed waits, and
    nothing is worked out or prepared for it;
    fails_when=the sheet of such an association names a month, has a
    condition, an account, a hash or a step, or is anything but
    `no_open_month`;
    no_claim=a ledger of twelve months with no entry but its opening, each
    closed here in turn.
    """
    books = new_books(world.admin)
    for month in range(1, 13):
        close(world.admin, books.association_id, f"2025-{month:02d}")
    sheet = close_sheet(books.association_id, datetime.date(2026, 6, 1))
    assert (sheet.period, sheet.month, sheet.readiness) == (None, None, NO_OPEN_MONTH)
    assert (sheet.conditions, sheet.accounts, sheet.entries) == ((), (), 0)
    assert sheet.hashed is None and sheet.figures_sha256 is None
    assert close_steps(sheet) == ()


# --- CD-3: the steps -------------------------------------------------------------


@pytest.mark.django_db
def test_the_steps_in_their_order_with_none_that_is_not_needed(world: World) -> None:
    """protects=a prepared close is the commands that close the month, in
    the order they can be carried out, and no command that has nothing to
    do;
    fails_when=a step is missing, out of order, names another statement,
    line or month, or is there although its work is done;
    no_claim=the desk's books; an association with no bank account.
    """
    desk = build_desk(world)
    accountant = desk.accountant
    operating = {"statement_id": str(desk.operating_statement)}
    reserve = {"statement_id": str(desk.reserve_statement)}
    fee = {"bank_line_id": str(desk.line(desk.operating_statement, 4))}
    interest = {"bank_line_id": str(desk.line(desk.reserve_statement, 2))}
    the_close = {"association_id": str(desk.association_id), "period": JANUARY}
    seven = (
        Step("match_bank_statement", operating),
        Step("record_bank_item", fee),
        Step("reconcile_bank_account", operating),
        Step("match_bank_statement", reserve),
        Step("record_bank_item", interest),
        Step("reconcile_bank_account", reserve),
        Step("close_period", the_close),
    )
    assert close_steps(desk.sheet()) == seven
    assert [step.command for step in seven] == SEVEN

    # Each step that is carried out is no longer among them.
    match_statement(accountant, desk.operating_statement)
    assert close_steps(desk.sheet()) == seven[1:]
    record_item(accountant, desk.line(desk.operating_statement, 4))
    assert close_steps(desk.sheet()) == seven[2:]
    reconcile(accountant, desk.operating_statement)
    assert close_steps(desk.sheet()) == seven[3:]
    # Out of the page's order: the interest before the reserve's matching.
    record_item(accountant, desk.line(desk.reserve_statement, 2))
    assert close_steps(desk.sheet()) == (seven[3], seven[5], seven[6])
    match_statement(accountant, desk.reserve_statement)
    reconcile(accountant, desk.reserve_statement)
    assert close_steps(desk.sheet()) == (seven[6],)
    # A month that is not ready has no step.
    assert close_steps(desk.sheet(LAST_OF_JANUARY)) == ()

    # An association with no bank account closes with the one command.
    plain = new_books(world.admin)
    sheet = close_sheet(plain.association_id, AFTER_JANUARY)
    assert (sheet.readiness, sheet.accounts) == (READY, ())
    assert close_steps(sheet) == (
        Step(
            "close_period",
            {"association_id": str(plain.association_id), "period": JANUARY},
        ),
    )


# --- CD-3: the hash --------------------------------------------------------------


@pytest.mark.django_db
def test_the_hash_changes_with_the_books_and_not_with_the_steps(world: World) -> None:
    """protects=a prepared close is out of date exactly when the books or
    the bank's side changed by something other than its own steps;
    fails_when=`figures_sha256` changes when a step is carried out or a
    person records a bank's item by hand, or stays as it was when a bill
    or a payment is recorded in the month, or changes for an entry dated
    after the month;
    no_claim=the desk's books; what is hashed is written out once, below.
    """
    desk = build_desk(world)
    admin, accountant = world.admin, desk.accountant
    sheet = desk.sheet()
    first = sheet.figures_sha256
    # What is hashed, in so many words: no count of places is in it.
    hashed: dict[str, Any] = {
        "month": JANUARY,
        "entries": sheet.entries,
        "accounts": [
            {
                "bank_account_id": str(desk.operating_account),
                "statement_id": str(desk.operating_statement),
                "closing_balance_cents": OPERATING_CLOSING,
                "line_count": 4,
                "items": [{"line_no": 4, "kind": "fee", "amount_cents": 1_500}],
                "ledger_balance_cents": 119_000,
                "deposits_in_transit_cents": 20_000,
                "outstanding_payments_cents": 7_000,
            },
            {
                "bank_account_id": str(desk.reserve_account),
                "statement_id": str(desk.reserve_statement),
                "closing_balance_cents": RESERVE_CLOSING,
                "line_count": 2,
                "items": [{"line_no": 2, "kind": "interest", "amount_cents": 300}],
                "ledger_balance_cents": 60_300,
                "deposits_in_transit_cents": 0,
                "outstanding_payments_cents": 0,
            },
        ],
    }
    assert sheet.hashed == hashed
    assert first == sha256_of(hashed)
    # The opening entry, the assessment, two owner payments, two bills, two
    # payments of them and the transfer.
    assert sheet.entries == 9

    def same() -> bool:
        now = desk.sheet()
        return now.figures_sha256 == first and now.hashed == hashed

    # Each step carried out leaves the hash as it was; the fee is recorded
    # by a person, by hand, before the matching.
    record_item(admin, desk.line(desk.operating_statement, 4))
    assert same()
    match_statement(accountant, desk.operating_statement)
    assert same()
    reconcile(accountant, desk.operating_statement)
    assert same()
    match_statement(accountant, desk.reserve_statement)
    assert same()
    record_item(accountant, desk.line(desk.reserve_statement, 2))
    assert same()
    reconcile(accountant, desk.reserve_statement)
    assert same()

    # An entry dated after the month changes nothing.
    later = new_bill(admin, desk.books, world.company.vendor_id, 2_000, "2025-02-03")
    assert same()
    # A bill recorded in the month changes the hash, through `entries`: it
    # moves no cash.
    bill_id = new_bill(admin, desk.books, world.company.vendor_id, 2_000, "2025-01-28")
    second = desk.sheet().figures_sha256
    assert second != first
    assert desk.sheet().entries == 10
    # And so does a payment in the month.
    approve(world.actors["manager"], bill_id, "2025-01-28")
    pay_bill(admin, bill_id, "2025-01-29", 2_000)
    third = desk.sheet().figures_sha256
    assert third not in (first, second)
    assert later != bill_id
