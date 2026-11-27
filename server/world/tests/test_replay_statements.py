"""The statements of a replayed world at small scale: the world's budget
adopted, two months verified against the second oracle for monthly, annual
and quarterly billing, and `verify_statements` shown able to fail (L8-17
and L8-18 of docs/specs/m1-8-budgets-statements.md)."""

import datetime
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from actions.models import CommandResult
from actions.tests.world import table_counts, table_rows
from audit.models import AuditEntry
from ledger import statements
from ledger.models import Account, Budget, BudgetLine, Period
from ledger.tests.books import books_of
from ledger.tests.budgeting import raw_budget
from tenancy.context import set_company
from world.budget import world_budget
from world.loader import ID_MAP_FILE, write_json
from world.management.commands import verify_statements as verifier
from world.oracle_statements import expected_statements
from world.tests.conftest import Written
from world.tests.loading import (
    Json,
    Ran,
    read_id_map,
    read_world,
    run,
    write_world_file,
)
from world.tests.replaying import (
    close_month,
    copy_dir,
    failed_checks,
    loaded_dir,
    read_events,
    read_replay_report,
    reconcile_month,
    replay,
    write_events,
)

# The monthly association of seed 1 at small scale, and its neighbours.
MONTHLY, ANNUAL, QUARTERLY = "assoc-001", "assoc-002", "assoc-003"
ASSOCIATIONS = (MONTHLY, ANNUAL, QUARTERLY)
# The two months, each with the day a replay goes through.
MONTHS = (("2025-01", "2025-01-31"), ("2025-02", "2025-02-28"))
# How many checks `verify_statements` prints: that each of the four
# statements is there; the income statement's fiscal year, accounts, funds
# and three rows of totals for each of two funds; the balance sheet's
# accounts and funds, and for each fund its totals and that it is in
# balance; the owners' rows, totals, counts, control accounts and agreement
# with the books; the vendors' funds and for each fund its rows, totals,
# payable account and agreement with the books; and the budget, its lines
# and the ledger's check of its budgets.
CHECKS_PRINTED = 4 + (3 + 2 * 3) + (2 + 2 * 2) + 5 + (1 + 2 * 4) + 3
# The nine trades the operating fund pays, written out here and not
# imported.
OPERATING_TRADES = (
    "landscaping",
    "pool",
    "janitorial",
    "pest_control",
    "plumbing",
    "electrical",
    "hvac",
    "general_handyman",
    "tree_service",
)


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own."""
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    return loaded_dir(world_dir, small_world)


def adopt_world_budget(
    folder: Path, association: str, *flags: str, year: int = 2025
) -> Ran:
    return run(
        "adopt_world_budget",
        folder,
        "--association",
        association,
        "--year",
        str(year),
        *flags,
    )


def verify_statements(
    folder: Path, association: str, *flags: str, period: str = "2025-01"
) -> Ran:
    return run(
        "verify_statements",
        folder,
        "--association",
        association,
        "--period",
        period,
        *flags,
    )


def _ok(ran: Ran) -> str:
    assert ran.exit_code == 0, ran.output
    return ran.output


def _company(folder: Path) -> UUID:
    return UUID(read_id_map(folder)["company"])


def _association_id(folder: Path, key: str) -> UUID:
    return UUID(read_id_map(folder)["associations"][key])


def _month_replayed(
    folder: Path, key: str, period: str = "2025-01", through: str = "2025-01-31"
) -> None:
    """One month of one association replayed, reconciled and closed."""
    _ok(replay(folder, key, through=through))
    _ok(reconcile_month(folder, key, period))
    _ok(close_month(folder, key, period))


# --- L8-17: two months, three associations --------------------------------------


@pytest.mark.django_db
def test_small_world_statements_agree(folder: Path, small_world: Written) -> None:
    """protects=the statements of a replayed month agree with an
    independent calculation, figure by figure;
    fails_when=any figure differs from the second oracle, or a changed
    input goes unnoticed;
    no_claim=seed 1, small scale, two months.
    """
    world = small_world.world
    frequencies = {
        entry["key"]: entry["assessment_frequency"] for entry in world["associations"]
    }
    assert frequencies == {MONTHLY: "monthly", ANNUAL: "annual", QUARTERLY: "quarterly"}

    for key in ASSOCIATIONS:
        association_id = _association_id(folder, key)
        _month_replayed(folder, key)
        # The budget is adopted once, and a second call is a replay that
        # changes nothing.
        first = _ok(adopt_world_budget(folder, key))
        assert first.strip() == f"{key} 2025: adopt_budget ended executed"
        set_company(_company(folder))
        rows, counts = table_rows(), table_counts()
        assert Budget.objects.filter(association_id=association_id).count() == 1
        second = _ok(adopt_world_budget(folder, key))
        assert second.strip() == f"{key} 2025: adopt_budget ended executed (replayed)"
        set_company(_company(folder))
        assert (table_rows(), table_counts()) == (rows, counts)

        checked = _ok(verify_statements(folder, key, "--max-seconds", "10"))
        assert "FAILED" not in checked
        assert f"{key} 2025-01: all {CHECKS_PRINTED + 1} checks hold" in checked
        assert checked.count("\nok ") + checked.startswith("ok ") == CHECKS_PRINTED + 1

    # February, on top of January: both months verify.
    for key in ASSOCIATIONS:
        _month_replayed(folder, key, "2025-02", "2025-02-28")
        for period, _ in MONTHS:
            checked = _ok(verify_statements(folder, key, period=period))
            assert "FAILED" not in checked
            assert f"{key} {period}: all {CHECKS_PRINTED} checks hold" in checked
    # The adoptions are no part of the replay: its latest run of each
    # association issued what the run before it had and three more months'
    # worth of nothing else, and none of its commands is an adoption.
    set_company(_company(folder))
    assert CommandResult.objects.filter(command_name="adopt_budget").count() == 3
    assert Budget.objects.count() == 3 and BudgetLine.objects.count() == 3 * 16 * 12
    for run_entry in read_replay_report(folder):
        assert run_entry["commands_issued"] == (
            run_entry["commands_executed"] + run_entry["commands_replayed"]
        )

    # The association billed quarterly bills a quarter in January: its
    # assessment revenue of the month is three times a month's budget, in
    # both funds, and February has none.
    quarterly = _association_id(folder, QUARTERLY)
    january = statements.income_statement(quarterly, datetime.date(2025, 1, 1))
    february = statements.income_statement(quarterly, datetime.date(2025, 2, 1))
    assert january is not None and february is not None
    for fund, code in ((0, "4000"), (1, "4500")):
        (billed,) = [
            account
            for account in january["funds"][fund]["revenue_accounts"]
            if account["code"] == code
        ]
        assert billed["month_budget_cents"] > 0
        assert billed["month_actual_cents"] == 3 * billed["month_budget_cents"]
        (later,) = [
            account
            for account in february["funds"][fund]["revenue_accounts"]
            if account["code"] == code
        ]
        assert later["month_actual_cents"] == 0
        assert later["ytd_actual_cents"] == billed["month_actual_cents"]
        assert later["ytd_budget_cents"] == 2 * billed["month_budget_cents"]

    # A changed input does not go unnoticed: with one more cent of interest
    # on the bank's January statement in a copy of the events, the same
    # statements no longer agree.
    changed = copy_dir(folder, folder.parent / "changed")
    events = read_events(changed)
    interest = next(
        event
        for event in events
        if event["type"] == "bank_transaction"
        and event["association"] == ANNUAL
        and event["kind"] == "interest"
    )
    interest["amount_cents"] += 1
    write_events(changed, events)
    for period, _ in MONTHS:
        differs = verify_statements(changed, ANNUAL, period=period)
        assert differs.exit_code == 1
        assert "income statement accounts" in failed_checks(differs.output)
        assert f"{ANNUAL} {period}: " in differs.output
        assert f"of {CHECKS_PRINTED} checks failed" in differs.output
    # The folder itself still verifies.
    assert f"all {CHECKS_PRINTED} checks hold" in _ok(verify_statements(folder, ANNUAL))


# --- L8-18: verify_statements is able to fail ------------------------------------

BUDGET_CHECKS = ["budget adopted for 2025", "budget lines of 2025"]
ALL_TOTALS = [
    f"{fund} {row}"
    for fund in ("operating", "reserve")
    for row in ("revenue", "expenses", "net")
]


def _an_owner_payment(folder: Path) -> list[str]:
    """One more dollar on an owner's payment of January: the cash, what the
    unit owes or has in credit, and every total they are in move."""
    events = read_events(folder)
    payment = next(
        event
        for event in events
        if event["type"] == "payment_received" and event["association"] == MONTHLY
    )
    assert payment["date"] <= "2025-01-31"
    payment["amount_cents"] += 100
    write_events(folder, events)
    return [
        "balance sheet accounts",
        "operating balance sheet",
        "owners' balances by unit",
        "owners' balances totals",
        "receivable and prepaid accounts",
    ]


def _an_invoices_trade(folder: Path) -> list[str]:
    """An operating invoice of January coded to another operating trade:
    two accounts of the income statement differ, and no total does."""
    events = read_events(folder)
    invoice = next(
        event
        for event in events
        if event["type"] == "vendor_invoice_received"
        and event["association"] == MONTHLY
        and event["fund"] == "operating"
    )
    assert invoice["date"] <= "2025-01-31"
    invoice["trade"] = next(
        trade for trade in OPERATING_TRADES if trade != invoice["trade"]
    )
    write_events(folder, events)
    return ["income statement accounts"]


def _the_spend_percent(folder: Path) -> list[str]:
    """Ten points off what the association plans to spend: the budget of
    the nine operating trades, and the operating fund's planned expenses
    and net income."""
    world: Json = read_world(folder)
    association = next(
        entry for entry in world["associations"] if entry["key"] == MONTHLY
    )
    association["operating_spend_percent"] -= 10
    write_world_file(folder, world)
    return [
        "income statement accounts",
        "operating expenses",
        "operating net",
        "budget lines of 2025",
    ]


CHANGES = {
    "an owner payment's amount": _an_owner_payment,
    "a vendor invoice's trade": _an_invoices_trade,
    "operating_spend_percent": _the_spend_percent,
}


@pytest.mark.parametrize("change", [*CHANGES, "no budget adopted"])
@pytest.mark.django_db
def test_verify_statements_fails_on_a_changed_input(folder: Path, change: str) -> None:
    """`verify_statements` exits 1, naming the checks that fail and no
    other, when an owner payment's amount is changed in a copy of
    events.jsonl after the replay, when a vendor invoice's trade is changed
    in such a copy, when `operating_spend_percent` is changed in a copy of
    world.json, and when no budget was adopted."""
    _month_replayed(folder, MONTHLY)
    if change == "no budget adopted":
        # Every budget figure of the statement is zero, and the oracle's is
        # not: the accounts, all six rows of totals, and the budget itself.
        refused = verify_statements(folder, MONTHLY)
        assert refused.exit_code == 1
        assert failed_checks(refused.output) == [
            "income statement accounts",
            *ALL_TOTALS,
            *BUDGET_CHECKS,
        ]
        assert "FAILED  budget adopted for 2025: expected " in refused.output
        assert "found no budget" in refused.output
        # Once it is adopted the same month verifies.
        _ok(adopt_world_budget(folder, MONTHLY))
        assert f"all {CHECKS_PRINTED} checks hold" in _ok(
            verify_statements(folder, MONTHLY)
        )
        return

    _ok(adopt_world_budget(folder, MONTHLY))
    assert f"all {CHECKS_PRINTED} checks hold" in _ok(
        verify_statements(folder, MONTHLY)
    )
    changed = copy_dir(folder, folder.parent / "changed")
    expected = CHANGES[change](changed)
    refused = verify_statements(changed, MONTHLY)
    assert refused.exit_code == 1, refused.output
    failed = failed_checks(refused.output)
    # The checks that must fail do, in the order they are printed, and no
    # check of another statement does. A payment that moves a unit across
    # zero also moves the count of units owing or in credit.
    assert [name for name in failed if name != "units owing and in credit"] == expected
    assert f"{MONTHLY} 2025-01: {len(failed)} of {CHECKS_PRINTED} checks failed" in (
        refused.output
    )
    # The folder the replay ran from is as it was, and still verifies.
    assert f"all {CHECKS_PRINTED} checks hold" in _ok(
        verify_statements(folder, MONTHLY)
    )


# --- The adoption -----------------------------------------------------------------


@pytest.mark.django_db
def test_adopt_world_budget_adopts_the_worlds_budget_once(
    folder: Path, small_world: Written
) -> None:
    """`adopt_world_budget` calls `adopt_budget` once, as the system actor,
    under the key of the association and the year: the fiscal year from
    January, adopted on its first day, the sixteen accounts in code order
    with twelve equal amounts each, which are the world's. A second call is
    a replay. It is no part of the replay, whose counts stay as they
    are."""
    _ok(replay(folder, MONTHLY))
    report = read_replay_report(folder)
    association_id = _association_id(folder, MONTHLY)
    set_company(_company(folder))
    counts = table_counts()

    adopted = _ok(adopt_world_budget(folder, MONTHLY))
    assert adopted.strip() == f"{MONTHLY} 2025: adopt_budget ended executed"
    set_company(_company(folder))
    # One budget, its lines, one stored result and one audit entry.
    assert table_counts() == {
        **counts,
        "ledger_budget": 1,
        "ledger_budget_line": 16 * 12,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    budget = Budget.objects.get(association_id=association_id)
    assert (
        budget.first_month,
        budget.adopted_on,
        budget.adopted_by_type,
        budget.adopted_by_id,
    ) == (datetime.date(2025, 1, 1), datetime.date(2025, 1, 1), "system", None)
    monthly = world_budget(small_world.world, MONTHLY, 2025)
    months = [datetime.date(2025, month, 1) for month in range(1, 13)]
    assert sorted(
        BudgetLine.objects.filter(budget_id=budget.id).values_list(
            "account__role", "month", "amount_cents"
        )
    ) == sorted(
        (role, month, cents) for role, cents in monthly.items() for month in months
    )

    # The call as it was made: its key, and its payload with the accounts
    # in code order.
    stored = CommandResult.objects.get(command_name="adopt_budget")
    assert stored.idempotency_key == f"world:1:small:adopt_budget:{MONTHLY}:2025"
    assert (stored.actor_type, stored.actor_id, stored.outcome) == (
        "system",
        None,
        "executed",
    )
    assert stored.result == {"budget_id": str(budget.id)}
    assert stored.audit_id is not None
    payload = AuditEntry.objects.get(pk=stored.audit_id).payload
    codes = dict(
        Account.objects.filter(association_id=association_id).values_list("id", "code")
    )
    roles = dict(
        Account.objects.filter(association_id=association_id).values_list("id", "role")
    )
    listed = [codes[UUID(line["account_id"])] for line in payload["lines"]]
    assert listed == sorted(listed) and len(listed) == 16
    assert {
        "association_id": payload["association_id"],
        "first_month": payload["first_month"],
        "adopted_on": payload["adopted_on"],
    } == {
        "association_id": str(association_id),
        "first_month": "2025-01",
        "adopted_on": "2025-01-01",
    }
    for line in payload["lines"]:
        assert line["monthly_cents"] == [monthly[roles[UUID(line["account_id"])]]] * 12

    # Again, with and without the flag: a replay each time, and no row.
    rows, counts = table_rows(), table_counts()
    for flags in ((), ("--expect-replay",)):
        again = _ok(adopt_world_budget(folder, MONTHLY, *flags))
        assert (
            again.strip() == f"{MONTHLY} 2025: adopt_budget ended executed (replayed)"
        )
    set_company(_company(folder))
    assert (table_rows(), table_counts()) == (rows, counts)

    # The replay's report is as it was, and a second replay issues what the
    # first did, all of it replayed: the adoption is not one of its
    # commands.
    assert read_replay_report(folder) == report
    again = _ok(replay(folder, MONTHLY))
    latest = read_replay_report(folder)[-1]
    assert latest["commands_issued"] == report[-1]["commands_issued"]
    assert (latest["commands_executed"], latest["commands_replayed"]) == (
        0,
        report[-1]["commands_issued"],
    )
    assert ", executed 0, replayed " in again


@pytest.mark.django_db
def test_adopt_world_budget_expecting_a_replay(folder: Path) -> None:
    """On a folder loaded and replayed through 2025-01-31 afresh, the first
    run with --expect-replay adopts the budget and exits 1, and the second
    exits 0 and changes nothing (L8-17)."""
    _ok(replay(folder, MONTHLY, through="2025-01-31"))
    set_company(_company(folder))
    assert not Budget.objects.exists()

    first = adopt_world_budget(folder, MONTHLY, "--expect-replay")
    assert first.exit_code == 1
    # The line the command prints, and then the same line as the error it
    # exits 1 with: without ` (replayed)`, so the call was carried out.
    line = f"{MONTHLY} 2025: adopt_budget ended executed"
    assert first.output == f"{line}\n{line}"
    set_company(_company(folder))
    budget = Budget.objects.get()
    assert budget.association_id == _association_id(folder, MONTHLY)
    assert BudgetLine.objects.filter(budget_id=budget.id).count() == 16 * 12
    rows, counts = table_rows(), table_counts()

    second = adopt_world_budget(folder, MONTHLY, "--expect-replay")
    assert second.exit_code == 0, second.output
    assert second.output == f"{MONTHLY} 2025: adopt_budget ended executed (replayed)\n"
    set_company(_company(folder))
    assert (table_rows(), table_counts()) == (rows, counts)


@pytest.mark.django_db
def test_adopt_world_budget_says_how_a_refused_call_ended(folder: Path) -> None:
    """A call that is refused prints its outcome and then its code, with no
    detail after it, and exits 1 with that line again as the error, with
    the flag and without it: here the year's budget was adopted under
    another key, that of a copy of the folder whose world.json names
    another seed."""
    _ok(replay(folder, MONTHLY))
    assert _ok(adopt_world_budget(folder, MONTHLY)) == (
        f"{MONTHLY} 2025: adopt_budget ended executed\n"
    )
    other_seed = copy_dir(folder, folder.parent / "other-seed")
    world: Json = read_world(other_seed)
    world["seed"] += 1
    write_world_file(other_seed, world)
    set_company(_company(folder))
    rows, counts = table_rows(), table_counts()

    line = f"{MONTHLY} 2025: adopt_budget ended rejected_invalid (already_adopted)"
    for calls, flags in enumerate(((), ("--expect-replay",)), start=1):
        refused = adopt_world_budget(other_seed, MONTHLY, *flags)
        assert refused.exit_code == 1
        assert refused.output == f"{line}\n{line}"
        # A refused call leaves its audit entry, and nothing else.
        set_company(_company(folder))
        assert table_counts() == {
            **counts,
            "audit_entry": counts["audit_entry"] + calls,
        }
    for table in ("ledger_budget", "ledger_budget_line", "command_result"):
        assert table_rows()[table] == rows[table], table
    # Under its own key the call is still a replay.
    assert _ok(adopt_world_budget(folder, MONTHLY, "--expect-replay")) == (
        f"{MONTHLY} 2025: adopt_budget ended executed (replayed)\n"
    )


@pytest.mark.django_db
def test_verify_statements_names_a_key_the_id_map_does_not_hold(
    folder: Path, small_world: Written
) -> None:
    """A unit that owes or is in credit, or a vendor that is owed, and that
    id-map.json does not hold, ends `verify_statements` with an error that
    names it, and no check is printed."""
    _month_replayed(folder, MONTHLY)
    _ok(adopt_world_budget(folder, MONTHLY))
    want = expected_statements(
        small_world.world, small_world.events, MONTHLY, "2025-01"
    )
    unit = min(want.receivables)
    vendor = min(vendor for fund in want.payables.values() for vendor in fund)
    for number, (kind, key) in enumerate((("units", unit), ("vendors", vendor))):
        damaged = copy_dir(folder, folder.parent / f"damaged-{number}")
        ids = read_id_map(damaged)
        del ids[kind][key]
        write_json(damaged / ID_MAP_FILE, ids)
        ended = verify_statements(damaged, MONTHLY)
        assert ended.exit_code == 1
        assert ended.output == (
            f"{key} is not in {damaged / ID_MAP_FILE}; run load_world"
        )
    # The folder itself still verifies.
    assert f"all {CHECKS_PRINTED} checks hold" in _ok(
        verify_statements(folder, MONTHLY)
    )


@pytest.mark.django_db
def test_verify_statements_takes_an_open_month(folder: Path) -> None:
    """The month may be open or closed: once January is replayed and
    reconciled and the budget adopted, its statements verify before the
    month is closed, and after it with the same lines."""
    _ok(replay(folder, MONTHLY, through="2025-01-31"))
    _ok(reconcile_month(folder, MONTHLY, "2025-01"))
    _ok(adopt_world_budget(folder, MONTHLY))
    association_id = _association_id(folder, MONTHLY)

    def status() -> str:
        set_company(_company(folder))
        return Period.objects.get(
            association_id=association_id, first_day=datetime.date(2025, 1, 1)
        ).status

    assert status() == "open"
    while_open = _ok(verify_statements(folder, MONTHLY))
    assert f"{MONTHLY} 2025-01: all {CHECKS_PRINTED} checks hold" in while_open
    _ok(close_month(folder, MONTHLY, "2025-01"))
    assert status() == "closed"
    assert _ok(verify_statements(folder, MONTHLY)) == while_open


# What a statement says that the books built by commands never make it say:
# each is the body of one statement, changed after the real function made
# it, with the checks that must then fail and no other.
Body = dict[str, Any]
Statement = Callable[[UUID, datetime.date], Body | None]


def _fund(body: Body, code: str) -> Body:
    (fund,) = [fund for fund in body["funds"] if fund["code"] == code]
    return cast(Body, fund)


def _a_fund_out_of_balance(body: Body) -> list[str]:
    _fund(body, "operating")["total_liabilities_and_fund_balance_cents"] += 1
    return ["operating balance sheet", "operating fund in balance"]


def _an_account_too_many(body: Body) -> list[str]:
    _fund(body, "reserve")["assets"].append(
        {"code": "1999", "name": "No such account", "amount_cents": 0}
    )
    return ["balance sheet accounts"]


def _an_account_left_out(body: Body) -> list[str]:
    del _fund(body, "operating")["expense_accounts"][0]
    return ["income statement accounts"]


def _the_receivable_account_moved(body: Body) -> list[str]:
    body["receivable_account_cents"] += 1
    return ["receivable and prepaid accounts", "owners' balances agree with the books"]


def _a_unit_left_out(body: Body) -> list[str]:
    del body["items"][0]
    return ["owners' balances by unit"]


def _a_unit_too_many(body: Body) -> list[str]:
    body["items"].append(
        {**body["items"][0], "unit": {"id": uuid4(), "label": "No such unit"}}
    )
    return ["owners' balances by unit"]


def _a_payable_account_moved(body: Body) -> list[str]:
    _fund(body, "reserve")["payable_account_cents"] += 1
    return ["reserve payable account", "reserve vendors' bills agree with the books"]


def _a_vendor_left_out(body: Body) -> list[str]:
    del _fund(body, "operating")["items"][0]
    return ["operating vendors' bills by vendor"]


def _a_vendor_too_many(body: Body) -> list[str]:
    owed = _fund(body, "operating")["items"][0]
    _fund(body, "reserve")["items"].append(
        {**owed, "vendor": {"id": uuid4(), "name": "No such vendor"}}
    )
    return ["reserve vendors' bills by vendor"]


SAID = {
    "a fund out of balance": ("balance sheet", _a_fund_out_of_balance),
    "an account too many": ("balance sheet", _an_account_too_many),
    "an account left out": ("income statement", _an_account_left_out),
    "the receivable account moved": (
        "owners' balances by age",
        _the_receivable_account_moved,
    ),
    "a unit left out": ("owners' balances by age", _a_unit_left_out),
    "a unit too many": ("owners' balances by age", _a_unit_too_many),
    "a payable account moved": ("vendors' bills by age", _a_payable_account_moved),
    "a vendor left out": ("vendors' bills by age", _a_vendor_left_out),
    "a vendor too many": ("vendors' bills by age", _a_vendor_too_many),
}


@pytest.mark.parametrize("said", list(SAID))
@pytest.mark.django_db
def test_verify_statements_holds_a_statement_to_itself_and_to_every_row(
    folder: Path, monkeypatch: pytest.MonkeyPatch, said: str
) -> None:
    """`verify_statements` fails the checks that say so, and no other, when
    a statement says a fund is out of balance, when an aging statement's
    control account is a cent away from its total, and when an account, a
    unit or a vendor is on one side only: left out of the statement, or in
    it and not in the oracle's leaves. Sound books never say any of these,
    so the body of one statement is changed after the real function made
    it."""
    _month_replayed(folder, MONTHLY)
    _ok(adopt_world_budget(folder, MONTHLY))
    assert f"all {CHECKS_PRINTED} checks hold" in _ok(
        verify_statements(folder, MONTHLY)
    )
    name, change = SAID[said]
    expected: list[str] = []

    def changed(real: Statement) -> Statement:
        def statement(association_id: UUID, day: datetime.date) -> Body | None:
            body = real(association_id, day)
            assert body is not None
            expected.extend(change(body))
            return body

        return statement

    real_statements = verifier.STATEMENTS
    assert name in [known for known, _ in real_statements]
    monkeypatch.setattr(
        verifier,
        "STATEMENTS",
        tuple(
            (known, changed(real) if known == name else real)
            for known, real in real_statements
        ),
    )
    refused = verify_statements(folder, MONTHLY)
    assert refused.exit_code == 1, refused.output
    assert expected and failed_checks(refused.output) == expected
    assert f"{MONTHLY} 2025-01: {len(expected)} of {CHECKS_PRINTED} checks failed" in (
        refused.output
    )
    # With the real functions back the month verifies again.
    monkeypatch.setattr(verifier, "STATEMENTS", real_statements)
    assert f"all {CHECKS_PRINTED} checks hold" in _ok(
        verify_statements(folder, MONTHLY)
    )


@pytest.mark.django_db
def test_verify_statements_runs_the_ledgers_check_of_its_budgets(folder: Path) -> None:
    """A budget the ledger's own check reports fails `budget_problems` and
    no other check: here a budget of another year with no line at all,
    written by raw SQL, beside the year's own, which is as it was."""
    _month_replayed(folder, MONTHLY)
    _ok(adopt_world_budget(folder, MONTHLY))
    set_company(_company(folder))
    raw_budget(books_of(_association_id(folder, MONTHLY)), "2026-01", months=0)

    refused = verify_statements(folder, MONTHLY)
    assert refused.exit_code == 1
    assert failed_checks(refused.output) == ["budget_problems"]
    assert (
        "FAILED  budget_problems: expected no problem, found 1 reported, the "
        "first: budget for the year from 2026-01: it has no line at all"
    ) in refused.output
    assert f"{MONTHLY} 2025-01: 1 of {CHECKS_PRINTED} checks failed" in refused.output


