"""The three readings widened by docs/specs/v2-vendor-records.md (V2-12 to
V2-15, V2-17, V2-19, V2-33, and the readings' half of V2-34): the list of
the vendors with each vendor's standing, one vendor's records and what each
association paid it in a year, and a bill's vendor with its standing.

Every day a test hands in is a fixed day. The readings read no clock.
"""

import ast
import datetime
from pathlib import Path
from typing import Any, get_args
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, executed
from ledger import api as ledger_api
from ledger import vendors_api
from ledger.api import MAX_SAFE_CENTS, StandingState
from ledger.tests.books import Books, books_of, new_association, set_up_payload
from ledger.tests.payments import approve, new_bill, pay_bill
from ledger.tests.year_end import open_year
from ledger.vendors_api import VendorAssociationRow, VendorFigureRows
from tenancy.context import set_company
from vendors import settings as vendor_settings
from vendors import standing
from vendors.settings import ReportingThreshold
from vendors.standing import STANDINGS, record_state, standing_facts, vendor_standing
from vendors.tests.support import (
    CARRIER,
    ENDED,
    ISSUER,
    LEAST_EACH,
    LEAST_TOTAL,
    NOT_SOON,
    ON,
    SOON,
    certificate_payload,
    compensation_payload,
    cover_payload,
    hold_to,
    new_vendor,
    record_certificate,
    record_insurance,
    record_license,
    record_tax_form,
    state_of,
    vendors_in_every_state,
)

MISSING = UUID("01960000-0000-7000-8000-00000000dead")
LIST_URL = "/api/vendors"
TOO_LARGE = {"detail": "figure too large"}
LAST_DAY = datetime.date(9999, 12, 31)
# The fixture's own vendor: a form, and cover and a license through
# 2025-12-31, so that it is not in good standing from 2025-12-01 on.
FIXTURE_VENDOR = "Alder Landscaping"
VENDOR_TABLES = (
    "vendor_tax_form",
    "vendor_insurance_certificate",
    "vendor_license",
)


def _url(vendor_id: UUID | str) -> str:
    return f"/api/vendors/{vendor_id}"


def _bills_url(association_id: UUID | str) -> str:
    return f"/api/associations/{association_id}/bills"


def _query(query: dict[str, Any]) -> dict[str, Any]:
    return {
        name: value.isoformat() if isinstance(value, datetime.date) else value
        for name, value in query.items()
    }


def _get(client: ApiClient, url: str, **query: Any) -> Any:
    response = client.get(url, _query(query))
    assert response.status_code == 200, response.content
    return response.json()


def _status(client: ApiClient, url: str, **query: Any) -> int:
    return int(client.get(url, _query(query)).status_code)


def _books(world: World, name: str) -> Books:
    """A new association with that name and a ledger for 2025 that holds
    cash enough for every payment of a test."""
    association_id = new_association(world.admin, name)
    executed(
        "set_up_ledger",
        set_up_payload(association_id, "2025-01", 50_000_000, 50_000_000),
        world.admin,
    )
    return books_of(association_id)


def _paid(
    world: World,
    books: Books,
    vendor_id: UUID,
    amount_cents: int,
    invoice_date: str,
    paid_date: str,
) -> UUID:
    """A bill recorded, approved on its invoice date and paid, by the
    commands."""
    bill_id = new_bill(world.admin, books, vendor_id, amount_cents, invoice_date)
    approve(world.actors["manager"], bill_id, invoice_date)
    pay_bill(world.actors["accountant"], bill_id, paid_date, amount_cents)
    return bill_id


def _listed(client: ApiClient, **query: Any) -> dict[str, Any]:
    """Every vendor of the list under `query`, by name, read page by page."""
    items: dict[str, Any] = {}
    cursor = None
    while True:
        page = _get(client, LIST_URL, **query, **({"cursor": cursor} if cursor else {}))
        for item in page["items"]:
            assert item["name"] not in items, item["name"]
            items[item["name"]] = item
        cursor = page["next_cursor"]
        if cursor is None:
            return items


def _vendor_statements(captured: CaptureQueriesContext) -> list[str]:
    """The statements of a request that name a table of the vendors: not
    the session's own."""
    return [
        query["sql"] for query in captured.captured_queries if "vendor" in query["sql"]
    ]


# --- V2-12: one rule, one place --------------------------------------------------


