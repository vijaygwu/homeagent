"""The four statement endpoints (L8-15): an association's balance sheet,
income statement, owners' balances by age and vendors' bills by age for one
month.
"""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, TwoCompanies
from ledger import statements
from ledger.api import MAX_SAFE_CENTS
from ledger.statements_api import Statement
from ledger.tests.books import Books, new_association
from ledger.tests.budgeting import EXPENSE_MONTHS, REVENUE_MONTHS, adopt
from ledger.tests.reporting import (
    assert_statements_tie,
    first_day,
    three_months,
)
from tenancy.context import set_company

REPO_ROOT = Path(__file__).resolve().parents[3]
MISSING = "01960000-0000-7000-8000-00000000dead"
NOT_FOUND = {"detail": "not found"}
# Each endpoint's last path segment, with the function of
# ledger/statements.py that computes its body.
ENDPOINTS = {
    "balance-sheet": "balance_sheet",
    "income-statement": "income_statement",
    "receivables-aging": "receivables_aging",
    "payables-aging": "payables_aging",
}
# In each statement's body, where one figure is: a path of keys and indexes
# to a dict, and the key of the figure in it. The first is a row's own
# figure and the second a total.
FIGURES: dict[str, list[tuple[tuple[Any, ...], str]]] = {
    "balance-sheet": [
        (("funds", 0, "assets", 0), "amount_cents"),
        (("funds", 1, "fund_balance"), "net_income_ytd_cents"),
    ],
    "income-statement": [
        (("funds", 0, "expense_accounts", 1), "month_actual_cents"),
        (("funds", 1, "net"), "annual_budget_cents"),
    ],
    "receivables-aging": [
        (("items", 0), "days_0_30_cents"),
        ((), "prepaid_account_cents"),
    ],
    "payables-aging": [
        (("funds", 0, "items", 0), "days_31_60_cents"),
        (("funds", 1), "payable_account_cents"),
    ],
}


def _url(association_id: UUID | str, endpoint: str) -> str:
    return f"/api/associations/{association_id}/{endpoint}"


def _as_json(body: Any) -> Any:
    """A body of ledger/statements.py as the API writes it: ids and dates
    as text."""
    return json.loads(json.dumps(body, default=str))


def _books_with_a_budget(world: World) -> Books:
    months = three_months(world)
    adopt(
        world.admin,
        months.books,
        "2025-01",
        operating_assessment_revenue=REVENUE_MONTHS,
        expense_landscaping=EXPENSE_MONTHS,
    )
    return months.books


@pytest.mark.django_db
def test_statement_endpoints_return_the_statements(world: World) -> None:
    """Each endpoint answers with the body its function of
    ledger/statements.py computes, written as JSON: every id as text,
    every date as YYYY-MM-DD, every amount an integer of cents."""
    books = _books_with_a_budget(world)
    client = world.client("accountant")
    for endpoint, function in ENDPOINTS.items():
        for period in ("2025-01", "2025-02", "2025-03"):
            response = client.get(
                _url(books.association_id, endpoint), {"period": period}
            )
            assert response.status_code == 200, (endpoint, response.content)
            set_company(world.company.id)
            computed = getattr(statements, function)(
                books.association_id, first_day(period)
            )
            assert response.json() == _as_json(computed), (endpoint, period)
    # What each body starts with, and what it holds after that.
    bodies = {
        endpoint: client.get(
            _url(books.association_id, endpoint), {"period": "2025-02"}
        ).json()
        for endpoint in ENDPOINTS
    }
    for body in bodies.values():
        assert list(body)[:2] == ["association", "period"]
        assert body["association"]["id"] == str(books.association_id)
        assert body["period"] == {
            "label": "2025-02",
            "first_day": "2025-02-01",
            "last_day": "2025-02-28",
            "status": "open",
            "closed_at": None,
        }
    assert list(bodies["balance-sheet"])[2:] == ["fiscal_year", "funds"]
    assert list(bodies["income-statement"])[2:] == ["fiscal_year", "budget", "funds"]
    assert list(bodies["receivables-aging"])[2:] == [
        "items",
        "totals",
        "units_owing",
        "units_in_credit",
        "receivable_account_cents",
        "prepaid_account_cents",
    ]
    assert list(bodies["payables-aging"])[2:] == ["funds"]
    assert bodies["income-statement"]["budget"] == {
        "first_month": "2025-01",
        "adopted_on": "2025-01-01",
    }
    # A negative figure is sent with its sign: in March interest income has
    # a debit of 300 and no credit.
    march = client.get(
        _url(books.association_id, "income-statement"), {"period": "2025-03"}
    ).json()
    interest = march["funds"][1]["revenue_accounts"][1]
    assert (interest["code"], interest["month_actual_cents"]) == ("4600", -300)
    set_company(world.company.id)
    assert_statements_tie(books.association_id)


