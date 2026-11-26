"""The bank's part of the replay at small scale: two months replayed,
reconciled, closed and checked against the oracle, `reconcile_month` and
its keys, and what it recovers from (L7-17 to L7-19c of
docs/specs/m1-7-bank-reconciliation.md)."""

import datetime
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import execute
from actions.models import CommandResult
from actions.tests.world import table_counts, table_rows
from conftest import executed
from ledger.balances import account_balances
from ledger.models import (
    Account,
    BankAccount,
    BankLine,
    BankMatch,
    BankReconciliation,
    BankStatement,
    JournalEntry,
    JournalLine,
    Period,
)
from tenancy.context import set_company
from world import oracle
from world import replay as replay_module
from world.loader import ID_MAP_FILE, write_json
from world.tests.conftest import Written
from world.tests.loading import Json, read_id_map
from world.tests.replaying import (
    BANK_ACCOUNTS,
    REPLAY_REPORT_FILE,
    SET_UP_COMMANDS,
    bank_lines,
    close_month,
    copy_dir,
    failed_checks,
    loaded_dir,
    money_events,
    read_events,
    reconcile_commands,
    reconcile_month,
    replay,
    verify_ledger,
    write_events,
)
from world.tests.test_replay import CHECKS_PRINTED, Crash, _crash_after

# The monthly association of seed 1 at small scale, and its neighbours.
MONTHLY, ANNUAL, QUARTERLY = "assoc-001", "assoc-002", "assoc-003"
ASSOCIATIONS = (MONTHLY, ANNUAL, QUARTERLY)
# The two months, each with the day a replay goes through.
MONTHS = (("2025-01", "2025-01-31"), ("2025-02", "2025-02-28"))
CASH_ROLES = {"operating": "operating_cash", "reserve": "reserve_cash"}
# The tables a pass that only replays may add a row to: a matching that
# runs again leaves a stored result and an audit entry.
RESULT_TABLES = ("command_result", "audit_entry")


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own."""
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    return loaded_dir(world_dir, small_world)


def _company(folder: Path) -> UUID:
    return UUID(read_id_map(folder)["company"])


def _association_id(folder: Path, key: str) -> UUID:
    return UUID(read_id_map(folder)["associations"][key])


def _ok(ran: Any) -> str:
    assert ran.exit_code == 0, ran.output
    output: str = ran.output
    return output


def _steps(output: str) -> list[str]:
    """The lines of a `reconcile_month` run that say how a command ended:
    every line but the last, which counts them."""
    return [
        line
        for line in output.splitlines()
        if " ended " in line and " commands ended executed" not in line
    ]


def _ledger_and_bank_rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every fenced table but the two a replayed command may
    add to."""
    rows = table_rows()
    return {table: found for table, found in rows.items() if table not in RESULT_TABLES}


# --- L7-17: two months, three associations -------------------------------------


