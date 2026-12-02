"""What an owner reads, against the synthetic world at small scale (P1-23):
after a month's events are replayed through the ledger's commands, every
unit's portal balance is the figure the oracle works out from world.json and
events.jsonl alone.
"""

import datetime
from pathlib import Path
from uuid import UUID

import pytest

from conftest import PASSWORD, ApiClient, staff_actor
from ledger.models import Account
from ledger.statements import income_statement
from portal import logins
from portal.balances import unit_figures
from portal.ownership import units_owned_today
from portal.tests.dues_support import lines_by_code, read, totals
from portal.tests.support import OWNER_PASSWORD, activate, invite
from tenancy.context import set_company
from world import oracle
from world.budget import world_budget
from world.generator import write_world
from world.replay import adopt_world_budget
from world.tests.conftest import Written, read_written
from world.tests.loading import Json, read_id_map
from world.tests.replaying import loaded_dir, replay

ASSOCIATIONS = ("assoc-001", "assoc-002", "assoc-003")
MONTH_ENDS = (datetime.date(2025, 1, 31), datetime.date(2025, 2, 28))
# Every ownership of the world starts on this day.
WORLD_START = datetime.date(2025, 1, 1)


@pytest.fixture(scope="module")
def small_world(tmp_path_factory: pytest.TempPathFactory) -> Written:
    """Seed 1 at small scale, generated once for this module."""
    folder = tmp_path_factory.mktemp("portal-world-small")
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


def _units_of(world: Json, ids: Json, association: str) -> dict[str, UUID]:
    """The association's units: world key to the id it was loaded under."""
    return {
        unit["key"]: UUID(ids["units"][unit["key"]])
        for unit in world["units"]
        if unit["association"] == association
    }


@pytest.mark.django_db
def test_small_world_owner_balances_agree(folder: Path, small_world: Written) -> None:
    """protects=every unit's portal balance agrees with an independent
    calculation;
    fails_when=any unit differs from the oracle;
    no_claim=seed 1, small scale, two months.
    """
    world, events = small_world.world, small_world.events
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    compared = owing = in_credit = 0
    for association in ASSOCIATIONS:
        units = _units_of(world, ids, association)
        assert len(units) >= 3
        january = oracle.expected(world, events, association, MONTH_ENDS[0])
        for month_end in MONTH_ENDS:
            ran = replay(folder, association, through=month_end.isoformat())
            assert ran.exit_code == 0, ran.output
            expected = oracle.expected(world, events, association, month_end)
            assert set(expected.unit_balances) == set(units)
            set_company(company_id)
            figures = {
                key: unit_figures(unit_id, WORLD_START, month_end)
                for key, unit_id in units.items()
            }
            assert {
                key: figure.balance_cents for key, figure in figures.items()
            } == expected.unit_balances, (association, month_end)
            # Every ownership began with the books: nothing is brought
            # forward, and every unit's association has a ledger.
            assert {figure.brought_forward_cents for figure in figures.values()} == {0}
            assert {figure.has_ledger for figure in figures.values()} == {True}
            compared += len(units)
            owing += sum(1 for cents in expected.unit_balances.values() if cents > 0)
            in_credit += sum(
                1 for cents in expected.unit_balances.values() if cents < 0
            )
        # With February in the books, January is still January's.
        set_company(company_id)
        assert {
            key: unit_figures(unit_id, None, MONTH_ENDS[0]).balance_cents
            for key, unit_id in units.items()
        } == january.unit_balances, association
    # The comparison was of something: units that owe and units in credit.
    assert compared == 2 * sum(
        1 for unit in world["units"] if unit["association"] in ASSOCIATIONS
    )
    assert owing > 0 and in_credit > 0


