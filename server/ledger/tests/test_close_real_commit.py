"""The real `close_period` command against calls that really overlap, in two
connections (L4-5a, L4-5b), and a trial balance read while a close commits
(L4-7b).

Each test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the other committing
tests do.
"""

import datetime
import threading
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction

from accounts.models import StaffUser
from actions.execute import CommandOutcome, execute
from conftest import ApiClient
from ledger import api as ledger_api
from ledger.commands import close_period, reverse_journal_entry
from ledger.models import Period, PeriodBalance
from ledger.posting import post_entry
from ledger.tests.books import (
    OPERATING_PAIR,
    CommittedBooks,
    commit_books,
    committed_journal_counts,
    run_sql,
)
from ledger.tests.closing import (
    DONE_WITHIN,
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    ZEROS,
    Figures,
    close_payload,
    held_for,
    stored_balances,
    thread_for,
    with_zeros,
)
from tenancy.context import set_company

# The opening entry of the committed books below, dated 2025-01-01: 40,000
# cents of operating cash against the operating fund balance.
OPENING = 40_000


def _close(committed: CommittedBooks, month: str) -> Callable[[], CommandOutcome]:
    payload = close_payload(committed.books.association_id, month)
    return lambda: execute("close_period", payload, uuid4().hex, committed.admin)


def _period(committed: CommittedBooks, month: str) -> tuple[str, dict[str, Figures]]:
    """A period's status and its stored balances, as a new transaction sees
    them."""
    period_id = committed.books.periods[month].id
    with transaction.atomic():
        set_company(committed.company_id)
        return Period.objects.get(pk=period_id).status, stored_balances(period_id)


def _then_wait(
    call: Callable[[], CommandOutcome], done: threading.Event, release: threading.Event
) -> Callable[[], CommandOutcome]:
    """`call`, after which the thread says it is done and waits, with its
    transaction still open."""

    def held() -> CommandOutcome:
        outcome = call()
        done.set()
        assert release.wait(GIVE_UP_AFTER), "never released"
        return outcome

    return held


