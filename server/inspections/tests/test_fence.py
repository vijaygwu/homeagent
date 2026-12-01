"""The fence around the ten tables of the inspections, with two companies
(the section "Fixture" of docs/specs/m4-7-1-inspections.md).

The tests' fixture gains nothing from this piece, so the shared test of
the fence, tenancy/tests/test_fence.py, holds the ten tables with no row
for a company and shows nothing of them. Here each of two companies is
given a row of each of the ten, by raw SQL, and neither reads or writes
the other's, by raw SQL and through the ORM. The test is rolled back.

`one_of_each` writes a row of each of the five tables of the agent that
reads the photographs as well, so the lists below hold the fifteen and
the test holds each. The five's own test of the fence, with the agent,
the proposal and the staff member a row of them names, is in
test_reading_tables.py.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import ProgrammingError, transaction

from conftest import CompanyData, TwoCompanies
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionPhotographWithdrawal,
    InspectionRound,
    InspectionRule,
    PhotographLook,
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
    Violation,
    ViolationClosing,
    ViolationClosingProposal,
    ViolationNotice,
    ViolationNoticeSighting,
)
from inspections.tests.raw_rows import insert, one_of_each
from inspections.tests.support import inspection_rows, png, run_sql
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES

# The ten tables, written out, each with its model, and after them the five
# of the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md), which `one_of_each` writes a
# row of as well.
MODELS: dict[str, Any] = {
    "inspection_rule": InspectionRule,
    "inspection_round": InspectionRound,
    "inspection_photograph": InspectionPhotograph,
    "inspection_photograph_image": InspectionPhotographImage,
    "inspection_photograph_withdrawal": InspectionPhotographWithdrawal,
    "violation": Violation,
    "violation_closing": ViolationClosing,
    "inspection_finding": InspectionFinding,
    "violation_notice": ViolationNotice,
    "violation_notice_sighting": ViolationNoticeSighting,
    "photograph_reading": PhotographReading,
    "photograph_reading_rule": PhotographReadingRule,
    "photograph_reading_proposal": PhotographReadingProposal,
    "violation_closing_proposal": ViolationClosingProposal,
    "photograph_look": PhotographLook,
}
TABLES = tuple(MODELS)
# The columns of each table that name another row, each with what it
# names: a table of the fifteen, or one of the three a row of the ten
# stands on.
NAMES = {
    "inspection_rule": {"association_id": "association", "document_id": "document"},
    "inspection_round": {"association_id": "association"},
    "inspection_photograph": {"round_id": "inspection_round", "unit_id": "unit"},
    "inspection_photograph_image": {"photograph_id": "inspection_photograph"},
    "inspection_photograph_withdrawal": {"photograph_id": "inspection_photograph"},
    "violation": {"association_id": "association", "unit_id": "unit"},
    "violation_closing": {"violation_id": "violation", "unit_id": "unit"},
    "inspection_finding": {
        "photograph_id": "inspection_photograph",
        "rule_id": "inspection_rule",
        "violation_id": "violation",
    },
    "violation_notice": {
        "violation_id": "violation",
        "rule_id": "inspection_rule",
        "photograph_id": "inspection_photograph",
    },
    "violation_notice_sighting": {
        "notice_id": "violation_notice",
        "finding_id": "inspection_finding",
    },
    # Of the five, the rows of the fifteen each names. The agent, the
    # proposal and the staff member three of them name beside are asked
    # for in test_reading_tables.py, which is the five's own test of the
    # fence.
    "photograph_reading": {"photograph_id": "inspection_photograph"},
    "photograph_reading_rule": {
        "reading_id": "photograph_reading",
        "rule_id": "inspection_rule",
    },
    "photograph_reading_proposal": {"reading_id": "photograph_reading"},
    "violation_closing_proposal": {
        "violation_id": "violation",
        "photograph_id": "inspection_photograph",
    },
    "photograph_look": {"photograph_id": "inspection_photograph"},
}


def _picture_of(company: CompanyData) -> bytes:
    """A file of the company's own, so that its bytes tell the two apart."""
    return png(tail=company.name.encode())


