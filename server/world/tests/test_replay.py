"""The replay, the month close and the check against the oracle, at small
scale (L4-9 to L4-13, with L4-12a and L4-12b, and the small-scale half of
L4-16), and the approvals and payments of vendor bills in all three (L6-17
and L6-18 of docs/specs/m1-6-vendor-payments.md). Since M1 child 7 a replay
also opens two bank accounts and records the reserve transfers, and a month
is reconciled before it is closed; the tests of the bank's own part of the
replay are in test_replay_bank.py."""

import datetime
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db.models import Sum

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import execute
from actions.models import CommandResult
from actions.tests.world import table_counts, table_rows
from conftest import executed
from ledger.commands import close_period
from ledger.models import (
    JournalEntry,
    JournalLine,
    OwnerCharge,
    OwnerPayment,
    Period,
    PeriodBalance,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
)
from ledger.tests.books import (
    books_of,
    check_constraints_now,
    insert_entry,
    insert_line,
)
from tenancy.context import set_company
from world import generator, oracle
from world import replay as replay_module
from world.generator import EVENTS_FILE, LOADER_FILES, WORLD_FILE
from world.loader import ID_MAP_FILE, write_json
from world.tests.conftest import Written
from world.tests.loading import Json, read_id_map
from world.tests.replaying import (
    MONEY_TYPES,
    MONTH_END,
    REPLAY_REPORT_FILE,
    SET_UP_COMMANDS,
    close_month,
    copy_dir,
    failed_checks,
    loaded_dir,
    money_events,
    read_events,
    read_replay_report,
    reconcile_commands,
    reconcile_month,
    replay,
    verify_ledger,
    write_events,
)

# The monthly association of seed 1 at small scale, and its neighbours.
MONTHLY, ANNUAL, QUARTERLY = "assoc-001", "assoc-002", "assoc-003"
REPORT_KEYS = {
    "run",
    "association",
    "through",
    "commands_issued",
    "commands_executed",
    "commands_replayed",
    "events_skipped",
    "elapsed_seconds",
}
# Every check verify_ledger prints without a flag: the period, the roles,
# 26 accounts, 2 funds, 5 checks, 2 on the stored balances, 6 lists of
# documents and transfers, 3 comparisons by unit and vendor, and 3 for each
# of the 2 bank accounts: its statement, its reconciliation and its
# outstanding payments.
CHECKS_PRINTED = 1 + 1 + 26 + 2 + 5 + 2 + 6 + 3 + 2 * 3


class Crash(Exception):
    """Stands in for the process dying: nothing in the replay catches it."""


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own."""
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    return loaded_dir(world_dir, small_world)


def _company(folder: Path) -> UUID:
    return UUID(read_id_map(folder)["company"])


def _counts(folder: Path) -> dict[str, int]:
    set_company(_company(folder))
    return table_counts()


def _association_id(folder: Path, key: str) -> UUID:
    return UUID(read_id_map(folder)["associations"][key])


def _by_type(events: list[Json]) -> Counter[str]:
    return Counter(event["type"] for event in events)


def _documents(folder: Path, key: str) -> tuple[int, int, int]:
    """(charges, payments, bills) of an association in the database."""
    set_company(_company(folder))
    scope = {"association_id": _association_id(folder, key)}
    return (
        OwnerCharge.objects.filter(**scope).count(),
        OwnerPayment.objects.filter(**scope).count(),
        VendorBill.objects.filter(**scope).count(),
    )


def _closed_and_verified(folder: Path, key: str) -> None:
    """Replay January for one association, reconcile its two bank accounts,
    close it and verify it."""
    ran = replay(folder, key)
    assert ran.exit_code == 0, ran.output
    reconciled = reconcile_month(folder, key)
    assert reconciled.exit_code == 0, reconciled.output
    closed = close_month(folder, key)
    assert closed.exit_code == 0, closed.output
    checked = verify_ledger(folder, key)
    assert checked.exit_code == 0, checked.output


# --- L4-9: three associations close and agree ----------------------------------


@pytest.mark.django_db
def test_small_world_months_close_and_agree(folder: Path, small_world: Written) -> None:
    """protects=billing, payments and invoices for a month, replayed through
    the commands, give the balances and the documents an independent
    calculation expects, unit by unit and vendor by vendor, for monthly,
    quarterly and annual billing;
    fails_when=any account, unit balance, vendor balance or document differs
    from the oracle, or a check reports a problem;
    no_claim=seed 1, small scale, January 2025 only.
    """
    world, events = small_world.world, small_world.events
    assert {
        entry["key"]: entry["assessment_frequency"] for entry in world["associations"]
    } == {MONTHLY: "monthly", ANNUAL: "annual", QUARTERLY: "quarterly"}
    loaded = _counts(folder)

    commands = 0
    for run_number, key in enumerate((MONTHLY, QUARTERLY, ANNUAL), start=1):
        money = money_events(events, key)
        through_january = [
            event
            for event in events
            if event["association"] == key and event["date"] <= MONTH_END
        ]
        # The set-up is three commands: the ledger and two bank accounts.
        issued = SET_UP_COMMANDS + len(money)
        # The month's reconciliation issues its own, under its own keys.
        commands += issued + reconcile_commands(events, key)
        assert len(money) > 200

        ran = replay(folder, key)
        assert ran.exit_code == 0, ran.output
        assert (
            f"run {run_number} for {key} through 2025-01-31 issued {issued} "
            f"commands, executed {issued}, replayed 0, skipped "
            f"{len(through_january) - len(money)} events"
        ) in ran.output

        # What the events give, in the database, row for row in number.
        by_type = _by_type(money)
        assert _documents(folder, key) == (
            by_type["assessment_due"],
            by_type["payment_received"],
            by_type["vendor_invoice_received"],
        )
        # Since M1 child 7 a month's bank accounts are reconciled before it
        # is closed.
        reconciled = reconcile_month(folder, key)
        assert reconciled.exit_code == 0, reconciled.output
        # An open month does not verify.
        assert failed_checks(verify_ledger(folder, key).output) == [
            "period 2025-01",
            "stored balances of 2025-01",
            "stored balances of 2025-01 against the lines",
        ]

        closed = close_month(folder, key)
        assert closed.exit_code == 0, closed.output
        assert f"{key} 2025-01: closed" in closed.output
        assert "26 balances" in closed.output

        checked = verify_ledger(folder, key, "--max-seconds", "30")
        assert checked.exit_code == 0, checked.output
        assert "FAILED" not in checked.output
        lines = checked.output.splitlines()
        assert sum(1 for line in lines if line.startswith("ok ")) == CHECKS_PRINTED + 3
        assert lines[-1] == f"{key} 2025-01: all {CHECKS_PRINTED + 3} checks hold"

        entry = read_replay_report(folder)[-1]
        assert set(entry) == REPORT_KEYS
        assert {name: entry[name] for name in REPORT_KEYS - {"elapsed_seconds"}} == {
            "run": run_number,
            "association": key,
            "through": "2025-01-31",
            "commands_issued": issued,
            "commands_executed": issued,
            "commands_replayed": 0,
            "events_skipped": len(through_january) - len(money),
        }
        assert isinstance(entry["elapsed_seconds"], float)
        assert 0 < entry["elapsed_seconds"] < 30

    # Three ledgers, three closed months, and one stored result and one
    # audit entry per command, the commands of the three reconciliations
    # and the three closes included.
    after = _counts(folder)
    assert (after["ledger_fund"], after["ledger_account"], after["ledger_period"]) == (
        6,
        78,
        36,
    )
    assert after["period_balance"] == 78
    assert after["command_result"] == loaded["command_result"] + commands + 3
    assert after["audit_entry"] == loaded["audit_entry"] + commands + 3
    assert Period.objects.filter(status="closed").count() == 3
    # Every entry of the kinds the system actor posts was posted by it
    # through its command, kind by kind: the four kinds a replay posted
    # before vendor payments, and the bank items `reconcile_month` records.
    assert set(
        JournalEntry.objects.exclude(
            kind__in=("vendor_payment", "interfund_transfer")
        ).values_list("kind", "actor_type", "actor_id", "command_name")
    ) == {
        ("opening", "system", None, "set_up_ledger"),
        ("assessment", "system", None, "bill_assessment"),
        ("owner_payment", "system", None, "record_owner_payment"),
        ("vendor_invoice", "system", None, "record_vendor_invoice"),
        ("bank_item", "system", None, "record_bank_item"),
    }
    # Each payment of a bill was posted by the staff member its event names
    # as `paid_by`, through its command, in an entry of its own.
    ids = read_id_map(folder)
    paid = [
        event
        for key in (MONTHLY, QUARTERLY, ANNUAL)
        for event in money_events(events, key)
        if event["type"] == "vendor_payment_issued"
    ]
    assert len(paid) > 20
    assert sorted(
        VendorPayment.objects.values_list(
            "vendor_id",
            "bill__invoice_number",
            "entry__kind",
            "entry__actor_type",
            "entry__actor_id",
            "entry__command_name",
        )
    ) == sorted(
        (
            UUID(ids["vendors"][event["vendor"]]),
            event["invoice_number"],
            "vendor_payment",
            "staff",
            UUID(ids["staff"][event["paid_by"]]),
            "pay_vendor_bill",
        )
        for event in paid
    )
    assert set(VendorPayment.objects.values_list("entry_id", flat=True)) == set(
        JournalEntry.objects.filter(kind="vendor_payment").values_list("id", flat=True)
    )
    assert JournalEntry.objects.filter(kind="vendor_payment").count() == len(paid)
    # Each transfer between the funds was posted by the staff member its
    # event names as `made_by`, through its command, in an entry of its
    # own, dated the event's day and for the event's amount.
    moved = [
        event
        for key in (MONTHLY, QUARTERLY, ANNUAL)
        for event in money_events(events, key)
        if event["type"] == "reserve_transfer"
    ]
    assert len(moved) == 3
    assert sorted(
        JournalLine.objects.filter(
            entry__kind="interfund_transfer", account__role="reserve_cash"
        ).values_list(
            "association_id",
            "entry__entry_date",
            "amount_cents",
            "entry__actor_type",
            "entry__actor_id",
            "entry__command_name",
        )
    ) == sorted(
        (
            UUID(ids["associations"][event["association"]]),
            datetime.date.fromisoformat(event["date"]),
            event["amount_cents"],
            "staff",
            UUID(ids["staff"][event["made_by"]]),
            "transfer_between_funds",
        )
        for event in moved
    )
    assert JournalEntry.objects.filter(kind="interfund_transfer").count() == len(moved)
    assert set(JournalEntry.objects.values_list("command_name", flat=True)) == {
        "set_up_ledger",
        "bill_assessment",
        "record_owner_payment",
        "record_vendor_invoice",
        "pay_vendor_bill",
        "transfer_between_funds",
        "record_bank_item",
    }


@pytest.mark.django_db
def test_replay_keys_and_payloads_follow_the_events(
    folder: Path, small_world: Written
) -> None:
    """Every command of a replay carries the key `world:<seed>:<scale>:
    <command>:<event type>:<seq>`, and each stored document is its event:
    the unit or vendor, the dates, the amounts, the period label, the method
    and the account of the invoice's trade."""
    events = money_events(small_world.events, MONTHLY)
    set_company(_company(folder))
    before = set(CommandResult.objects.values_list("idempotency_key", flat=True))
    assert replay(folder, MONTHLY).exit_code == 0
    ids = read_id_map(folder)

    set_company(_company(folder))
    command_of = {
        "assessment_due": "bill_assessment",
        "payment_received": "record_owner_payment",
        "vendor_invoice_received": "record_vendor_invoice",
        "vendor_bill_approved": "approve_vendor_bill",
        "vendor_payment_issued": "pay_vendor_bill",
        "reserve_transfer": "transfer_between_funds",
    }
    keys = set(CommandResult.objects.values_list("idempotency_key", flat=True)) - before
    # The set-up's three commands have keys of their own form: the ledger
    # by its association, and each bank account by its cash account's role.
    assert keys == {
        "world:1:small:set_up_ledger:assoc-001",
        "world:1:small:open_bank_account:assoc-001:operating_cash",
        "world:1:small:open_bank_account:assoc-001:reserve_cash",
    } | {
        f"world:1:small:{command_of[event['type']]}:{event['type']}:{event['seq']}"
        for event in events
    }
    assert len(keys) == SET_UP_COMMANDS + len(events)

    charges = sorted(
        OwnerCharge.objects.values_list(
            "unit_id", "period_label", "due_date", "amount_cents", "reserve_cents"
        )
    )
    assert charges == sorted(
        (
            UUID(ids["units"][event["unit"]]),
            event["period"],
            datetime.date.fromisoformat(event["due_date"]),
            event["amount_cents"],
            event["reserve_cents"],
        )
        for event in events
        if event["type"] == "assessment_due"
    )
    payments = sorted(
        OwnerPayment.objects.values_list(
            "unit_id", "received_date", "amount_cents", "method", "reference"
        )
    )
    assert payments == sorted(
        (
            UUID(ids["units"][event["unit"]]),
            datetime.date.fromisoformat(event["date"]),
            event["amount_cents"],
            event["method"],
            None,
        )
        for event in events
        if event["type"] == "payment_received"
    )
    bills = sorted(
        VendorBill.objects.values_list(
            "vendor_id",
            "invoice_number",
            "invoice_date",
            "amount_cents",
            "expense_account__role",
            "expense_account__fund__code",
            "description",
        )
    )
    assert bills == sorted(
        (
            UUID(ids["vendors"][event["vendor"]]),
            event["invoice_number"],
            datetime.date.fromisoformat(event["date"]),
            event["amount_cents"],
            f"expense_{event['trade']}",
            event["fund"],
            event["description"],
        )
        for event in events
        if event["type"] == "vendor_invoice_received"
    )
    assert {fund for *_, fund, _ in bills} == {"operating", "reserve"}
    # The opening entry holds the two amounts of world.json.
    association = small_world.world["associations"][0]
    books = books_of(_association_id(folder, MONTHLY))
    opening = JournalEntry.objects.get(kind="opening")
    assert opening.entry_date == datetime.date(2025, 1, 1)
    assert sorted(
        opening.journalline_set.values_list("account__role", "amount_cents")
    ) == sorted(
        [
            ("operating_cash", association["opening_operating_cash_cents"]),
            ("operating_fund_balance", -association["opening_operating_cash_cents"]),
            ("reserve_cash", association["opening_reserve_cash_cents"]),
            ("reserve_fund_balance", -association["opening_reserve_cash_cents"]),
        ]
    )
    assert sorted(books.periods) == [f"2025-{month:02d}" for month in range(1, 13)]