@pytest.mark.django_db
def test_a_world_owner_reads_the_oracles_balance(
    folder: Path, small_world: Written
) -> None:
    """An owner of the loaded world, invited by the world's admin, signs up
    and reads, over HTTP, the balance the oracle gives their unit, with as
    many activity rows as the unit has charges and payments in the events
    that were replayed."""
    world, events = small_world.world, small_world.events
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    association, through = ASSOCIATIONS[0], MONTH_ENDS[1]
    ran = replay(folder, association, through=through.isoformat())
    assert ran.exit_code == 0, ran.output
    expected = oracle.expected(world, events, association, through)

    # The unit that owes the most, and the one with the largest credit.
    by_balance = sorted(expected.unit_balances.items(), key=lambda item: item[1])
    most_credit, most_owed = by_balance[0], by_balance[-1]
    assert most_credit[1] < 0 < most_owed[1]
    set_company(company_id)
    admin = staff_actor(UUID(ids["staff"]["staff-admin"]))
    for unit_key, balance_cents in (most_owed, most_credit):
        ownership = next(
            entry for entry in world["ownerships"] if entry["unit"] == unit_key
        )
        person = next(
            entry
            for entry in world["persons"]
            if entry["key"] == ownership["persons"][0]
        )
        person_id = UUID(ids["persons"][person["key"]])
        unit_id = UUID(ids["units"][unit_key])
        set_company(company_id)
        assert units_owned_today(person_id)[unit_id] == WORLD_START
        token = logins.invite_token(company_id, invite(admin, person_id))
        client = ApiClient()
        signed = activate(client, token, OWNER_PASSWORD)
        assert signed.status_code == 200, signed.content
        assert signed.json()["email"] == person["email"]

        items = {
            item["unit"]["id"]: item
            for item in client.get("/api/portal/units").json()["items"]
        }
        item = items[str(unit_id)]
        assert (item["balance_cents"], item["brought_forward_cents"]) == (
            balance_cents,
            0,
        )
        assert item["owned_since"] == WORLD_START.isoformat()
        documents = [
            event
            for event in events
            if event["association"] == association
            and event.get("unit") == unit_key
            and event["type"] in ("assessment_due", "payment_received")
            and event["date"] <= through.isoformat()
        ]
        activity = client.get(
            f"/api/portal/units/{unit_id}/activity", {"limit": 200}
        ).json()
        assert activity["next_cursor"] is None
        assert len(activity["items"]) == len(documents) > 0
        charged = sum(
            i["amount_cents"] for i in activity["items"] if i["kind"] == "charge"
        )
        paid = sum(
            i["amount_cents"] for i in activity["items"] if i["kind"] == "payment"
        )
        assert charged - paid == balance_cents


@pytest.mark.django_db
def test_a_world_owner_reads_the_worlds_budget(
    folder: Path, small_world: Written
) -> None:
    """protects=criterion 4 of where the assessments go
    (docs/specs/m3-4-where-the-assessments-go.md), for the world: with
    January 2025 of `assoc-001` replayed and the world's budget for 2025
    adopted, the budget an owner of a home of it reads on every line is the
    income statement's annual budget of that account, and twelve times the
    monthly figure the world's rule gives the account's role;
    fails_when=a line's `budget_cents` differs from `annual_budget_cents`
    of the income statement of January 2025, or from twelve times the
    figure of `world_budget`, one of the sixteen accounts is not read, or
    a total is not the statement's;
    no_claim=seed 1, small scale, one association and one year; the month
    is replayed and not closed, so no year so far is read here.
    """
    world = small_world.world
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    association = ASSOCIATIONS[0]
    association_id = UUID(ids["associations"][association])
    ran = replay(folder, association, through=MONTH_ENDS[0].isoformat())
    assert ran.exit_code == 0, ran.output
    assert adopt_world_budget(folder, association, 2025).outcome == "executed"

    # An owner of a home of that association, invited by the world's admin.
    set_company(company_id)
    admin = staff_actor(UUID(ids["staff"]["staff-admin"]))
    units = _units_of(world, ids, association)
    ownership = next(entry for entry in world["ownerships"] if entry["unit"] in units)
    person_id = UUID(ids["persons"][ownership["persons"][0]])
    assert units[ownership["unit"]] in units_owned_today(person_id)
    token = logins.invite_token(company_id, invite(admin, person_id))
    client = ApiClient()
    signed = activate(client, token, OWNER_PASSWORD)
    assert signed.status_code == 200, signed.content

    body = read(client, association_id, "2025-01")
    assert body["years"] == [{"first_month": "2025-01", "last_month": "2025-12"}]
    assert body["year"]["previous"] is None
    assert body["year"]["through"] is None
    assert [listed["unit"]["id"] for listed in body["homes"]] == [
        str(units[ownership["unit"]])
    ]

    set_company(company_id)
    monthly = world_budget(world, association, 2025)
    roles = dict(
        Account.objects.filter(association_id=association_id).values_list(
            "code", "role"
        )
    )
    income = income_statement(association_id, WORLD_START)
    assert income is not None
    assert income["budget"] == {"first_month": "2025-01", "adopted_on": WORLD_START}
    annual = {
        account["code"]: account["annual_budget_cents"]
        for fund in income["funds"]
        for account in (*fund["revenue_accounts"], *fund["expense_accounts"])
    }
    lines = lines_by_code(body)
    assert len(lines) == 16 and set(lines) == set(annual)
    assert {roles[code] for code in lines} == set(monthly)
    for code, line in lines.items():
        assert line == (annual[code], None, None, None), code
        assert line[0] == 12 * monthly[roles[code]], (code, roles[code])
    # Fund by fund, the totals are the statement's own.
    by_fund = {fund["code"]: fund for fund in income["funds"]}
    assert totals(body) == {
        (code, name): (by_fund[code][theirs]["annual_budget_cents"], None, None, None)
        for code in by_fund
        for name, theirs in (("comes_in", "revenue"), ("pays_for", "expenses"))
    }
    # The comparison was of something: every account of the world's budget
    # for this association has an amount.
    assert all(line[0] > 0 for line in lines.values()), lines
