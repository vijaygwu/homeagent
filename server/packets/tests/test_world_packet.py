"""A board packet against the synthetic world at small scale (P2-15):
after a month's events are replayed through the ledger's commands, the
world's budget adopted and the month reconciled and closed, the packet made
for it agrees with the two independent calculations, which read world.json
and events.jsonl alone.
"""

import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from conftest import PASSWORD, run_command, staff_actor
from ledger.models import Account
from packets.models import BoardPacket
from packets.tests.support import CONTENT_KEYS, expected_summary, fund_of
from tenancy.context import set_company
from world import oracle
from world.generator import write_world
from world.oracle_statements import expected_statements
from world.tests.conftest import Written, read_written
from world.tests.loading import Json, read_id_map, run
from world.tests.replaying import close_month, loaded_dir, reconcile_month, replay

ASSOCIATION = "assoc-001"
PERIOD = "2025-01"
MONTH_END = datetime.date(2025, 1, 31)
AGES = ("days_0_30_cents", "days_31_60_cents", "days_61_90_cents", "days_over_90_cents")
FIVE = (
    "month_actual_cents",
    "month_budget_cents",
    "ytd_actual_cents",
    "ytd_budget_cents",
    "annual_budget_cents",
)
CASH_ROLES = {"operating": "operating_cash", "reserve": "reserve_cash"}


@pytest.fixture(scope="module")
def small_world(tmp_path_factory: pytest.TempPathFactory) -> Written:
    """Seed 1 at small scale, generated once for this module."""
    folder = tmp_path_factory.mktemp("packet-world-small")
    write_world(folder, 1, "small")
    return read_written(folder)