@pytest.mark.django_db
def test_replay_stops_at_the_day_it_is_given(
    folder: Path, small_world: Written, tmp_path: Path
) -> None:
    """Only events dated on or before `--through` are recorded. A later
    replay to a later day replays what the first one did and executes the
    rest, which `--max-seconds` takes for a clean first replay of the
    month; it fails when that run replayed more than the run before it
    issued."""
    early = money_events(small_world.events, MONTHLY, through="2025-01-10")
    january = money_events(small_world.events, MONTHLY)
    assert 0 < len(early) < len(january)

    first = replay(folder, MONTHLY, through="2025-01-10")
    assert first.exit_code == 0, first.output
    by_type = _by_type(early)
    assert _documents(folder, MONTHLY) == (
        by_type["assessment_due"],
        by_type["payment_received"],
        by_type["vendor_invoice_received"],
    )
    latest = max(OwnerPayment.objects.values_list("received_date", flat=True))
    assert latest <= datetime.date(2025, 1, 10)
    assert not JournalEntry.objects.filter(entry_date__gt="2025-01-10").exists()

    second = replay(folder, MONTHLY)
    assert second.exit_code == 0, second.output
    report = read_replay_report(folder)
    assert [
        (
            entry["through"],
            entry["commands_issued"],
            entry["commands_executed"],
            entry["commands_replayed"],
        )
        for entry in report
    ] == [
        (
            "2025-01-10",
            SET_UP_COMMANDS + len(early),
            SET_UP_COMMANDS + len(early),
            0,
        ),
        (
            "2025-01-31",
            SET_UP_COMMANDS + len(january),
            len(january) - len(early),
            SET_UP_COMMANDS + len(early),
        ),
    ]
    assert reconcile_month(folder, MONTHLY).exit_code == 0
    assert close_month(folder, MONTHLY).exit_code == 0
    checked = verify_ledger(folder, MONTHLY)
    assert checked.exit_code == 0, checked.output
    # The first run through the month's last day is the second of the file.
    # It replayed exactly what the run before it had issued and executed
    # the rest: since M1 child 7 a month replayed on top of an earlier
    # complete run is a clean replay, and the timed check passes.
    timed = verify_ledger(folder, MONTHLY, "--max-seconds", "30")
    assert timed.exit_code == 0, timed.output
    assert failed_checks(timed.output) == []
    # With the earlier run's `commands_issued` one lower in a copy of the
    # report, the same run replayed one command more than the run before it
    # issued: the same check fails, under the same name.
    lowered = copy_dir(folder, tmp_path / "lowered")
    runs = read_replay_report(lowered)
    runs[0]["commands_issued"] -= 1
    write_json(lowered / REPLAY_REPORT_FILE, runs)
    timed = verify_ledger(lowered, MONTHLY, "--max-seconds", "30")
    assert timed.exit_code == 1
    assert failed_checks(timed.output) == ["first replay commands_replayed"]


