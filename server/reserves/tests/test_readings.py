"""The list of the plans of an association and one plan read again, with
what happened since beside it (criteria 23, 24 and 26 of
docs/specs/f1-reserve-fund-planner.md)."""

import ast
from pathlib import Path
from typing import Any

import pytest

from accounts.models import StaffUser
from actions.tests.world import World
from conftest import ApiClient, TwoCompanies, executed
from documents.tests.support import record, section
from ledger.tests.books import books_of
from ledger.tests.budgeting import adopt, equal_months
from ledger.tests.documents import invoice
from reserves.models import ReservePlan
from reserves.tests.raw_rows import insert_plan, one_of_each
from reserves.tests.support import (
    OPTIONS,
    as_text,
    close_through,
    closed_books,
    component,
    february,
    nowhere,
    plan_rows,
    plans_url,
    read_plan,
    save,
    sourced,
)
from tenancy.context import set_company

SERVER = Path(__file__).resolve().parents[2]


@pytest.mark.django_db
def test_a_saved_plan_never_moves(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=a board reads the plan it was given, and beside it what the
    books and the documents hold today (criterion 23);
    fails_when=a later month, a budget or an amendment changes the plan, the
    figures since are not the ledger's for the same months, or the source is
    not marked once it is replaced;
    no_claim=no reason is given for a difference.
    """
    books, unit_ids = closed_books(world)
    own = books.association_id
    study = record(
        world.admin,
        own,
        kind="reserve_study",
        title="A made-up study",
        sections=[section("1"), section("2", "Roofing", "The roof costs $5,000.00.")],
    )
    plan = save(
        world.actors["accountant"],
        own,
        **{
            **OPTIONS,
            "components": [
                sourced(study),
                sourced(study, name="Gutters", cost_cents=60_000),
                component("Gate", 40_000),
            ],
        },
    )
    client = clients["read_only"]
    stored = plan_rows()
    before = read_plan(client, plan.id)
    source = {
        "document_id": str(study),
        "section_number": "2",
        "kind": "reserve_study",
        "title": "A made-up study",
        "heading": "Roofing",
        "body": "The roof costs $5,000.00.",
        "replaced": False,
    }
    # The section two things name is there once.
    assert before["sources"] == [source]
    assert before["since"] == {
        "closed_through": "2025-01",
        "balance_cents": 208_000,
        "years": [],
    }
    assert before["association"]["id"] == str(own)

    set_company(world.company.id)
    february(world, books, unit_ids)
    executed(
        "post_journal_entry",
        books.entry(
            ("reserve_cash", "debit", 700),
            ("reserve_interest_income", "credit", 700),
            entry_date="2025-03-10",
        ),
        world.admin,
    )
    invoice(
        world.admin,
        books,
        world.company.vendor_id,
        "expense_painting",
        "2025-03-15",
        3_000,
    )
    adopt(world.admin, books, "2026-01", reserve_assessment_revenue=equal_months(9_000))
    record(world.admin, own, kind="amendment", amends=study, sections=[section("2")])
    close_through(world.admin, own, "2025-11")
    # Eleven months of the year are closed: it is no closed year yet.
    since = read_plan(client, plan.id)["since"]
    assert (since["closed_through"], since["years"]) == ("2025-11", [])
    set_company(world.company.id)
    close_through(world.admin, own, "2025-12")

    after = read_plan(client, plan.id)
    # The plan's 2025 is its last eleven months, and so are the ledger's
    # figures: January's 12,000 billed and 4,000 spent are in neither. The
    # plan ends 2025 with 208,000 + 2,860 of interest + 188,000.
    assert after["since"] == {
        "closed_through": "2025-12",
        "balance_cents": 217_700,
        "years": [
            {
                "year": 2025,
                "came_in_cents": 12_000,
                "interest_cents": 700,
                "spent_cents": 3_000,
                "closing_cents": 217_700,
                "closing_less_plan_cents": 217_700 - 398_860,
            }
        ],
    }
    assert after["sources"] == [{**source, "replaced": True}]
    for moved in (before, after):
        del moved["since"], moved["sources"]
    assert as_text(after) == as_text(before)
    set_company(world.company.id)
    assert plan_rows() == stored


@pytest.mark.django_db
def test_the_list_is_the_associations_newest_first(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a person finds each plan saved for the association, who
    made it and from which month;
    fails_when=a plan is missing, is another association's, stands in
    another order, is labelled by another than its maker, or more than 100
    are sent;
    no_claim=no page of older plans exists.
    """
    books, _ = closed_books(world)
    other = books_of(world.company.association_ids[1])
    save(world.admin, other.association_id, name="Elsewhere")
    client = clients["read_only"]
    assert client.get(plans_url(books.association_id)).json() == {"items": []}
    set_company(world.company.id)
    first = save(world.actors["manager"], books.association_id, name="The first")
    second = save(world.admin, books.association_id, name="<b>The second</b>")
    email = StaffUser.objects.get(pk=world.staff_ids["manager"]).email
    items: list[dict[str, Any]] = client.get(plans_url(books.association_id)).json()[
        "items"
    ]
    assert [(item["id"], item["version"], item["name"]) for item in items] == [
        (str(second.id), 2, "<b>The second</b>"),
        (str(first.id), 1, "The first"),
    ]
    assert list(items[1]) == ["id", "version", "name", "period", "made_by", "made_at"]
    assert items[1]["period"] == "2025-01"
    maker = items[1]["made_by"]
    assert (maker["type"], maker["id"]) == ("staff", str(world.staff_ids["manager"]))
    assert maker["label"] and maker["label"] in email
    reading = read_plan(client, first.id)
    assert {name: reading[name] for name in items[1]} == items[1]

    set_company(world.company.id)
    for version in range(3, 104):
        insert_plan(
            world.company.id,
            books.association_id,
            books.periods["2025-01"].id,
            version,
        )
    items = client.get(plans_url(books.association_id)).json()["items"]
    assert [item["version"] for item in items] == list(range(103, 3, -1))
    assert items[0]["made_by"] == {"type": "system", "id": None, "label": None}


@pytest.mark.django_db
def test_another_companys_plans_are_not_found(
    world: World, two_companies: TwoCompanies, clients: dict[str, ApiClient]
) -> None:
    """protects=no answer tells that another company's plan exists
    (criterion 24);
    fails_when=another company's plan or association gives any other answer
    than one that does not exist;
    no_claim=two companies from the fixture.
    """
    b = two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id)["reserve_plan"]
    client = clients["admin"]
    for url in (
        f"/api/reserve-plans/{theirs}",
        f"/api/reserve-plans/{nowhere()}",
        plans_url(b.association_ids[1]),
        plans_url(nowhere()),
        f"/api/associations/{b.association_ids[1]}/reserve-plan-start",
    ):
        response = client.get(url)
        assert (response.status_code, response.json()) == (404, {"detail": "not_found"})
    set_company(world.company.id)
    assert not ReservePlan.objects.exists()


def test_no_file_of_the_ledger_reads_a_plan() -> None:
    """protects=the books never rest on a plan (criterion 26);
    fails_when=a file under server/ledger/ but its tests imports the app or
    names its table;
    no_claim=what another app does with a plan.
    """
    files = [
        path
        for path in (SERVER / "ledger").rglob("*.py")
        if "tests" not in path.relative_to(SERVER).parts
    ]
    assert len(files) > 20
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "reserve_plan" not in text, path
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            assert not any(name.split(".")[0] == "reserves" for name in names), path
