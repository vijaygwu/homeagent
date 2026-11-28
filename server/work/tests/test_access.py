"""Who may read the board and the queue, and what reading them does (W-7,
W-8): 401 with no session, every role, nothing of another company, nothing
written, and a number of queries that does not grow with the associations.
"""

from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts, table_rows
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, staff_actor
from ledger.tests.books import books_of, new_association
from ledger.tests.payments import new_bill
from tenancy.context import set_company
from work.tests.support import (
    BOARD,
    QUEUE,
    banked_books,
    board,
    counts_of,
    items_of,
    queue,
    quiet_statement,
    reconciled_statement,
)


@pytest.mark.django_db
def test_the_two_endpoints_need_a_session_and_answer_every_role(
    world: World, api_client: ApiClient
) -> None:
    """protects=W-7: nobody reads the work without signing in, and every
    staff role may read it, `read_only` too;
    fails_when=either endpoint answers anything but 401 with no session,
    or anything but 200 to one of the four roles;
    no_claim=the fixture's company; an owner's session is refused by
    `test_sessions_do_not_cross`, which walks every operation of the
    schema.
    """
    for path in (BOARD, QUEUE):
        response = api_client.get(path)
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Unauthorized"}
        response = api_client.get(path, {"scope": "all"})
        assert response.status_code == 401, path
    response = api_client.get(QUEUE, {"association_id": str(world.association_id)})
    assert response.status_code == 401

    for role in ROLES:
        client = world.client(role)
        assert len(board(client, scope="all")["items"]) == 2, role
        assert counts_of(queue(client, scope="all")) == {
            "proposal": 1,
            "invoice_email": 1,
        }, role
        assert queue(client, association_id=world.association_id)["association"] == {
            "id": str(world.association_id),
            "name": "Alder Association 1",
        }


@pytest.mark.django_db
def test_the_work_of_another_company_is_not_shown(
    two_companies: TwoCompanies,
) -> None:
    """protects=W-7: a staff member sees the work of their own company and
    nothing of another's;
    fails_when=the board lists another company's association, counts its
    items, or the queue lists one of them;
    no_claim=two companies, the second with one open bill more than the
    first; the fence is what keeps them apart, and no query here filters
    by company.
    """
    a, b = two_companies.a, two_companies.b
    # Company B gains an open bill on its first association.
    set_company(b.id)
    new_bill(
        staff_actor(b.admin_id),
        books_of(b.association_ids[0]),
        b.vendor_id,
        9_900,
        "2025-03-10",
    )
    set_company(None)

    as_a = ApiClient()
    assert as_a.login(a.admin_email).status_code == 200
    shown = board(as_a, scope="all")
    assert [item["association_id"] for item in shown["items"]] == [
        str(association_id) for association_id in a.association_ids
    ]
    assert [item["name"] for item in shown["items"]] == [
        "Alder Association 1",
        "Alder Association 2",
    ]
    assert {item["waiting"] for item in shown["items"]} == {0}
    assert shown["unplaced"] == 2
    listed = queue(as_a, scope="all")
    assert counts_of(listed) == {"proposal": 1, "invoice_email": 1}
    assert [entry["agent"] for entry in items_of(listed, "proposal")] == ["Alder Agent"]
    assert [entry["title"] for entry in items_of(listed, "invoice_email")] == [
        "Invoice Alder-0002"
    ]
    assert (
        as_a.get(QUEUE, {"association_id": str(b.association_ids[0])}).status_code
        == 404
    )

    # Company B sees its own, the bill among them.
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    shown = board(as_b, scope="all")
    assert [item["name"] for item in shown["items"]] == [
        "Birch Association 1",
        "Birch Association 2",
    ]
    assert [item["kinds"] for item in shown["items"]] == [{"bill_to_approve": 1}, {}]
    listed = queue(as_b, scope="all")
    assert counts_of(listed) == {
        "proposal": 1,
        "invoice_email": 1,
        "bill_to_approve": 1,
    }
    assert [entry["agent"] for entry in items_of(listed, "proposal")] == ["Birch Agent"]


def _queries(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


@pytest.mark.django_db
def test_reading_the_work_changes_nothing(world: World) -> None:
    """protects=W-7 and rule 1: the two endpoints read; no row and no
    audit entry is written by either, in any scope;
    fails_when=a request to either endpoint runs a statement that changes
    a row other than the session's, or a fenced table holds another row
    afterwards;
    no_claim=the fixture's company with one reconciled statement of an
    open month more, so that every kind's rows are read.
    """
    books, accounts = banked_books(world, "operating_cash")
    reconciled_statement(world.admin, accounts["operating_cash"], "operating_cash")
    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    statements: list[str] = []
    for path, query in (
        (BOARD, {}),
        (BOARD, {"scope": "all"}),
        (BOARD, {"scope": "mine"}),
        (QUEUE, {}),
        (QUEUE, {"scope": "all"}),
        (QUEUE, {"scope": "mine"}),
        (QUEUE, {"association_id": str(books.association_id)}),
    ):
        statements += _queries(client, path, **query)

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries


@pytest.mark.django_db
def test_the_number_of_queries_does_not_grow_with_the_associations(
    world: World,
) -> None:
    """protects=W-8: the board and the queue ask the database the same
    number of times with 3 associations without books as with 30, and
    whether a reconciliation is current is worked out for a reconciled
    statement of an open month and for no other;
    fails_when=either endpoint runs a query for each association, or the
    books' figures are read for a statement that is not reconciled or
    whose month is closed;
    no_claim=associations without books only; the number may grow with the
    reconciled statements of open months, as the spec allows.
    """
    admin = world.admin
    client = world.client("admin")
    figures = "WITH cash AS"

    def asked() -> dict[str, list[str]]:
        return {
            "board, all": _queries(client, BOARD, scope="all"),
            "board, mine": _queries(client, BOARD, scope="mine"),
            "queue, all": _queries(client, QUEUE, scope="all"),
            "queue, mine": _queries(client, QUEUE, scope="mine"),
        }

    def assign(association_id: Any) -> None:
        executed(
            "assign_staff",
            {
                "association_id": str(association_id),
                "staff_user_id": str(world.company.admin_id),
                "assigned": True,
            },
            admin,
        )

    for _ in range(3):
        assign(new_association(admin))
    with_three = asked()
    for _ in range(27):
        assign(new_association(admin))
    with_thirty = asked()

    assert len(board(client, scope="all")["items"]) == 32
    assert len(board(client, scope="mine")["items"]) == 32
    for name, statements in with_three.items():
        assert len(with_thirty[name]) == len(statements), name
        # The fixture's one statement is of a closed month: its figures are
        # not read.
        assert not any(figures in sql for sql in statements), name

    # A statement of an open month that is not reconciled: no figures are
    # read for it. Reconciled, they are read once.
    books, accounts = banked_books(world, "operating_cash")
    assign(books.association_id)
    reconciled_statement(admin, accounts["operating_cash"], "operating_cash")
    _, more = banked_books(world, "operating_cash")
    quiet_statement(admin, more["operating_cash"], "operating_cash")
    for name, statements in asked().items():
        assert len([sql for sql in statements if figures in sql]) == 1, name
