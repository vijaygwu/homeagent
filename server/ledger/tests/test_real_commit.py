"""The ledger with real commits: what the database refuses at COMMIT, what a
failed command leaves behind, and calls that really overlap.

Each test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own with a `commit-<random hex>@example.com` admin, and leaves
its rows behind, as the other committing tests do. Journal rows could not be
removed anyway.
"""

import secrets
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from types import ModuleType
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import ProgrammingError, connection, transaction

from actions.execute import CommandOutcome, execute
from actions.models import CommandResult
from audit.models import AuditEntry
from ledger import posting
from ledger.commands import reverse_journal_entry, set_up_ledger
from ledger.models import Account, Fund, JournalEntry, JournalLine, Period
from ledger.tests.books import (
    OPERATING_PAIR,
    Books,
    CommittedBooks,
    close_period,
    commit_books,
    committed_journal_counts,
    insert_balanced_pair,
    insert_entry,
    insert_line,
    new_association,
    set_up_payload,
)
from tenancy.context import set_company

# Long enough for a thread that is not blocked to have finished many times
# over: a command takes a few milliseconds.
STILL_BLOCKED_AFTER = 1.0
GIVE_UP_AFTER = 30.0
# A call that must not be blocked is given this long to finish.
DONE_WITHIN = 10.0


@contextmanager
def refused_at_commit(company_id: UUID, match: str) -> Iterator[None]:
    """The statements inside run in a transaction of their own, with the
    company set, and are all accepted; the COMMIT is refused with a message
    matching `match`."""
    assert not connection.in_atomic_block
    every_statement_accepted = False
    with pytest.raises(ProgrammingError, match=match), transaction.atomic():
        set_company(company_id)
        yield
        every_statement_accepted = True
    assert every_statement_accepted, "refused before COMMIT"
    assert not connection.in_atomic_block


def test_unbalanced_entry_cannot_commit(django_db_blocker: Any) -> None:
    """protects=an entry that does not balance inside every fund never
    reaches the database;
    fails_when=a one-cent difference, or a cross-fund imbalance, commits;
    no_claim=one association; raw SQL, not a command.
    """
    with django_db_blocker.unblock():
        # No wrapping test transaction: every block below really commits,
        # or is really refused at COMMIT.
        assert not connection.in_atomic_block
        committed = commit_books("Unbalanced Commit", operating=10_000)
        books = committed.books
        scope = (committed.company_id, books.association_id)
        before = committed_journal_counts(*scope)
        assert before == (1, 2)

        cases: dict[str, list[tuple[str, int]]] = {
            "one cent over": [("expense_plumbing", 1_000), ("operating_cash", -999)],
            "one cent under": [("expense_plumbing", 1_000), ("operating_cash", -1_001)],
            "balanced only across the two funds": [
                ("operating_cash", 500),
                ("reserve_fund_balance", -500),
            ],
            "each fund off by a cent, zero in total": [
                ("operating_cash", 500),
                ("operating_fund_balance", -499),
                ("reserve_cash", 300),
                ("reserve_fund_balance", -301),
            ],
        }
        for case, rows in cases.items():
            with refused_at_commit(committed.company_id, "does not balance in fund"):
                entry_id = insert_entry(books, "2025-03-10", len(rows))
                for number, (role, cents) in enumerate(rows, start=1):
                    insert_line(books, entry_id, number, role, cents)
            assert committed_journal_counts(*scope) == before, case

        # The same rows to the cent commit, so each refusal above was the
        # imbalance and nothing else.
        with transaction.atomic():
            set_company(committed.company_id)
            entry_id = insert_entry(books, "2025-03-10", 4)
            insert_line(books, entry_id, 1, "operating_cash", 500)
            insert_line(books, entry_id, 2, "operating_fund_balance", -500)
            insert_line(books, entry_id, 3, "reserve_cash", 300)
            insert_line(books, entry_id, 4, "reserve_fund_balance", -300)
        assert committed_journal_counts(*scope) == (before[0] + 1, before[1] + 4)
        assert not connection.in_atomic_block
        connection.close()