@pytest.mark.django_db
def test_small_world_two_months_reconcile_and_agree(
    folder: Path, small_world: Written
) -> None:
    """protects=two months replayed, reconciled and closed agree with an
    independent calculation in every account and every reconciliation
    figure, for monthly, quarterly and annual billing;
    fails_when=any balance, transfer, statement figure or outstanding
    payment differs from the oracle, or a month fails to close;
    no_claim=seed 1, small scale, January and February 2025 only.
    """
    world, events = small_world.world, small_world.events
    ids = read_id_map(folder)
    in_transit = outstanding = 0

    # The first pass: each month replayed on top of the one before it,
    # reconciled, closed and verified.
    for key in ASSOCIATIONS:
        association_id = UUID(ids["associations"][key])
        for period, through in MONTHS:
            _ok(replay(folder, key, through=through))
            reconciled = _ok(reconcile_month(folder, key, period))
            steps = _steps(reconciled)
            assert len(steps) == reconcile_commands(events, key, period)
            assert all(" ended executed" in step for step in steps), reconciled
            assert "(replayed)" not in reconciled
            closed = _ok(close_month(folder, key, period))
            assert f"{key} {period}: closed" in closed and "26 balances" in closed
            checked = _ok(
                verify_ledger(folder, key, "--max-seconds", "30", period=period)
            )
            assert "FAILED" not in checked
            assert f"{key} {period}: all {CHECKS_PRINTED + 3} checks hold" in checked

            # The books and the bank, read here and held against the oracle
            # figure by figure.
            last_day = datetime.date.fromisoformat(through)
            want = oracle.expected(world, events, key, last_day)
            set_company(_company(folder))
            balances = account_balances(association_id, last_day)
            assert {
                account.role: balances[account.id]
                for account in Account.objects.filter(association_id=association_id)
            } == want.balances
            assert len(want.balances) == 26
            if key == MONTHLY:
                # Its transfer on the 25th clears all that is owed.
                assert want.balances["due_to_reserve"] == 0
            assert want.balances["expense_bank_fees"] > 0
            assert want.balances["reserve_interest_income"] < 0
            for account, role in CASH_ROLES.items():
                expected_bank = want.bank[account]
                statement = BankStatement.objects.get(
                    association_id=association_id,
                    bank_account__cash_account__role=role,
                    period__first_day=last_day.replace(day=1),
                )
                assert (
                    statement.opening_balance_cents,
                    statement.closing_balance_cents,
                    statement.line_count,
                    BankLine.objects.filter(statement_id=statement.id).count(),
                ) == (
                    expected_bank.opening_balance_cents,
                    expected_bank.closing_balance_cents,
                    expected_bank.line_count,
                    len(bank_lines(events, key, account, period)),
                )
                # Every line is matched, and the one reconciliation holds
                # the oracle's four figures, which satisfy rule 9.
                assert not BankLine.objects.filter(
                    statement_id=statement.id, bankmatch__isnull=True
                ).exists()
                owed = sum(cents for _, _, cents in expected_bank.outstanding_payments)
                figures = (
                    expected_bank.closing_balance_cents,
                    expected_bank.ledger_balance_cents,
                    expected_bank.deposits_in_transit_cents,
                    owed,
                )
                assert list(
                    BankReconciliation.objects.filter(
                        statement_id=statement.id
                    ).values_list(
                        "statement_closing_cents",
                        "ledger_balance_cents",
                        "deposits_in_transit_cents",
                        "outstanding_payments_cents",
                        "reconciled_by_type",
                        "reconciled_by_id",
                    )
                ) == [(*figures, "system", None)]
                assert figures[0] == figures[1] - figures[2] + figures[3]
                in_transit += figures[2] > 0
                outstanding += figures[3] > 0
            # The transfers, each by the staff member its event names.
            assert sorted(
                (entry.entry_date.isoformat(), str(entry.actor_id), entry.actor_type)
                for entry in JournalEntry.objects.filter(
                    association_id=association_id, kind="interfund_transfer"
                )
            ) == sorted(
                (dated, ids["staff"][made_by], "staff")
                for dated, _, made_by in want.transfers
            )
            assert len(want.transfers) >= 1
    # The two months left deposits in transit and payments outstanding.
    assert in_transit >= 3 and outstanding >= 3
    set_company(_company(folder))
    assert Period.objects.filter(status="closed").count() == 6
    assert BankAccount.objects.count() == 6
    assert BankStatement.objects.count() == 12
    assert BankReconciliation.objects.count() == 12

    # A second pass and a third change no row of the ledger's or the bank's
    # tables. In the second, every command is a replay except the two
    # matchings of each month, which run, match nothing, and add one stored
    # result and one audit entry each and nothing else. In the third, every
    # command is a replay and no table gains a row.
    rows, counts = _ledger_and_bank_rows(), table_counts()
    for matchings_that_run in (2, 0):
        for key in ASSOCIATIONS:
            for period, through in MONTHS:
                again = _ok(replay(folder, key, through=through))
                assert ", executed 0, replayed " in again
                steps = _steps(_ok(reconcile_month(folder, key, period)))
                # An import, a matching and a reconciliation for each of
                # the two accounts: a fee or interest that has its match is
                # passed over.
                assert [step.split(": ")[1].split(" ended ")[0] for step in steps] == [
                    "import_bank_statement",
                    "match_bank_statement",
                    "reconcile_bank_account",
                ] * 2
                ran = [step for step in steps if "(replayed)" not in step]
                assert len(ran) == matchings_that_run, steps
                assert all(
                    "match_bank_statement ended executed: matched 0 lines, 0 left "
                    "unmatched" in step
                    for step in ran
                )
                assert f"{key} {period}: replayed" in _ok(
                    close_month(folder, key, period)
                )
                replayed = _ok(
                    verify_ledger(folder, key, "--expect-replay", period=period)
                )
                assert f"all {CHECKS_PRINTED + 3} checks hold" in replayed
        set_company(_company(folder))
        assert _ledger_and_bank_rows() == rows
        added = matchings_that_run * len(MONTHS) * len(ASSOCIATIONS)
        after = table_counts()
        assert after == {
            **counts,
            "command_result": counts["command_result"] + added,
            "audit_entry": counts["audit_entry"] + added,
        }
        counts = after
    # In particular, January reconciled again after February was reconciled
    # inserted no reconciliation.
    assert BankReconciliation.objects.count() == 12
    assert BankMatch.objects.count() == len(rows["bank_match"])


