"""The fence around the three tables of owners' emails, with two companies
(the section "Fixture" of docs/specs/m4-2-1-owner-emails.md).

The tests' fixture gains nothing from this piece, so the shared test of
the fence, tenancy/tests/test_fence.py, holds the three tables with no row
for a company and shows nothing of them. Here each of two companies is
given a row of each of the three, by raw SQL, and neither reads or writes
the other's, by raw SQL and through the ORM. The test is rolled back.
"""

import json
from typing import Any
from uuid import UUID

import pytest
from django.db import ProgrammingError, transaction

from conftest import CompanyData, TwoCompanies
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReply
from correspondence.tests.raw_rows import insert, one_of_each
from correspondence.tests.support import correspondence_rows, run_sql
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES

# The three tables, written out, each with its model.
MODELS: dict[str, Any] = {
    "owner_email": OwnerEmail,
    "owner_reply": OwnerReply,
    "owner_email_handling": OwnerEmailHandling,
}
TABLES = tuple(MODELS)
# The columns of each table that name another row, each with what it
# names: a table of the three, or one of the three a reply and a handling
# stand on. An email names no row.
NAMES: dict[str, dict[str, str]] = {
    "owner_email": {},
    "owner_reply": {
        "email_id": "owner_email",
        "association_id": "association",
        "unit_id": "unit",
        "staff_user_id": "staff_user",
    },
    "owner_email_handling": {
        "email_id": "owner_email",
        "reply_id": "owner_reply",
        "staff_user_id": "staff_user",
    },
}


def _stands_on(company: CompanyData) -> dict[str, UUID]:
    """The association, the home and the staff member the company's reply
    and its handling name."""
    return {
        "association": company.association_ids[0],
        "unit": company.unit_ids[0],
        "staff_user": company.admin_id,
    }


def _as_sent(table: str, row: dict[str, Any]) -> dict[str, Any]:
    """A row a model gave, as raw SQL sends it: a reply's parts as JSON
    text."""
    if table == "owner_reply":
        return {**row, "parts": json.dumps(row["parts"])}
    return row


@pytest.mark.django_db
def test_neither_company_reads_the_others_rows(two_companies: TwoCompanies) -> None:
    """protects=design rule 1's fence and ledger rule 8 for the three
    tables: a company reads and writes only its own emails of owners,
    replies and handlings, by raw SQL and through the ORM;
    fails_when=with one company set, a row of the other is returned from
    one of the three tables, when all rows are asked for, when the other's
    row is asked for by its id, by its company or by a row it names, by
    raw SQL or through a model; a copy of the other company's row can be
    written from here, by raw SQL or through a model; a row of either is
    read with no company set; or the fixture's companies hold a row of
    the three before this test writes one;
    no_claim=two companies of the fixture, each given one row of each
    table by raw SQL; the readings and the commands are other tests'.
    """
    a, b = two_companies.a, two_companies.b
    assert run_sql("SELECT current_user") == [("homeagent_app",)]

    # The fixture gave neither company a row of the three, and the shared
    # test of the fence says so.
    for table in TABLES:
        assert FENCED_TABLES[table] == ("company_id", 0)
    made: dict[UUID, dict[str, UUID]] = {}
    for company in (a, b):
        set_company(company.id)
        assert correspondence_rows() == {table: [] for table in TABLES}
        made[company.id] = one_of_each(
            company.id,
            company.association_ids[0],
            company.unit_ids[0],
            company.admin_id,
        )
        assert tuple(made[company.id]) == TABLES

    for company, other in ((a, b), (b, a)):
        own_ids, their_ids = made[company.id], made[other.id]
        named_by_them = {**_stands_on(other), **their_ids}

        # What the other company holds, read as that company: every row
        # as its model gives it, to be tried from this company below.
        set_company(other.id)
        the_others = correspondence_rows()
        copies: dict[str, dict[str, Any]] = {}
        for table, model in MODELS.items():
            (row,) = model._default_manager.values()
            assert (row["id"], row["company_id"]) == (their_ids[table], other.id)
            del row["id"], row["created_at"]
            copies[table] = row

        set_company(company.id)
        own = correspondence_rows()
        assert {table: [row[0] for row in rows] for table, rows in own.items()} == {
            table: [row_id] for table, row_id in own_ids.items()
        }
        for table, model in MODELS.items():
            manager = model._default_manager
            # By raw SQL: its own row, and nothing of the other company's,
            # also when asked for by id, by company or by a row it names.
            assert run_sql(f"SELECT id, company_id FROM {table}") == [
                (own_ids[table], company.id)
            ]
            for column, value in (
                ("id", their_ids[table]),
                ("company_id", other.id),
                *(
                    (column, named_by_them[names])
                    for column, names in NAMES[table].items()
                ),
            ):
                assert (
                    run_sql(f"SELECT 1 FROM {table} WHERE {column} = %s", [value]) == []
                ), (table, column)
                # Through the ORM: the same.
                assert not manager.filter(**{column: value}).exists(), (table, column)
            assert list(manager.values_list("id", "company_id")) == [
                (own_ids[table], company.id)
            ]
            assert manager.count() == 1
            with pytest.raises(model.DoesNotExist):
                manager.get(pk=their_ids[table])
            # A copy of the other company's row cannot be written from
            # here, by raw SQL or through the ORM.
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                insert(table, _as_sent(table, copies[table]))
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                manager.create(**copies[table])
        # A row found by what it names leads only to rows of this company.
        handling = OwnerEmailHandling.objects.select_related(
            "email",
            "staff_user",
            "reply__email",
            "reply__association",
            "reply__unit",
            "reply__staff_user",
        ).get()
        assert handling.reply is not None and handling.reply.unit is not None
        assert {
            handling.company_id,
            handling.email.company_id,
            handling.staff_user.company_id,
            handling.reply.company_id,
            handling.reply.email.company_id,
            handling.reply.association.company_id,
            handling.reply.unit.company_id,
            handling.reply.staff_user.company_id,
        } == {company.id}
        assert handling.reply.email_id == handling.email_id == own_ids["owner_email"]

        # Nothing of either company was changed by what was tried.
        assert correspondence_rows() == own
        set_company(other.id)
        assert correspondence_rows() == the_others

    # With no company set, no row of either.
    set_company(None)
    for table, model in MODELS.items():
        assert run_sql(f"SELECT 1 FROM {table}") == [], table
        assert not model._default_manager.exists(), table
        for company in (a, b):
            assert not model._default_manager.filter(
                pk=made[company.id][table]
            ).exists(), table