def test_lines_cannot_be_added_to_a_posted_entry(django_db_blocker: Any) -> None:
    """protects=a posted entry keeps exactly the lines it was posted with;
    fails_when=a balanced pair added to a committed entry commits, in an
    open or a closed month, with or without the company setting being
    switched before the commit;
    no_claim=really commits; one entry.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Posted Lines")
        other = commit_books("Posted Lines Other")
        books = committed.books
        company_id = committed.company_id
        scope = (company_id, books.association_id)
        with transaction.atomic():
            outcome = execute(
                "post_journal_entry",
                books.entry(*OPERATING_PAIR, entry_date="2025-03-10"),
                uuid4().hex,
                committed.admin,
            )
        assert outcome.outcome == "executed" and outcome.result is not None
        entry_id = UUID(outcome.result["entry_id"])
        posted = committed_journal_counts(*scope)
        assert posted == (1, 2)

        # What the company setting is switched to between the insert and the
        # COMMIT: left alone, another company, and nothing.
        switches: dict[str, Callable[[], None]] = {
            "not switched": lambda: None,
            "switched to another company": lambda: set_company(other.company_id),
            "cleared": lambda: set_company(None),
        }

        def refuse_added_lines(month: str) -> None:
            for name, switch in switches.items():
                with refused_at_commit(company_id, "not the number it was posted with"):
                    insert_balanced_pair(books, entry_id, first_line_number=3)
                    switch()
                assert committed_journal_counts(*scope) == posted, (month, name)

        refuse_added_lines("while its month is open")
        with transaction.atomic():
            set_company(company_id)
            close_period(books.periods["2025-03"].id)
        refuse_added_lines("after its month is closed")

        # A new entry that is off by one cent, under the same switches. With
        # the company switched the triggers see no line at all, and must
        # still refuse.
        for name, switch in switches.items():
            match = (
                "does not balance in fund"
                if name == "not switched"
                else "lines, not the"
            )
            with refused_at_commit(company_id, match):
                off_by_one = insert_entry(books, "2025-04-10", 2)
                insert_line(books, off_by_one, 1, "expense_plumbing", 1_000)
                insert_line(books, off_by_one, 2, "operating_cash", -999)
                switch()
            assert committed_journal_counts(*scope) == posted, name
        # A balanced entry is refused under a switch as well: the database
        # will not commit an entry it cannot check.
        for name in ("switched to another company", "cleared"):
            with refused_at_commit(company_id, "lines, not the"):
                unseen = insert_entry(books, "2025-04-10", 2)
                insert_balanced_pair(books, unseen)
                switches[name]()
            assert committed_journal_counts(*scope) == posted, name

        with transaction.atomic():
            set_company(company_id)
            assert JournalLine.objects.filter(entry_id=entry_id).count() == 2
            assert Period.objects.get(pk=books.periods["2025-03"].id).status == "closed"
        # The other company gained nothing either.
        assert committed_journal_counts(
            other.company_id, other.books.association_id
        ) == (0, 0)
        assert not connection.in_atomic_block
        connection.close()


def test_database_refusal_inside_a_command_keeps_the_audit_entry(
    django_db_blocker: Any,
) -> None:
    """protects=a posting bug the database catches ends the call as `failed`
    and leaves its audit entry;
    fails_when=the audit entry is missing after the commit, the outcome is
    not `failed`, or journal rows remain;
    no_claim=the bug is simulated by replacing `check_lines`; one command.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Kept Audit")
        books = committed.books
        scope = (committed.company_id, books.association_id)
        before = committed_journal_counts(*scope)
        key = f"off-by-one-{secrets.token_hex(8)}"
        off_by_one = books.entry(
            ("expense_plumbing", "debit", 1_000), ("operating_cash", "credit", 999)
        )

        accepted: list[int] = []
        with pytest.MonkeyPatch.context() as patch:
            # The bug: the check in Python lets everything through, so the
            # database is the only thing left to refuse the entry.
            patch.setattr(posting, "check_lines", lambda lines: accepted.append(1))
            with transaction.atomic():
                outcome = execute(
                    "post_journal_entry", off_by_one, key, committed.admin
                )
        assert accepted == [1]
        assert not connection.in_atomic_block
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "failed",
            "internal_error",
            "internal error",
        )

        # The call's transaction committed. Its audit entry is there, and
        # nothing of the entry is.
        with transaction.atomic():
            set_company(committed.company_id)
            (entry,) = AuditEntry.objects.filter(idempotency_key=key)
            assert entry.id == outcome.audit_id
            assert (entry.command_name, entry.outcome, entry.error_code) == (
                "post_journal_entry",
                "failed",
                "internal_error",
            )
            assert entry.error_detail == "ProgrammingError"
            assert entry.association_id == books.association_id
            # A failed call frees its key.
            assert not CommandResult.objects.filter(idempotency_key=key).exists()
        assert committed_journal_counts(*scope) == before

        # With the real check back, the same call is refused before the
        # database is asked, and the same key then posts a corrected entry.
        with transaction.atomic():
            refused = execute("post_journal_entry", off_by_one, key, committed.admin)
        assert (refused.outcome, refused.error_code) == (
            "rejected_invalid",
            "unbalanced",
        )
        with transaction.atomic():
            fixed = execute(
                "post_journal_entry",
                books.entry(*OPERATING_PAIR),
                key,
                committed.admin,
            )
        assert fixed.outcome == "executed"
        assert committed_journal_counts(*scope) == (before[0] + 1, before[1] + 2)
        assert not connection.in_atomic_block
        connection.close()