@pytest.mark.django_db
def test_adopt_world_budget_and_verify_statements_say_what_is_missing(
    folder: Path,
) -> None:
    """`adopt_world_budget` exits 1 for an association that is not in the
    world, for one whose ledger is not set up, and for a year the world
    holds no assessment figures for. `verify_statements` exits 1 for a
    month that is not written YYYY-MM, and for a month the ledger has no
    period for, which it reports as four failed checks."""
    unknown = adopt_world_budget(folder, "assoc-999")
    assert unknown.exit_code == 1
    assert "assoc-999 is not an association of this world" in unknown.output
    # Loaded, and not replayed: no ledger, so no account to budget.
    no_ledger = adopt_world_budget(folder, MONTHLY)
    assert no_ledger.exit_code == 1
    assert f"{MONTHLY} has no account with the role " in no_ledger.output
    assert "run replay_events first" in no_ledger.output

    _month_replayed(folder, MONTHLY)
    set_company(_company(folder))
    counts = table_counts()
    for year in (2024, 2027):
        no_figures = adopt_world_budget(folder, MONTHLY, year=year)
        assert no_figures.exit_code == 1
        assert f"there is no budget to work out for {year}" in no_figures.output
    set_company(_company(folder))
    assert table_counts() == counts

    assert _ok(adopt_world_budget(folder, MONTHLY)).strip() == (
        f"{MONTHLY} 2025: adopt_budget ended executed"
    )
    # The world also holds the figures of 2026, whose budget is another
    # year's: adopted beside the first, under a key of its own.
    assert _ok(adopt_world_budget(folder, MONTHLY, year=2026)).strip() == (
        f"{MONTHLY} 2026: adopt_budget ended executed"
    )
    set_company(_company(folder))
    assert sorted(Budget.objects.values_list("first_month", flat=True)) == [
        datetime.date(2025, 1, 1),
        datetime.date(2026, 1, 1),
    ]

    not_a_month = verify_statements(folder, MONTHLY, period="2025-13")
    assert not_a_month.exit_code == 1
    assert "'2025-13' is not a month written YYYY-MM" in not_a_month.output
    no_period = verify_statements(folder, MONTHLY, period="2026-01")
    assert no_period.exit_code == 1
    assert failed_checks(no_period.output) == [
        "balance sheet of 2026-01",
        "income statement of 2026-01",
        "owners' balances by age of 2026-01",
        "vendors' bills by age of 2026-01",
    ]
    assert f"{MONTHLY} 2026-01: 4 of 4 checks failed" in no_period.output
    # Each of the four says that the books have no such month.
    assert no_period.output.count("found no period for that month") == 4
    # A statement that takes longer than it may fails that check alone.
    slow = verify_statements(folder, MONTHLY, "--max-seconds", "0")
    assert slow.exit_code == 1
    assert failed_checks(slow.output) == ["statements elapsed_seconds"]
