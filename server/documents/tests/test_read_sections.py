"""`read_sections`, which reads the sections a page cites of many documents
at once, held to `read_document`, the one place that says which amendment
stands in a section's place (document rule 3). Every test is rolled back.
"""

from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.auth import StaffRequest
from conftest import TwoCompanies, staff_actor
from documents.api import read_document, read_sections
from documents.tests.support import new_association, record, section
from tenancy.context import set_company

pytestmark = pytest.mark.django_db


def test_a_section_is_read_as_its_document_reads_it(
    two_companies: TwoCompanies,
) -> None:
    """protects=document rule 3: a section read among many is replaced
    exactly where the document's own reading says so, for a base document,
    for an amendment and for one a later amendment replaced in turn;
    fails_when=the two readings differ for one section, a pair that names
    no section or another company's has one, or the statements grow with
    the sections;
    no_claim=the reading says that a section is replaced, and not by which
    amendment.
    """
    company = two_companies.a
    set_company(company.id)
    actor = staff_actor(company.admin_id)
    documents: list[UUID] = []
    for _ in range(2):
        association_id = new_association(actor)
        base = record(
            actor, association_id, sections=[section(n) for n in ("1", "2", "3", "4")]
        )
        documents.append(base)
        # Recorded in another order than their dates, two of one date.
        for title, effective, numbers in (
            ("C", "2023-01-01", ("2", "3")),
            ("A", "2021-01-01", ("2", "5")),
            ("D", "2023-01-01", ("3",)),
            ("B", "2022-01-01", ("5",)),
        ):
            documents.append(
                record(
                    actor,
                    association_id,
                    kind="amendment",
                    title=title,
                    effective_date=effective,
                    amends=base,
                    sections=[section(n, body=f"{title} {n}.") for n in numbers],
                )
            )
    expected = {}
    for document_id in documents:
        body = read_document(StaffRequest(), document_id).value
        for shown in body["sections"]:
            expected[document_id, shown["number"]] = (
                body["title"],
                shown["number"],
                shown["heading"],
                shown["body"],
                shown["replaced_by"] is not None,
            )
    assert {found[-1] for found in expected.values()} == {True, False}
    missing = [
        (uuid4(), "1"),
        (documents[0], "99"),
        (two_companies.b.document_id, "1"),
    ]
    with CaptureQueriesContext(connection) as many:
        found = read_sections([*expected, *missing])
    assert {
        key: (row.title, row.number, row.heading, row.body, row.replaced)
        for key, row in found.items()
    } == expected
    with CaptureQueriesContext(connection) as one:
        read_sections([(documents[0], "2")])
    assert len(many) == len(one) == 3
    with CaptureQueriesContext(connection) as none:
        assert read_sections([]) == {}
    assert len(none) == 0