@pytest.fixture
def folder(
    tmp_path: Path, small_world: Written, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    return loaded_dir(world_dir, small_world)


def _january_payments(world: Json, events: list[Json]) -> list[Json]:
    """The association's `vendor_payment_issued` events dated in January,
    by date, then the vendor's name in world.json, then invoice number."""
    names = {vendor["key"]: vendor["name"] for vendor in world["vendors"]}
    paid = [
        event
        for event in events
        if event["type"] == "vendor_payment_issued"
        and event["association"] == ASSOCIATION
        and event["date"][:7] == PERIOD
    ]
    return sorted(
        paid,
        key=lambda event: (
            event["date"],
            names[event["vendor"]],
            event["invoice_number"],
        ),
    )


@pytest.mark.django_db
def test_small_world_packet_agrees(folder: Path, small_world: Written) -> None:
    """protects=a packet of a replayed month agrees with the independent
    calculations;
    fails_when=a leaf, a payment or a cash figure differs;
    no_claim=seed 1, small scale, one month.
    """
    world, events = small_world.world, small_world.events
    for step in (
        replay(folder, ASSOCIATION, through=MONTH_END.isoformat()),
        run(
            "adopt_world_budget", folder, "--association", ASSOCIATION, "--year", "2025"
        ),
        reconcile_month(folder, ASSOCIATION, PERIOD),
        close_month(folder, ASSOCIATION, PERIOD),
    ):
        assert step.exit_code == 0, step.output

    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    association_id = UUID(ids["associations"][ASSOCIATION])
    set_company(company_id)
    admin_id = UUID(ids["staff"]["staff-admin"])
    outcome = run_command(
        "make_board_packet",
        {
            "association_id": str(association_id),
            "period": PERIOD,
            "note": "January, from the replay.",
        },
        staff_actor(admin_id),
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None and outcome.result["version"] == 1
    packet = BoardPacket.objects.get(pk=outcome.result["board_packet_id"])
    assert (packet.made_by_type, packet.made_by_id) == ("staff", admin_id)
    content: dict[str, Any] = packet.content
    assert set(content) == CONTENT_KEYS

    # The second oracle's leaves, each against the same figure of the
    # packet's four statements, with nothing on one side only.
    want = expected_statements(world, events, ASSOCIATION, PERIOD)
    codes = {
        role: (fund, code)
        for role, fund, code in Account.objects.filter(
            association_id=association_id
        ).values_list("role", "fund__code", "code")
    }
    assert len(codes) == 26

    # The income statement: the five figures of each of the sixteen roles.
    income = {
        (fund["code"], account["code"]): tuple(account[name] for name in FIVE)
        for fund in content["income_statement"]["funds"]
        for account in (*fund["revenue_accounts"], *fund["expense_accounts"])
    }
    assert len(want.income) == 16
    assert income == {codes[role]: figures for role, figures in want.income.items()}
    assert content["income_statement"]["budget"] == {
        "first_month": "2025-01",
        "adopted_on": "2025-01-01",
    }

    # The balance sheet: the ten balances, and each fund's two results.
    sheet = content["balance_sheet"]
    position = {
        (fund["code"], account["code"]): account["amount_cents"]
        for fund in sheet["funds"]
        for account in (
            *fund["assets"],
            *fund["liabilities"],
            *fund["fund_balance"]["accounts"],
        )
    }
    assert len(want.position) == 10
    assert position == {codes[role]: cents for role, cents in want.position.items()}
    assert {
        fund["code"]: fund["fund_balance"]["prior_years_net_cents"]
        for fund in sheet["funds"]
    } == want.prior_years_net
    assert {
        fund["code"]: fund["fund_balance"]["net_income_ytd_cents"]
        for fund in sheet["funds"]
    } == want.net_income_ytd

    # Owners' balances by age: each unit's four ages and what it paid ahead.
    receivables = {
        item["unit"]["id"]: (*(item[name] for name in AGES), item["prepaid_cents"])
        for item in content["receivables_aging"]["items"]
    }
    assert receivables == {
        ids["units"][key]: figures for key, figures in want.receivables.items()
    }
    assert len(receivables) > 0

    # Vendors' bills by age: each vendor's four ages, under its fund.
    payables = {
        fund["code"]: {
            item["vendor"]["id"]: tuple(item[name] for name in AGES)
            for item in fund["items"]
        }
        for fund in content["payables_aging"]["funds"]
    }
    assert payables == {
        fund: {ids["vendors"][key]: figures for key, figures in vendors.items()}
        for fund, vendors in want.payables.items()
    }
    assert sum(len(vendors) for vendors in payables.values()) > 0

    # The payments: January's `vendor_payment_issued` events, in count,
    # order and amounts.
    paid = _january_payments(world, events)
    assert len(paid) > 1
    assert [
        (
            payment["paid_date"],
            payment["vendor"]["id"],
            payment["invoice_number"],
            payment["fund"]["code"],
            payment["method"],
            payment["check_number"],
            payment["reference"],
            payment["amount_cents"],
        )
        for payment in content["payments"]
    ] == [
        (
            event["date"],
            ids["vendors"][event["vendor"]],
            event["invoice_number"],
            event["account"],
            event["method"],
            event["check_number"],
            event["reference"],
            event["amount_cents"],
        )
        for event in paid
    ]
    names = {vendor["key"]: vendor["name"] for vendor in world["vendors"]}
    assert [payment["vendor"]["name"] for payment in content["payments"]] == [
        names[event["vendor"]] for event in paid
    ]
    assert content["summary"]["payments"] == {
        "count": len(paid),
        "total_cents": sum(event["amount_cents"] for event in paid),
    }

    # The summary's cash of each fund: the first oracle's balance of that
    # fund's cash role. And the bank's side of each account, as the first
    # oracle gives it.
    books = oracle.expected(world, events, ASSOCIATION, MONTH_END)
    summary = content["summary"]
    assert {fund["code"]: fund["cash_cents"] for fund in summary["funds"]} == {
        fund: books.balances[role] for fund, role in CASH_ROLES.items()
    }
    assert all(fund["cash_cents"] > 0 for fund in summary["funds"])
    assert summary == expected_summary(content)
    assert summary["bank"] == {"accounts": 2}
    for item in content["bank_accounts"]:
        bank = books.bank[item["fund"]["code"]]
        assert (
            item["statement"]["opening_balance_cents"],
            item["statement"]["closing_balance_cents"],
            item["ledger_balance_cents"],
            item["deposits_in_transit"]["total_cents"],
            item["outstanding_payments"]["total_cents"],
            item["difference_cents"],
        ) == (
            bank.opening_balance_cents,
            bank.closing_balance_cents,
            bank.ledger_balance_cents,
            bank.deposits_in_transit_cents,
            sum(amount for _, _, amount in bank.outstanding_payments),
            0,
        ), item["fund"]["code"]
        assert item["reconciliation"]["by"] == {
            "type": "system",
            "id": None,
            "email": None,
        }
    assert [item["fund"]["code"] for item in content["bank_accounts"]] == [
        "operating",
        "reserve",
    ]
    # The fund's results in the summary are the oracle's as well.
    for fund in summary["funds"]:
        assert fund["net_income_ytd_cents"] == want.net_income_ytd[fund["code"]]
        assert (
            fund["fund_balance_cents"]
            == fund_of(sheet["funds"], fund["code"])["fund_balance"]["end_cents"]
        )