# --- Calls that overlap -------------------------------------------------------


def _in_own_transaction(call: Callable[[], Any], out: dict[str, Any]) -> None:
    """Thread body: run one call in its own transaction, on the thread's own
    connection, and keep what it returned or raised."""
    try:
        with transaction.atomic():
            out["result"] = call()
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


def _race_for_the_association(
    module: ModuleType,
    first: Callable[[], CommandOutcome],
    second: Callable[[], CommandOutcome],
    bystander: Callable[[], CommandOutcome],
) -> tuple[CommandOutcome, CommandOutcome, CommandOutcome]:
    """Run `first` and `second` so that they overlap, and `bystander` while
    `first` is still open.

    `first` runs in thread A and is held inside `module.post_entry`, that is
    after its handler has locked the association row and before it commits.
    `bystander` is another command that writes rows referencing the same
    association: it must finish while A is held, which a plain FOR UPDATE on
    the association would prevent. `second` must still be waiting after a
    second; it finishes once A is released and has committed.
    """
    a_holds_the_lock = threading.Event()
    release_a = threading.Event()
    real_post_entry = module.post_entry

    def held_post_entry(*args: Any, **kwargs: Any) -> Any:
        if threading.current_thread().name == "thread-a":
            a_holds_the_lock.set()
            assert release_a.wait(GIVE_UP_AFTER), "thread A was never released"
        return real_post_entry(*args, **kwargs)

    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}, "c": {}}
    threads = {
        name: threading.Thread(
            target=_in_own_transaction, args=(call, outs[name]), name=f"thread-{name}"
        )
        for name, call in (("a", first), ("b", second), ("c", bystander))
    }
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(module, "post_entry", held_post_entry)
        try:
            threads["a"].start()
            assert a_holds_the_lock.wait(GIVE_UP_AFTER), "A never reached post_entry"
            # The no-key lock lets inserts that reference the association
            # through.
            threads["c"].start()
            threads["c"].join(DONE_WITHIN)
            assert not threads["c"].is_alive(), "blocked by A's lock on the association"
            # The second call of the same command waits for A.
            threads["b"].start()
            threads["b"].join(STILL_BLOCKED_AFTER)
            assert threads["b"].is_alive(), (
                f"B finished before A committed: {outs['b']}"
            )
            assert "result" not in outs["b"]
        finally:
            # Always let A go, or a failed assertion would leave it waiting.
            release_a.set()
            for thread in threads.values():
                if thread.ident is not None:
                    thread.join(GIVE_UP_AFTER)
    assert not any(thread.is_alive() for thread in threads.values())
    for name in ("a", "b", "c"):
        assert "error" not in outs[name], (name, outs[name])
    return outs["a"]["result"], outs["b"]["result"], outs["c"]["result"]


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_set_up_ledger_calls(django_db_blocker: Any) -> None:
    """Two set_up_ledger calls for one association with different keys, in
    two real connections at the same time: one ends `executed`, the other
    `rejected_invalid / already_set_up`, and the association has 2 funds and
    26 accounts. A create_unit for that association is not held up."""
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Set Up")
        admin, company_id = committed.admin, committed.company_id
        with transaction.atomic():
            set_company(company_id)
            association_id = new_association(admin)

        def set_up(operating: int) -> Callable[[], CommandOutcome]:
            payload = set_up_payload(association_id, "2025-01", operating, 500)
            return lambda: execute("set_up_ledger", payload, uuid4().hex, admin)

        unit = {
            "association_id": str(association_id),
            "label": "101",
            "street": "101 Concurrent Way",
            "city": "Springfield",
            "postal_code": "00000",
        }
        first, second, bystander = _race_for_the_association(
            set_up_ledger,
            set_up(1_000),
            set_up(2_000),
            lambda: execute("create_unit", unit, uuid4().hex, admin),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_set_up",
        )
        assert bystander.outcome == "executed"
        with transaction.atomic():
            set_company(company_id)
            scope = {"association_id": association_id}
            assert Fund.objects.filter(**scope).count() == 2
            assert Account.objects.filter(**scope).count() == 26
            assert Period.objects.filter(**scope).count() == 12
            # The opening entry is the first call's.
            entry = JournalEntry.objects.get(**scope)
            assert first.result is not None
            assert str(entry.id) == first.result["opening_entry_id"]
            assert sorted(
                JournalLine.objects.filter(entry=entry).values_list(
                    "amount_cents", flat=True
                )
            ) == [-1_000, -500, 500, 1_000]
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_reversals_of_one_entry(django_db_blocker: Any) -> None:
    """Two reverse_journal_entry calls for one entry with different keys, in
    two real connections at the same time: one ends `executed`, the other
    `rejected_invalid / already_reversed`, and one reversal exists. A post
    to the same association is not held up."""
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Reversal")
        admin, company_id, books = (
            committed.admin,
            committed.company_id,
            committed.books,
        )
        with transaction.atomic():
            posted = execute(
                "post_journal_entry", books.entry(*OPERATING_PAIR), uuid4().hex, admin
            )
        assert posted.outcome == "executed" and posted.result is not None
        entry_id = posted.result["entry_id"]

        def reverse(entry_date: str) -> Callable[[], CommandOutcome]:
            payload = {"entry_id": entry_id, "entry_date": entry_date, "memo": "Undo"}
            return lambda: execute("reverse_journal_entry", payload, uuid4().hex, admin)

        first, second, bystander = _race_for_the_association(
            reverse_journal_entry,
            reverse("2025-03-11"),
            reverse("2025-03-12"),
            lambda: execute(
                "post_journal_entry",
                books.entry(*OPERATING_PAIR, entry_date="2025-05-05"),
                uuid4().hex,
                admin,
            ),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_reversed",
        )
        assert bystander.outcome == "executed"
        with transaction.atomic():
            set_company(company_id)
            reversal = JournalEntry.objects.get(reverses_entry_id=entry_id)
            assert first.result is not None
            assert str(reversal.id) == first.result["entry_id"]
            assert reversal.entry_date.isoformat() == "2025-03-11"
            assert JournalEntry.objects.filter(kind="reversal").count() == 1
        # The original, the bystander's entry and one reversal.
        assert committed_journal_counts(company_id, books.association_id) == (3, 6)
        assert not connection.in_atomic_block
        connection.close()