# --- L4-10 and L4-16: a second replay ------------------------------------------


@pytest.mark.django_db
def test_a_second_replay_executes_nothing(folder: Path, small_world: Written) -> None:
    """A second `replay_events` reports every command replayed and none
    executed, and no row of any table changes. `verify_ledger
    --expect-replay` exits 1 after a first replay only and 0 after the
    second; `--max-seconds` exits 1 when the first replay was not in time."""
    issued = SET_UP_COMMANDS + len(money_events(small_world.events, MONTHLY))
    assert replay(folder, MONTHLY).exit_code == 0
    assert reconcile_month(folder, MONTHLY).exit_code == 0
    assert close_month(folder, MONTHLY).exit_code == 0

    # After a first replay only.
    only_first = verify_ledger(folder, MONTHLY, "--expect-replay")
    assert only_first.exit_code == 1
    assert failed_checks(only_first.output) == [
        "latest replay commands_executed",
        "latest replay commands_replayed",
    ]
    assert f"3 of {CHECKS_PRINTED + 3} checks failed" not in only_first.output
    assert f"2 of {CHECKS_PRINTED + 3} checks failed" in only_first.output
    # The first replay took longer than a thousandth of a second.
    too_slow = verify_ledger(folder, MONTHLY, "--max-seconds", "0.001")
    assert too_slow.exit_code == 1
    assert failed_checks(too_slow.output) == ["first replay elapsed_seconds"]
    assert "expected below 0.001" in too_slow.output
    assert verify_ledger(folder, MONTHLY, "--max-seconds", "30").exit_code == 0

    counts, rows = _counts(folder), table_rows()
    second = replay(folder, MONTHLY)
    assert second.exit_code == 0, second.output
    assert (
        f"run 2 for {MONTHLY} through 2025-01-31 issued {issued} commands, "
        f"executed 0, replayed {issued}"
    ) in second.output
    assert _counts(folder) == counts
    assert table_rows() == rows
    report = read_replay_report(folder)
    assert [
        (entry["run"], entry["commands_executed"], entry["commands_replayed"])
        for entry in report
    ] == [(1, issued, 0), (2, 0, issued)]

    replayed = verify_ledger(folder, MONTHLY, "--expect-replay")
    assert replayed.exit_code == 0, replayed.output
    both = verify_ledger(folder, MONTHLY, "--max-seconds", "30", "--expect-replay")
    assert both.exit_code == 0, both.output
    assert f"all {CHECKS_PRINTED + 6} checks hold" in both.output
    # A second close is a replay of the first, and exits 0.
    again = close_month(folder, MONTHLY)
    assert again.exit_code == 0, again.output
    assert f"{MONTHLY} 2025-01: replayed" in again.output
    assert _counts(folder) == counts

    # The flags look only at this association's runs through this month's
    # last day: another association has none.
    other = verify_ledger(folder, QUARTERLY, "--expect-replay")
    assert "a run in replay-report.json" in failed_checks(other.output)


# --- L4-11: a crash part way ----------------------------------------------------


def _crash_after(calls: int) -> Callable[..., Any]:
    """`execute`, except that the call after the first `calls` raises."""
    made = 0

    def counted(*args: Any, **kwargs: Any) -> Any:
        nonlocal made
        if made == calls:
            raise Crash
        made += 1
        return execute(*args, **kwargs)

    return counted