def _stands_on(company: CompanyData) -> dict[str, UUID]:
    """The association, the home and the document the company's rows of
    the ten name."""
    return {
        "association": company.association_ids[0],
        "unit": company.unit_ids[0],
        "document": company.document_id,
    }


@pytest.mark.django_db
def test_neither_company_reads_the_others_rows(two_companies: TwoCompanies) -> None:
    """protects=design rule 1's fence and ledger rule 8 for the ten tables:
    a company reads and writes only its own rule lines, rounds,
    photographs and their bytes, withdrawals, violations, closings,
    findings, notices and sightings, by raw SQL and through the ORM;
    fails_when=with one company set, a row of the other is returned from
    one of the ten tables, when all rows are asked for, when the other's
    row is asked for by its id, by its company or by a row it names, by
    raw SQL or through a model; a copy of the other company's row can be
    written from here, by raw SQL or through a model; a row of either is
    read with no company set; or the fixture's companies hold a row of
    the ten before this test writes one;
    no_claim=two companies of the fixture, each given one row of each
    table by raw SQL; the readings and the commands are other tests'.
    """
    a, b = two_companies.a, two_companies.b
    assert run_sql("SELECT current_user") == [("homeagent_app",)]

    # The fixture gave neither company a row of the ten, and the shared
    # test of the fence says so.
    for table in TABLES:
        assert FENCED_TABLES[table] == ("company_id", 0)
    made: dict[UUID, dict[str, UUID]] = {}
    for company in (a, b):
        set_company(company.id)
        assert inspection_rows() == {table: [] for table in TABLES}
        made[company.id] = one_of_each(
            company.id,
            company.association_ids[0],
            company.unit_ids[0],
            company.document_id,
            content=_picture_of(company),
        )
    assert _picture_of(a) != _picture_of(b)

    for company, other in ((a, b), (b, a)):
        own_ids, their_ids = made[company.id], made[other.id]
        named_by_them = {**_stands_on(other), **their_ids}

        # What the other company holds, read as that company: every row
        # as its model gives it, to be tried from this company below.
        set_company(other.id)
        the_others = inspection_rows()
        copies: dict[str, dict[str, Any]] = {}
        for table, model in MODELS.items():
            (row,) = model._default_manager.values()
            assert (row["id"], row["company_id"]) == (their_ids[table], other.id)
            del row["id"], row["created_at"]
            if "content" in row:
                row["content"] = bytes(row["content"])
            copies[table] = row

        set_company(company.id)
        own = inspection_rows()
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
                insert(table, copies[table])
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                manager.create(**copies[table])
        # The bytes a company reads are its own file.
        image = InspectionPhotographImage.objects.get()
        assert bytes(image.content) == _picture_of(company)
        assert bytes(image.content) != _picture_of(other)
        assert run_sql(
            "SELECT count(*) FROM inspection_photograph_image WHERE content = %s",
            [_picture_of(other)],
        ) == [(0,)]
        # A row found by what it names leads only to rows of this company.
        finding = InspectionFinding.objects.select_related(
            "photograph__round", "photograph__unit", "rule__document", "violation"
        ).get()
        assert {
            finding.company_id,
            finding.photograph.company_id,
            finding.photograph.round.company_id,
            finding.photograph.unit.company_id,
            finding.rule.company_id,
            finding.rule.document.company_id,
            finding.violation.company_id,
        } == {company.id}

        # Nothing of either company was changed by what was tried.
        assert inspection_rows() == own
        set_company(other.id)
        assert inspection_rows() == the_others

    # With no company set, no row of either.
    set_company(None)
    for table, model in MODELS.items():
        assert run_sql(f"SELECT 1 FROM {table}") == [], table
        assert not model._default_manager.exists(), table
        for company in (a, b):
            assert not model._default_manager.filter(
                pk=made[company.id][table]
            ).exists(), table
