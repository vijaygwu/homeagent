"""Test support for the reading of where the assessments go
(docs/specs/m3-4-where-the-assessments-go.md): the reading as a test asks
it, its lines and totals by their codes, a reader with a login who owns the
homes a test gives them, a home under a label of the test's choosing, and a
budget adopted on a day of the test's choosing.

Not a test module. No token and no password made here is ever printed.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.tests.world import World
from conftest import ApiClient, executed
from ledger.tests.books import Books
from ledger.tests.budgeting import budget_payload
from portal.tests.support import (
    Owner,
    new_email,
    new_person,
    set_owners,
    signed_up,
)
from tenancy.context import set_company

Json = dict[str, Any]

# The body of the 404 for a fiscal year that has no budget, of an association
# the reader owns a home in, and of the 500 for a figure a browser would read
# inexactly.
NO_BUDGET = {"detail": "No budget of that year"}
TOO_LARGE = {"detail": "figure too large"}
# What every answer of the portal says in `Cache-Control`.
NO_STORE = "no-store"
# The four figures of a line and of a total, in the order the tests write
# them.
FIGURES = ("budget_cents", "previous_budget_cents", "change_cents", "so_far_cents")
# A line's or a total's four figures.
Four = tuple[int, int | None, int | None, int | None]
# The two lists of a fund, each with the name of its total.
LISTS = (("comes_in", "comes_in_total"), ("pays_for", "pays_for_total"))


def path(association_id: UUID | str) -> str:
    return f"/api/portal/associations/{association_id}/assessments"


def ask(
    client: ApiClient, association_id: UUID | str, first_month: str | None = None
) -> Any:
    """GET the reading of an association, for the year `first_month` names
    or with no year named, and return the response whatever it is."""
    query = {} if first_month is None else {"first_month": first_month}
    return client.get(path(association_id), query)


def read(
    client: ApiClient, association_id: UUID, first_month: str | None = None
) -> Json:
    """The reading of an association, which must be answered 200."""
    response = ask(client, association_id, first_month)
    assert response.status_code == 200, response.content
    body: Json = response.json()
    assert set(body) == {"association", "years", "year", "homes"}
    return body


def four(row: Json) -> Four:
    """The four figures of a line or of a total."""
    return (
        row["budget_cents"],
        row["previous_budget_cents"],
        row["change_cents"],
        row["so_far_cents"],
    )


def lines_by_code(body: Json) -> dict[str, Four]:
    """Every line of the year in view by its account's code, with its four
    figures."""
    return {
        line["code"]: four(line)
        for fund in body["year"]["funds"]
        for name, _ in LISTS
        for line in fund[name]
    }


def totals(body: Json) -> dict[tuple[str, str], Four]:
    """The totals of the year in view, by fund code and by `comes_in` or
    `pays_for`, each with its four figures."""
    return {
        (fund["code"], name): four(fund[total])
        for fund in body["year"]["funds"]
        for name, total in LISTS
    }


def months(first: int, step: int) -> list[int]:
    """Twelve amounts for a budget's line, the first `first` and each next
    one `step` more: no two months are alike, so a month dropped or counted
    twice shows in their sum, which is 12 x first + 66 x step."""
    return [first + step * month for month in range(12)]


def adopt_on(
    actor: Actor, books: Books, first_month: str, adopted_on: str, **monthly_cents: Any
) -> None:
    """Run adopt_budget, which must succeed, for the fiscal year that
    starts in `first_month`, with the adoption dated `adopted_on` and one
    line for each account role named."""
    executed(
        "adopt_budget",
        budget_payload(books, first_month, adopted_on, **monthly_cents),
        actor,
    )


def home(world: World, association_id: UUID, label: str) -> UUID:
    """A new home of an association under a label of the test's choosing,
    with no owner."""
    result = executed(
        "create_unit",
        {
            "association_id": str(association_id),
            "label": label,
            "street": f"{label} Budget Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        world.admin,
    )
    return UUID(result["unit_id"])


@dataclass(frozen=True)
class Reader:
    """A person with a login to the owner portal, and a client signed in
    as them."""

    person_id: UUID
    email: str
    client: ApiClient


def reader_of(world: World, first_days: dict[UUID, str]) -> Reader:
    """A new person who owns each home of `first_days`, alone, from the day
    written beside it, and who has used a sign-up link: the client is
    signed in as them. An owner the home had before is an owner no longer
    from that day. The company is left set to the world's."""
    assert first_days, "a login is given to a person who owns a home"
    email = new_email("reader")
    person_id = new_person(world.admin, email)
    for unit_id, first_day in first_days.items():
        set_owners(world.admin, unit_id, [person_id], first_day)
    client = signed_up(
        world, Owner(person_id, email, next(iter(first_days)), world.company.id)
    )
    set_company(world.company.id)
    return Reader(person_id, email, client)