@pytest.mark.django_db
def test_reconcile_month_keys_follow_the_state_of_the_books(
    folder: Path, small_world: Written
) -> None:
    """Every command of `reconcile_month` runs as the system actor under the
    key `world:<seed>:<scale>:<command>:<association key>:<account>:
    <period>`. A fee or an interest line adds its line number; a matching
    the number of the cash account's journal lines dated by the month's
    last day and the number of them that have a match; a reconciliation the
    number of unmatched lines and the four figures of rule 9."""
    events = small_world.events
    _ok(replay(folder, MONTHLY))
    set_company(_company(folder))
    association_id = _association_id(folder, MONTHLY)
    before = set(CommandResult.objects.values_list("idempotency_key", flat=True))
    cash_lines = {
        account: JournalLine.objects.filter(
            association_id=association_id, account__role=role
        ).count()
        for account, role in CASH_ROLES.items()
    }
    # Read before the month's fee and interest are in the books: the cash
    # lines of the opening entry, the receipts, the payments and the
    # transfer.
    assert cash_lines["operating"] > 100 and cash_lines["reserve"] >= 2

    _ok(reconcile_month(folder, MONTHLY))

    set_company(_company(folder))
    want = oracle.expected(
        small_world.world, events, MONTHLY, datetime.date(2025, 1, 31)
    )
    expected_keys = set()
    for account in BANK_ACCOUNTS:
        prefix = "world:1:small:{}:assoc-001:" + account + ":2025-01"
        bank = want.bank[account]
        item_lines = [
            line_no
            for line_no, line in enumerate(
                bank_lines(events, MONTHLY, account), start=1
            )
            if line["kind"] in ("fee", "interest")
        ]
        assert len(item_lines) == 1
        figures = (
            bank.closing_balance_cents,
            bank.ledger_balance_cents,
            bank.deposits_in_transit_cents,
            sum(cents for _, _, cents in bank.outstanding_payments),
        )
        expected_keys |= {
            prefix.format("import_bank_statement"),
            # Nothing was matched before the first matching.
            prefix.format("match_bank_statement") + f":{cash_lines[account]}:0",
            prefix.format("record_bank_item") + f":{item_lines[0]}",
            prefix.format("reconcile_bank_account")
            + ":0:"
            + ":".join(str(cents) for cents in figures),
        }
    made = CommandResult.objects.exclude(idempotency_key__in=before)
    assert set(made.values_list("idempotency_key", flat=True)) == expected_keys
    assert len(expected_keys) == 8
    assert set(made.values_list("actor_type", "actor_id")) == {("system", None)}

    # The run straight after: the fee and the interest are cash lines now,
    # and the lines the first run matched have a match, so each matching
    # has a new key; nothing else has.
    _ok(reconcile_month(folder, MONTHLY))
    set_company(_company(folder))
    second = set(
        CommandResult.objects.exclude(idempotency_key__in=before).values_list(
            "idempotency_key", flat=True
        )
    )
    new = second - expected_keys
    assert len(new) == 2
    for account in BANK_ACCOUNTS:
        matched = BankMatch.objects.filter(
            association_id=association_id,
            journal_line__account__role=CASH_ROLES[account],
        ).count()
        assert (
            f"world:1:small:match_bank_statement:assoc-001:{account}:2025-01:"
            f"{cash_lines[account] + 1}:{matched}"
        ) in new
        assert matched > 0


# --- L7-18 and L7-19: the checks can fail --------------------------------------


def _reconciled_and_closed(folder: Path, key: str = MONTHLY) -> None:
    _ok(replay(folder, key))
    _ok(reconcile_month(folder, key))
    _ok(close_month(folder, key))
    _ok(verify_ledger(folder, key))