def _one_after_the_other(
    first: Callable[[], CommandOutcome], second: Callable[[], CommandOutcome]
) -> tuple[CommandOutcome, CommandOutcome]:
    """Run `first` to the end of its call and hold its transaction open;
    start `second`, which must still be waiting a second later; then let
    `first` commit. Returns how the two calls ended."""
    first_done, release_first = threading.Event(), threading.Event()
    outs: dict[str, dict[str, Any]] = {"first": {}, "second": {}}
    leader = thread_for(
        "first", _then_wait(first, first_done, release_first), outs["first"]
    )
    follower = thread_for("second", second, outs["second"])
    try:
        leader.start()
        assert first_done.wait(GIVE_UP_AFTER), "the first call never finished"
        follower.start()
        follower.join(STILL_BLOCKED_AFTER)
        # The second is waiting on the first one's lock on the period row.
        assert follower.is_alive(), f"did not wait for the other: {outs['second']}"
        assert not outs["second"]
    finally:
        # Always let the first go, or a failed assertion would leave it waiting.
        release_first.set()
        for thread in (leader, follower):
            if thread.ident is not None:
                thread.join(GIVE_UP_AFTER)
    assert not leader.is_alive() and not follower.is_alive()
    for name in ("first", "second"):
        assert "error" not in outs[name], (name, outs[name])
    return outs["first"]["result"], outs["second"]["result"]


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize("first", ["the post", "the close"])
def test_close_command_and_post_race(django_db_blocker: Any, first: str) -> None:
    """protects=the balances a close stores are the balances of everything
    that got into the month;
    fails_when=a post commits into the month and is missing from the stored
    balances, or a post lands after the close;
    no_claim=two connections on one machine; the order is forced with a
    lock, not random.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Close And Post", operating=OPENING)
        books = committed.books
        scope = (committed.company_id, books.association_id)
        assert committed_journal_counts(*scope) == (1, 2)
        payload = books.entry(*OPERATING_PAIR, entry_date="2025-01-15")

        def post() -> CommandOutcome:
            return execute("post_journal_entry", payload, uuid4().hex, committed.admin)

        opening: dict[str, Figures] = {
            "operating_cash": (0, OPENING, 0, OPENING),
            "operating_fund_balance": (0, 0, OPENING, -OPENING),
        }
        if first == "the post":
            # The post is done and not committed: the close waits for it,
            # then ends `executed`, and every stored balance includes it.
            posted, closed = _one_after_the_other(post, _close(committed, "2025-01"))
            assert (posted.outcome, closed.outcome) == ("executed", "executed")
            expected = {
                "operating_cash": (0, OPENING, 1_250, OPENING - 1_250),
                "operating_fund_balance": opening["operating_fund_balance"],
                "expense_plumbing": (0, 1_250, 0, 1_250),
            }
            assert closed.result is not None
            assert closed.result["closing_debit_cents"] == OPENING
            assert committed_journal_counts(*scope) == (2, 4)
        else:
            # The close is done and not committed: the post waits for it,
            # then ends `period_closed`, and the stored balances are those
            # of the month without it.
            closed, posted = _one_after_the_other(_close(committed, "2025-01"), post)
            assert closed.outcome == "executed"
            assert (posted.outcome, posted.error_code) == (
                "rejected_invalid",
                "period_closed",
            )
            expected = opening
            assert committed_journal_counts(*scope) == (1, 2)

        status, stored = _period(committed, "2025-01")
        assert status == "closed"
        assert stored == with_zeros(expected, books.accounts)
        assert sum(figures[3] for figures in stored.values()) == 0
        assert sum(1 for figures in stored.values() if figures != ZEROS) == len(
            expected
        )
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize("first", ["the reversal", "the close"])
def test_reversal_and_close_do_not_deadlock(django_db_blocker: Any, first: str) -> None:
    """protects=a reversal and a close of the same month always both finish;
    fails_when=either order ends in a deadlock error, or the reversal lands
    in a closed month;
    no_claim=two connections on one machine; each pause is forced by the
    test at the first lock.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Reversal And Close", operating=OPENING)
        books = committed.books
        scope = (committed.company_id, books.association_id)
        # A general entry in February, to be reversed with a date in January.
        with transaction.atomic():
            general = execute(
                "post_journal_entry",
                books.entry(*OPERATING_PAIR, entry_date="2025-02-10"),
                uuid4().hex,
                committed.admin,
            )
        assert general.outcome == "executed" and general.result is not None
        reversal_payload = {
            "entry_id": general.result["entry_id"],
            "entry_date": "2025-01-20",
            "memo": "Undo",
        }

        def reverse() -> CommandOutcome:
            return execute(
                "reverse_journal_entry", reversal_payload, uuid4().hex, committed.admin
            )

        def reference_the_period() -> list[tuple[Any, ...]]:
            # What the foreign-key check of an insert that references the
            # period does to its row.
            set_company(committed.company_id)
            return run_sql(
                "SELECT status FROM ledger_period WHERE id = %s FOR KEY SHARE",
                [books.periods["2025-01"].id],
            )

        reached, release = threading.Event(), threading.Event()
        outs: dict[str, dict[str, Any]] = {"reversal": {}, "close": {}, "bystander": {}}
        reversal = thread_for("reversal", reverse, outs["reversal"])
        closing = thread_for("close", _close(committed, "2025-01"), outs["close"])
        bystander = thread_for("bystander", reference_the_period, outs["bystander"])
        with pytest.MonkeyPatch.context() as patch:
            try:
                if first == "the reversal":
                    # The reversal stops straight after it has locked the
                    # association: the next thing it does is post, which
                    # asks for the period.
                    patch.setattr(
                        reverse_journal_entry,
                        "post_entry",
                        held_for(
                            "reversal",
                            post_entry,
                            reached,
                            release,
                        ),
                    )
                    reversal.start()
                    assert reached.wait(GIVE_UP_AFTER), "the reversal never got there"
                    # The close runs to its end without waiting for the
                    # association: its inserts only reference that row.
                    closing.start()
                    closing.join(DONE_WITHIN)
                    assert not closing.is_alive(), "blocked by the reversal's lock"
                    assert reversal.is_alive() and not outs["reversal"]
                else:
                    # The close stops straight after it has locked the
                    # period: the checks are the next thing it runs.
                    patch.setattr(
                        close_period,
                        "first_problem",
                        held_for("close", close_period.first_problem, reached, release),
                    )
                    closing.start()
                    assert reached.wait(GIVE_UP_AFTER), "the close never got there"
                    # The close's lock is the no-key kind: a row that
                    # references the period can still be inserted, which
                    # asks for the period FOR KEY SHARE. A plain FOR UPDATE
                    # would make this wait.
                    bystander.start()
                    bystander.join(DONE_WITHIN)
                    assert not bystander.is_alive(), "blocked by the close's lock"
                    assert outs["bystander"].get("result") == [("open",)]
                    # The reversal locks the association, then waits for the
                    # period.
                    reversal.start()
                    reversal.join(STILL_BLOCKED_AFTER)
                    assert reversal.is_alive(), (
                        f"the reversal did not wait for the close: {outs['reversal']}"
                    )
                    assert not outs["reversal"] and not outs["close"]
            finally:
                # Always let the held thread go.
                release.set()
                for thread in (reversal, closing, bystander):
                    if thread.ident is not None:
                        thread.join(GIVE_UP_AFTER)
        assert not reversal.is_alive() and not closing.is_alive()
        assert not bystander.is_alive()
        # Neither thread raised, and neither call ended `failed`, which is
        # how a deadlock error inside a handler would end it.
        for name in ("reversal", "close", "bystander"):
            assert "error" not in outs[name], (name, outs[name])
        closed: CommandOutcome = outs["close"]["result"]
        reversed_: CommandOutcome = outs["reversal"]["result"]
        assert (closed.outcome, closed.error_code) == ("executed", None)
        assert (reversed_.outcome, reversed_.error_code) == (
            "rejected_invalid",
            "period_closed",
        )

        status, stored = _period(committed, "2025-01")
        assert status == "closed"
        assert stored == with_zeros(
            {
                "operating_cash": (0, OPENING, 0, OPENING),
                "operating_fund_balance": (0, 0, OPENING, -OPENING),
            },
            books.accounts,
        )
        # The opening entry and the general entry, and no reversal.
        assert committed_journal_counts(*scope) == (2, 4)
        assert not connection.in_atomic_block
        connection.close()


