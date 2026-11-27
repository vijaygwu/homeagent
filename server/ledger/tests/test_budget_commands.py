"""`adopt_budget`, in process and over HTTP (L8-1 to L8-4 and L8-6): what
it stores, what it refuses, what a payload must hold, who may call it, what
an agent may do with it, and what a replayed call does.

A budget posts nothing, so every test here also requires the journal and
the documents of its association to be as they were. Every test ends with
`budget_problems` reporting nothing for every association of the company:
see `no_budget_is_wrong`. Two adoptions at the same time are in
test_budget_real_commit.py, and the tables themselves in
test_budget_tables.py.
"""

import datetime
from collections.abc import Callable, Iterator
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.execute import autonomy_level
from actions.models import Proposal
from actions.registry import registered_commands
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import ApiClient, executed, run_command
from ledger.checks import budget_problems
from ledger.models import Budget, BudgetLine
from ledger.tests.books import (
    Books,
    books_of,
    journal,
    new_association,
    new_books,
    run_sql,
    set_up_payload,
)
from ledger.tests.budgeting import (
    EXPENSE_MONTHS,
    REVENUE_MONTHS,
    adopt,
    budget_payload,
    budget_rows,
    equal_months,
    months_from,
    stored_lines,
)
from ledger.tests.documents import document_rows
from tenancy.context import set_company
from tenancy.models import Association

MISSING = "01960000-0000-7000-8000-00000000dead"


@pytest.fixture(autouse=True)
def no_budget_is_wrong(world: World) -> Iterator[None]:
    """L8-8: `budget_problems` reports nothing after the fixture, and at
    the end of every test of this module, for every association of the
    company."""
    associations = list(Association.objects.values_list("id", flat=True))
    assert len(associations) == 2
    assert Budget.objects.count() == 1
    for association_id in associations:
        assert budget_problems(association_id) == []
    yield
    set_company(world.company.id)
    for association_id in Association.objects.values_list("id", flat=True):
        assert budget_problems(association_id) == [], association_id


@pytest.fixture
def clients(world: World) -> dict[str, ApiClient]:
    """One signed-in client per staff role."""
    return {role: world.client(role) for role in ROLES}