def _a_bank_line_removed(folder: Path, tmp_path: Path) -> tuple[Path, set[str]]:
    """One `bank_transaction` is removed from a copy of events.jsonl after
    the replay, and the statement's closing balance is lowered to match."""
    _reconciled_and_closed(folder)
    changed = copy_dir(folder, tmp_path / "changed")
    events = read_events(changed)
    deposit = next(
        line
        for line in bank_lines(events, MONTHLY, "operating")
        if line["kind"] == "deposit"
    )
    events.remove(deposit)
    statement = next(
        event
        for event in events
        if event["type"] == "bank_statement"
        and event["association"] == MONTHLY
        and (event["account"], event["period"]) == ("operating", "2025-01")
    )
    statement["closing_balance_cents"] -= deposit["amount_cents"]
    statement["line_count"] -= 1
    write_events(changed, events)
    # The statement is not the file's, and the payments of that deposit
    # are ones the file no longer shows at the bank.
    return changed, {
        "operating statement of 2025-01",
        "operating reconciliation of 2025-01",
    }


def _a_transfer_changed(folder: Path, tmp_path: Path) -> tuple[Path, set[str]]:
    """A `reserve_transfer` amount is changed in a copy of events.jsonl
    after the replay."""
    _reconciled_and_closed(folder)
    changed = copy_dir(folder, tmp_path / "changed")
    events = read_events(changed)
    moved = next(
        event
        for event in money_events(events, MONTHLY)
        if event["type"] == "reserve_transfer"
    )
    moved["amount_cents"] -= 1
    write_events(changed, events)
    return changed, {
        "1000 operating_cash",
        "1500 reserve_cash",
        "1900 due_from_operating",
        "2900 due_to_reserve",
        "transfers",
        "operating reconciliation of 2025-01",
        "reserve reconciliation of 2025-01",
    }


@pytest.mark.django_db
@pytest.mark.parametrize("difference", [_a_bank_line_removed, _a_transfer_changed])
def test_verify_ledger_can_fail_on_the_bank(
    difference: Callable[[Path, Path], tuple[Path, set[str]]],
    folder: Path,
    tmp_path: Path,
) -> None:
    """`verify_ledger` exits 1 when one `bank_transaction` is removed from a
    copy of events.jsonl after the replay and the statement's closing
    balance is lowered to match, and when a `reserve_transfer` amount is
    changed in a copy. Exactly the checks the difference touches fail."""
    checked_dir, must_fail = difference(folder, tmp_path)

    checked = verify_ledger(checked_dir, MONTHLY)

    assert checked.exit_code == 1, checked.output
    assert set(failed_checks(checked.output)) == must_fail, checked.output
    assert f"{len(must_fail)} of {CHECKS_PRINTED} checks failed" in checked.output


@pytest.mark.django_db
def test_a_month_that_was_not_reconciled_does_not_close_or_verify(
    folder: Path,
) -> None:
    """`close_month` for January exits 1 with `not_reconciled`, naming the
    bank account, when `reconcile_month` has not been run, and
    `verify_ledger` exits 1: there is no statement and no reconciliation,
    and the month's fee and interest are not in the books."""
    _ok(replay(folder, MONTHLY))
    set_company(_company(folder))
    counts = table_counts()

    closed = close_month(folder, MONTHLY)

    assert closed.exit_code == 1
    assert closed.output == (
        "close_period: assoc-001 2025-01 ended rejected_invalid (not_reconciled): "
        "Operating account"
    )
    set_company(_company(folder))
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 1}
    assert not Period.objects.filter(status="closed").exists()

    checked = verify_ledger(folder, MONTHLY)
    assert checked.exit_code == 1
    failed = set(failed_checks(checked.output))
    assert failed >= {
        "period 2025-01",
        "1000 operating_cash",
        "1500 reserve_cash",
        "4600 reserve_interest_income",
        "6300 expense_bank_fees",
        "operating statement of 2025-01",
        "operating reconciliation of 2025-01",
        "operating outstanding payments",
        "reserve statement of 2025-01",
        "reserve reconciliation of 2025-01",
    }, checked.output
    assert "expected (" in checked.output and "found no statement" in checked.output
    assert "found no reconciliation" in checked.output

    # Reconciled, the month closes and verifies.
    _ok(reconcile_month(folder, MONTHLY))
    _ok(close_month(folder, MONTHLY))
    _ok(verify_ledger(folder, MONTHLY))


@pytest.mark.django_db
def test_expect_replay_needs_the_latest_run_to_reach_the_month(folder: Path) -> None:
    """`verify_ledger --expect-replay` fails, on `latest replay through` and
    nothing else, when the latest run of the association stopped before the
    month's last day, although it executed nothing and replayed everything
    it issued."""
    _reconciled_and_closed(folder)
    again = _ok(replay(folder, MONTHLY))
    assert ", executed 0, replayed " in again
    replayed = _ok(verify_ledger(folder, MONTHLY, "--expect-replay"))
    assert f"all {CHECKS_PRINTED + 3} checks hold" in replayed

    # A run through the 10th has nothing to execute either, and stops short
    # of the month.
    short = _ok(replay(folder, MONTHLY, through="2025-01-10"))
    assert ", executed 0, replayed " in short

    checked = verify_ledger(folder, MONTHLY, "--expect-replay")

    assert checked.exit_code == 1, checked.output
    assert failed_checks(checked.output) == ["latest replay through"]
    assert f"1 of {CHECKS_PRINTED + 3} checks failed" in checked.output