def test_trial_balance_is_one_moment_of_the_database(django_db_blocker: Any) -> None:
    """A close that commits while the trial balance response is being built
    is wholly in the response: just before the statement of the trial
    balance runs, another connection posts into the month, closes it and
    commits; the response then says `closed`, carries that close's
    `closed_at`, and its figures equal the stored `period_balance` rows."""
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Trial Balance And Close", operating=OPENING)
        books = committed.books
        january = books.periods["2025-01"].id
        with transaction.atomic():
            set_company(committed.company_id)
            assert committed.admin.id is not None
            email = StaffUser.objects.get(pk=committed.admin.id).email
        client = ApiClient()
        assert client.login(email).status_code == 200

        def post_and_close() -> tuple[CommandOutcome, CommandOutcome]:
            posted = execute(
                "post_journal_entry",
                books.entry(*OPERATING_PAIR, entry_date="2025-01-15"),
                uuid4().hex,
                committed.admin,
            )
            return posted, _close(committed, "2025-01")()

        real_rows = ledger_api.trial_balance_rows
        others: list[dict[str, Any]] = []

        def close_first(association_id: UUID, first_day: datetime.date) -> Any:
            # The request has got as far as its one statement. Before it
            # runs, the other connection does its work and commits.
            out: dict[str, Any] = {}
            other = thread_for("close", post_and_close, out)
            other.start()
            other.join(GIVE_UP_AFTER)
            assert not other.is_alive()
            others.append(out)
            return real_rows(association_id, first_day)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(ledger_api, "trial_balance_rows", close_first)
            response = client.get(
                f"/api/associations/{books.association_id}/trial-balance",
                {"period": "2025-01"},
            )

        assert response.status_code == 200, response.content
        (other_out,) = others
        assert "error" not in other_out, other_out
        posted, closed = other_out["result"]
        assert (posted.outcome, closed.outcome) == ("executed", "executed")
        body = response.json()
        with transaction.atomic():
            set_company(committed.company_id)
            period = Period.objects.get(pk=january)
            stored = {
                code: (opening, debits, credits, closing)
                for code, opening, debits, credits, closing in (
                    PeriodBalance.objects.filter(period_id=january).values_list(
                        "account__code",
                        "opening_cents",
                        "debit_cents",
                        "credit_cents",
                        "closing_cents",
                    )
                )
            }
        assert period.status == "closed" and period.closed_at is not None
        assert body["period"]["status"] == "closed"
        assert body["period"]["closed_at"] == period.closed_at.astimezone(
            datetime.UTC
        ).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        figures = {
            account["code"]: (
                account["opening_debit_cents"] - account["opening_credit_cents"],
                account["debit_cents"],
                account["credit_cents"],
                account["closing_debit_cents"] - account["closing_credit_cents"],
            )
            for fund in body["funds"]
            for account in fund["accounts"]
        }
        assert len(stored) == 26
        assert figures == stored
        # The post that committed with the close is in both.
        assert figures["6200"] == (0, 1_250, 0, 1_250)
        assert figures["1000"] == (0, OPENING, 1_250, OPENING - 1_250)
        assert not connection.in_atomic_block
        connection.close()