def _state(association_id: UUID) -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: the journal and the
    documents of an association, every budget and budget line of the
    company, and the row counts of every table."""
    counts = table_counts()
    del counts["audit_entry"]
    return (
        journal(association_id),
        document_rows(association_id),
        budget_rows(),
        counts,
    )


def _refused(
    world: World,
    clients: dict[str, ApiClient],
    payload: dict[str, Any],
    code: str,
    status: int = 409,
    role: str = "admin",
) -> None:
    """`adopt_budget`, called by the staff member with `role`, ends
    `rejected_invalid` with `code`, in process and over HTTP with `status`,
    and each time writes one audit entry and nothing else."""
    counts = table_counts()
    outcome = run_command("adopt_budget", payload, world.actors[role])
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert audit_entry_of(outcome).error_code == code
    response = post_command(clients[role], "adopt_budget", payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    set_company(world.company.id)
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 2}


def _july_books(world: World) -> Books:
    """A new association whose fiscal year starts in July, with a ledger
    for 2025."""
    association_id = UUID(
        executed(
            "create_association",
            {
                "name": f"July Association {uuid4().hex[:8]}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 7,
            },
            world.admin,
        )["association_id"]
    )
    executed("set_up_ledger", set_up_payload(association_id), world.admin)
    return books_of(association_id)


# --- L8-1: what is stored ------------------------------------------------------


@pytest.mark.django_db
def test_adopt_budget_stores_twelve_months(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a budget is stored month by month as it was given;
    fails_when=an amount lands in another month or account, or a line is
    missing;
    no_claim=two accounts.
    """
    books = new_books(world.admin, operating=50_000)
    association_id = books.association_id
    before = journal(association_id), document_rows(association_id)
    counts = table_counts()

    # One revenue and one expense account, twelve unequal amounts each. The
    # adoption may carry any date: here a day of the year before.
    payload = budget_payload(books, "2025-01", "2024-12-15")
    assert [line["monthly_cents"] for line in payload["lines"]] == [
        REVENUE_MONTHS,
        EXPENSE_MONTHS,
    ]
    outcome = run_command("adopt_budget", payload, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None and set(outcome.result) == {"budget_id"}
    budget = Budget.objects.get(pk=outcome.result["budget_id"])
    assert (
        budget.company_id,
        budget.association_id,
        budget.first_month,
        budget.adopted_on,
        budget.adopted_by_type,
        budget.adopted_by_id,
    ) == (
        world.company.id,
        association_id,
        datetime.date(2025, 1, 1),
        datetime.date(2024, 12, 15),
        "staff",
        world.staff_ids["admin"],
    )
    # 24 lines: each amount in the month its place in the list gives it,
    # under the account it was given for.
    months = months_from("2025-01")
    assert months[0] == datetime.date(2025, 1, 1)
    assert months[-1] == datetime.date(2025, 12, 1)
    assert stored_lines(budget.id) == {
        "operating_assessment_revenue": list(zip(months, REVENUE_MONTHS, strict=True)),
        "expense_landscaping": list(zip(months, EXPENSE_MONTHS, strict=True)),
    }
    lines = BudgetLine.objects.filter(budget_id=budget.id)
    assert lines.count() == 24
    assert set(lines.values_list("company_id", "association_id", "first_month")) == {
        (world.company.id, association_id, datetime.date(2025, 1, 1))
    }
    # One budget, 24 lines, one stored result and one audit entry, and
    # nothing in the books: a budget posts no entry.
    assert table_counts() == {
        **counts,
        "ledger_budget": counts["ledger_budget"] + 1,
        "ledger_budget_line": counts["ledger_budget_line"] + 24,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    assert (journal(association_id), document_rows(association_id)) == before
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.association_id) == (
        "adopt_budget",
        "executed",
        association_id,
    )

    # Over HTTP, as the accountant, for a year the ledger has no month of,
    # with the smallest and the largest amount a month may hold.
    edges = [0, 10**12, *range(1, 11)]
    response = post_command(
        clients["accountant"],
        "adopt_budget",
        budget_payload(books, "2031-01", reserve_interest_income=edges),
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["outcome"] == "executed" and set(body["result"]) == {"budget_id"}
    set_company(world.company.id)
    second = Budget.objects.get(pk=body["result"]["budget_id"])
    assert (second.first_month, second.adopted_by_type, second.adopted_by_id) == (
        datetime.date(2031, 1, 1),
        "staff",
        world.staff_ids["accountant"],
    )
    assert stored_lines(second.id) == {
        "reserve_interest_income": list(zip(months_from("2031-01"), edges, strict=True))
    }

    # The state of the months does not matter: the fixture's second
    # association has a closed January, and adopts a budget for that year.
    # Since M1 child 9 its fiscal year starts in February, so the year that
    # holds that January is 2024-02, which is itself closed.
    closed = books_of(world.company.association_ids[1])
    assert closed.periods["2025-01"].status == "closed"
    third = adopt(world.admin, closed, "2024-02")
    assert Budget.objects.get(pk=third).association_id == closed.association_id
    assert (journal(association_id), document_rows(association_id)) == before


# --- L8-2: what is refused -----------------------------------------------------


@pytest.mark.django_db
def test_adopt_budget_refusals(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=a budget cannot be adopted twice, for the wrong year, or on
    an account that is not income or spending;
    fails_when=a refused call stores anything, or a wrong budget is
    accepted;
    no_claim=one association per case.
    """
    books = new_books(world.admin, operating=50_000)
    association_id = books.association_id
    other = new_books(world.admin)
    no_ledger = new_association(world.admin)
    july = _july_books(world)
    before = _state(association_id)

    # An association with no ledger, naming accounts that exist.
    _refused(
        world,
        clients,
        {**budget_payload(books, "2025-01"), "association_id": str(no_ledger)},
        "not_set_up",
    )
    # A year that does not start in the association's first month: February
    # where the year starts in January, and January where it starts in July.
    _refused(world, clients, budget_payload(books, "2025-02"), "not_fiscal_year_start")
    assert Association.objects.get(pk=july.association_id).fiscal_year_start_month == 7
    _refused(world, clients, budget_payload(july, "2025-01"), "not_fiscal_year_start")
    # An account of another association of the same company: alone, among
    # the association's own, and when the association's own is one a budget
    # may not name. The wrong association is found first.
    foreign = {
        "account_id": other.account_id("expense_landscaping"),
        "monthly_cents": equal_months(500),
    }
    payload = budget_payload(books, "2025-01")
    for lines in (
        [foreign],
        [*payload["lines"], foreign],
        [
            {
                "account_id": books.account_id("operating_cash"),
                "monthly_cents": equal_months(500),
            },
            foreign,
        ],
    ):
        _refused(world, clients, {**payload, "lines": lines}, "wrong_association")
    # An account that is not revenue and not an expense: an asset, a
    # liability and an equity account, each tried, alone and among accounts
    # a budget may name.
    for role in ("operating_cash", "operating_payable", "reserve_fund_balance"):
        assert books.accounts[role].type in ("asset", "liability", "equity")
        _refused(
            world,
            clients,
            budget_payload(books, "2025-01", **{role: equal_months(500)}),
            "not_budgetable",
        )
        _refused(
            world,
            clients,
            budget_payload(
                books,
                "2025-01",
                operating_assessment_revenue=REVENUE_MONTHS,
                **{role: equal_months(500)},
            ),
            "not_budgetable",
        )
    # An association and an account that do not exist.
    _refused(
        world,
        clients,
        {**budget_payload(books, "2025-01"), "association_id": MISSING},
        "not_found",
        404,
    )
    _refused(
        world,
        clients,
        {
            **payload,
            "lines": [
                *payload["lines"],
                {"account_id": MISSING, "monthly_cents": equal_months(500)},
            ],
        },
        "not_found",
        404,
    )
    assert _state(association_id) == before
    assert not Budget.objects.filter(
        association_id__in=(association_id, july.association_id, no_ledger)
    ).exists()

    # The same year, in the association's own first month, is adopted. A
    # second budget for it is refused, whatever it holds.
    first = adopt(world.admin, books, "2025-01")
    adopted = _state(association_id)
    _refused(world, clients, budget_payload(books, "2025-01"), "already_adopted")
    _refused(
        world,
        clients,
        budget_payload(books, "2025-01", "2025-06-30", expense_pool=equal_months(9)),
        "already_adopted",
    )
    assert _state(association_id) == adopted
    assert list(
        Budget.objects.filter(association_id=association_id).values_list(
            "id", flat=True
        )
    ) == [first]
    # July of that year is the July association's first month.
    adopt(world.admin, july, "2025-07")
    assert set(
        stored_lines(Budget.objects.get(association_id=july.association_id).id)[
            "expense_landscaping"
        ]
    ) == set(zip(months_from("2025-07"), EXPENSE_MONTHS, strict=True))
    assert months_from("2025-07")[-1] == datetime.date(2026, 6, 1)


@pytest.mark.django_db
def test_a_budget_for_the_next_fiscal_year_is_adopted(world: World) -> None:
    """An association that has adopted a budget for one fiscal year adopts
    one for the next, and each year keeps its own lines."""
    books = new_books(world.admin)
    this_year = adopt(world.admin, books, "2025-01")
    outcome = run_command(
        "adopt_budget",
        budget_payload(books, "2026-01", expense_pool=equal_months(7_000)),
        world.actors["accountant"],
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    next_year = UUID(outcome.result["budget_id"])
    assert next_year != this_year
    assert list(
        Budget.objects.filter(association_id=books.association_id)
        .order_by("first_month")
        .values_list("id", "first_month")
    ) == [
        (this_year, datetime.date(2025, 1, 1)),
        (next_year, datetime.date(2026, 1, 1)),
    ]
    assert stored_lines(next_year) == {
        "expense_pool": [(month, 7_000) for month in months_from("2026-01")]
    }
    assert set(stored_lines(this_year)) == {
        "operating_assessment_revenue",
        "expense_landscaping",
    }


# --- L8-3: what a payload must hold --------------------------------------------


def _line(books: Books, role: str, cents: Any) -> dict[str, Any]:
    return {"account_id": books.account_id(role), "monthly_cents": cents}


PAYLOAD_CASES: dict[str, Callable[[Books], list[dict[str, Any]]]] = {
    "no line": lambda books: [],
    "101 lines": lambda books: [
        {"account_id": str(uuid4()), "monthly_cents": equal_months(1)}
        for _ in range(101)
    ],
    "11 amounts": lambda books: [_line(books, "expense_pool", [1] * 11)],
    "13 amounts": lambda books: [_line(books, "expense_pool", [1] * 13)],
    "a negative amount": lambda books: [
        _line(books, "expense_pool", [*equal_months(1)[:11], -1])
    ],
    "a float": lambda books: [
        _line(books, "expense_pool", [*equal_months(1)[:11], 1.0])
    ],
    "an amount above 10^12": lambda books: [
        _line(books, "expense_pool", [10**12 + 1, *equal_months(1)[:11]])
    ],
    "an account named twice": lambda books: [
        _line(books, "expense_pool", equal_months(1)),
        _line(books, "expense_landscaping", equal_months(1)),
        _line(books, "expense_pool", equal_months(2)),
    ],
}


@pytest.mark.parametrize("case", list(PAYLOAD_CASES))
@pytest.mark.django_db
def test_adopt_budget_payload_rules(
    world: World, clients: dict[str, ApiClient], books: Books, case: str
) -> None:
    """A budget with no line, with 101 lines, with a list of 11 or of 13
    amounts, with a negative amount, a float or an amount above 10^12, or
    that names an account twice ends `validation_error`, in process and
    with 422 over HTTP, and stores nothing."""
    before = _state(books.association_id)
    payload = {**budget_payload(books, "2026-01"), "lines": PAYLOAD_CASES[case](books)}
    _refused(world, clients, payload, "validation_error", 422)
    assert _state(books.association_id) == before
    # The same payload with the one fault taken out is not a validation
    # error: 100 lines that name no account end `not_found`, and the others
    # are adopted. So the refusal above is the fault and nothing else.
    if case == "no line":
        sound = budget_payload(books, "2026-01")["lines"]
    elif case == "101 lines":
        sound = payload["lines"][:100]
    elif case == "an account named twice":
        sound = payload["lines"][:2]
    else:
        sound = [_line(books, "expense_pool", [0, 10**12, *equal_months(1)[:10]])]
    outcome = run_command("adopt_budget", {**payload, "lines": sound}, world.admin)
    assert (outcome.outcome, outcome.error_code) == (
        ("rejected_invalid", "not_found") if case == "101 lines" else ("executed", None)
    ), outcome


# --- L8-4: who may adopt ---------------------------------------------------------


@pytest.mark.django_db
def test_adopt_budget_roles(world: World, clients: dict[str, ApiClient]) -> None:
    """`adopt_budget` ends `executed` for an admin and for an accountant,
    and `denied_permission` for a manager and a read-only user, in process
    and with 403 over HTTP. A denied call writes nothing but its audit
    entry."""
    wrong = []
    for year, role in enumerate(ROLES, start=2026):
        allowed = role in ("admin", "accountant")
        books = new_books(world.admin)
        payload = budget_payload(books, f"{year}-01")
        before = _state(books.association_id)
        outcome = run_command("adopt_budget", payload, world.actors[role])
        expected: tuple[str, str | None] = (
            ("executed", None) if allowed else ("denied_permission", "forbidden")
        )
        if (outcome.outcome, outcome.error_code) != expected:
            wrong.append((role, outcome.outcome, outcome.error_code))
        # Over HTTP, for the fiscal year after that one.
        response = post_command(
            clients[role], "adopt_budget", budget_payload(books, f"{year + 1}-01")
        )
        set_company(world.company.id)
        if response.status_code != (200 if allowed else 403):
            wrong.append((role, "http", response.status_code))
        adopted = Budget.objects.filter(association_id=books.association_id)
        if allowed:
            assert set(adopted.values_list("adopted_by_type", "adopted_by_id")) == {
                ("staff", world.staff_ids[role])
            }
            assert adopted.count() == 2
        else:
            assert response.json()["outcome"] == "denied_permission"
            assert _state(books.association_id) == before
    assert wrong == []


@pytest.mark.django_db
def test_agent_cannot_adopt_budget(world: World) -> None:
    """protects=an agent can propose a budget and never adopt one;
    fails_when=an agent's call is carried out at any level;
    no_claim=one agent; the stored `auto` row is written by raw SQL.
    """
    assert registered_commands()["adopt_budget"].agent_may_execute is False
    assert registered_commands()["adopt_budget"].moves_money is False
    admin, agent = world.admin, world.agent
    books = new_books(admin)
    association_id = books.association_id
    payload = budget_payload(books, "2025-01")

    # At the default level the agent's call is proposed, and nothing is
    # stored but the proposal.
    assert autonomy_level(association_id, "adopt_budget") == "suggest"
    before = _state(association_id)
    proposed = run_command("adopt_budget", payload, agent)
    assert proposed.outcome == "proposed", proposed
    after = _state(association_id)
    assert after[:3] == before[:3]
    assert after[3] == {
        **before[3],
        "proposal": before[3]["proposal"] + 1,
        "command_result": before[3]["command_result"] + 1,
    }
    assert proposed.result is not None
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    assert (proposal.command_name, proposal.reason, proposal.status) == (
        "adopt_budget",
        "suggest",
        "pending",
    )

    # `auto` is refused for the command, for the association and for the
    # whole company; `suggest` and `off` are accepted.
    for scope in ({"association_id": str(association_id)}, {}):
        refused = run_command(
            "set_autonomy_level",
            {**scope, "command_name": "adopt_budget", "level": "auto"},
            admin,
        )
        assert (refused.outcome, refused.error_code, refused.detail) == (
            "rejected_invalid",
            "validation_error",
            "payload: level_not_allowed",
        )
    for level in ("suggest", "off"):
        executed(
            "set_autonomy_level",
            {"command_name": "adopt_budget", "level": level},
            admin,
        )
        assert autonomy_level(association_id, "adopt_budget") == level

    # A row written around the command, for the association and for the
    # whole company: at `auto` and at `suggest` the agent's call is still
    # only proposed, and at `off` it is blocked. Nothing is ever adopted.
    endings = {"auto": "proposed", "suggest": "proposed", "off": "blocked_off"}
    for scope_id in (association_id, None):
        for level, ending in endings.items():
            run_sql("DELETE FROM autonomy_setting WHERE command_name = 'adopt_budget'")
            run_sql(
                "INSERT INTO autonomy_setting (company_id, association_id, "
                "command_name, level) VALUES (%s, %s, 'adopt_budget', %s)",
                [world.company.id, scope_id, level],
            )
            assert autonomy_level(association_id, "adopt_budget") == level
            stored = _state(association_id)
            outcome = run_command("adopt_budget", payload, agent)
            assert outcome.outcome == ending, (level, outcome)
            assert _state(association_id)[:3] == stored[:3], level
    assert not Budget.objects.filter(association_id=association_id).exists()

    # A manager may not approve what a manager may not do. When an
    # accountant approves the proposal, the budget is stored with that
    # accountant as the one who adopted it.
    denied = run_command(
        "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors["manager"]
    )
    assert denied.outcome == "denied_permission", denied
    assert not Budget.objects.filter(association_id=association_id).exists()
    approved = executed(
        "approve_proposal",
        {"proposal_id": str(proposal.id)},
        world.actors["accountant"],
    )
    budget = Budget.objects.get(association_id=association_id)
    assert str(budget.id) == approved["result"]["budget_id"]
    assert (budget.adopted_by_type, budget.adopted_by_id, budget.first_month) == (
        "staff",
        world.staff_ids["accountant"],
        datetime.date(2025, 1, 1),
    )
    assert BudgetLine.objects.filter(budget_id=budget.id).count() == 24


# --- L8-6: a replayed call --------------------------------------------------------


@pytest.mark.django_db
def test_a_replayed_adoption_inserts_nothing(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """The same `adopt_budget` call under the same key returns the stored
    result and inserts nothing, in process and over HTTP; a different
    payload under that key is refused."""
    books = new_books(world.admin)
    payload = budget_payload(books, "2025-01")
    key = uuid4().hex
    first = run_command("adopt_budget", payload, world.admin, key)
    assert (first.outcome, first.replayed) == ("executed", False), first
    stored = _state(books.association_id)
    audits = AuditEntry.objects.count()
    again = run_command("adopt_budget", payload, world.admin, key)
    assert (again.outcome, again.replayed, again.result, again.audit_id) == (
        "executed",
        True,
        first.result,
        first.audit_id,
    )
    assert _state(books.association_id) == stored
    assert AuditEntry.objects.count() == audits
    # Another payload under the same key is another call.
    other = run_command(
        "adopt_budget", budget_payload(books, "2026-01"), world.admin, key
    )
    assert (other.outcome, other.error_code) == (
        "rejected_invalid",
        "key_reuse_mismatch",
    )
    assert _state(books.association_id) == stored

    # Over HTTP: the second answer is the first, and one budget is stored.
    http_key = uuid4().hex
    next_year = budget_payload(books, "2026-01")
    answers = [
        post_command(clients["admin"], "adopt_budget", next_year, http_key)
        for _ in range(2)
    ]
    assert [answer.status_code for answer in answers] == [200, 200]
    assert answers[0].json() == answers[1].json()
    set_company(world.company.id)
    assert Budget.objects.filter(association_id=books.association_id).count() == 2
    assert BudgetLine.objects.filter(association_id=books.association_id).count() == 48
    # Without the key the same payload is a second budget for the year.
    retried = run_command("adopt_budget", payload, world.admin)
    assert (retried.outcome, retried.error_code) == (
        "rejected_invalid",
        "already_adopted",
    )