def _post_by_command(committed: CommittedBooks, entry_date: str) -> Callable[[], Any]:
    payload = committed.books.entry(*OPERATING_PAIR, entry_date=entry_date)
    return lambda: execute("post_journal_entry", payload, uuid4().hex, committed.admin)


def _post_by_raw_sql(committed: CommittedBooks, entry_date: str) -> Callable[[], Any]:
    def post() -> UUID:
        set_company(committed.company_id)
        entry_id = insert_entry(committed.books, entry_date, 2)
        insert_balanced_pair(committed.books, entry_id)
        return entry_id

    return post


def _race_post_and_close(
    committed: CommittedBooks, month: str, post: Callable[[], Any], post_first: bool
) -> tuple[dict[str, Any], int, int]:
    """Run a post into `month` and a close of it so that they overlap, in the
    order asked for. Returns what the posting thread kept, the number of
    entries of that month the closing transaction counted straight after its
    UPDATE, and the number there once both are done."""
    books: Books = committed.books
    period_id = books.periods[month].id
    posted, closed = threading.Event(), threading.Event()
    release_post, release_close = threading.Event(), threading.Event()
    post_out: dict[str, Any] = {}
    close_out: dict[str, Any] = {}

    def entries_in_month() -> int:
        return JournalEntry.objects.filter(period_id=period_id).count()

    def post_then_wait() -> Any:
        result = post()
        # The post is done and not committed: it holds the period FOR SHARE.
        posted.set()
        assert release_post.wait(GIVE_UP_AFTER), "the post was never released"
        return result

    def close_then_wait() -> int:
        set_company(committed.company_id)
        close_period(period_id)
        # Straight after the UPDATE, in the same transaction.
        seen = entries_in_month()
        closed.set()
        assert release_close.wait(GIVE_UP_AFTER), "the close was never released"
        return seen

    def quietly(call: Callable[[], Any], out: dict[str, Any]) -> None:
        # A post that loses the race by raw SQL ends in an error the test
        # expects; the thread keeps it instead of printing a traceback.
        try:
            _in_own_transaction(call, out)
        except ProgrammingError:
            pass

    poster = threading.Thread(
        target=quietly, args=(post_then_wait, post_out), name="thread-post"
    )
    closer = threading.Thread(
        target=quietly, args=(close_then_wait, close_out), name="thread-close"
    )
    leader, leader_ready, follower, follower_out = (
        (poster, posted, closer, close_out)
        if post_first
        else (closer, closed, poster, post_out)
    )
    try:
        leader.start()
        assert leader_ready.wait(GIVE_UP_AFTER), "the first of the two never got there"
        follower.start()
        follower.join(STILL_BLOCKED_AFTER)
        # The second is waiting on the first one's lock on the period row.
        assert follower.is_alive(), f"did not wait for the other: {follower_out}"
        assert not follower_out
    finally:
        # Always let both go, or a failed assertion would leave one waiting.
        release_post.set()
        release_close.set()
        for thread in (leader, follower):
            if thread.ident is not None:
                thread.join(GIVE_UP_AFTER)
    assert not poster.is_alive() and not closer.is_alive()
    assert "error" not in close_out, close_out

    with transaction.atomic():
        set_company(committed.company_id)
        assert Period.objects.get(pk=period_id).status == "closed"
        return post_out, close_out["result"], entries_in_month()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize("post_through", ["the command", "raw SQL"])