@pytest.mark.django_db
def test_the_three_readings_give_one_standing(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the list, a vendor's reading and a bill's row give one
    standing, which is the rule's, and the vendors that need attention are
    exactly those the rule says are not good;
    fails_when=a reading works the standing out for itself, takes the row
    with the latest day and not the row recorded last, or the list keeps
    another set of vendors than the rule gives;
    no_claim=the fixture's vendor and eleven vendors made by commands,
    each with one bill in one association.
    """
    admin = world.admin
    vendors = vendors_in_every_state(admin)
    assert {state_of(label) for label in vendors} == set(STANDINGS)
    books = _books(world, "One Rule Commons")
    for vendor_id in vendors.values():
        new_bill(admin, books, vendor_id, 1_000, "2025-03-10")
    client = world.client("read_only")
    set_company(world.company.id)
    facts = standing_facts(vendors.values())

    listed = {
        UUID(item["id"]): item["standing"]
        for item in _listed(client, on=ON, limit=200).values()
    }
    billed = {
        UUID(item["vendor"]["id"]): item["vendor"]["standing"]
        for item in _get(client, _bills_url(books.association_id), on=ON, limit=200)[
            "items"
        ]
    }
    assert set(billed) == set(vendors.values())
    for label, vendor_id in vendors.items():
        expected = {"state": state_of(label), "soon_days": 30}
        detail = _get(client, _url(vendor_id), on=ON)
        assert listed[vendor_id] == expected, label
        assert billed[vendor_id] == expected, label
        assert {
            name: detail["standing"][name] for name in ("state", "soon_days")
        } == expected, label
        assert vendor_standing(facts[vendor_id], ON) == state_of(label), label
        # The five facts the vendor's reading states are those the one
        # statement of `standing_facts` reads.
        assert detail["standing"] == {
            **expected,
            "on": ON.isoformat(),
            "tax_form_on_file": facts[vendor_id].tax_form_on_file,
            "insured_through": _iso(facts[vendor_id].insured_through),
            "licensed_through": _iso(facts[vendor_id].licensed_through),
            "insurance_missing": facts[vendor_id].insurance_missing,
            "insurance_below": facts[vendor_id].insurance_below,
        }, label
        # Each row's state is what `record_state` gives, with the row
        # recorded last of its kind or number as the one that stands.
        for rows, group in (
            (detail["insurance"], "kind"),
            (detail["licenses"], "license_number"),
        ):
            latest: dict[str, UUID] = {}
            for row in rows:
                row_id = UUID(row["id"])
                if row[group] not in latest or row_id > latest[row[group]]:
                    latest[row[group]] = row_id
            for row in rows:
                assert row["state"] == record_state(
                    datetime.date.fromisoformat(row["expires_on"]),
                    latest[row[group]] == UUID(row["id"]),
                    ON,
                ), (label, row)
    # The newer certificate that ends earlier decides, and is the one that
    # stands: the older one, with the later day, is replaced.
    newer_row = _get(client, _url(vendors["insurance_expired: the newer row"]), on=ON)[
        "insurance"
    ]
    assert [(row["expires_on"], row["state"]) for row in newer_row] == [
        (ENDED.isoformat(), "expired"),
        (NOT_SOON.isoformat(), "replaced"),
    ]

    # `attention=true` lists exactly those whose state is not good, and
    # with them the fixture's own vendor on any day from 2025-12-01 on.
    names = {
        vendor_id: name
        for name, item in _listed(client, limit=200).items()
        for vendor_id in [UUID(item["id"])]
    }
    not_good = {
        names[vendor_id]
        for label, vendor_id in vendors.items()
        if state_of(label) != "good"
    }
    assert len(not_good) == 9
    needing = _listed(client, on=ON, attention="true", limit=200)
    assert set(needing) == not_good | {FIXTURE_VENDOR}
    assert all(item["standing"]["state"] != "good" for item in needing.values())
    assert needing[FIXTURE_VENDOR]["standing"]["state"] == "insurance_expired"
    for day, fixture_listed in (
        (datetime.date(2025, 11, 30), False),
        (datetime.date(2025, 12, 1), True),
        (datetime.date(2025, 12, 31), True),
        (datetime.date(2026, 1, 1), True),
        (LAST_DAY, True),
    ):
        expected_names = {
            names[vendor_id]
            for vendor_id in vendors.values()
            if vendor_standing(facts[vendor_id], day) != "good"
        }
        if fixture_listed:
            expected_names.add(FIXTURE_VENDOR)
        assert set(_listed(client, on=day, attention="true", limit=200)) == (
            expected_names
        ), day

    # With the rule replaced by a function that answers one fixed state
    # whatever the facts, all three readings answer that state for every
    # vendor: none works a standing out for itself.
    for fixed in STANDINGS:
        monkeypatch.setattr(standing, "vendor_standing", lambda facts, on, s=fixed: s)
        answer = {"state": fixed, "soon_days": 30}
        every = _listed(client, on=ON, limit=200)
        assert len(every) == 12
        assert all(item["standing"] == answer for item in every.values()), fixed
        bills = _get(client, _bills_url(books.association_id), on=ON, limit=200)
        assert len(bills["items"]) == 11
        assert all(item["vendor"]["standing"] == answer for item in bills["items"])
        for vendor_id in (*vendors.values(), world.company.vendor_id):
            detail = _get(client, _url(vendor_id), on=ON)
            assert detail["standing"]["state"] == fixed, fixed
    monkeypatch.undo()
    assert _listed(client, on=ON, limit=200)[FIXTURE_VENDOR]["standing"] == {
        "state": "insurance_expired",
        "soon_days": 30,
    }
    # The days that count as soon are the settings', read when asked.
    monkeypatch.setattr(vendor_settings, "SOON_DAYS", 45)
    assert _listed(client, on=ON, limit=200)[FIXTURE_VENDOR]["standing"] == {
        "state": "insurance_expired",
        "soon_days": 45,
    }


def _iso(day: datetime.date | None) -> str | None:
    return None if day is None else day.isoformat()


# --- V2-13: no clock ---------------------------------------------------------------

# The names of `ledger/api.py` that make up the bills list.
BILLS_LIST_NAMES = (
    "AssociationBillListParams",
    "VendorStandingOut",
    "standing_out",
    "BillVendorOut",
    "_BILLS_SQL",
    "AFTER_CURSOR_SQL",
    "_bill_out",
    "_status_condition",
    "list_bills",
)


def _clock_names(tree: ast.AST) -> list[str]:
    """Every name on a syntax tree that reads a date of today."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            name = ast.unparse(node)
            if name.endswith((".today", ".now", ".utcnow", ".localtime")):
                found.append(name)
        if isinstance(node, ast.Name) and node.id in ("now", "today", "localdate"):
            found.append(node.id)
        if isinstance(node, ast.ImportFrom) and node.module in ("time", "django.utils"):
            found.append(f"from {node.module}")
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names if alias.name == "time"]
    return found


@pytest.mark.django_db
def test_no_reading_reads_a_date_of_today(world: World) -> None:
    """protects=a standing is worked out from the stored days and the day a
    request hands in, and from no clock;
    fails_when=the rule, the vendors' readings or the bills list names a
    date of today, or a statement one of them sends asks the database for
    one;
    no_claim=the names and the words listed here; the session's own
    statements are not the readings'.
    """
    for path in (standing.__file__, vendors_api.__file__):
        assert _clock_names(ast.parse(Path(path).read_text())) == []
    # The part of ledger/api.py that lists bills.
    tree = ast.parse(Path(ledger_api.__file__).read_text())
    parts = [
        node
        for node in tree.body
        if (
            isinstance(node, ast.FunctionDef | ast.ClassDef)
            and node.name in BILLS_LIST_NAMES
        )
        or (
            isinstance(node, ast.Assign)
            and any(ast.unparse(target) in BILLS_LIST_NAMES for target in node.targets)
        )
    ]
    assert len(parts) == len(BILLS_LIST_NAMES)
    for part in parts:
        assert _clock_names(part) == []
    # The check sees each form.
    for line in (
        "day = datetime.date.today()",
        "day = date.today()",
        "moment = datetime.datetime.now()",
        "moment = timezone.now()",
        "from django.utils import timezone",
        "import time",
    ):
        assert _clock_names(ast.parse(line)) != [], line

    # No statement any of the three readings sends asks the database for
    # the time.
    admin = world.admin
    vendors = vendors_in_every_state(admin)
    books = _books(world, "No Clock Commons")
    for vendor_id in vendors.values():
        _paid(world, books, vendor_id, 1_000, "2025-03-10", "2025-03-12")
    client = world.client("accountant")
    with CaptureQueriesContext(connection) as captured:
        _get(client, LIST_URL)
        _get(client, LIST_URL, on=ON)
        _get(client, LIST_URL, on=ON, attention="true", q="expired", limit=2)
        for vendor_id in vendors.values():
            _get(client, _url(vendor_id))
            _get(client, _url(vendor_id), on=ON)
        _get(client, _bills_url(books.association_id))
        _get(client, _bills_url(books.association_id), on=ON, status="paid")
    statements = _vendor_statements(captured)
    assert len(statements) > 20
    assert any("vendor_tax_form" in sql for sql in statements)
    assert any("asked.day" in sql for sql in statements)
    for sql in statements:
        lowered = sql.lower()
        for clock in ("current_date", "now(", "clock_timestamp", "current_timestamp"):
            assert clock not in lowered, sql
        # And none reads the time a row was written.
        assert "created_at" not in lowered, sql