@pytest.mark.django_db
def test_reconcile_month_refuses_what_it_cannot_do(
    folder: Path, tmp_path: Path
) -> None:
    """`reconcile_month` exits 1 and changes nothing for an association
    that has no bank account yet, a period that is not a month, a month the
    file has no statement for, an association that is not in the world and
    a file that is missing."""
    set_company(_company(folder))
    counts = table_counts()

    def refused(
        directory: Path, association: str = MONTHLY, period: str = "2025-01"
    ) -> str:
        ran = reconcile_month(directory, association, period)
        assert ran.exit_code == 1, ran.output
        output: str = ran.output
        return output

    assert refused(folder) == (
        "assoc-001 has no bank account behind operating_cash; run replay_events first"
    )
    assert "is not a month written YYYY-MM" in refused(folder, period="2025-13")
    assert refused(folder, "assoc-999") == (
        "assoc-999 is not an association of this world"
    )
    gone = copy_dir(folder, tmp_path / "gone")
    (gone / "events.jsonl").unlink()
    assert str(gone / "events.jsonl") in refused(gone)
    set_company(_company(folder))
    assert table_counts() == counts

    _ok(replay(folder, MONTHLY))
    set_company(_company(folder))
    counts = table_counts()
    # The world's bank stops with 2026: the file has no statement of 2027.
    assert refused(folder, period="2027-01") == (
        f"{folder / 'events.jsonl'} has no bank_statement of assoc-001 operating "
        "for 2027-01"
    )
    # February before January: the statement is out of order, for both
    # accounts, and nothing is kept.
    out_of_order = refused(folder, period="2025-02")
    assert _steps(out_of_order) == [
        f"assoc-001 2025-02 {account}: import_bank_statement ended rejected_invalid "
        "(statement_out_of_order): statement_out_of_order"
        for account in BANK_ACCOUNTS
    ]
    assert "2 of 2 commands did not end executed" in out_of_order
    set_company(_company(folder))
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 2}


# --- L7-19a: reconcile_month recovers -------------------------------------------