def test_post_and_close_race(django_db_blocker: Any, post_through: str) -> None:
    """protects=closing a month and posting into it cannot both win;
    fails_when=the entry is in a closed period that did not see it, or both
    fail;
    no_claim=two connections on one machine; timing is forced with a lock,
    not random.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Post And Close")
        make_post = (
            _post_by_command if post_through == "the command" else _post_by_raw_sql
        )

        # The post gets there first: the close waits, and then sees the entry.
        post_out, seen_by_close, in_month = _race_post_and_close(
            committed, "2025-03", make_post(committed, "2025-03-15"), post_first=True
        )
        assert "error" not in post_out, post_out
        if post_through == "the command":
            assert post_out["result"].outcome == "executed"
        assert (seen_by_close, in_month) == (1, 1)

        # The close gets there first: the post waits, and then fails with the
        # period closed. The close saw no entry and there is none.
        post_out, seen_by_close, in_month = _race_post_and_close(
            committed, "2025-04", make_post(committed, "2025-04-15"), post_first=False
        )
        if post_through == "the command":
            refused: CommandOutcome = post_out["result"]
            assert (refused.outcome, refused.error_code) == (
                "rejected_invalid",
                "period_closed",
            )
        else:
            assert isinstance(post_out["error"], ProgrammingError)
            assert "period is closed" in str(post_out["error"])
        assert (seen_by_close, in_month) == (0, 0)

        # Nothing else is in the journal: one entry, in March.
        assert committed_journal_counts(
            committed.company_id, committed.books.association_id
        ) == (1, 2)
        assert not connection.in_atomic_block
        connection.close()