# --- V2-14: the list ---------------------------------------------------------------


@pytest.mark.django_db
def test_the_list_gives_each_vendor_its_standing(world: World) -> None:
    """protects=the list gives each vendor its standing on the day asked,
    keeps the vendors that need attention before the page is cut, and is
    read by one statement;
    fails_when=a standing is given with no day, `attention` is applied
    after the page is cut so that a page comes short or a vendor is
    missed, the search is lost under `attention`, a day that is no day is
    answered, or a second statement reads the standings;
    no_claim=3 vendors and then 120 more; how long the statement takes is
    not measured.
    """
    admin = world.admin
    client = world.client("read_only")
    good = new_vendor(admin, "Aa Good Plumbing")
    record_tax_form(admin, good)
    # A license that ends on 2027-02-10: in good standing on the day asked,
    # and within thirty days of its end from 2027-01-11 on.
    later = new_vendor(admin, "Ab Later Plumbing")
    record_tax_form(admin, later)
    record_license(admin, later, expires_on="2027-02-10")

    def statements(**query: Any) -> int:
        with CaptureQueriesContext(connection) as captured:
            _get(client, LIST_URL, **query)
        return len(_vendor_statements(captured))

    def one_statement_each() -> None:
        assert statements() == 1
        assert statements(on=ON) == 1
        assert statements(on=ON, attention="true") == 1
        assert statements(on=ON, attention="true", q="plumb", limit=1) == 1
        assert statements(on=ON, attention="false", limit=200) == 1

    one_statement_each()

    # Without `on` every item's standing is null, and the answer is
    # otherwise what it is with a day.
    without = _get(client, LIST_URL)
    with_day = _get(client, LIST_URL, on=ON)
    assert [item["name"] for item in without["items"]] == [
        "Aa Good Plumbing",
        "Ab Later Plumbing",
        FIXTURE_VENDOR,
    ]
    assert [item["standing"] for item in without["items"]] == [None, None, None]
    assert [item["standing"] for item in with_day["items"]] == [
        {"state": "good", "soon_days": 30},
        {"state": "good", "soon_days": 30},
        {"state": "insurance_expired", "soon_days": 30},
    ]
    assert without == {
        "items": [{**item, "standing": None} for item in with_day["items"]],
        "next_cursor": None,
    }
    assert set(without["items"][0]) == {
        "id",
        "name",
        "trade",
        "is_active",
        "bill_count",
        "billed_cents",
        "paid_cents",
        "waiting_cents",
        "standing",
    }
    # `attention=false` answers as with `attention` left out.
    assert _get(client, LIST_URL, on=ON, attention="false") == with_day
    assert _get(client, LIST_URL, attention="false") == without
    assert [
        item["name"]
        for item in _get(client, LIST_URL, on=ON, attention="true")["items"]
    ] == [FIXTURE_VENDOR]
    # Another day, another standing: the day is the request's.
    assert [
        item["standing"]["state"]
        for item in _get(client, LIST_URL, on="2025-11-30")["items"]
    ] == ["good", "good", "good"]
    assert [
        item["standing"]["state"]
        for item in _get(client, LIST_URL, on="2027-01-11")["items"]
    ] == ["good", "license_expiring", "insurance_expired"]
    assert [
        item["name"]
        for item in _get(client, LIST_URL, on="2027-01-11", attention="true")["items"]
    ] == ["Ab Later Plumbing", FIXTURE_VENDOR]
    assert [
        item["standing"]["state"]
        for item in _get(client, LIST_URL, on="2027-01-10")["items"]
    ] == ["good", "good", "insurance_expired"]

    # `attention=true` needs the day; a day that is no day is refused.
    for refused in (
        {"attention": "true"},
        {"attention": "true", "q": "plumb"},
        {"on": "2026-02-31"},
        {"on": "2026-02-31", "attention": "true"},
        {"on": "today"},
        {"on": ""},
        {"on": "2026-12-15T00:00:00"},
        {"on": "20261215"},
        {"on": "2026-12-15", "attention": "perhaps"},
        {"on": "0000-01-01"},
    ):
        assert _status(client, LIST_URL, **refused) == 422, refused

    # 120 vendors more, a tax form recorded for two of every three.
    set_company(world.company.id)
    without_form = []
    for number in range(120):
        # 37 is coprime with 120: the vendors are made out of the order of
        # their names.
        at = (number * 37) % 120
        name = f"Paged Vendor {at:03d}"
        vendor_id = new_vendor(admin, name)
        if at % 3 == 2:
            without_form.append(name)
        else:
            record_tax_form(admin, vendor_id)
    assert len(without_form) == 40
    client = world.client("read_only")
    one_statement_each()

    # At `limit` 15 the forty without a tax form and the fixture's own
    # vendor, whose cover ended on 2025-12-31, are paged with none twice
    # and none missing, and every page but the last is full.
    expected = sorted([*without_form, FIXTURE_VENDOR])
    assert len(expected) == 41
    pages = []
    query: dict[str, Any] = {"on": ON, "attention": "true", "limit": 15}
    while True:
        pages.append(_get(client, LIST_URL, **query))
        if pages[-1]["next_cursor"] is None:
            break
        query = {**query, "cursor": pages[-1]["next_cursor"]}
    assert [len(page["items"]) for page in pages] == [15, 15, 11]
    listed = [item["name"] for page in pages for item in page["items"]]
    assert listed == expected
    assert len({item["id"] for page in pages for item in page["items"]}) == 41
    states = {
        item["name"]: item["standing"]["state"]
        for page in pages
        for item in page["items"]
    }
    assert states == {
        **dict.fromkeys(without_form, "no_tax_form"),
        FIXTURE_VENDOR: "insurance_expired",
    }
    # A full last page has no cursor: no empty page follows it.
    assert (
        _get(client, LIST_URL, on=ON, attention="true", limit=41)["next_cursor"] is None
    )
    assert (
        _get(client, LIST_URL, on=ON, attention="true", limit=40)["next_cursor"]
        is not None
    )
    # With `q` it pages those of them the search keeps: the vendors 000 to
    # 099 that have no tax form.
    kept = sorted(name for name in without_form if "Vendor 0" in name)
    assert len(kept) == 33
    found = []
    query = {"on": ON, "attention": "true", "limit": 15, "q": " vendor 0 "}
    while True:
        page = _get(client, LIST_URL, **query)
        found += [item["name"] for item in page["items"]]
        if page["next_cursor"] is None:
            break
        query = {**query, "cursor": page["next_cursor"]}
    assert found == kept
    # Without `attention` the list is every vendor, as it was.
    every = _listed(client, on=ON, limit=50)
    assert len(every) == 123
    assert sum(1 for item in every.values() if item["standing"]["state"] != "good") == (
        41
    )


