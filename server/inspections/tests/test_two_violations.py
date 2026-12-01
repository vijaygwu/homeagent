"""Two transactions that each open a home's first violation of one kind at
the same moment (the last sentence of criterion 4 of
docs/specs/m4-7-1-inspections.md), in two real connections.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, named "Two Violations Management" and eight characters
of its id, and leaves its rows behind, as the tests in
ledger/tests/test_real_commit.py do: the company, its one association, its
one home and the one violation the first transaction commits. A violation
could not be removed anyway: the ten tables refuse `DELETE` and `TRUNCATE`
for every role. The rows are written by raw SQL, so no command runs and no
audit entry is written. The test holds a thread still blocked after a
second, and so it is marked `serial`: the gate runs it after the
side-by-side tests, alone. This file holds no test that is rolled back.
"""

import threading
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, connection, transaction

from inspections.tests.raw_rows import insert, insert_unit, insert_violation
from inspections.tests.support import INSPECTION_TABLES, run_sql
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER, thread_for
from tenancy.context import set_company

# The key that gives a home one violation of a kind that names no closing.
ONE_FOR_A_CLOSING = "violation_unit_kind_previous_closing_uniq"
# The three tables the committed home stands in.
STANDS_IN = ("unit", "association", "company")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _commit_a_home() -> tuple[UUID, UUID, UUID]:
    """Commit a company of the test's own with one association and one
    home, by raw SQL: the three ids. No command runs, so no audit entry and
    no stored result is written. The rows are left behind."""
    company_id = uuid4()
    with transaction.atomic():
        set_company(company_id)
        run_sql(
            "INSERT INTO company (id, name) VALUES (%s, %s)",
            [company_id, f"Two Violations Management {company_id.hex[:8]}"],
        )
        association_id = insert(
            "association",
            {
                "company_id": company_id,
                "name": "Two Violations Association",
                "kind": "hoa",
                "state": "TX",
            },
        )
        unit_id = insert_unit(company_id, association_id, "1")
    return company_id, association_id, unit_id


def _rows_of(company_id: UUID) -> dict[str, int]:
    """How many rows the company holds in the three tables its home stands
    in and in each of the ten, as a new transaction sees them."""
    with transaction.atomic():
        set_company(company_id)
        return {
            table: int(run_sql(f"SELECT count(*) FROM {table}")[0][0])
            for table in (*STANDS_IN, *INSPECTION_TABLES)
        }


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_two_first_violations_at_once_do_not_both_stand(django_db_blocker: Any) -> None:
    """protects=criterion 4, its last sentence, and inspection rule 7: two
    people who each record a home's first finding of one kind at the same
    moment do not leave the home with two open violations;
    fails_when=the second transaction's violation of the same home and
    kind, which names no closing either, is written while the first one's
    is not yet committed; what the second waits for is anything but the
    first one's transaction; once the first has committed, the second is
    accepted, or is refused by anything but the key on a home, a kind and
    the closing before; a second such row in the first one's own
    transaction is accepted; or anything of the second is stored;
    no_claim=two threads of one process, each with a connection of its
    own, and rows by raw SQL, with no command: the command's own lock on
    the home is not what is shown. The first is held after it wrote its
    row and before it commits. The company, its association, its home and
    the first one's violation stay in the database.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        company_id, association_id, unit_id = _commit_a_home()
        home = (company_id, association_id, unit_id)
        assert _rows_of(company_id) == {
            **dict.fromkeys(STANDS_IN, 1),
            **dict.fromkeys(INSPECTION_TABLES, 0),
        }
        reached, release = threading.Event(), threading.Event()
        about_to_write = threading.Event()
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}

        def first() -> dict[str, Any]:
            set_company(company_id)
            violation_id = insert_violation(*home)
            # Where it stands, a second one of this same transaction is
            # refused by the key.
            with pytest.raises(IntegrityError) as error, transaction.atomic():
                insert_violation(*home)
            ((outs["a"]["transaction"],),) = run_sql(
                "SELECT pg_current_xact_id()::xid::text"
            )
            reached.set()
            assert release.wait(GIVE_UP_AFTER), "the first was never released"
            holds = run_sql("SELECT id FROM violation")
            # The thread's transaction ends here, and commits.
            return {
                "violation_id": violation_id,
                "refused_by": _constraint(error.value),
                "holds": holds,
            }

        def second() -> dict[str, Any]:
            set_company(company_id)
            ((outs["b"]["backend"],),) = run_sql("SELECT pg_backend_pid()")
            about_to_write.set()
            refused_by = None
            try:
                with transaction.atomic():
                    # Waits here for as long as the first one's row is
                    # neither committed nor rolled back.
                    insert_violation(*home)
            except IntegrityError as error:
                refused_by = _constraint(error)
            holds = run_sql("SELECT id FROM violation")
            if refused_by is None:
                # Not refused: the row must not stay, whatever the test
                # then says.
                transaction.set_rollback(True)
            return {"refused_by": refused_by, "holds": holds}

        threads = {
            "a": thread_for("a", first, outs["a"]),
            "b": thread_for("b", second, outs["b"]),
        }
        try:
            threads["a"].start()
            assert reached.wait(GIVE_UP_AFTER), "the first never wrote its row"
            threads["b"].start()
            assert about_to_write.wait(GIVE_UP_AFTER), "the second never began"
            threads["b"].join(STILL_BLOCKED_AFTER)
            assert threads["b"].is_alive(), f"the second finished: {outs['b']}"
            assert "result" not in outs["b"]
            assert "error" not in outs["b"]
            # What the second waits for is the first one's transaction,
            # and nothing else.
            assert run_sql(
                "SELECT locktype, mode, transactionid::text FROM pg_locks "
                "WHERE pid = %s AND NOT granted",
                [outs["b"]["backend"]],
            ) == [("transactionid", "ShareLock", outs["a"]["transaction"])]
            # Nothing of either is committed yet.
            assert _rows_of(company_id)["violation"] == 0
        finally:
            release.set()
            for thread in threads.values():
                if thread.ident is not None:
                    thread.join(GIVE_UP_AFTER)
        assert not any(thread.is_alive() for thread in threads.values())
        for name in ("a", "b"):
            assert "error" not in outs[name], (name, outs[name])
        first_one, second_one = outs["a"]["result"], outs["b"]["result"]

        # The first held its one row, and its own second was refused by
        # the key.
        assert first_one["refused_by"] == ONE_FOR_A_CLOSING
        assert first_one["holds"] == [(first_one["violation_id"],)]
        # The first committed, and the second, which had waited for it,
        # was refused by the same key: it reads the first one's row and
        # holds none of its own.
        assert second_one["refused_by"] == ONE_FOR_A_CLOSING
        assert second_one["holds"] == [(first_one["violation_id"],)]
        # What is stored is the first one's violation and nothing of the
        # second.
        assert _rows_of(company_id) == {
            **dict.fromkeys(STANDS_IN, 1),
            **dict.fromkeys(INSPECTION_TABLES, 0),
            "violation": 1,
        }
        with transaction.atomic():
            set_company(company_id)
            assert run_sql(
                "SELECT id, unit_id, kind, previous_closing_id FROM violation"
            ) == [(first_one["violation_id"], unit_id, "lawn", None)]
        assert not connection.in_atomic_block
        connection.close()