@pytest.mark.django_db
def test_reconcile_month_recovers_from_a_missing_payment_and_a_late_entry(
    folder: Path, small_world: Written
) -> None:
    """Run before one owner payment of the month is recorded,
    `reconcile_month` exits 1 with `unmatched_lines` for that deposit; after
    the payment is recorded, the same command exits 0, because its matching
    runs again. Run again after a late cash entry made a reconciliation
    stale, it records a new reconciliation and `close_month` then exits
    0."""
    events = read_events(folder)
    # The one payment of a day and method, received early enough for its
    # deposit to be on January's statement.
    batches: dict[tuple[str, str], list[Json]] = {}
    for event in money_events(events, MONTHLY):
        if event["type"] == "payment_received":
            batches.setdefault((event["date"], event["method"]), []).append(event)
    (missing,) = next(
        batch
        for (received, _), batch in sorted(batches.items())
        if len(batch) == 1 and "2025-01-02" < received < "2025-01-20"
    )
    write_events(folder, [event for event in events if event is not missing])
    _ok(replay(folder, MONTHLY))

    first = reconcile_month(folder, MONTHLY)

    assert first.exit_code == 1
    assert (
        "assoc-001 2025-01 operating: reconcile_bank_account ended rejected_invalid "
        "(unmatched_lines): 1; statement closing "
    ) in first.output
    assert "1 of 8 commands did not end executed" in first.output
    # The reserve account does not wait for the operating account.
    assert "assoc-001 2025-01 reserve: reconcile_bank_account ended executed;" in (
        first.output
    )
    set_company(_company(folder))
    association_id = _association_id(folder, MONTHLY)
    deposit = BankLine.objects.get(
        association_id=association_id,
        reference=f"DEP-{missing['method']}-{missing['date']}",
    )
    assert not BankMatch.objects.filter(bank_line_id=deposit.id).exists()
    assert BankReconciliation.objects.filter(association_id=association_id).count() == 1
    assert close_month(folder, MONTHLY).exit_code == 1

    # The payment is recorded: the same command matches the deposit and
    # reconciles the account.
    write_events(folder, events)
    recorded = _ok(replay(folder, MONTHLY))
    assert ", executed 1, replayed " in recorded
    second = _ok(reconcile_month(folder, MONTHLY))
    assert (
        "assoc-001 2025-01 operating: match_bank_statement ended executed: matched "
        "1 lines, 0 left unmatched"
    ) in second
    assert "assoc-001 2025-01 operating: reconcile_bank_account ended executed;" in (
        second
    )
    set_company(_company(folder))
    assert BankMatch.objects.filter(bank_line_id=deposit.id).count() == 1
    assert BankReconciliation.objects.filter(association_id=association_id).count() == 2

    # A late cash entry, not in the file: 1,234 cents more from one unit on
    # January 15. The operating account's reconciliation is stale and the
    # month does not close.
    ids = read_id_map(folder)
    executed(
        "record_owner_payment",
        {
            "unit_id": ids["units"][missing["unit"]],
            "received_date": "2025-01-15",
            "amount_cents": 1_234,
            "method": "check",
            "reference": None,
        },
        Actor.system(_company(folder)),
    )
    stale = close_month(folder, MONTHLY)
    assert stale.exit_code == 1
    assert "rejected_invalid (not_tied): bank account Operating account, 2025-01: " in (
        stale.output
    )
    assert "no longer agrees with the books" in stale.output

    third = _ok(reconcile_month(folder, MONTHLY))
    # The operating account's matching runs again, since its cash account
    # has a line more, and finds nothing; the account is reconciled again,
    # with the entry in transit. Nothing of the reserve account has changed:
    # its three commands are replayed.
    steps = _steps(third)
    assert [("(replayed)" in step) for step in steps] == [
        True,
        False,
        False,
        True,
        True,
        True,
    ], third
    set_company(_company(folder))
    latest = BankReconciliation.objects.filter(
        association_id=association_id,
        statement__bank_account__cash_account__role="operating_cash",
    ).order_by("id")
    assert latest.count() == 2
    before, after = latest
    assert (
        after.ledger_balance_cents - before.ledger_balance_cents,
        after.deposits_in_transit_cents - before.deposits_in_transit_cents,
        after.outstanding_payments_cents - before.outstanding_payments_cents,
        after.statement_closing_cents - before.statement_closing_cents,
    ) == (1_234, 1_234, 0, 0)
    assert "assoc-001 2025-01: closed" in _ok(close_month(folder, MONTHLY))


# --- L7-19b: matching recovers across months ------------------------------------


def _two_equal_transfers(folder: Path) -> int:
    """Rewrite the folder's events so that the monthly association makes two
    transfers of one amount on January 25 in place of one, of which the
    bank shows one that day, on January's statements, and the other on
    February 3, on February's. The statements' balances follow. Returns the
    amount of each."""
    events = read_events(folder)
    mine = [event for event in events if event["association"] == MONTHLY]
    moved = next(
        event
        for event in mine
        if event["type"] == "reserve_transfer" and event["date"] == "2025-01-25"
    )
    whole = moved["amount_cents"]
    half = whole // 2
    moved["amount_cents"] = half
    twin = {
        **moved,
        "seq": 1 + max(e["seq"] for e in events if e["type"] == "reserve_transfer"),
    }
    events.insert(events.index(moved) + 1, twin)
    next_seq = 1 + max(e["seq"] for e in events if e["type"] == "bank_transaction")
    for line in [e for e in mine if e["type"] == "bank_transaction"]:
        if (line["kind"], line["date"]) == ("transfer", "2025-01-25"):
            line["amount_cents"] = half
            # The other half reaches the bank on February 3.
            events.append(
                {**line, "date": "2025-02-03", "seq": next_seq, "reference": "TRF-LATE"}
            )
            next_seq += 1
    # What stayed in the operating account at the end of January, and what
    # February's statements show less or more for it.
    kept = whole - half
    for statement in [e for e in mine if e["type"] == "bank_statement"]:
        sign = 1 if statement["account"] == "operating" else -1
        if statement["period"] == "2025-01":
            statement["closing_balance_cents"] += sign * kept
        elif statement["period"] == "2025-02":
            statement["opening_balance_cents"] += sign * kept
            statement["closing_balance_cents"] += sign * (kept - half)
            statement["line_count"] += 1
    write_events(folder, events)
    return int(half)