# --- V2-15: a vendor's records and years --------------------------------------------


@pytest.mark.django_db
def test_a_vendors_records_and_years(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a vendor's reading lists its records in the stated order
    with their states, and what each association paid it in each calendar
    year, by the day of payment, held against that year's threshold;
    fails_when=a payment is counted in the year of its invoice's day or in
    another association's row, `reached` is worked out by "more than",
    from the company's total or from another year's threshold, a year's
    sum is not the sum of its rows, or a fifth statement reads the years;
    no_claim=books of three associations built by commands; the thresholds
    are put in place by the test.
    """
    admin = world.admin
    client = world.client("read_only")
    set_company(world.company.id)

    # A vendor with nothing on file and no bill: four statements at most.
    def statements(vendor_id: UUID, **query: Any) -> int:
        with CaptureQueriesContext(connection) as captured:
            _get(client, _url(vendor_id), **query)
        named = _vendor_statements(captured)
        assert sum(1 for sql in named if "vendor_tax_form" in sql) == 1
        return len(named)

    bare = new_vendor(admin, "Bare Paving", "paving")
    assert statements(bare) == 4
    assert statements(bare, on=ON) == 4
    body = _get(client, _url(bare), on=ON)
    assert (body["tax_forms"], body["insurance"], body["licenses"]) == ([], [], [])
    assert body["by_year"] == []
    assert body["standing"] == {
        "state": "no_tax_form",
        "soon_days": 30,
        "on": "2026-12-15",
        "tax_form_on_file": False,
        "insured_through": None,
        "licensed_through": None,
        "insurance_missing": False,
        "insurance_below": False,
    }
    assert body["requirement"] is None
    assert _get(client, _url(bare))["standing"] is None

    # Nine records: two tax forms, four certificates of two kinds and three
    # licenses of two numbers.
    vendor_id = new_vendor(admin, "Records Plumbing")
    forms = [
        record_tax_form(admin, vendor_id, received_on="2023-02-03"),
        record_tax_form(
            admin, vendor_id, received_on="2024-10-11", tax_classification="individual"
        ),
    ]
    liability = [
        record_insurance(admin, vendor_id, expires_on="2026-06-30"),
        record_insurance(admin, vendor_id, expires_on=SOON),
    ]
    compensation = [
        record_insurance(
            admin,
            vendor_id,
            kind="workers_compensation",
            policy_number="DEMO-WC-000042",
            carrier="Corvane General Mutual",
            expires_on=NOT_SOON,
        ),
        record_insurance(
            admin,
            vendor_id,
            kind="workers_compensation",
            policy_number="DEMO-WC-000043",
            carrier="Corvane General Mutual",
            expires_on="2031-01-01",
        ),
    ]
    licenses = [
        record_license(
            admin, vendor_id, license_number="DEMO-LIC-000200", expires_on=ENDED
        ),
        record_license(
            admin, vendor_id, license_number="DEMO-LIC-000100", expires_on="2026-03-01"
        ),
        record_license(
            admin, vendor_id, license_number="DEMO-LIC-000100", expires_on="2031-03-01"
        ),
    ]
    body = _get(client, _url(vendor_id), on=ON)
    # The one recorded last first.
    assert body["tax_forms"] == [
        {
            "id": str(forms[1]),
            "received_on": "2024-10-11",
            "tax_classification": "individual",
            "state": "on_file",
        },
        {
            "id": str(forms[0]),
            "received_on": "2023-02-03",
            "tax_classification": "partnership",
            "state": "replaced",
        },
    ]
    # General liability first, then workers' compensation; in a kind, the
    # row recorded last first.
    assert body["insurance"] == [
        {
            "id": str(liability[1]),
            "kind": "general_liability",
            "carrier": CARRIER,
            "policy_number": "DEMO-GL-000042",
            "expires_on": SOON.isoformat(),
            "begins_on": None,
            "each_occurrence_cents": None,
            "total_cents": None,
            "insured_name": None,
            "also_insured": [],
            "name_differs": False,
            "state": "expiring",
        },
        {
            "id": str(liability[0]),
            "kind": "general_liability",
            "carrier": CARRIER,
            "policy_number": "DEMO-GL-000042",
            "expires_on": "2026-06-30",
            "begins_on": None,
            "each_occurrence_cents": None,
            "total_cents": None,
            "insured_name": None,
            "also_insured": [],
            "name_differs": False,
            "state": "replaced",
        },
        {
            "id": str(compensation[1]),
            "kind": "workers_compensation",
            "carrier": "Corvane General Mutual",
            "policy_number": "DEMO-WC-000043",
            "expires_on": "2031-01-01",
            "begins_on": None,
            "each_occurrence_cents": None,
            "total_cents": None,
            "insured_name": None,
            "also_insured": [],
            "name_differs": False,
            "state": "in_force",
        },
        {
            "id": str(compensation[0]),
            "kind": "workers_compensation",
            "carrier": "Corvane General Mutual",
            "policy_number": "DEMO-WC-000042",
            "expires_on": NOT_SOON.isoformat(),
            "begins_on": None,
            "each_occurrence_cents": None,
            "total_cents": None,
            "insured_name": None,
            "also_insured": [],
            "name_differs": False,
            "state": "replaced",
        },
    ]
    # By license number, and in a number the row recorded last first.
    assert body["licenses"] == [
        {
            "id": str(licenses[2]),
            "license_number": "DEMO-LIC-000100",
            "issued_by": ISSUER,
            "expires_on": "2031-03-01",
            "state": "in_force",
        },
        {
            "id": str(licenses[1]),
            "license_number": "DEMO-LIC-000100",
            "issued_by": ISSUER,
            "expires_on": "2026-03-01",
            "state": "replaced",
        },
        {
            "id": str(licenses[0]),
            "license_number": "DEMO-LIC-000200",
            "issued_by": ISSUER,
            "expires_on": ENDED.isoformat(),
            "state": "expired",
        },
    ]
    # The five facts: the earliest of the rows that stand, of two kinds
    # of cover and of two license numbers. The license that ended comes
    # before the cover that ends soon.
    assert body["standing"] == {
        "state": "license_expired",
        "soon_days": 30,
        "on": "2026-12-15",
        "tax_form_on_file": True,
        "insured_through": SOON.isoformat(),
        "licensed_through": ENDED.isoformat(),
        "insurance_missing": False,
        "insurance_below": False,
    }
    # Without `on` the standing is null, and so is the state of each
    # certificate and license; a tax form's state needs no day.
    plain = _get(client, _url(vendor_id))
    assert plain["standing"] is None
    assert [row["state"] for row in plain["tax_forms"]] == ["on_file", "replaced"]
    assert {row["state"] for row in plain["insurance"] + plain["licenses"]} == {None}
    assert plain == {
        **body,
        "standing": None,
        "insurance": [{**row, "state": None} for row in body["insurance"]],
        "licenses": [{**row, "state": None} for row in body["licenses"]],
    }
    for query in ({"on": "2026-02-31"}, {"on": "tomorrow"}, {"on": ""}):
        assert _status(client, _url(vendor_id), **query) == 422, query
    assert _status(client, _url(MISSING), on=ON) == 404

    # Books of three associations whose next year is opened by the command,
    # with bills of the vendor in all three. The amounts are told against
    # thresholds of the test's own: 10,000 cents for payments made in 2025
    # and 50,000 for those made in 2026.
    below = _books(world, "Aspen Below")
    at = _books(world, "Birch At")
    above = _books(world, "Cedar Above")
    for books in (below, at, above):
        open_year(admin, books.association_id)
    paid = [
        # 2025: one cent below, at the threshold, and one cent above, the
        # first of them in two payments.
        (below, 4_000, "2025-02-10", "2025-02-20"),
        (below, 5_999, "2025-06-10", "2025-12-31"),
        (at, 10_000, "2025-03-10", "2025-03-11"),
        (above, 10_001, "2025-04-10", "2025-05-01"),
        # 2026: two associations that are each below and together above.
        # The first bill is dated in December 2025 and paid on the first
        # day of 2026: it counts in 2026.
        (below, 30_000, "2025-12-15", "2026-01-01"),
        (at, 30_000, "2026-02-01", "2026-02-02"),
    ]
    for books, cents, invoice_date, paid_date in paid:
        _paid(world, books, vendor_id, cents, invoice_date, paid_date)
    # A bill that is approved and one that is open: neither is a payment.
    waiting = new_bill(admin, above, vendor_id, 77_000, "2025-07-01")
    approve(world.actors["manager"], waiting, "2025-07-02")
    new_bill(admin, at, vendor_id, 88_000, "2026-03-01")
    thresholds = {
        2025: ReportingThreshold(10_000, "The instructions of the test, first"),
        2026: ReportingThreshold(50_000, "The instructions of the test, second"),
    }
    monkeypatch.setattr(vendor_settings, "REPORTING_THRESHOLDS", thresholds)
    client = world.client("read_only")
    assert statements(vendor_id, on=ON) == 4
    assert statements(vendor_id) == 4
    body = _get(client, _url(vendor_id), on=ON)

    def ref(books: Books, name: str) -> dict[str, str]:
        return {"id": str(books.association_id), "name": name}

    # Exactly the years in which a payment is dated, newest first, each
    # with the associations that paid in it, by name.
    assert body["by_year"] == [
        {
            "year": 2026,
            "threshold": {
                "cents": 50_000,
                "read_in": "The instructions of the test, second",
            },
            "associations": [
                {
                    "association": ref(below, "Aspen Below"),
                    "paid_cents": 30_000,
                    "reached": False,
                },
                {
                    "association": ref(at, "Birch At"),
                    "paid_cents": 30_000,
                    "reached": False,
                },
            ],
            # Together above the threshold: the sum carries no verdict.
            "paid_cents": 60_000,
        },
        {
            "year": 2025,
            "threshold": {
                "cents": 10_000,
                "read_in": "The instructions of the test, first",
            },
            "associations": [
                {
                    "association": ref(below, "Aspen Below"),
                    "paid_cents": 9_999,
                    "reached": False,
                },
                {
                    "association": ref(at, "Birch At"),
                    "paid_cents": 10_000,
                    "reached": True,
                },
                {
                    "association": ref(above, "Cedar Above"),
                    "paid_cents": 10_001,
                    "reached": True,
                },
            ],
            "paid_cents": 30_000,
        },
    ]
    assert set(body["by_year"][0]) == {
        "year",
        "threshold",
        "associations",
        "paid_cents",
    }
    # Each year's sum equals the sum of that year's payments by month.
    for year in body["by_year"]:
        assert year["paid_cents"] == sum(
            row["paid_cents"] for row in year["associations"]
        )
        assert year["paid_cents"] == sum(
            month["paid_cents"]
            for month in body["by_month"]
            if month["month"].startswith(str(year["year"]))
        )
    # For each association the sum of its rows over the years is the
    # `paid_cents` of its row by association, and the totals are the sum of
    # all the rows.
    by_association = {row["association"]["name"]: row for row in body["by_association"]}
    assert list(by_association) == ["Aspen Below", "Birch At", "Cedar Above"]
    over_years: dict[str, int] = {}
    for year in body["by_year"]:
        for row in year["associations"]:
            name = row["association"]["name"]
            over_years[name] = over_years.get(name, 0) + row["paid_cents"]
    assert over_years == {
        name: row["paid_cents"] for name, row in by_association.items()
    }
    assert over_years == {
        "Aspen Below": 39_999,
        "Birch At": 40_000,
        "Cedar Above": 10_001,
    }
    assert body["totals"]["paid_cents"] == 90_000 == sum(over_years.values())
    assert body["totals"]["paid_count"] == 6
    assert body["totals"]["billed_cents"] == 90_000 + 77_000 + 88_000
    assert (body["totals"]["approved_cents"], body["totals"]["open_cents"]) == (
        77_000,
        88_000,
    )
    # An association's row is the sum of its rows, days to pay included:
    # 10 days and 204 days over two paid bills, and 17 over the third.
    assert by_association["Aspen Below"] == {
        "association": ref(below, "Aspen Below"),
        "bill_count": 3,
        "billed_cents": 39_999,
        "paid_cents": 39_999,
        "waiting_cents": 0,
        "days_to_pay": 77,
    }
    assert by_association["Cedar Above"]["waiting_cents"] == 77_000
    assert by_association["Birch At"]["bill_count"] == 3

    # A year with no row in the settings has a null threshold and a null
    # `reached` in every row.
    monkeypatch.setattr(
        vendor_settings, "REPORTING_THRESHOLDS", {2026: thresholds[2026]}
    )
    again = _get(client, _url(vendor_id), on=ON)
    assert again["by_year"][0] == body["by_year"][0]
    assert again["by_year"][1] == {
        **body["by_year"][1],
        "threshold": None,
        "associations": [
            {**row, "reached": None} for row in body["by_year"][1]["associations"]
        ],
    }
    monkeypatch.setattr(vendor_settings, "REPORTING_THRESHOLDS", {})
    assert [
        (year["threshold"], {row["reached"] for row in year["associations"]})
        for year in _get(client, _url(vendor_id))["by_year"]
    ] == [(None, {None}), (None, {None})]

    # A total above MAX_SAFE_CENTS answers 500, shown by replacing the
    # function that reads the rows: each row within the limit, and the
    # year's sum one cent over.
    def a_row(number: int, cents: int, year: int | None) -> VendorAssociationRow:
        return VendorAssociationRow(
            association_id=UUID(int=number),
            association_name=f"Association {number}",
            bill_count=1,
            billed_cents=cents,
            paid_count=1,
            paid_cents=cents,
            approved_count=0,
            approved_cents=0,
            open_count=0,
            open_cents=0,
            paid_days=3,
            paid_year=year,
        )

    half = 4_503_599_627_370_496
    assert 2 * half == MAX_SAFE_CENTS + 1
    figures = VendorFigureRows(by_association=[a_row(1, half - 1, 2025)], by_month=[])
    monkeypatch.setattr(vendors_api, "vendor_figure_rows", lambda vendor_id: figures)
    answer = _get(client, _url(vendor_id))
    assert answer["by_year"][0]["paid_cents"] == half - 1
    figures = VendorFigureRows(
        by_association=[a_row(1, half, 2025), a_row(2, half, 2025)], by_month=[]
    )
    response = client.get(_url(vendor_id))
    assert response.status_code == 500
    assert response.json() == TOO_LARGE
    # The same association in two years: its row by association is their
    # sum, which is one cent over.
    figures = VendorFigureRows(
        by_association=[a_row(1, half, 2025), a_row(1, half, 2026)], by_month=[]
    )
    response = client.get(_url(vendor_id), {"on": "2026-12-15"})
    assert response.status_code == 500
    assert response.json() == TOO_LARGE


# --- V2-17: a bill's row -------------------------------------------------------------


@pytest.mark.django_db
def test_a_bills_vendor_carries_its_standing(world: World) -> None:
    """protects=each bill of an association's list carries its vendor's
    standing on the day asked, by one statement more for the page;
    fails_when=a standing is given with no day, a bill carries another
    vendor's standing, a statement is sent for each bill or each vendor,
    or the vendor's own bills reading changes;
    no_claim=eleven vendors with two bills each in one association.
    """
    admin = world.admin
    vendors = vendors_in_every_state(admin)
    books = _books(world, "Marked Commons")
    for number, vendor_id in enumerate(vendors.values()):
        new_bill(admin, books, vendor_id, 1_000 + number, "2025-03-10")
        new_bill(admin, books, vendor_id, 2_000 + number, "2025-03-11")
    client = world.client("read_only")
    url = _bills_url(books.association_id)
    states = {str(vendor_id): state_of(label) for label, vendor_id in vendors.items()}

    def read(**query: Any) -> tuple[Any, list[str]]:
        with CaptureQueriesContext(connection) as captured:
            body = _get(client, url, **query)
        return body, _vendor_statements(captured)

    without, sent = read()
    # One statement names `vendor_bill`, with `on` and without.
    assert sum(1 for sql in sent if "vendor_bill" in sql) == 1
    assert not any("vendor_tax_form" in sql for sql in sent)
    assert len(without["items"]) == 22
    assert {item["vendor"]["standing"] for item in without["items"]} == {None}
    assert set(without["items"][0]["vendor"]) == {"id", "name", "standing"}

    with_day, sent = read(on=ON)
    assert sum(1 for sql in sent if "vendor_bill" in sql) == 1
    # And one reads the facts of the page's vendors, whatever their number.
    assert sum(1 for sql in sent if "vendor_tax_form" in sql) == 1
    assert len(sent) == 2
    assert [
        (item["vendor"]["id"], item["vendor"]["standing"]) for item in with_day["items"]
    ] == [
        (item["vendor"]["id"], {"state": states[item["vendor"]["id"]], "soon_days": 30})
        for item in without["items"]
    ]
    assert without == {
        "items": [
            {**item, "vendor": {**item["vendor"], "standing": None}}
            for item in with_day["items"]
        ],
        "next_cursor": None,
    }
    # A page of one bill and a later page, both of the bills that wait:
    # the same number of statements, and the standing of that bill's
    # vendor. The twenty-two bills all wait, so the list under `waiting`
    # holds the bills `with_day` holds, by due day and then by id: a
    # cursor of the list with no status would answer 422 there.
    due_first = sorted(
        with_day["items"], key=lambda item: (item["due_date"], item["id"])
    )
    page, sent = read(on=ON, limit=1, status="waiting")
    assert len(sent) == 2 and len(page["items"]) == 1
    assert page["items"][0] == due_first[0]
    second, sent = read(on=ON, limit=7, cursor=page["next_cursor"], status="waiting")
    assert len(sent) == 2
    assert second["items"] == due_first[1:8]
    # An association with a ledger and no bill: no vendor's facts are read.
    empty = _books(world, "Unmarked Commons")
    client = world.client("read_only")
    with CaptureQueriesContext(connection) as captured:
        assert _get(client, _bills_url(empty.association_id), on=ON)["items"] == []
    assert not any("vendor_tax_form" in sql["sql"] for sql in captured.captured_queries)
    # Another day, another standing: what is required is asked on every day
    # alike, so its two states stay.
    earlier = _get(client, url, on="2025-03-10")
    assert {item["vendor"]["standing"]["state"] for item in earlier["items"]} == {
        "good",
        "no_tax_form",
        "insurance_missing",
        "insurance_below",
    }
    # A day that is no day answers 422.
    for query in ({"on": "2026-02-31"}, {"on": "today"}, {"on": ""}, {"on": "2026"}):
        assert _status(client, url, **query) == 422, query

    # The vendor's own bills reading answers as it did: it has no standing
    # and takes no day into account.
    vendor_id = vendors["no_tax_form"]
    own = _get(client, f"/api/vendors/{vendor_id}/bills")
    assert _get(client, f"/api/vendors/{vendor_id}/bills", on=ON) == own
    assert len(own["items"]) == 2
    assert set(own["items"][0]) == {
        "id",
        "association",
        "invoice_number",
        "invoice_date",
        "description",
        "amount_cents",
        "fund",
        "status",
        "approved_on",
        "paid_date",
    }


# --- V2-19: nothing is written, and who may read --------------------------------------


@pytest.mark.django_db
def test_the_readings_change_nothing(world: World, api_client: ApiClient) -> None:
    """protects=the three readings, with their new parameters, write no row
    and are open to every staff role and to no one else;
    fails_when=a read inserts, updates or deletes anything but the session,
    a table's row count moves, a reading accepts a POST, answers without a
    session, or refuses a role;
    no_claim=eleven vendors with a paid bill each in one association.
    """
    admin = world.admin
    vendors = vendors_in_every_state(admin)
    books = _books(world, "Read Only Commons")
    for vendor_id in vendors.values():
        _paid(world, books, vendor_id, 1_000, "2025-03-10", "2025-03-12")
    vendor_id = vendors["insurance_expired"]
    requests: list[tuple[str, dict[str, Any]]] = [
        (LIST_URL, {"on": ON}),
        (LIST_URL, {"on": ON, "attention": "true"}),
        (LIST_URL, {"on": ON, "attention": "true", "q": "expired", "limit": 1}),
        (_url(vendor_id), {"on": ON}),
        (_url(vendor_id), {}),
        (_bills_url(books.association_id), {"on": ON}),
        (_bills_url(books.association_id), {"on": ON, "status": "paid", "limit": 2}),
    ]

    # 401 with no session.
    for url, query in requests:
        response = api_client.get(url, _query(query))
        assert response.status_code == 401, url
    # Each of the four roles reads them, and reads the same.
    answers = []
    for role in ROLES:
        client = world.client(role)
        answers.append([_get(client, url, **query) for url, query in requests])
    assert all(answer == answers[0] for answer in answers[1:])
    assert answers[0][0]["items"][0]["standing"] is not None

    client = world.client("read_only")
    set_company(world.company.id)
    counts = table_counts()
    with CaptureQueriesContext(connection) as captured:
        for url, query in requests:
            _get(client, url, **query)
    every = [entry["sql"] for entry in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in every if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql.upper() for sql in every)
    assert any("vendor_license" in sql for sql in every)
    set_company(world.company.id)
    assert table_counts() == counts
    # None accepts a POST.
    for url, query in requests:
        assert client.post(url, {}).status_code == 405, url
    set_company(world.company.id)
    assert table_counts() == counts


# --- V2-33: a vendor that is not active ------------------------------------------------


@pytest.mark.django_db
def test_attention_keeps_a_vendor_that_is_not_active(world: World) -> None:
    """protects=a vendor that is not active is given its standing as any
    other, and is listed among those that need attention when it is not in
    good standing;
    fails_when=`attention` leaves out a vendor that is not active, lists
    one that is in good standing, or an inactive vendor carries no
    standing;
    no_claim=two vendors made inactive by the command.
    """
    admin = world.admin
    no_form = new_vendor(admin, "Idle Without A Form")
    good = new_vendor(admin, "Idle In Good Standing")
    record_tax_form(admin, good)
    books = _books(world, "Idle Commons")
    for vendor_id in (no_form, good):
        new_bill(admin, books, vendor_id, 1_000, "2025-03-10")
        executed(
            "update_vendor", {"vendor_id": str(vendor_id), "is_active": False}, admin
        )
    client = world.client("read_only")

    every = _listed(client, on=ON)
    assert {
        name: (item["is_active"], item["standing"]["state"])
        for name, item in every.items()
    } == {
        FIXTURE_VENDOR: (True, "insurance_expired"),
        "Idle In Good Standing": (False, "good"),
        "Idle Without A Form": (False, "no_tax_form"),
    }
    needing = _listed(client, on=ON, attention="true")
    assert list(needing) == [FIXTURE_VENDOR, "Idle Without A Form"]
    assert needing["Idle Without A Form"] == every["Idle Without A Form"]
    # On a vendor's page and on a bill's row an inactive vendor is marked
    # as an active one is.
    assert _get(client, _url(no_form), on=ON)["standing"]["state"] == "no_tax_form"
    assert _get(client, _url(no_form), on=ON)["is_active"] is False
    assert _get(client, _url(good), on=ON)["standing"]["state"] == "good"
    bills = _get(client, _bills_url(books.association_id), on=ON)["items"]
    assert sorted(
        (item["vendor"]["name"], item["vendor"]["standing"]["state"]) for item in bills
    ) == [("Idle In Good Standing", "good"), ("Idle Without A Form", "no_tax_form")]


# --- V2-34: the end of the calendar ------------------------------------------------------


@pytest.mark.django_db
def test_the_readings_answer_for_the_last_day(world: World) -> None:
    """protects=each of the three readings answers for the last day a date
    can hold, and gives the state the rule gives;
    fails_when=a statement adds days to the day asked, or to a record's
    last day, so that the database refuses a date out of range;
    no_claim=one vendor whose cover ends on 9999-12-31 and one whose
    license does.
    """
    admin = world.admin
    covered = new_vendor(admin, "Covered To The End")
    record_tax_form(admin, covered)
    record_insurance(admin, covered, expires_on=LAST_DAY)
    licensed = new_vendor(admin, "Licensed To The End")
    record_tax_form(admin, licensed)
    record_license(admin, licensed, expires_on=LAST_DAY)
    books = _books(world, "Last Day Commons")
    for vendor_id in (covered, licensed):
        new_bill(admin, books, vendor_id, 1_000, "2025-03-10")
    client = world.client("read_only")
    set_company(world.company.id)
    facts = standing_facts([covered, licensed])

    for on, covered_state, licensed_state in (
        (LAST_DAY, "insurance_expiring", "license_expiring"),
        (datetime.date(9999, 12, 1), "insurance_expiring", "license_expiring"),
        (datetime.date(9999, 11, 30), "good", "good"),
        (datetime.date(1, 1, 1), "good", "good"),
    ):
        assert vendor_standing(facts[covered], on) == covered_state
        assert vendor_standing(facts[licensed], on) == licensed_state
        listed = _listed(client, on=on)
        assert listed["Covered To The End"]["standing"]["state"] == covered_state
        assert listed["Licensed To The End"]["standing"]["state"] == licensed_state
        needing = _listed(client, on=on, attention="true")
        assert ("Covered To The End" in needing) == (covered_state != "good")
        assert ("Licensed To The End" in needing) == (licensed_state != "good")
        # The fixture's vendor: expired on the last day, and in good
        # standing on the first.
        assert (FIXTURE_VENDOR in needing) == (on.year == 9999)
        detail = _get(client, _url(covered), on=on)
        assert detail["standing"]["state"] == covered_state
        assert detail["standing"]["insured_through"] == "9999-12-31"
        assert [row["state"] for row in detail["insurance"]] == [
            "expiring" if covered_state != "good" else "in_force"
        ]
        assert (
            _get(client, _url(licensed), on=on)["standing"]["state"] == licensed_state
        )
        bills = _get(client, _bills_url(books.association_id), on=on)["items"]
        assert {
            item["vendor"]["name"]: item["vendor"]["standing"]["state"]
            for item in bills
        } == {
            "Covered To The End": covered_state,
            "Licensed To The End": licensed_state,
        }


# --- docs/specs/v3-insurance-required.md: what a vendor must carry -------------------


def test_the_answers_name_every_state_of_the_rule() -> None:
    """protects=criterion 12, the server's half: the states an answer can
    give are those of the rule, in its order;
    fails_when=`StandingState` lacks a state of `STANDINGS`, holds another
    or holds them in another order;
    no_claim=the words of each state are held by a web test.
    """
    assert get_args(StandingState) == STANDINGS


@pytest.mark.django_db
def test_no_reading_sends_a_statement_more_for_a_requirement(world: World) -> None:
    """protects=criterion 13: the list sends one statement, a vendor's page
    four and the bills two, with and without a requirement and details;
    fails_when=what is required, or what stands on a certificate, is read
    by a statement of its own;
    no_claim=the statements that name a table of the vendors or of the
    requirement; three vendors with a bill each.
    """
    admin = world.admin
    books = _books(world, "Required Commons")
    vendors = [new_vendor(admin) for _ in range(3)]
    for vendor_id in vendors:
        record_tax_form(admin, vendor_id)
        new_bill(admin, books, vendor_id, 1_000, "2025-03-10")
    client = world.client("read_only")

    def sent(url: str, **query: Any) -> int:
        with CaptureQueriesContext(connection) as captured:
            _get(client, url, **query)
        return sum(
            "vendor" in query["sql"] or "liability_requirement" in query["sql"]
            for query in captured.captured_queries
        )

    def as_they_were() -> None:
        assert sent(LIST_URL) == 1
        assert sent(LIST_URL, on=ON) == 1
        assert sent(LIST_URL, on=ON, attention="true") == 1
        assert sent(_url(vendors[0])) == 4
        assert sent(_url(vendors[0]), on=ON) == 4
        assert sent(_bills_url(books.association_id), on=ON) == 2

    as_they_were()
    set_company(world.company.id)
    record_certificate(admin, vendors[0], cover_payload(), compensation_payload())
    record_certificate(admin, vendors[1], cover_payload(each_occurrence_cents=1))
    as_they_were()
    set_company(world.company.id)
    hold_to(admin)
    as_they_were()
    # The requirement does reach the three.
    assert [
        _get(client, _url(vendor_id), on=ON)["standing"]["state"]
        for vendor_id in vendors
    ] == ["good", "insurance_below", "insurance_missing"]


@pytest.mark.django_db
def test_a_vendors_page_gives_what_stands_on_a_certificate(world: World) -> None:
    """protects="What the readings gain": a certificate gives its first
    day, its amounts and its names as written, and says where the insured
    is another than the vendor; the page gives what is required now, and
    the two facts of it;
    fails_when=a value is lost or changed, an earlier certificate gives
    anything but nulls and an empty list, a name that is one by `same_name`
    is said to differ, or the requirement follows the day asked;
    no_claim=one vendor; the words are the page's.
    """
    admin = world.admin
    client = world.client("read_only")
    set_company(world.company.id)
    vendor_id = new_vendor(admin, "Harris & Sons, Inc.")
    record_tax_form(admin, vendor_id)
    plain = record_insurance(admin, vendor_id)
    markup = "<b>Oak Commons</b>"
    first = certificate_payload(
        vendor_id,
        compensation_payload(begins_on="2026-01-01"),
        cover_payload(each_occurrence_cents=LEAST_EACH // 2, total_cents=None),
        insured_name="Bright Roofs LLC",
        also_insured=["Alder Management", markup],
    )
    compensation, liability = (
        UUID(row_id)
        for row_id in executed("record_insurance_certificate", first, admin)[
            "certificate_ids"
        ]
    )
    body = _get(client, _url(vendor_id), on=ON)
    assert body["requirement"] is None
    assert body["standing"]["state"] == "good"
    names = {
        "insured_name": "Bright Roofs LLC",
        "also_insured": ["Alder Management", markup],
        "name_differs": True,
    }
    assert body["insurance"] == [
        {
            "id": str(liability),
            "kind": "general_liability",
            "carrier": CARRIER,
            "policy_number": "DEMO-GL-000042",
            "expires_on": "2031-06-01",
            "begins_on": "2024-06-01",
            "each_occurrence_cents": LEAST_EACH // 2,
            "total_cents": None,
            **names,
            "state": "in_force",
        },
        {
            "id": str(plain),
            "kind": "general_liability",
            "carrier": CARRIER,
            "policy_number": "DEMO-GL-000042",
            "expires_on": "2031-06-01",
            "begins_on": None,
            "each_occurrence_cents": None,
            "total_cents": None,
            "insured_name": None,
            "also_insured": [],
            "name_differs": False,
            "state": "replaced",
        },
        {
            "id": str(compensation),
            "kind": "workers_compensation",
            "carrier": CARRIER,
            "policy_number": "DEMO-WC-000042",
            "expires_on": "2031-06-01",
            "begins_on": "2026-01-01",
            "each_occurrence_cents": None,
            "total_cents": None,
            **names,
            "state": "in_force",
        },
    ]

    # What is required now is given on every day alike, and without one.
    set_company(world.company.id)
    hold_to(admin)
    required = {
        "certificate_required": True,
        "least_each_cents": LEAST_EACH,
        "least_total_cents": LEAST_TOTAL,
    }
    for query in ({}, {"on": ON}, {"on": "2020-01-01"}):
        assert _get(client, _url(vendor_id), **query)["requirement"] == required
    standing_now = _get(client, _url(vendor_id), on=ON)["standing"]
    assert (
        standing_now["state"],
        standing_now["insurance_missing"],
        standing_now["insurance_below"],
    ) == ("insurance_below", False, True)

    # One name, written another way, does not differ.
    set_company(world.company.id)
    record_certificate(admin, vendor_id, insured_name="HARRIS AND SONS")
    newest = _get(client, _url(vendor_id), on=ON)["insurance"][0]
    assert (newest["insured_name"], newest["name_differs"]) == (
        "HARRIS AND SONS",
        False,
    )

    # A requirement that is taken back is given as it is, and marks nobody.
    set_company(world.company.id)
    hold_to(
        admin,
        certificate_required=False,
        least_each_cents=None,
        least_total_cents=None,
    )
    body = _get(client, _url(vendor_id), on=ON)
    assert body["requirement"] == {
        "certificate_required": False,
        "least_each_cents": None,
        "least_total_cents": None,
    }
    assert body["standing"]["state"] == "good"