@pytest.mark.django_db
def test_replay_resumes_after_crash(
    folder: Path, small_world: Written, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a replay that stops part way can be finished without posting
    anything twice;
    fails_when=the rerun fails, or a figure differs from the oracle
    afterwards;
    no_claim=stopped by a raised exception, not a killed process.
    """
    money = money_events(small_world.events, MONTHLY)
    issued = SET_UP_COMMANDS + len(money)
    loaded = _counts(folder)

    # The three commands of the set-up and 120 event commands run; the
    # 121st event command raises.
    with monkeypatch.context() as patch:
        patch.setattr(replay_module, "execute", _crash_after(SET_UP_COMMANDS + 120))
        with pytest.raises(Crash):
            replay(folder, MONTHLY, "--batch-size", "50")

    # The set-up and two batches of 50 are kept; 20 more are rolled back.
    # A crashed run writes no report.
    assert not (folder / REPLAY_REPORT_FILE).exists()
    at_crash = _counts(folder)
    assert at_crash["command_result"] == loaded["command_result"] + 103
    assert at_crash["audit_entry"] == loaded["audit_entry"] + 103
    kept = _by_type(money[:100])
    assert _documents(folder, MONTHLY) == (
        kept["assessment_due"],
        kept["payment_received"],
        kept["vendor_invoice_received"],
    )
    assert sum(kept.values()) == 100
    assert verify_ledger(folder, MONTHLY).exit_code == 1

    rerun = replay(folder, MONTHLY, "--batch-size", "50")
    assert rerun.exit_code == 0, rerun.output
    (run_1,) = read_replay_report(folder)
    assert (
        run_1["run"],
        run_1["commands_issued"],
        run_1["commands_executed"],
        run_1["commands_replayed"],
    ) == (1, issued, issued - 103, 103)
    by_type = _by_type(money)
    assert _documents(folder, MONTHLY) == (
        by_type["assessment_due"],
        by_type["payment_received"],
        by_type["vendor_invoice_received"],
    )
    after = _counts(folder)
    assert after["command_result"] == loaded["command_result"] + issued

    assert reconcile_month(folder, MONTHLY).exit_code == 0
    closed = close_month(folder, MONTHLY)
    assert closed.exit_code == 0, closed.output
    checked = verify_ledger(folder, MONTHLY)
    assert checked.exit_code == 0, checked.output
    # A replay that needed a rerun is not a clean first replay.
    timed = verify_ledger(folder, MONTHLY, "--max-seconds", "30")
    assert failed_checks(timed.output) == ["first replay commands_replayed"]


# --- L4-12 and L4-12b: a command that is refused, an event that is wrong --------


@pytest.mark.django_db
def test_replay_stops_on_a_refused_command(folder: Path) -> None:
    """When one command returns anything but `executed` (an invoice number
    made to repeat), `replay_events` exits 1 and its output names the event
    type, `seq`, command and outcome. Nothing of its batch is kept."""
    events = read_events(folder)
    invoices = [
        event
        for event in money_events(events, MONTHLY)
        if event["type"] == "vendor_invoice_received"
    ]
    first, repeat = invoices[0], invoices[-1]
    # The last invoice of the month becomes a second copy of the first.
    for field in ("vendor", "invoice_number", "trade", "fund"):
        repeat[field] = first[field]
    write_events(folder, events)
    loaded = _counts(folder)

    ran = replay(folder, MONTHLY)

    assert ran.exit_code == 1
    assert ran.output == (
        f"vendor_invoice_received {repeat['seq']}: record_vendor_invoice ended "
        "rejected_invalid (duplicate)"
    )
    # One batch held every event command: the set-up, which is three
    # commands, is all that is kept.
    after = _counts(folder)
    assert after["command_result"] == loaded["command_result"] + SET_UP_COMMANDS
    assert _documents(folder, MONTHLY) == (0, 0, 0)
    assert (after["ledger_fund"], after["journal_entry"]) == (2, 1)
    assert not (folder / REPLAY_REPORT_FILE).exists()


@pytest.mark.django_db
def test_replay_stops_on_an_invoice_in_the_wrong_fund(folder: Path) -> None:
    """With `--batch-size 50`, one invoice event has its `fund` changed from
    `operating` to `reserve`. `replay_events` exits 1; its output names
    `vendor_invoice_received`, that event's `seq`, and both fund codes; no
    command of the batch that held the event is kept; and every batch before
    it is kept."""
    events = read_events(folder)
    money = money_events(events, MONTHLY)
    position, wrong = next(
        (index, event)
        for index, event in enumerate(money)
        if event["type"] == "vendor_invoice_received"
        and event["fund"] == "operating"
        and index >= 150
        and index % 50 != 0
    )
    wrong["fund"] = "reserve"
    write_events(folder, events)
    loaded = _counts(folder)
    batches_before = position // 50
    assert batches_before >= 3

    ran = replay(folder, MONTHLY, "--batch-size", "50")

    assert ran.exit_code == 1
    assert ran.output == (
        f"vendor_invoice_received {wrong['seq']}: the event's fund is reserve "
        f"and the account expense_{wrong['trade']} is in the operating fund"
    )
    # The set-up and every batch before the event's; nothing of its own.
    after = _counts(folder)
    kept = 50 * batches_before
    assert after["command_result"] == loaded["command_result"] + SET_UP_COMMANDS + kept
    assert after["audit_entry"] == loaded["audit_entry"] + SET_UP_COMMANDS + kept
    by_type = _by_type(money[:kept])
    assert _documents(folder, MONTHLY) == (
        by_type["assessment_due"],
        by_type["payment_received"],
        by_type["vendor_invoice_received"],
    )
    assert not (folder / REPLAY_REPORT_FILE).exists()


@pytest.mark.django_db
def test_replay_refuses_what_it_cannot_read(folder: Path, tmp_path: Path) -> None:
    """A missing or unparseable file prints its path and exits 1 with
    nothing changed, and so does an association that is not in the world, a
    ledger set up by another call, and a batch size below 1."""
    counts = _counts(folder)

    def refused(directory: Path, *flags: str, association: str = MONTHLY) -> str:
        ran = replay(directory, association, *flags)
        assert ran.exit_code == 1, ran.output
        return ran.output

    for number, name in enumerate((WORLD_FILE, ID_MAP_FILE, EVENTS_FILE)):
        missing = copy_dir(folder, tmp_path / f"missing-{number}")
        (missing / name).unlink()
        assert str(missing / name) in refused(missing)
    for number, name in enumerate((WORLD_FILE, ID_MAP_FILE, REPLAY_REPORT_FILE)):
        broken = copy_dir(folder, tmp_path / f"broken-{number}")
        (broken / name).write_text("not json")
        output = refused(broken)
        assert str(broken / name) in output and "does not parse" in output
    assert refused(folder, association="assoc-999") == (
        "assoc-999 is not an association of this world"
    )
    assert "batch size" in refused(folder, "--batch-size", "0")
    assert _counts(folder) == counts
    assert not (folder / REPLAY_REPORT_FILE).exists()

    # A line of the event file that is not JSON stops the replay where it
    # is met: the set-up is kept and the batch is not.
    garbled = copy_dir(folder, tmp_path / "garbled")
    lines = (garbled / EVENTS_FILE).read_text().splitlines(keepends=True)
    first = next(n for n, line in enumerate(lines) if f'"{MONTHLY}"' in line)
    lines.insert(first + 3, f'{{"association":"{MONTHLY}",\n')
    (garbled / EVENTS_FILE).write_text("".join(lines))
    output = refused(garbled)
    assert f"{garbled / EVENTS_FILE} does not parse at line {first + 4}" in output
    assert _documents(folder, MONTHLY) == (0, 0, 0)

    # A ledger another call set up: the replay's own set-up is refused.
    executed(
        "set_up_ledger",
        {
            "association_id": str(_association_id(folder, QUARTERLY)),
            "first_period": "2025-01",
            "opening_operating_cash_cents": 0,
            "opening_reserve_cash_cents": 0,
        },
        Actor.system(_company(folder)),
    )
    assert refused(folder, association=QUARTERLY) == (
        f"set_up_ledger: {QUARTERLY} ended rejected_invalid (already_set_up)"
    )


# --- L4-12a: later months do not disturb a closed one ---------------------------


@pytest.mark.django_db
def test_commands_dated_later_leave_a_verified_month_verified(
    folder: Path, small_world: Written
) -> None:
    """After January is replayed, closed and verified, one `bill_assessment`
    and one `record_owner_payment` dated in February are run; `verify_ledger`
    for January still exits 0."""
    _closed_and_verified(folder, MONTHLY)
    ids = read_id_map(folder)
    want = oracle.expected(
        small_world.world,
        small_world.events,
        MONTHLY,
        datetime.date(2025, 1, 31),
    )
    # A unit that ends January in credit is billed, which uses its credit;
    # a unit that ends it owing pays, which settles January's charge.
    in_credit = next(unit for unit, b in want.unit_balances.items() if b < 0)
    owing = next(unit for unit, b in want.unit_balances.items() if b > 0)
    system = Actor.system(_company(folder))
    set_company(_company(folder))
    billed = executed(
        "bill_assessment",
        {
            "unit_id": ids["units"][in_credit],
            "period_label": "2025-02",
            "due_date": "2025-02-01",
            "amount_cents": 20_000,
            "reserve_cents": 5_000,
        },
        system,
    )
    paid = executed(
        "record_owner_payment",
        {
            "unit_id": ids["units"][owing],
            "received_date": "2025-02-03",
            "amount_cents": want.unit_balances[owing],
            "method": "check",
            "reference": None,
        },
        system,
    )
    assert billed["applied_cents"] > 0 and paid["applied_cents"] > 0
    assert JournalEntry.objects.filter(entry_date__gt="2025-01-31").count() >= 2

    checked = verify_ledger(folder, MONTHLY)
    assert checked.exit_code == 0, checked.output
    assert "FAILED" not in checked.output


# --- L4-13: the check can fail --------------------------------------------------


def _amount_changed(
    folder: Path, tmp_path: Path, small_world: Written
) -> tuple[Path, set[str]]:
    """One payment's amount is changed by a cent in a copy of events.jsonl,
    after the replay and the close."""
    _closed_and_verified(folder, MONTHLY)
    changed = copy_dir(folder, tmp_path / "changed")
    events = read_events(changed)
    payment = next(
        event
        for event in money_events(events, MONTHLY)
        if event["type"] == "payment_received"
    )
    payment["amount_cents"] += 1
    write_events(changed, events)
    # Since M1 child 7 the books' balance of the operating account is also
    # one of the four figures of its reconciliation.
    return changed, {
        "1000 operating_cash",
        "payments",
        "operating reconciliation of 2025-01",
    }


def _entry_added(
    folder: Path, tmp_path: Path, small_world: Written
) -> tuple[Path, set[str]]:
    """One balanced entry (debit `operating_cash`, credit
    `operating_assessment_revenue`) is added by raw SQL before the close."""
    assert replay(folder, MONTHLY).exit_code == 0
    set_company(_company(folder))
    books = books_of(_association_id(folder, MONTHLY))
    entry_id = insert_entry(books, "2025-01-15", 2)
    insert_line(books, entry_id, 1, "operating_cash", 500)
    insert_line(books, entry_id, 2, "operating_assessment_revenue", -500)
    check_constraints_now()
    # The ledger's own checks see nothing wrong with it: the bank accounts
    # reconcile, with the 500 cents as a deposit that has not reached the
    # bank, and the month closes.
    reconciled = reconcile_month(folder, MONTHLY)
    assert reconciled.exit_code == 0, reconciled.output
    closed = close_month(folder, MONTHLY)
    assert closed.exit_code == 0, closed.output
    # The books' balance and the deposits in transit are two of the four
    # figures of the operating account's reconciliation.
    return folder, {
        "1000 operating_cash",
        "4000 operating_assessment_revenue",
        "operating reconciliation of 2025-01",
    }


def _units_exchanged(
    folder: Path, tmp_path: Path, small_world: Written
) -> tuple[Path, set[str]]:
    """The replay is run with two units' ids exchanged in a copy of
    id-map.json, and `verify_ledger` is then run with the true one."""
    payments: dict[str, list[tuple[str, int, str]]] = {}
    for event in money_events(small_world.events, MONTHLY):
        if event["type"] == "payment_received":
            payments.setdefault(event["unit"], []).append(
                (event["date"], event["amount_cents"], event["method"])
            )
    want = oracle.expected(
        small_world.world, small_world.events, MONTHLY, datetime.date(2025, 1, 31)
    )
    # Two units whose payments through the month end differ in date, amount
    # or method: one that ends the month owing and one that ends it in
    # credit, so that what each owes and what each has in credit differ too.
    first = next(unit for unit, b in want.unit_balances.items() if b > 0)
    second = next(unit for unit, b in want.unit_balances.items() if b < 0)
    assert payments.get(first, []) != payments[second]
    exchanged = copy_dir(folder, tmp_path / "exchanged")
    ids = read_id_map(exchanged)
    ids["units"][first], ids["units"][second] = (
        ids["units"][second],
        ids["units"][first],
    )
    write_json(exchanged / ID_MAP_FILE, ids)
    assert replay(exchanged, MONTHLY).exit_code == 0
    assert reconcile_month(exchanged, MONTHLY).exit_code == 0
    closed = close_month(exchanged, MONTHLY)
    assert closed.exit_code == 0, closed.output
    # With the map the replay used, everything agrees.
    assert verify_ledger(exchanged, MONTHLY).exit_code == 0
    return folder, {"payments", "receivable by unit", "prepaid by unit"}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "difference", [_amount_changed, _entry_added, _units_exchanged]
)
def test_verify_ledger_can_fail(
    difference: Callable[[Path, Path, Written], tuple[Path, set[str]]],
    folder: Path,
    tmp_path: Path,
    small_world: Written,
) -> None:
    """protects=the oracle check is able to fail, including when every
    account total is right;
    fails_when=a changed event amount, an extra balanced entry, or
    transactions recorded against the wrong unit pass `verify_ledger`;
    no_claim=three kinds of difference only.
    """
    checked_dir, must_fail = difference(folder, tmp_path, small_world)

    checked = verify_ledger(checked_dir, MONTHLY)

    assert checked.exit_code == 1, checked.output
    failed = set(failed_checks(checked.output))
    assert must_fail <= failed, checked.output
    by_unit = {"payments", "receivable by unit", "prepaid by unit"}
    if difference is _units_exchanged:
        # Every account total is right, the month is closed and the
        # ledger's own checks pass: the comparisons unit by unit fail, all
        # three of them, and nothing else does.
        assert failed == by_unit == must_fail
        ok = [line for line in checked.output.splitlines() if line.startswith("ok ")]
        assert len(ok) == CHECKS_PRINTED - len(failed)
        assert sum(1 for line in ok if line[8:12].isdigit()) == 26
    elif difference is _entry_added:
        assert failed == must_fail
    else:
        # The cash, the unit's own balance and the two control accounts
        # that balance is part of.
        assert failed <= (
            must_fail
            | by_unit
            | {"1200 assessments_receivable", "2100 prepaid_assessments"}
        )
    assert f"{len(failed)} of {CHECKS_PRINTED} checks failed" in checked.output


@pytest.mark.django_db
def test_verify_ledger_fails_on_each_thing_it_compares(
    folder: Path, tmp_path: Path
) -> None:
    """Each list and each comparison by unit or vendor fails on its own: a
    changed invoice fails the bills and that vendor's payable, a changed
    assessment the charges, a stored balance that is not what the lines give
    the stored balances, and a month, a file or an association that is not
    there ends with exit 1."""
    _closed_and_verified(folder, MONTHLY)

    def failed_with(change: Callable[[list[Json]], None]) -> set[str]:
        changed = copy_dir(
            folder, tmp_path / f"changed-{len(list(tmp_path.iterdir()))}"
        )
        events = read_events(changed)
        change(money_events(events, MONTHLY))
        write_events(changed, events)
        checked = verify_ledger(changed, MONTHLY)
        assert checked.exit_code == 1
        return set(failed_checks(checked.output))

    def of_type(events: list[Json], kind: str) -> Json:
        return next(event for event in events if event["type"] == kind)

    def invoice_amount(events: list[Json]) -> None:
        of_type(events, "vendor_invoice_received")["amount_cents"] += 1

    def invoice_number(events: list[Json]) -> None:
        of_type(events, "vendor_invoice_received")["invoice_number"] += "-X"

    def charge_label(events: list[Json]) -> None:
        of_type(events, "assessment_due")["period"] = "2025-Q1"

    def reserve_share(events: list[Json]) -> None:
        of_type(events, "assessment_due")["reserve_cents"] += 1

    def payment_method(events: list[Json]) -> None:
        payment = of_type(events, "payment_received")
        payment["method"] = "card" if payment["method"] != "card" else "ach"

    def one_event_fewer(events: list[Json]) -> None:
        of_type(events, "payment_received")["date"] = "2025-02-01"

    invoice = of_type(
        money_events(read_events(folder), MONTHLY), "vendor_invoice_received"
    )
    assert failed_with(invoice_amount) == {
        (
            "2000 operating_payable"
            if invoice["fund"] == "operating"
            else "2500 reserve_payable"
        ),
        f"{_code(invoice['trade'])} expense_{invoice['trade']}",
        "bills",
        "payable by vendor",
    }
    assert failed_with(invoice_number) == {"bills"}
    assert failed_with(charge_label) == {"charges"}
    assert failed_with(reserve_share) == {
        "1900 due_from_operating",
        "2900 due_to_reserve",
        "4000 operating_assessment_revenue",
        "4500 reserve_assessment_revenue",
        "charges",
    }
    assert failed_with(payment_method) == {"payments"}
    assert "payments" in failed_with(one_event_fewer)

    # A month that is not there, a period that is not a month, and files
    # and associations that are not there.
    missing = verify_ledger(folder, MONTHLY, period="2026-01")
    assert missing.exit_code == 1
    assert "period 2026-01" in failed_checks(missing.output)
    assert "expected closed, found no such period" in missing.output
    assert verify_ledger(folder, MONTHLY, period="2025-13").exit_code == 1
    assert verify_ledger(folder, MONTHLY, period="2025-1").exit_code == 1
    assert verify_ledger(folder, "assoc-999").exit_code == 1
    for number, name in enumerate((WORLD_FILE, ID_MAP_FILE, EVENTS_FILE)):
        gone = copy_dir(folder, tmp_path / f"gone-{number}")
        (gone / name).unlink()
        ran = verify_ledger(gone, MONTHLY)
        assert ran.exit_code == 1 and str(gone / name) in ran.output
    # A month that is open, in an association with a ledger.
    assert "period 2025-02" in failed_checks(
        verify_ledger(folder, MONTHLY, period="2025-02").output
    )


def _code(trade: str) -> str:
    """The account code of a trade's expense account, from the chart in
    docs/specs/m1-ledger.md."""
    return {
        "landscaping": "6100",
        "pool": "6110",
        "janitorial": "6120",
        "pest_control": "6130",
        "plumbing": "6200",
        "electrical": "6210",
        "hvac": "6220",
        "general_handyman": "6230",
        "tree_service": "6240",
        "roofing": "7100",
        "painting": "7200",
        "paving": "7300",
    }[trade]


@pytest.mark.django_db
def test_verify_ledger_compares_the_stored_balances_with_the_lines(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A close that stored a figure the lines do not give fails the check of
    the stored balances and no other."""
    assert replay(folder, MONTHLY).exit_code == 0
    assert reconcile_month(folder, MONTHLY).exit_code == 0
    real = close_period.period_figures

    def one_cent_off(period: Period) -> dict[UUID, tuple[int, int, int]]:
        figures = real(period)
        books = books_of(period.association_id)
        cash, revenue = (
            books.accounts[role].id
            for role in ("operating_cash", "operating_assessment_revenue")
        )
        # A cent more debited to cash and credited to revenue: still in
        # balance, and not what the lines give.
        figures[cash] = (figures[cash][0], figures[cash][1] + 1, figures[cash][2])
        figures[revenue] = (
            figures[revenue][0],
            figures[revenue][1],
            figures[revenue][2] + 1,
        )
        return figures

    with monkeypatch.context() as patch:
        patch.setattr(close_period, "period_figures", one_cent_off)
        closed = close_month(folder, MONTHLY)
    assert closed.exit_code == 0, closed.output
    assert PeriodBalance.objects.count() == 26

    checked = verify_ledger(folder, MONTHLY)
    assert checked.exit_code == 1
    assert failed_checks(checked.output) == [
        "stored balances of 2025-01 against the lines"
    ]


# --- close_month ----------------------------------------------------------------


@pytest.mark.django_db
def test_close_month_exits_1_unless_the_month_closes(folder: Path) -> None:
    """`close_month` exits 1 and names the outcome when the association has
    no ledger, an earlier month is open, the period is not a month or the
    association is not in the world; it runs `close_period` as the system
    actor under the key `world:<seed>:<scale>:close_period:<association>:
    <period>`."""
    no_ledger = close_month(folder, MONTHLY)
    assert no_ledger.exit_code == 1
    assert no_ledger.output == (
        f"close_period: {MONTHLY} 2025-01 ended rejected_invalid (no_period): no_period"
    )
    assert replay(folder, MONTHLY).exit_code == 0
    out_of_order = close_month(folder, MONTHLY, "2025-02")
    assert out_of_order.exit_code == 1
    assert "rejected_invalid (earlier_period_open)" in out_of_order.output
    not_a_month = close_month(folder, MONTHLY, "2025-13")
    assert not_a_month.exit_code == 1
    assert "rejected_invalid (validation_error)" in not_a_month.output
    unknown = close_month(folder, "assoc-999")
    assert (unknown.exit_code, unknown.output) == (
        1,
        "assoc-999 is not an association of this world",
    )
    set_company(_company(folder))
    assert not Period.objects.filter(status="closed").exists()

    # Since M1 child 7 the month's bank accounts are reconciled first.
    assert reconcile_month(folder, MONTHLY).exit_code == 0
    closed = close_month(folder, MONTHLY)
    assert closed.exit_code == 0, closed.output
    period = Period.objects.get(status="closed")
    assert (period.closed_by_type, period.closed_by_id) == ("system", None)
    assert f"period {period.id}, 26 balances" in closed.output
    stored = CommandResult.objects.get(command_name="close_period")
    assert stored.idempotency_key == "world:1:small:close_period:assoc-001:2025-01"
    assert (stored.actor_type, stored.actor_id) == ("system", None)


# --- The files -------------------------------------------------------------------


def test_a_new_world_deletes_the_replay_report(tmp_path: Path) -> None:
    """`generate_world` deletes replay-report.json when it deletes the
    loader's two files, and `SIDE_FILES` names the three."""
    assert generator.SIDE_FILES == (*LOADER_FILES, "replay-report.json")
    assert replay_module.REPLAY_REPORT_FILE == REPLAY_REPORT_FILE
    assert generator.LOADER_FILES == ("id-map.json", "load-report.json")
    for name in generator.SIDE_FILES:
        (tmp_path / name).write_text("[]")
    (tmp_path / "notes.txt").write_text("kept")

    generator.write_world(tmp_path, 1, "small")

    assert sorted(path.name for path in tmp_path.iterdir()) == [
        EVENTS_FILE,
        "notes.txt",
        WORLD_FILE,
    ]


def test_the_replay_records_exactly_the_six_money_events() -> None:
    """The replay has a command for the six money events and no other."""
    assert set(replay_module.EVENT_COMMANDS) == set(MONEY_TYPES)
    assert replay_module.EVENT_COMMANDS == {
        "assessment_due": "bill_assessment",
        "payment_received": "record_owner_payment",
        "vendor_invoice_received": "record_vendor_invoice",
        "vendor_bill_approved": "approve_vendor_bill",
        "vendor_payment_issued": "pay_vendor_bill",
        "reserve_transfer": "transfer_between_funds",
    }
    assert replay_module.DEFAULT_BATCH_SIZE == 500
    assert replay_module.FIRST_PERIOD == "2025-01"


# --- L6-17: three associations approve, pay, close and agree -------------------

ASSOCIATIONS = (MONTHLY, ANNUAL, QUARTERLY)
JANUARY = datetime.date(2025, 1, 31)
FEBRUARY = "2025-02-28"
CASH_AND_PAYABLE = (
    "operating_cash",
    "reserve_cash",
    "operating_payable",
    "reserve_payable",
)


def _of_type(events: list[Json], kind: str) -> list[Json]:
    return [event for event in events if event["type"] == kind]


@pytest.mark.django_db
def test_small_world_payments_agree(folder: Path, small_world: Written) -> None:
    """protects=approvals and payments replayed for a month agree with an
    independent calculation, bill by bill and vendor by vendor, with the
    right person recorded;
    fails_when=any document, balance or staff member differs from the
    oracle;
    no_claim=seed 1, small scale, January 2025 only.
    """
    world, events = small_world.world, small_world.events
    ids = read_id_map(folder)
    role_of = {entry["key"]: entry["role"] for entry in world["staff"]}
    manager_of = {
        entry["association"]: entry["staff"] for entry in world["staff_assignments"]
    }
    methods: set[str] = set()

    for key in ASSOCIATIONS:
        ran = replay(folder, key)
        assert ran.exit_code == 0, ran.output
        reconciled = reconcile_month(folder, key)
        assert reconciled.exit_code == 0, reconciled.output
        closed = close_month(folder, key)
        assert closed.exit_code == 0, closed.output
        checked = verify_ledger(folder, key, "--max-seconds", "30")
        assert checked.exit_code == 0, checked.output

        want = oracle.expected(world, events, key, JANUARY)
        # The month holds bills in each state: open, approved, and paid.
        assert 0 < len(want.vendor_payments) < len(want.approvals) < len(want.bills)
        printed = checked.output.splitlines()
        assert f"ok      approvals: {len(want.approvals)} rows" in printed
        assert f"ok      vendor payments: {len(want.vendor_payments)} rows" in printed

        set_company(_company(folder))
        scope = {"association_id": UUID(ids["associations"][key])}

        # Bill by bill: each approval on its event's date, by the staff
        # member the event names, who manages this association.
        assert sorted(
            VendorBillApproval.objects.filter(**scope).values_list(
                "bill__vendor_id",
                "bill__invoice_number",
                "approved_on",
                "approved_by_type",
                "approved_by_id",
            )
        ) == sorted(
            (
                UUID(ids["vendors"][vendor]),
                number,
                datetime.date.fromisoformat(dated),
                "staff",
                UUID(ids["staff"][approved_by]),
            )
            for vendor, number, dated, approved_by in want.approvals
        )
        approver_of = {
            (vendor, number): approved_by
            for vendor, number, _, approved_by in want.approvals
        }
        assert set(approver_of.values()) == {manager_of[key]}
        assert role_of[manager_of[key]] == "manager"

        # Bill by bill: each payment on its event's date, for the bill's
        # amount, by its method, out of its account, by the staff member the
        # event names, who did not approve the bill and whose role may pay.
        assert sorted(
            VendorPayment.objects.filter(**scope).values_list(
                "vendor_id",
                "bill__invoice_number",
                "paid_date",
                "amount_cents",
                "method",
                "check_number",
                "reference",
                "cash_account__role",
                "paid_by_type",
                "paid_by_id",
                "bill__vendor_id",
                "bill__amount_cents",
            )
        ) == sorted(
            (
                UUID(ids["vendors"][vendor]),
                number,
                datetime.date.fromisoformat(dated),
                cents,
                method,
                check_number,
                reference,
                f"{account}_cash",
                "staff",
                UUID(ids["staff"][paid_by]),
                UUID(ids["vendors"][vendor]),
                cents,
            )
            for (
                vendor,
                number,
                dated,
                cents,
                method,
                check_number,
                reference,
                account,
                paid_by,
            ) in want.vendor_payments
        )
        for vendor, number, *_, paid_by in want.vendor_payments:
            assert paid_by != approver_of[vendor, number]
            assert role_of[paid_by] in ("accountant", "admin")
            staff = StaffUser.objects.get(pk=ids["staff"][paid_by])
            assert staff.role == role_of[paid_by]
        methods |= {row[4] for row in want.vendor_payments}

        # Each payment is one entry of two lines on its date: the amount off
        # what the fund owes that vendor, and out of that fund's cash.
        assert sorted(
            JournalLine.objects.filter(
                entry__kind="vendor_payment", **scope
            ).values_list(
                "entry__vendorpayment__bill__invoice_number",
                "entry__entry_date",
                "account__role",
                "amount_cents",
                "vendor_id",
            )
        ) == sorted(
            line
            for vendor, number, dated, cents, *_, account, _ in want.vendor_payments
            for line in (
                (
                    number,
                    datetime.date.fromisoformat(dated),
                    f"{account}_cash",
                    -cents,
                    None,
                ),
                (
                    number,
                    datetime.date.fromisoformat(dated),
                    f"{account}_payable",
                    cents,
                    UUID(ids["vendors"][vendor]),
                ),
            )
        )
        assert JournalEntry.objects.filter(
            kind="vendor_payment", **scope
        ).count() == len(want.vendor_payments)

        # Vendor by vendor: what the journal says each is owed, the paid
        # ones at nothing.
        owed = {
            vendor_id: -int(total)
            for vendor_id, total in JournalLine.objects.filter(
                account__role__in=("operating_payable", "reserve_payable"), **scope
            )
            .values_list("vendor_id")
            .annotate(total=Sum("amount_cents"))
        }
        assert owed == {
            UUID(ids["vendors"][vendor]): cents
            for vendor, cents in want.vendor_payables.items()
        }
        assert 0 in owed.values() and max(owed.values()) > 0

        # The cash and the payables of both funds.
        balances = dict.fromkeys(CASH_AND_PAYABLE, 0)
        for role, total in (
            JournalLine.objects.filter(account__role__in=CASH_AND_PAYABLE, **scope)
            .values_list("account__role")
            .annotate(total=Sum("amount_cents"))
        ):
            balances[role] = int(total)
        assert balances == {role: want.balances[role] for role in CASH_AND_PAYABLE}
        assert sum(row[3] for row in want.vendor_payments) > 0

    # Both ways of paying a vendor were replayed.
    assert methods == {"check", "ach"}


@pytest.mark.django_db
def test_a_second_replay_of_payments_executes_nothing_and_february_leaves_january(
    folder: Path, small_world: Written
) -> None:
    """For each of the three associations a second replay of January
    executes nothing and changes no row. After February is replayed as
    well, with approvals and payments of January's bills among its
    commands, `verify_ledger` for January still exits 0, and February
    closes and verifies too."""
    events = small_world.events
    for key in ASSOCIATIONS:
        _closed_and_verified(folder, key)
    set_company(_company(folder))
    counts, rows = table_counts(), table_rows()

    for number, key in enumerate(ASSOCIATIONS, start=1):
        issued = SET_UP_COMMANDS + len(money_events(events, key))
        second = replay(folder, key)
        assert second.exit_code == 0, second.output
        assert (
            f"run {3 + number} for {key} through 2025-01-31 issued {issued} "
            f"commands, executed 0, replayed {issued}"
        ) in second.output
        replayed = verify_ledger(folder, key, "--expect-replay")
        assert replayed.exit_code == 0, replayed.output
        assert f"all {CHECKS_PRINTED + 3} checks hold" in replayed.output
    set_company(_company(folder))
    assert table_counts() == counts
    assert table_rows() == rows

    for key in ASSOCIATIONS:
        january = money_events(events, key)
        both = money_events(events, key, through=FEBRUARY)
        later = replay(folder, key, through=FEBRUARY)
        assert later.exit_code == 0, later.output
        assert (
            f"through {FEBRUARY} issued {SET_UP_COMMANDS + len(both)} commands, "
            f"executed {len(both) - len(january)}, replayed "
            f"{SET_UP_COMMANDS + len(january)}"
        ) in later.output
        in_february = both[len(january) :]
        assert _of_type(in_february, "vendor_bill_approved")
        assert _of_type(in_february, "vendor_payment_issued")

    # February approved and paid bills that January invoiced, and paid
    # bills that January approved.
    set_company(_company(folder))
    after = {"approved_on__gt": JANUARY, "bill__invoice_date__lte": JANUARY}
    assert VendorBillApproval.objects.filter(**after).count() > 2
    paid_after = VendorPayment.objects.filter(paid_date__gt=JANUARY)
    assert paid_after.filter(bill__invoice_date__lte=JANUARY).count() > 2
    assert (
        paid_after.filter(bill__vendorbillapproval__approved_on__lte=JANUARY).count()
        > 2
    )

    for key in ASSOCIATIONS:
        checked = verify_ledger(folder, key)
        assert checked.exit_code == 0, checked.output
        assert "FAILED" not in checked.output
        assert f"{key} 2025-01: all {CHECKS_PRINTED} checks hold" in checked.output

        reconciled = reconcile_month(folder, key, "2025-02")
        assert reconciled.exit_code == 0, reconciled.output
        closed = close_month(folder, key, "2025-02")
        assert closed.exit_code == 0, closed.output
        february = verify_ledger(folder, key, period="2025-02")
        assert february.exit_code == 0, february.output


# --- L6-18: the check can fail on a payment ------------------------------------


def _account_changed(
    folder: Path, tmp_path: Path, small_world: Written
) -> tuple[Path, set[str]]:
    """One payment's `account` is changed from `operating` to `reserve` in a
    copy of events.jsonl, after the replay and the close."""
    _closed_and_verified(folder, MONTHLY)
    changed = copy_dir(folder, tmp_path / "changed")
    events = read_events(changed)
    payment = _of_type(money_events(events, MONTHLY), "vendor_payment_issued")[0]
    assert payment["account"] == "operating"
    payment["account"] = "reserve"
    write_events(changed, events)
    # Since M1 child 7 the bank's side differs with it. The books' balance
    # of each account is one of the four figures of its reconciliation. And
    # the payment, which reached the bank on the operating account, is one
    # the file now says left the reserve account, where no line of the bank
    # holds it: it is outstanding there.
    return changed, {
        "1000 operating_cash",
        "1500 reserve_cash",
        "2000 operating_payable",
        "2500 reserve_payable",
        "vendor payments",
        "operating reconciliation of 2025-01",
        "reserve reconciliation of 2025-01",
        "reserve outstanding payments",
    }


def _vendors_exchanged(
    folder: Path, tmp_path: Path, small_world: Written
) -> tuple[Path, set[str]]:
    """The replay is run with two vendors' ids exchanged in a copy of
    id-map.json, and `verify_ledger` is then run with the true one."""
    want = oracle.expected(small_world.world, small_world.events, MONTHLY, JANUARY)
    paid = {row[0] for row in want.vendor_payments}
    approved = {row[0] for row in want.approvals}
    # A vendor that was paid in January, and one with an approved bill that
    # was not: their bills, approvals, payments and what each is owed all
    # differ.
    first = min(paid)
    second = min(approved - paid)
    assert want.vendor_payables[first] != want.vendor_payables[second]
    exchanged = copy_dir(folder, tmp_path / "exchanged")
    ids = read_id_map(exchanged)
    ids["vendors"][first], ids["vendors"][second] = (
        ids["vendors"][second],
        ids["vendors"][first],
    )
    write_json(exchanged / ID_MAP_FILE, ids)
    assert replay(exchanged, MONTHLY).exit_code == 0
    assert reconcile_month(exchanged, MONTHLY).exit_code == 0
    closed = close_month(exchanged, MONTHLY)
    assert closed.exit_code == 0, closed.output
    # With the map the replay used, everything agrees.
    assert verify_ledger(exchanged, MONTHLY).exit_code == 0
    return folder, {"bills", "approvals", "vendor payments", "payable by vendor"}


@pytest.mark.django_db
@pytest.mark.parametrize("difference", [_account_changed, _vendors_exchanged])
def test_verify_ledger_can_fail_on_payments(
    difference: Callable[[Path, Path, Written], tuple[Path, set[str]]],
    folder: Path,
    tmp_path: Path,
    small_world: Written,
) -> None:
    """`verify_ledger` exits 1 when a payment's `account` is changed in a
    copy of events.jsonl after the replay, and when two vendors' ids are
    exchanged in a copy of id-map.json before the replay and the true file
    is used to verify. Exactly the checks that the difference touches fail:
    with the vendors exchanged every account total is right, and the lists
    and the comparison vendor by vendor fail."""
    checked_dir, must_fail = difference(folder, tmp_path, small_world)

    checked = verify_ledger(checked_dir, MONTHLY)

    assert checked.exit_code == 1, checked.output
    assert set(failed_checks(checked.output)) == must_fail, checked.output
    assert f"{len(must_fail)} of {CHECKS_PRINTED} checks failed" in checked.output
    ok = [line for line in checked.output.splitlines() if line.startswith("ok ")]
    assert len(ok) == CHECKS_PRINTED - len(must_fail)


@pytest.mark.django_db
def test_verify_ledger_fails_on_each_part_of_an_approval_and_a_payment(
    folder: Path, tmp_path: Path
) -> None:
    """Each thing an approval or a payment holds is compared on its own: a
    changed approver or approval date fails the approvals and nothing else;
    a changed payer, payment date or check number fails the vendor payments
    and nothing else; a changed reference or method fails them and, since
    M1 child 7, the bank's side, where the payment is then one no line of
    the bank holds; a changed amount fails the vendor payments, the cash,
    the payable, that vendor's balance and the books' balance in the
    account's reconciliation; and an approval or a payment moved out of the
    month fails its list."""
    _closed_and_verified(folder, MONTHLY)

    def failed_with(change: Callable[[list[Json]], None]) -> set[str]:
        changed = copy_dir(
            folder, tmp_path / f"changed-{len(list(tmp_path.iterdir()))}"
        )
        events = read_events(changed)
        change(money_events(events, MONTHLY))
        write_events(changed, events)
        checked = verify_ledger(changed, MONTHLY)
        assert checked.exit_code == 1, checked.output
        return set(failed_checks(checked.output))

    def approval(events: list[Json]) -> Json:
        return _of_type(events, "vendor_bill_approved")[0]

    def payment(events: list[Json], method: str = "check") -> Json:
        return next(
            event
            for event in _of_type(events, "vendor_payment_issued")
            if event["method"] == method
        )

    def approver(events: list[Json]) -> None:
        approval(events)["approved_by"] = "staff-admin"

    def approval_date(events: list[Json]) -> None:
        approval(events)["date"] = "2025-01-31"

    def approval_next_month(events: list[Json]) -> None:
        approval(events)["date"] = "2025-02-01"

    def payer(events: list[Json]) -> None:
        payment(events)["paid_by"] = "staff-manager-1"

    def payment_date(events: list[Json]) -> None:
        payment(events)["date"] = "2025-01-31"

    def check_number(events: list[Json]) -> None:
        payment(events)["check_number"] += 1

    def reference(events: list[Json]) -> None:
        payment(events, "ach")["reference"] += "-X"

    def method(events: list[Json]) -> None:
        paid = payment(events)
        paid["method"], paid["reference"] = "ach", f"CHECK-{paid['check_number']}"
        paid["check_number"] = None

    def amount(events: list[Json]) -> None:
        payment(events)["amount_cents"] += 1

    def payment_next_month(events: list[Json]) -> None:
        payment(events)["date"] = "2025-02-01"

    for change in (approver, approval_date, approval_next_month):
        assert failed_with(change) == {"approvals"}, change.__name__
    # The check with the next number reached the bank as well, so the bank's
    # side is as it was.
    for change in (payer, payment_date, check_number):
        assert failed_with(change) == {"vendor payments"}, change.__name__
    # Under another reference, and as a bank transfer in place of a check,
    # the payment is one no line of the bank holds: the oracle counts it as
    # outstanding, and the books do not.
    for change in (reference, method):
        assert failed_with(change) == {
            "vendor payments",
            "operating reconciliation of 2025-01",
            "operating outstanding payments",
        }, change.__name__
    # The books' balance of the operating account is one of the four
    # figures of its reconciliation.
    money = {
        "1000 operating_cash",
        "2000 operating_payable",
        "vendor payments",
        "payable by vendor",
        "operating reconciliation of 2025-01",
    }
    assert failed_with(amount) == money
    assert failed_with(payment_next_month) == money

    # A staff key of the events that the loader never made ends with exit 1
    # and names the key.
    unknown = copy_dir(folder, tmp_path / "unknown")
    events = read_events(unknown)
    approval(money_events(events, MONTHLY))["approved_by"] = "staff-manager-9"
    write_events(unknown, events)
    ran = verify_ledger(unknown, MONTHLY)
    assert ran.exit_code == 1
    assert ran.output == (
        f"staff-manager-9 is not in {unknown / ID_MAP_FILE}; run load_world"
    )


# --- The replay stops on an approval or a payment it cannot place --------------


def _no_such_bill(events: list[Json], ids: Json) -> str:
    """An approval of an invoice number no bill has."""
    event = _nth(events, "vendor_bill_approved")
    event["invoice_number"] += "-X"
    return (
        f"vendor_bill_approved {event['seq']}: {MONTHLY} has no bill "
        f"{event['invoice_number']} from {event['vendor']}"
    )


def _no_such_vendor(events: list[Json], ids: Json) -> str:
    """A payment to a vendor key that is not in the id map."""
    event = _nth(events, "vendor_payment_issued")
    event["vendor"] = "vendor-999"
    return (
        f"vendor_payment_issued {event['seq']}: {MONTHLY} has no bill "
        f"{event['invoice_number']} from vendor-999"
    )


def _bill_of_another_vendor(events: list[Json], ids: Json) -> str:
    """An approval that names the right invoice number and another vendor
    of the same association, which holds no bill under that number."""
    event = _nth(events, "vendor_bill_approved")
    other = next(
        invoice["vendor"]
        for invoice in _of_type(
            money_events(events, MONTHLY), "vendor_invoice_received"
        )
        if invoice["vendor"] != event["vendor"]
    )
    event["vendor"] = other
    return (
        f"vendor_bill_approved {event['seq']}: {MONTHLY} has no bill "
        f"{event['invoice_number']} from {other}"
    )


def _bill_of_another_association(events: list[Json], ids: Json) -> str:
    """An approval that names a bill of another association, which the
    replay of that association has recorded."""
    other = _of_type(money_events(events, QUARTERLY), "vendor_invoice_received")[0]
    event = _nth(events, "vendor_bill_approved")
    event["vendor"], event["invoice_number"] = other["vendor"], other["invoice_number"]
    return (
        f"vendor_bill_approved {event['seq']}: {MONTHLY} has no bill "
        f"{other['invoice_number']} from {other['vendor']}"
    )


def _no_such_approver(events: list[Json], ids: Json) -> str:
    """An approval by a staff key that is not in the id map."""
    event = _nth(events, "vendor_bill_approved")
    event["approved_by"] = "staff-manager-9"
    return (
        f"vendor_bill_approved {event['seq']}: the staff key staff-manager-9 "
        "is not in id-map.json"
    )


def _no_such_payer(events: list[Json], ids: Json) -> str:
    """A payment by a staff key that is not in the id map."""
    event = _nth(events, "vendor_payment_issued")
    event["paid_by"] = "staff-accountant-9"
    return (
        f"vendor_payment_issued {event['seq']}: the staff key "
        "staff-accountant-9 is not in id-map.json"
    )


def _payer_is_no_one(events: list[Json], ids: Json) -> str:
    """A payment by a staff key whose id in the id map is no staff
    member's."""
    event = _nth(events, "vendor_payment_issued")
    event["paid_by"] = "staff-accountant-9"
    ids["staff"]["staff-accountant-9"] = str(uuid4())
    return (
        f"vendor_payment_issued {event['seq']}: id-map.json gives "
        "staff-accountant-9 an id that is no staff member's"
    )


def _payer_approved_it(events: list[Json], ids: Json) -> str:
    """A payment whose bill the payer approved: the command refuses it."""
    event = _nth(events, "vendor_payment_issued")
    approval = next(
        approved
        for approved in _of_type(events, "vendor_bill_approved")
        if (approved["vendor"], approved["invoice_number"])
        == (event["vendor"], event["invoice_number"])
    )
    approval["approved_by"] = event["paid_by"]
    return (
        f"vendor_payment_issued {event['seq']}: pay_vendor_bill ended "
        "rejected_invalid (same_person)"
    )


def _manager_pays(events: list[Json], ids: Json) -> str:
    """A payment by a manager, whose role may not pay."""
    event = _nth(events, "vendor_payment_issued")
    event["paid_by"] = "staff-manager-1"
    return (
        f"vendor_payment_issued {event['seq']}: pay_vendor_bill ended "
        "denied_permission (forbidden)"
    )


def _nth(events: list[Json], kind: str) -> Json:
    """An event of the month of `kind` that is neither in the first three
    batches of 50 nor the first of its batch, so that commands of its own
    batch run before it."""
    money = money_events(events, MONTHLY)
    return next(
        event
        for index, event in enumerate(money)
        if event["type"] == kind and index >= 150 and index % 50 != 0
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "damage",
    [
        _no_such_bill,
        _no_such_vendor,
        _bill_of_another_vendor,
        _bill_of_another_association,
        _no_such_approver,
        _no_such_payer,
        _payer_is_no_one,
        _payer_approved_it,
        _manager_pays,
    ],
)
def test_replay_stops_on_an_approval_or_a_payment_it_cannot_place(
    damage: Callable[[list[Json], Json], str], folder: Path
) -> None:
    """With `--batch-size 50`: a bill that cannot be found, a staff key that
    is not in the id map or names no staff member, and a payment the command
    refuses each make `replay_events` exit 1 with exactly one line that
    names the event type and its `seq`. No command of the batch that held
    the event is kept, every batch before it is, and no report is
    written."""
    # The other association's bills are in the database, under its own id.
    assert replay(folder, QUARTERLY).exit_code == 0
    (folder / REPLAY_REPORT_FILE).unlink()
    events = read_events(folder)
    ids = read_id_map(folder)
    message = damage(events, ids)
    write_events(folder, events)
    write_json(folder / ID_MAP_FILE, ids)
    money = money_events(events, MONTHLY)
    seq = int(message.split(":")[0].split()[1])
    kind = message.split()[0]
    position = next(
        index
        for index, event in enumerate(money)
        if (event["type"], event["seq"]) == (kind, seq)
    )
    kept = 50 * (position // 50)
    assert kept >= 150 and position > kept
    set_company(_company(folder))
    before = table_counts()

    ran = replay(folder, MONTHLY, "--batch-size", "50")

    assert ran.exit_code == 1
    assert ran.output == message
    # The set-up and every batch before the event's; nothing of its own.
    set_company(_company(folder))
    after = table_counts()
    assert after["command_result"] == before["command_result"] + SET_UP_COMMANDS + kept
    assert after["audit_entry"] == before["audit_entry"] + SET_UP_COMMANDS + kept
    recorded = {
        kind: len(_of_type(money[:kept], kind))
        for kind in ("vendor_bill_approved", "vendor_payment_issued")
    }
    scope = {"association_id": UUID(ids["associations"][MONTHLY])}
    assert (
        VendorBillApproval.objects.filter(**scope).count()
        == (recorded["vendor_bill_approved"])
    )
    assert (
        VendorPayment.objects.filter(**scope).count()
        == (recorded["vendor_payment_issued"])
    )
    assert VendorBill.objects.filter(**scope).count() == len(
        _of_type(money[:kept], "vendor_invoice_received")
    )
    assert not (folder / REPLAY_REPORT_FILE).exists()