@pytest.mark.django_db
def test_matching_recovers_across_months(folder: Path) -> None:
    """Two transfers of the same amount on the same day leave that day's
    `transfer` line unmatched. After one of them is matched by hand to a
    line of another statement, `reconcile_month` for the first month
    matches the line to the other and exits 0, although nothing in the
    first month's own statement had changed."""
    half = _two_equal_transfers(folder)
    _ok(replay(folder, MONTHLY))
    set_company(_company(folder))
    association_id = _association_id(folder, MONTHLY)
    transfers = JournalEntry.objects.filter(
        association_id=association_id, kind="interfund_transfer"
    )
    assert [entry.entry_date.isoformat() for entry in transfers] == ["2025-01-25"] * 2

    # Two candidates for the one line of each account: neither is matched,
    # and neither account reconciles.
    january = reconcile_month(folder, MONTHLY)
    assert january.exit_code == 1
    for account in BANK_ACCOUNTS:
        assert (
            f"assoc-001 2025-01 {account}: reconcile_bank_account ended "
            "rejected_invalid (unmatched_lines): 1;"
        ) in january.output
    set_company(_company(folder))
    lines = list(
        BankLine.objects.filter(
            association_id=association_id, kind="transfer"
        ).select_related("statement__bank_account__cash_account")
    )
    assert len(lines) == 2
    assert not BankMatch.objects.filter(bank_line__in=lines).exists()

    # February's statements are taken in. Its transfer line is dated
    # February 3, when the books hold no transfer, so it stays unmatched.
    _ok(replay(folder, MONTHLY, through="2025-02-28"))
    february = reconcile_month(folder, MONTHLY, "2025-02")
    assert february.exit_code == 1
    set_company(_company(folder))
    late = {
        line.statement.bank_account.cash_account.role: line
        for line in BankLine.objects.filter(
            association_id=association_id, reference="TRF-LATE"
        ).select_related("statement__bank_account__cash_account")
    }
    assert set(late) == set(CASH_ROLES.values())

    # A person matches one of the two transfers to February's line, on
    # each account: the first of the two, by the cash line of its entry.
    first = transfers.order_by("id")[0]
    system = Actor.system(_company(folder))
    for role, line in late.items():
        journal_line = JournalLine.objects.get(entry_id=first.id, account__role=role)
        assert abs(journal_line.amount_cents) == half == line.amount_cents
        executed(
            "match_bank_line",
            {"bank_line_id": str(line.id), "journal_line_ids": [str(journal_line.id)]},
            system,
        )

    # January's statement has not changed. Its matching has a new key,
    # because a line of the cash account was matched elsewhere; it runs,
    # finds exactly one transfer left, and the month reconciles.
    again = _ok(reconcile_month(folder, MONTHLY))
    for account in BANK_ACCOUNTS:
        assert (
            f"assoc-001 2025-01 {account}: match_bank_statement ended executed: "
            "matched 1 lines, 0 left unmatched"
        ) in again
        assert (
            f"assoc-001 2025-01 {account}: reconcile_bank_account ended executed;"
        ) in again
    set_company(_company(folder))
    second = transfers.order_by("id")[1]
    for line in lines:
        role = line.statement.bank_account.cash_account.role
        assert list(
            BankMatch.objects.filter(bank_line_id=line.id).values_list(
                "journal_line__entry_id", "journal_line__account__role"
            )
        ) == [(second.id, role)]
    # The transfer that reached the bank in February was outstanding on the
    # operating account, and in transit on the reserve account, at the end
    # of January.
    by_role = {
        row.statement.bank_account.cash_account.role: row
        for row in BankReconciliation.objects.filter(
            association_id=association_id, statement__period__first_day="2025-01-01"
        ).select_related("statement__bank_account__cash_account")
    }
    assert by_role["reserve_cash"].deposits_in_transit_cents == half
    assert by_role["operating_cash"].outstanding_payments_cents >= half
    _ok(close_month(folder, MONTHLY))
    # February then reconciles and closes as well.
    _ok(reconcile_month(folder, MONTHLY, "2025-02"))
    _ok(close_month(folder, MONTHLY, "2025-02"))


# --- L7-19c: a fee already recorded does not block ------------------------------