@pytest.mark.parametrize("endpoint", list(ENDPOINTS))
@pytest.mark.django_db
def test_statement_endpoints_answer_401_404_422_and_every_role(
    world: World, two_companies: TwoCompanies, api_client: ApiClient, endpoint: str
) -> None:
    """The endpoint answers 401 without a session; 200 to each of the four
    roles; 404 for another company's association, for an association with
    no ledger, for one that does not exist and for a month with no period;
    and 422 for a `period` that is not a `Month`."""
    a, b = world.company, two_companies.b
    association_id = a.association_ids[0]
    response = api_client.get(_url(association_id, endpoint), {"period": "2025-01"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}

    for role in ROLES:
        client = world.client(role)
        answered = client.get(_url(association_id, endpoint), {"period": "2025-01"})
        assert answered.status_code == 200, role
        body = answered.json()
        assert body["association"] == {
            "id": str(association_id),
            "name": "Alder Association 1",
        }
        assert body["period"]["label"] == "2025-01"

    client = world.client("read_only")
    no_ledger = new_association(world.admin)
    # Company B's first association has a ledger, a period for that month
    # and a budget of its own.
    for other in (b.association_ids[0], b.association_ids[1], no_ledger, MISSING):
        answered = client.get(_url(other, endpoint), {"period": "2025-01"})
        assert answered.status_code == 404, other
        assert answered.json() == NOT_FOUND
    # A month the ledger has no period for.
    for period in ("2024-12", "2026-01", "2099-12"):
        answered = client.get(_url(association_id, endpoint), {"period": period})
        assert answered.status_code == 404, period
        assert answered.json() == NOT_FOUND
    # A `period` that is not a Month, or is missing.
    for period in (
        "2025-13",
        "2025-1",
        "2025-00",
        "1999-12",
        "January",
        "2025-01-31",
        "",
    ):
        answered = client.get(_url(association_id, endpoint), {"period": period})
        assert answered.status_code == 422, period
    assert client.get(_url(association_id, endpoint)).status_code == 422
    assert (
        client.get(_url("not-an-id", endpoint), {"period": "2025-01"}).status_code
        == 422
    )


@pytest.mark.parametrize("endpoint", list(ENDPOINTS))
@pytest.mark.django_db
def test_statement_endpoints_refuse_a_figure_too_large(
    world: World, monkeypatch: pytest.MonkeyPatch, endpoint: str
) -> None:
    """A figure above 9,007,199,254,740,991 in absolute value, positive and
    negative each tried, in a row and in a total, answers 500 `figure too
    large`; a figure of exactly that, and of exactly minus that, is
    sent."""
    books = _books_with_a_budget(world)
    client = world.client("admin")
    function = ENDPOINTS[endpoint]
    real: Statement = getattr(statements, function)
    url = _url(books.association_id, endpoint)

    def answer_with(path: tuple[Any, ...], key: str, figure: int) -> Any:
        """The endpoint's answer when its statement holds `figure` at that
        place, and what the place held."""

        def swapped(association_id: UUID, day: Any) -> dict[str, Any] | None:
            body = real(association_id, day)
            assert body is not None
            target: Any = body
            for step in path:
                target = target[step]
            assert isinstance(target[key], int)
            target[key] = figure
            return body

        monkeypatch.setattr(statements, function, swapped)
        response = client.get(url, {"period": "2025-02"})
        monkeypatch.setattr(statements, function, real)
        set_company(world.company.id)
        return response

    assert MAX_SAFE_CENTS == 9_007_199_254_740_991
    for path, key in FIGURES[endpoint]:
        for sign in (1, -1):
            too_large = answer_with(path, key, sign * (MAX_SAFE_CENTS + 1))
            assert too_large.status_code == 500, (path, key, sign)
            assert too_large.json() == {"detail": "figure too large"}
            largest = answer_with(path, key, sign * MAX_SAFE_CENTS)
            assert largest.status_code == 200, (path, key, sign)
            target: Any = largest.json()
            for step in path:
                target = target[step]
            assert target[key] == sign * MAX_SAFE_CENTS
    # With nothing swapped the endpoint answers as it did.
    assert client.get(url, {"period": "2025-02"}).status_code == 200


@pytest.mark.django_db
def test_the_statement_endpoints_change_nothing(world: World) -> None:
    """Reading the four statements writes no row, reads the books with one
    statement each, and the endpoints accept no POST."""
    books = _books_with_a_budget(world)
    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()
    for endpoint in ENDPOINTS:
        with CaptureQueriesContext(connection) as captured:
            response = client.get(
                _url(books.association_id, endpoint), {"period": "2025-02"}
            )
        assert response.status_code == 200
        queries = [query["sql"] for query in captured.captured_queries]
        changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
        written = [sql for sql in queries if sql.lstrip().upper().startswith(changing)]
        # The session is the only thing a read may touch.
        assert all("django_session" in sql for sql in written), written
        # One statement reads the ledger: the statement is one moment of
        # the database.
        assert len([sql for sql in queries if "ledger_period" in sql]) == 1, endpoint
        assert (
            len([sql for sql in queries if "ledger_" in sql or "journal_" in sql]) == 1
        )
        assert client.post(_url(books.association_id, endpoint), {}).status_code == 405
    set_company(world.company.id)
    assert table_counts() == counts


def test_the_exported_schema_holds_the_four_operations() -> None:
    """`web/openapi.json` and `web/src/api/schema.d.ts`, which `make types`
    writes and the gate requires to be committed as generated, hold the
    four operations with their query parameter and their four answers."""
    schema = json.loads((REPO_ROOT / "web" / "openapi.json").read_bytes())
    generated = (REPO_ROOT / "web" / "src" / "api" / "schema.d.ts").read_text()
    bodies = {
        "balance-sheet": "BalanceSheetOut",
        "income-statement": "IncomeStatementOut",
        "receivables-aging": "ReceivablesAgingOut",
        "payables-aging": "PayablesAgingOut",
    }
    assert set(bodies) == set(ENDPOINTS)
    for endpoint, body in bodies.items():
        path = f"/api/associations/{{association_id}}/{endpoint}"
        assert set(schema["paths"][path]) == {"get"}
        operation = schema["paths"][path]["get"]
        parameters = {
            (parameter["name"], parameter["in"], parameter["required"])
            for parameter in operation["parameters"]
        }
        assert parameters == {
            ("association_id", "path", True),
            ("period", "query", True),
        }
        assert set(operation["responses"]) == {"200", "404", "500"}
        answer = operation["responses"]["200"]["content"]["application/json"]["schema"]
        assert answer == {"$ref": f"#/components/schemas/{body}"}
        assert body in schema["components"]["schemas"]
        assert f'"{path}"' in generated
        assert f'components["schemas"]["{body}"]' in generated