@pytest.mark.django_db
def test_a_fee_already_recorded_does_not_block(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After the statement is imported and its fee recorded by a person
    through `record_bank_item`, `reconcile_month` for that month exits 0,
    records the interest, posts no second fee entry, and the month
    verifies."""
    _ok(replay(folder, MONTHLY))
    # The run stops straight after it has taken in the operating account's
    # statement: its second command raises.
    with monkeypatch.context() as patch:
        patch.setattr(replay_module, "execute", _crash_after(1))
        with pytest.raises(Crash):
            reconcile_month(folder, MONTHLY)
    set_company(_company(folder))
    association_id = _association_id(folder, MONTHLY)
    assert BankStatement.objects.filter(association_id=association_id).count() == 1
    assert not BankMatch.objects.filter(association_id=association_id).exists()
    fee = BankLine.objects.get(association_id=association_id, kind="fee")

    # A person records the fee, under a key of their own. The small world
    # has no accountant: its admin, whose role may, stands in for one.
    admin = Actor.for_staff(
        StaffUser.objects.get(pk=read_id_map(folder)["staff"]["staff-admin"])
    )
    outcome = execute(
        "record_bank_item", {"bank_line_id": str(fee.id)}, "recorded-by-hand", admin
    )
    assert outcome.outcome == "executed", outcome

    ran = _ok(reconcile_month(folder, MONTHLY))

    steps = _steps(ran)
    # The fee is passed over: no command is issued for it. The interest is
    # recorded.
    assert [step.split(": ")[1].split(" ended ")[0] for step in steps] == [
        "import_bank_statement",
        "match_bank_statement",
        "reconcile_bank_account",
        "import_bank_statement",
        "match_bank_statement",
        "record_bank_item for line " + steps[5].split(" for line ")[1].split()[0],
        "reconcile_bank_account",
    ]
    assert "(replayed)" in steps[0] and "(replayed)" not in "".join(steps[1:])
    set_company(_company(folder))
    items = JournalEntry.objects.filter(association_id=association_id, kind="bank_item")
    assert sorted(items.values_list("memo", "actor_type", "actor_id")) == [
        ("Interest", "system", None),
        ("Monthly service fee", "staff", admin.id),
    ]
    assert BankMatch.objects.filter(bank_line_id=fee.id).count() == 1
    _ok(close_month(folder, MONTHLY))
    checked = _ok(verify_ledger(folder, MONTHLY))
    assert f"all {CHECKS_PRINTED} checks hold" in checked


# --- The replay stops on a transfer it cannot place ------------------------------


def _transfer_of(events: list[Json]) -> Json:
    return next(
        event
        for event in money_events(events, MONTHLY)
        if event["type"] == "reserve_transfer"
    )


def _no_such_staff(events: list[Json], ids: Json) -> str:
    """A transfer made by a staff key that is not in the id map."""
    event = _transfer_of(events)
    event["made_by"] = "staff-accountant-9"
    return (
        f"reserve_transfer {event['seq']}: the staff key staff-accountant-9 is "
        "not in id-map.json"
    )


def _a_manager_moves_money(events: list[Json], ids: Json) -> str:
    """A transfer made by a manager, whose role may not."""
    event = _transfer_of(events)
    event["made_by"] = "staff-manager-1"
    return (
        f"reserve_transfer {event['seq']}: transfer_between_funds ended "
        "denied_permission (forbidden)"
    )


def _more_than_is_owed(events: list[Json], ids: Json) -> str:
    """A transfer of one cent more than the operating fund owes."""
    event = _transfer_of(events)
    event["amount_cents"] += 1
    return (
        f"reserve_transfer {event['seq']}: transfer_between_funds ended "
        "rejected_invalid (exceeds_owed)"
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "damage", [_no_such_staff, _a_manager_moves_money, _more_than_is_owed]
)
def test_replay_stops_on_a_transfer_it_cannot_place(
    damage: Callable[[list[Json], Json], str], folder: Path
) -> None:
    """A transfer by a staff key that is not in the id map, by a staff
    member whose role may not move money, and of more than is owed each
    make `replay_events` exit 1 with exactly one line that names the event
    type and its `seq`. Nothing of the batch is kept, and no report is
    written."""
    events = read_events(folder)
    ids = read_id_map(folder)
    message = damage(events, ids)
    write_events(folder, events)
    write_json(folder / ID_MAP_FILE, ids)
    set_company(_company(folder))
    before = table_counts()

    ran = replay(folder, MONTHLY)

    assert ran.exit_code == 1
    assert ran.output == message
    # One batch held every event command: the set-up's three are kept.
    set_company(_company(folder))
    after = table_counts()
    assert after["command_result"] == before["command_result"] + SET_UP_COMMANDS
    assert after["bank_account"] == before["bank_account"] + 2
    assert not JournalEntry.objects.filter(kind="interfund_transfer").exists()
    assert not (folder / REPLAY_REPORT_FILE).exists()
